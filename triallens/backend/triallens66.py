"""Authenticated planning gateway. Only finite vocabulary IDs are accepted by the provider boundary."""
import asyncio
import json
import os
import re
import time
from pathlib import Path
from typing import Literal

import httpx
from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field, ValidationError
from pymongo.errors import DuplicateKeyError

from security import db, Audit, same_origin, current_identity, mfa_elevated

router = APIRouter(prefix="/api/triallens")
manifest = json.loads(Path(__file__).with_name("triallens66.json").read_text())
KEY = "triallens66"
WORDS = manifest["concepts"]
TOOLS = manifest["tools"]


class Settings(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    revision: int = Field(ge=0)
    enabled: bool
    cloud_default: bool
    model: str = Field(max_length=90)
    daily: int = Field(ge=1, le=5000)
    minute: int = Field(ge=1, le=120)
    timeout: int = Field(ge=2, le=25)
    tokens: int = Field(ge=12, le=512)
    max_tools: int = Field(ge=1, le=3)
    priority: Literal["balanced", "integrity", "safety"]
    examples: list[str] = Field(min_length=1, max_length=4)
    followups: bool
    samples: bool
    local_browser_ai: bool


def profiles():
    return [m.strip() for m in os.getenv("TL67_QWEN_MODELS", manifest["defaults"]["model"]).split(",")
            if re.fullmatch(r"@cf/qwen/[a-z0-9.-]{2,64}", m.strip())]


def ready():
    return bool(os.getenv("TL67_FREE_ACCOUNT_CONFIRMED") == "yes"
                and os.getenv("TL67_KILL_SWITCH", "off") == "off"
                and re.fullmatch("[0-9a-fA-F]{32}", os.getenv("TL67_CF_ACCOUNT_ID", ""))
                and os.getenv("TL67_CF_API_TOKEN", "").strip()
                and profiles())


def out(data, status=200):
    return JSONResponse(data, status_code=status, headers={"Cache-Control": "no-store"})


async def load():
    doc = await db.platform_settings.find_one({"key": KEY})
    values = dict(manifest["defaults"])
    if doc:
        values.update(doc["value"])
    elif profiles():
        values["model"] = profiles()[0]
    return Settings.model_validate(values)


async def read(request, maximum):
    origin = os.getenv("TL67_PUBLIC_ORIGIN", "").rstrip("/")
    if (not same_origin(request) or not request.headers["origin"].startswith("https://")
            or (origin and request.headers["origin"] != origin)
            or request.headers.get("content-type", "").split(";")[0].strip() != "application/json"):
        raise HTTPException(403, "Invalid origin or type.")
    body = bytearray()
    async for part in request.stream():
        if len(body) + len(part) > maximum:
            raise HTTPException(413, "Too large.")
        body.extend(part)
    try:
        data = json.loads(body)
        if isinstance(data, dict):
            return data
    except (ValueError, RecursionError):
        pass
    raise HTTPException(400, "Invalid JSON.")


def active(s):
    return s.enabled and ready() and s.model in profiles()


def period():
    return int(time.time()) // 86400


@router.get("/config")
async def config(user=Depends(current_identity)):
    s = await load()
    return out(dict(cloud=active(s), default_on=s.cloud_default, revision=s.revision, examples=s.examples,
                    samples=s.samples, followups=s.followups, browser=s.local_browser_ai,
                    timeout=s.timeout, model=s.model if active(s) else None))


@router.api_route("/admin", methods=["GET", "POST"])
async def admin(request: Request, ident=Depends(current_identity)):
    if not await mfa_elevated(request, ident):
        raise HTTPException(403, "Super Admin verification required.")
    if request.method == "POST":
        try:
            s = Settings.model_validate(await read(request, 4096))
        except ValidationError:
            raise HTTPException(400, "Review the settings and limits.") from None
        if any(not q.strip() or len(q) > 180 or not q.isprintable() for q in s.examples):
            raise HTTPException(400, "Provide short public examples.")
        if s.enabled and (not ready() or s.model not in profiles()):
            raise HTTPException(409, "Check provider secrets, approved models and free account confirmation.")
        old = s.revision
        s.revision += 1
        try:
            result = await db.platform_settings.update_one({"key": KEY, "value.revision": old},
                    {"$set": {"value": s.model_dump()}}, upsert=old == 0)
        except DuplicateKeyError:
            raise HTTPException(409, "Settings changed. Reload.") from None
        if not result.modified_count and not result.upserted_id:
            raise HTTPException(409, "Settings changed. Reload.")
        await Audit.log("platform", ident.email, "triallens_policy", f"r{s.revision} enabled={s.enabled} {s.model} cap={s.daily}")
    s = await load()
    stats = await db.platform_settings.find_one({"key": "tl66_day"}) or {}
    v = stats.get("value", {})
    return out(dict(settings=s.model_dump(), profiles=profiles(), configured=ready(),
                    active=active(s), attempts=v.get("count", 0) if v.get("period") == period() else 0))


async def reserve(key, bucket, limit):
    # Atomic reservations in two fixed documents, shared across replicas.
    collection = db.platform_settings
    try:
        await collection.update_one({"key": key}, {"$setOnInsert": {"key": key, "value": {"period": bucket, "count": 0}}}, upsert=True)
    except DuplicateKeyError:
        pass
    await collection.update_one({"key": key, "value.period": {"$lt": bucket}},
                                {"$set": {"value": {"period": bucket, "count": 0}}})
    result = await collection.update_one({"key": key, "value.period": bucket, "value.count": {"$lt": limit}},
                                         {"$inc": {"value.count": 1}})
    return bool(result.modified_count)


async def provider(s, concepts):
    account = os.environ["TL67_CF_ACCOUNT_ID"]
    url = f"https://api.cloudflare.com/client/v4/accounts/{account}/ai/v1/chat/completions"
    # Both messages are built from server-owned strings only.
    system = ("Choose the best read-only clinical analysis tools. Order by relevance. "
              f"Priority: {s.priority}. Return ONLY a JSON array of one to {s.max_tools} unique tool keys. "
              "Never generate clinical answers. Tools: " + json.dumps(TOOLS))
    message = "Question topics: " + ", ".join(WORDS[k][0] for k in concepts)
    body = {"model": s.model, "messages": [{"role":"system","content":system},{"role":"user","content":message}],
            "temperature":0, "max_tokens":s.tokens, "stream":False,
            "chat_template_kwargs":{"enable_thinking":False}}
    async with httpx.AsyncClient(timeout=s.timeout, follow_redirects=False, trust_env=False) as client:
        res = await client.post(url, headers={"Authorization":"Bearer "+os.environ["TL67_CF_API_TOKEN"]}, json=body)
        res.raise_for_status()
        return res.json()["choices"][0]["message"]["content"]


@router.post("/plan")
async def plan(request: Request, user=Depends(current_identity)):
    payload = await read(request, 384)
    ids = payload.get("concepts")
    if (set(payload) != {"concepts","revision"} or type(payload["revision"]) is not int
            or not isinstance(ids, list) or not 1 <= len(ids) <= 12
            or any(type(i) is not int or not 0 <= i < len(WORDS) for i in ids)
            or ids != sorted(set(ids))):
        raise HTTPException(400, "Only known concept IDs accepted.")
    s = await load()
    if payload["revision"] != s.revision or not active(s):
        return out({"fallback":True}, 409)
    if not await reserve("tl66_min", int(time.time())//60, s.minute) or not await reserve("tl66_day", period(), s.daily):
        return out({"fallback":True}, 429)
    try:
        raw = await asyncio.wait_for(provider(s, ids), s.timeout)
        if not isinstance(raw,str) or len(raw)>120:
            raise ValueError()
        keys=json.loads(raw)
        if (not isinstance(keys,list) or not 1<=len(keys)<=s.max_tools or
                any(not isinstance(k,str) or k not in TOOLS for k in keys) or len(set(keys))!=len(keys)):
            raise ValueError()
    except (ValueError, KeyError, IndexError, TypeError, httpx.HTTPError, asyncio.TimeoutError):
        return out({"fallback":True}, 503)
    if not active(s) or (await load()).revision != s.revision:
        return out({"fallback":True},409)
    return out({"tools":keys,"revision":s.revision})
