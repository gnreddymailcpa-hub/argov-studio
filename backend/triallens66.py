"""Authenticated planning gateway. Only finite vocabulary IDs are accepted by the provider boundary."""
import asyncio
import json
import os
import re
import time
from decimal import Decimal, InvalidOperation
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
    review_plan: bool = True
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
    choices = os.getenv("TL67_QWEN_MODELS", manifest["defaults"]["model"]+",qwen/qwen3-32b:free")
    return [m for m in dict.fromkeys(x.strip() for x in choices.split(","))
            if re.fullmatch(r"(@cf/qwen/[a-z0-9.-]{2,64}|qwen/qwen[a-z0-9.-]{2,64}:free)", m)]


def ready(model):
    if (os.getenv("TL67_KILL_SWITCH") != "off" or model not in profiles()
            or os.getenv("TL68_VERIFIED_FREE_MODEL") != model):
        return False
    if model.endswith(":free"):
        return bool(os.getenv("TL68_OPENROUTER_KEY","").strip())
    return bool(os.getenv("TL67_FREE_ACCOUNT_CONFIRMED") == "yes"
                and re.fullmatch("[0-9a-fA-F]{32}", os.getenv("TL67_CF_ACCOUNT_ID", ""))
                and os.getenv("TL67_CF_API_TOKEN", "").strip())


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
    return s.enabled and ready(s.model) and s.model in profiles()


def period():
    return int(time.time()) // 86400


@router.get("/config")
async def config(user=Depends(current_identity)):
    s = await load()
    return out(dict(paid79=paid_ready79(user), cloud=active(s), default_on=s.cloud_default, revision=s.revision, examples=s.examples,
                    samples=s.samples, followups=s.followups, browser=s.local_browser_ai,
                    review_plan=s.review_plan, timeout=s.timeout, model=s.model if active(s) else None))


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
        if s.enabled and os.getenv("TL67_KILL_SWITCH") != "off":
            raise HTTPException(409, "Cloud planning is blocked by the kill switch. Local analysis remains available.")
        if s.enabled and s.model not in profiles():
            raise HTTPException(409, "The selected model is outside the approved model list.")
        if s.enabled and os.getenv("TL68_VERIFIED_FREE_MODEL") != s.model:
            raise HTTPException(409, "This model has no verified free route. Keep cloud planning disabled.")
        if s.enabled and not ready(s.model):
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
    return out(dict(settings=s.model_dump(), profiles=profiles(), configured=ready(s.model),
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


# Separate transport factory makes offline interception possible without a live key.
transport_client = httpx.AsyncClient


async def provider(s, concepts, draft=None):
    free_route = s.model.endswith(":free")
    if free_route:
        url = "https://openrouter.ai/api/v1/chat/completions"
        key = os.environ["TL68_OPENROUTER_KEY"]
    else:
        account = os.environ["TL67_CF_ACCOUNT_ID"]
        url = f"https://api.cloudflare.com/client/v4/accounts/{account}/ai/v1/chat/completions"
        key = os.environ["TL67_CF_API_TOKEN"]
    instruction = "Plan an investigation. Select primary checks first."
    if draft:
        instruction = ("Review this proposed tool order " + json.dumps(draft) +
                       ". Replace irrelevant checks. Include verification or a query when useful. "
                       "Return the entire revised plan.")
    system = (instruction + f" Priority {s.priority}. Return ONLY a JSON array of 1 to "
              f"{s.max_tools} unique single-letter keys. Never generate clinical answers. "
              "Choose from " + json.dumps(TOOLS))
    message = "Question topics: " + ", ".join(WORDS[k][0] for k in concepts)
    body = {"model":s.model,"messages":[{"role":"system","content":system},{"role":"user","content":message}],
            "temperature":0,"max_tokens":s.tokens,"stream":False}
    if free_route:
        body["usage"] = {"include": True}
        body["provider"] = {"allow_fallbacks":False, "data_collection":"deny",
                            "max_price":{"prompt":0,"completion":0,"request":0}}
        body["reasoning"] = {"enabled":False}
    else:
        body["chat_template_kwargs"] = {"enable_thinking":False}
    async with transport_client(timeout=s.timeout, follow_redirects=False, trust_env=False) as client:
        res = await client.post(url,headers={"Authorization":"Bearer "+key},json=body)
        res.raise_for_status()
        if free_route:
            # Only explicit numeric zero is acceptable. Avoid float underflow.
            try:
                reply = json.loads(res.content, parse_float=Decimal)
            except InvalidOperation as exc:
                raise ValueError("Invalid usage data") from exc
            usage = reply.get("usage")
            cost = usage.get("cost") if isinstance(usage, dict) else None
            if type(cost) not in (int, Decimal) or cost != 0:
                raise ValueError("Free usage could not be verified")
        else:
            reply = res.json()
        return reply["choices"][0]["message"]["content"]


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
    need_rounds = 2 if s.review_plan else 1
    draft = None
    for turn in range(need_rounds):
        if not active(s) or (await load()).revision != s.revision:
            return out({"fallback":True},409)
        if not await reserve("tl66_min", int(time.time())//60, s.minute) or not await reserve("tl66_day", period(), s.daily):
            return out({"fallback":True},429)
        await Audit.log(user.org,user.email,"planning attempt",f"{s.model} r{s.revision} step {turn+1}")
        try:
            raw = await asyncio.wait_for(provider(s,ids,draft),s.timeout)
            if not isinstance(raw,str) or len(raw)>120:
                raise ValueError()
            keys=json.loads(raw)
            if (not isinstance(keys,list) or not 1<=len(keys)<=s.max_tools or
                    any(not isinstance(k,str) or k not in TOOLS for k in keys) or len(set(keys))!=len(keys)):
                raise ValueError()
        except (ValueError, KeyError, IndexError, TypeError, AttributeError, httpx.HTTPError, asyncio.TimeoutError):
            return out({"fallback":True},503)
        await current_identity(request)
        if not active(s) or (await load()).revision != s.revision:
            return out({"fallback":True},409)
        if turn == 0:
            draft = keys
    await Audit.log(user.org,user.email,"planning complete",f"r{s.revision} steps {need_rounds}")
    return out({"tools":keys,"draft":draft,"rounds":need_rounds,"revision":s.revision})

# Stage 79: opt-in synthetic preview only. No provider-controlled execution.
MODEL79 = "gpt-5-mini"
SCOPE79 = {"quality", "changes", "safety"}


def paid_ready79(user):
    return bool(os.getenv("TL79_PAID") == "preview"
                and os.getenv("TL67_KILL_SWITCH") == "off"
                and os.getenv("TL79_OPENAI_KEY")
                and user.role == "Analyst"
                and user.org and user.org == os.getenv("TL79_ORG")
                and re.fullmatch(r"https://[a-z0-9-]+\.preview\.emergentagent\.com",
                                 os.getenv("TL67_PUBLIC_ORIGIN", "")))


@router.post("/plan79")
async def paid79(request: Request, user=Depends(current_identity)):
    data = await read(request, 180)
    tasks = data.get("tasks")
    if (set(data) != {"tasks","ordered","consent"} or data["consent"] is not True
            or type(data["ordered"]) is not bool or type(tasks) is not list
            or not 1 <= len(tasks) <= 3 or any(type(t) is not str or t not in SCOPE79 for t in tasks)
            or len(set(tasks)) != len(tasks)):
        raise HTTPException(400, "Invalid planning scope")
    if not paid_ready79(user) or active(await load()):
        return out({"fallback":True},409)
    # Fixed lifetime limit across replicas. Reserve failures too. Never auto-reset.
    if not await reserve("stage79.preview", 1, 10):
        return out({"fallback":True},429)
    await Audit.log(user.org,user.email,"paid79 attempt",MODEL79)
    body = dict(model=MODEL79, store=False, reasoning_effort="minimal",
                max_completion_tokens=256, response_format={"type":"json_object"},
                messages=[dict(role="system",content='Order all supplied review tasks exactly once. If ordered preserve sequence. Otherwise prioritize data integrity and revision checks before safety. Return only JSON {"plan":["quality"]} with the appropriate task list.'),
                          dict(role="user",content=json.dumps(dict(tasks=tasks,ordered=data["ordered"])))])
    try:
        async with transport_client(timeout=9,trust_env=False) as client:
            if not paid_ready79(user):
                return out({"fallback":True},409)
            res = await asyncio.wait_for(client.post("https://api.openai.com/v1/chat/completions",
                headers={"Authorization":"Bearer "+os.environ["TL79_OPENAI_KEY"]},json=body),10)
            res.raise_for_status()
            reply = res.json()
            tokens = reply["usage"]["total_tokens"]
            choice = reply["choices"][0]
            answer = json.loads(choice["message"]["content"])
            plan = answer["plan"]
            if (type(tokens) is not int or tokens <= 0 or choice["finish_reason"]!="stop"
                    or set(answer)!={"plan"} or type(plan) is not list or len(plan)!=len(tasks)
                    or set(plan)!=set(tasks) or (data["ordered"] and plan!=tasks)):
                raise ValueError()
    except (httpx.HTTPError, asyncio.TimeoutError, ValueError, TypeError, KeyError, IndexError):
        await Audit.log(user.org,user.email,"paid79 fallback",MODEL79)
        return out({"fallback":True})
    await Audit.log(user.org,user.email,"paid79 accepted",f"{MODEL79} tokens={tokens}")
    return out(dict(plan=plan,tokens=tokens))
