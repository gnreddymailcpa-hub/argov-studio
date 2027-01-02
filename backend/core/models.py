"""Server-provisioned OpenAI-compatible routes, scoped to one workspace."""
import hashlib
import json
import os
import re
from types import SimpleNamespace as Obj
from urllib.parse import urlsplit

import httpx
from pymongo.errors import DuplicateKeyError

from core import sovereignty
from core.db import db, Settings, Audit, ReleaseStore
from triallens82.managed_model import managed_profile_allowed


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True).encode()).hexdigest()


def catalog(scope):
    out = {"default": dict(id="default", provider="openai", model="gpt-4.1-mini",
                           region="unspecified", billing="managed", ready=bool(os.getenv("EMERGENT_LLM_KEY")))}
    for p in json.loads(os.getenv("ARGOV_MODELS", "[]")):
        if p["workspace"] != scope:
            continue
        for field in ("id", "provider", "region", "model"):
            if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._:/-]{0,119}", p[field]):
                raise ValueError("Invalid model identifier")
        u = urlsplit(p["url"])
        local = p["billing"] == "local"
        if (p["id"] in out or not u.hostname or u.username or u.password or u.query or u.fragment
                or not (u.scheme == "https" or (local and u.scheme == "http" and u.hostname in {"localhost", "127.0.0.1", "::1"}))):
            raise ValueError("Invalid model endpoint")
        key = p.get("keyEnv", "")
        if p["billing"] not in ("local", "customer", "managed"):
            raise ValueError("Invalid model billing")
        if key == "EMERGENT_LLM_KEY":
            if not managed_profile_allowed(scope, p, os.environ):
                raise ValueError("Invalid championship managed model profile")
        elif (key or not local) and not re.fullmatch("ARGOV_KEY_[A-Z0-9_]+", key):
            raise ValueError("Invalid model secret reference")
        rates = {k: p[k] for k in ("input", "cached", "output")}
        if not all(type(x) in (float, int) and 0 <= x <= 100000 for x in rates.values()) or rates["cached"] > rates["input"]:
            raise ValueError("Invalid model rates")
        if not local and (not rates["input"] or not rates["output"]):
            raise ValueError("Remote rates required")
        out[p["id"]] = {**{k: p[k] for k in ("id", "provider", "model", "region", "billing")},
                        "loopback": sovereignty.loopback(p["url"]), "rates": dict(rates, markup=0, byok=p["billing"] != "managed"),
                        "ready": not key or bool(os.getenv(key)), "fingerprint": digest(p)}
        version = p.get("releaseVersion")
        if isinstance(version, str) and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._:/-]{0,119}", version):
            out[p["id"]]["releaseVersion"] = version
    allowed = json.loads(os.getenv("ARGOV_ROUTE_ALLOWLIST", "{}")).get(scope)
    if allowed is None:
        return out
    if not isinstance(allowed, list):
        return {}
    return {k:v for k,v in out.items() if k in allowed}


async def policy(scope, *, database=None):
    return await Settings.get("models:"+scope, {"id": "default", "revision": 0, "agents": [], "region": "unspecified"}, database=database)


async def active(scope, *, database=None):
    rule = await policy(scope, database=database)
    p = catalog(scope).get(rule["id"])
    if not p or p["region"] != rule["region"] or rule.get("fingerprint") != p.get("fingerprint"):
        return None
    boundary = await sovereignty.policy(scope, database=database)
    if not sovereignty.permits(boundary,p):
        return None
    return dict(p, revision=rule["revision"], agents=rule["agents"], boundary=boundary["revision"])


async def configure(scope, actor, body, *, database=None):
    database = db if database is None else database
    p = catalog(scope).get(body.get("id")) if isinstance(body.get("id"), str) else None
    ids = body.get("agents", [])
    rev = body.get("revision")
    if (not sovereignty.permits(await sovereignty.policy(scope, database=database),p) or not p["ready"] or p["region"] != body.get("region") or p.get("fingerprint") != body.get("fingerprint")
            or type(rev) is not int or not isinstance(ids, list) or len(ids)>1000 or any(not isinstance(i,str) for i in ids)):
        return False
    if ids and await database.assets.count_documents({"tenant_id":scope,"asset_type":"agent","asset_id":{"$in":ids}}) != len(ids):
        return False
    mid = p["provider"]+":"+p["model"]
    guard = {"key":"models:"+scope, "value.revision":rev, "release.pending":None}
    control = (await ReleaseStore.read(scope, database=database)).get("release", {})
    active_release = control.get("active")
    if control.get("pending"):
        return False
    if active_release:
        # Additional IDs can publish for review. Only an approved pin authorizes inference.
        if (p.get("fingerprint") != active_release["profile"]["fingerprint"]
                or not all(pin["agent"] in ids for pin in active_release["pins"])):
            return False
        guard["release.revision"] = control["revision"]
    else:
        guard["release.active"] = None
        await database.model_registry.update_one({"model_id":mid}, {"$setOnInsert":{"provider":p["provider"],"name":p["model"],"status":"approved"}}, upsert=True)
    if not await database.model_registry.find_one({"model_id":mid,"status":"approved"}):
        return False
    value = dict(id=p["id"], region=p["region"], fingerprint=p.get("fingerprint"), agents=ids, revision=rev+1, actor=actor)
    try:
        result = await database.platform_settings.update_one(guard,
                                                       {"$set":{"value":value}}, upsert=rev==0)
    except DuplicateKeyError:
        return False
    if not result.modified_count and not result.upserted_id:
        return False
    await Audit.log(scope, actor, "model_route", json.dumps(value), subject=mid, database=database)
    return True


async def send(scope, route, messages, tools, *, stage82=False):
    p = next(p for p in json.loads(os.environ["ARGOV_MODELS"]) if p["workspace"] == scope and digest(p)==route["fingerprint"])
    if p.get("keyEnv") == "EMERGENT_LLM_KEY" and (
            not stage82 or not managed_profile_allowed(scope, p, os.environ)
            or os.getenv("STUDIO82_ENABLED") != "preview"
            or os.getenv("STUDIO82D_RELEASE_APPROVED") != "yes"
            or os.getenv("STUDIO82D_RECOVERY_VERIFIED") != "yes"
            or os.getenv("STUDIO82D_MANAGEMENT_ENABLED")):
        raise ValueError("Championship managed inference refused")
    return await _post(p, messages, tools, stage82)


async def _post(p, messages, tools, stage82):
    headers = {"Authorization":"Bearer "+os.environ[p["keyEnv"]]} if p.get("keyEnv") else {}
    payload = dict(model=p["model"], messages=messages, max_tokens=1800)
    if stage82 and p["provider"]=="openai" and p["model"].startswith("gpt-5.4-mini"):
        payload.pop("max_tokens")
        payload.update(max_completion_tokens=1800,reasoning_effort="none",store=False,response_format={"type":"json_object"})
    if tools:
        payload["tools"] = tools
    async with httpx.AsyncClient(timeout=60, trust_env=False, follow_redirects=False) as client:
        response = await client.post(p["url"], headers=headers, json=payload)
        response.raise_for_status()
        data = response.json()
    message = data["choices"][0]["message"]
    usage = data.get("usage") or {}
    details = Obj(cached_tokens=(usage.get("prompt_tokens_details") or {}).get("cached_tokens",0))
    calls = [Obj(id=t["id"], name=t["function"]["name"], raw_arguments=t["function"]["arguments"])
             for t in message.get("tool_calls") or []]
    return Obj(content=message.get("content"), tool_calls=calls,
               response_id=data.get("id"), response_model=data.get("model"), finish_reason=data["choices"][0].get("finish_reason"),
               usage=Obj(input_tokens=usage.get("prompt_tokens"), output_tokens=usage.get("completion_tokens")),
               raw=Obj(usage=Obj(prompt_tokens_details=details)))
