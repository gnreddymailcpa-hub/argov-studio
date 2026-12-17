"""Scope-bound reusable connections. Provisioning and secrets stay on the server."""
import asyncio
import base64
import hashlib
import json
import os
import re
import secrets
import time
from urllib.parse import urlencode, urlsplit

import httpx
from cryptography.fernet import InvalidToken
from core.sovereignty import vault
from pymongo.errors import DuplicateKeyError

from core import connectors, postgres, private_routes
from core.db import db, new_id

MS = "https://login.microsoftonline.com/organizations/oauth2/v2.0/"
OAUTH = {
    "google": ("https://accounts.google.com/o/oauth2/v2/auth", "https://oauth2.googleapis.com/token",
               "https://www.googleapis.com/auth/drive.metadata.readonly"),
    "microsoft": (MS+"authorize", MS+"token", "offline_access https://graph.microsoft.com/Files.Read"),
}
READ = {
    "google": ("https://www.googleapis.com/drive/v3/files", {"fields":"files(id,name,mimeType)", "pageSize":10}, "files"),
    "microsoft": ("https://graph.microsoft.com/v1.0/me/drive/root/children", {"$select":"id,name", "$top":10}, "value"),
    "hubspot": ("https://api.hubapi.com/crm/v3/objects/contacts", {"limit":10, "properties":"firstname,lastname"}, "results"),
}


def profiles(scope, *, private_pg=False, route_for=None):
    try:
        rows = json.loads(os.getenv("ARGOV_CONNECTIONS", "[]"),
                          object_pairs_hook=private_routes.distinct if private_routes.enabled() else None)
    except (ValueError, RecursionError):
        return {}
    result = {}
    for p in rows if isinstance(rows, list) else []:
        if not isinstance(p, dict) or p.get("scope") != scope:
            continue
        key, provider = p.get("id"), p.get("provider")
        if route_for is not None and key != route_for:
            continue
        if not isinstance(key, str) or not re.fullmatch(r"lib_[a-z0-9_]{1,30}", key):
            continue
        # Server credentials are keyed by ID, so duplicates across tenants fail closed.
        if sum(isinstance(r, dict) and r.get("id") == key for r in rows) != 1:
            continue
        route = None
        if private_routes.enabled():
            try:
                route = private_routes.resolve(p)
            except ValueError:
                continue
            if route_for is not None:
                result[key] = route
                continue
        if provider == "postgres" and isinstance(p.get("label"), str) and postgres.valid(p):
            row = dict(id=key, label=p["label"], kind="PostgreSQL", url="Read-only approved views",
                       operation="Adverse events by arm", cutoff=p["cutoff"], version=p["version"])
            result[key] = (provider, p if private_pg else row, route.digest if route else postgres.digest(p))
            continue
        if provider not in (*READ, "postgrest", "mcp") or not isinstance(p.get("label"), str):
            continue
        op = p.get("operation") if provider == "mcp" else provider+"_read"
        if not isinstance(op, str) or not re.fullmatch(r"[\w.-]{1,100}", op):
            continue
        url = READ[provider][0] if provider in READ else p.get("url")
        if not isinstance(url, str) or not re.fullmatch(r"https://[a-zA-Z0-9.-]+/[\w./~-]*", url):
            continue
        row = dict(id=key, label=p["label"][:100], url=url, operation=op, kind="MCP" if provider=="mcp" else "GET")
        digest = hashlib.sha256(json.dumps([scope, provider, row, p.get("version"), os.getenv("ARGOV_"+provider.upper()+"_CLIENT_ID")]).encode()).hexdigest()
        if route:
            row["url"] = "Private read · " + route.policy["region"]
            digest = route.digest
        result[key] = (provider, row, digest)
    return result


def pg_profile(scope, key, fingerprint):
    provider, profile, actual = profiles(scope, private_pg=True)[key]
    if provider != "postgres" or actual != fingerprint:
        raise ValueError
    return profile


def oauth_config(provider, scope):
    if private_routes.enabled():
        raise ValueError
    uri = os.environ["ARGOV_OAUTH_REDIRECT_URI"]
    parsed = urlsplit(uri)
    prefix = "ARGOV_"+provider.upper()
    client, secret = os.environ[prefix+"_CLIENT_ID"], os.environ[prefix+"_CLIENT_SECRET"]
    if not client or not secret or not parsed.hostname or parsed.scheme != "https" or parsed.path != "/api/connections/callback" or parsed.query or parsed.fragment:
        raise ValueError
    vault(scope)
    return dict(client_id=client, redirect_uri=uri), secret


def private_route(d):
    if not private_routes.enabled() or d.get("blocked"):
        return None
    route = profiles(d["scope"], route_for=d["key"]).get(d["key"])
    return route if route and route.digest == d["_id"] else None


def key_for(d):
    if private_routes.enabled() or d.get("_id", "").startswith("private-"):
        route = private_route(d)
        return route.secret if route else None
    return os.getenv("ARGOV_KEY_"+d["key"].upper())


def ready(provider, d):
    if provider not in OAUTH:
        return bool(key_for(d))
    try:
        oauth_config(provider, d["scope"])
        return bool(d.get("token") and vault(d["scope"]).decrypt(d["token"].encode()))
    except (KeyError, InvalidToken, ValueError):
        return False


async def state(scope, key, digest):
    empty = dict(_id=digest, scope=scope, key=key, rev="", agents=[])
    if private_routes.enabled() or digest.startswith("private-"):
        route = private_route(empty)
        if not route or not await private_routes.observe(db.connection_vault, route):
            return dict(empty, blocked=True)
    return await db.connection_vault.find_one({"_id":digest}) or empty


def revision(d):
    # An empty vault must still distinguish the exact profile reviewed by the Owner.
    if d["_id"].startswith("private-"):
        return hashlib.sha256((d["_id"] + ":" + d["rev"]).encode()).hexdigest()
    return d["rev"]


async def current(d):
    fresh = await state(d["scope"], d["key"], d["_id"])
    if fresh.get("blocked") or fresh["rev"] != d["rev"]:
        raise ValueError("Private connection changed.")


async def save(d, **changes):
    if private_routes.enabled() or d["_id"].startswith("private-"):
        await current(d)
    try:
        r = await db.connection_vault.update_one({"_id":d["_id"], "rev":d["rev"]},
            {"$set":dict(scope=d["scope"], key=d["key"], rev=new_id(), **changes)}, upsert=not d["rev"])
        if not r.matched_count and not r.upserted_id:
            raise ValueError
    except DuplicateKeyError:
        raise ValueError from None


async def listing(scope, aid=None):
    result = {}
    for key, (provider, row, digest) in profiles(scope).items():
        if aid and provider == "postgres":
            continue  # never expose a database as an HTTP or model tool
        d = await state(scope, key, digest)
        connected = ready(provider, d)
        if aid:
            if connected and aid in d["agents"]:
                result[key] = dict(row, revision=d["binding"])
        else:
            result[key] = dict(row, provider=provider, oauth=provider in OAUTH, connected=connected,
                               rev=revision(d), agents=d["agents"], check=d.get("check"))
            if private_routes.enabled():
                route = private_route(d)
                result[key]["private"] = (dict(region=route.policy["region"], generation=route.generation)
                                          if route else {"blocked":True})
    return result


async def start(provider, d, uid):
    config, _ = oauth_config(provider, d["scope"])
    state_id, verifier = secrets.token_urlsafe(32), secrets.token_urlsafe(48)
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip("=")
    pending = dict(uid=uid, digest=hashlib.sha256(state_id.encode()).hexdigest(),
                   verifier=vault(d["scope"]).encrypt(verifier.encode()).decode(), until=time.time()+600)
    await save(d, pending=pending, agents=d["agents"])
    if provider == "google":
        config.update(access_type="offline", prompt="consent")
    return OAUTH[provider][0]+"?"+urlencode(dict(config, response_type="code", scope=OAUTH[provider][2],
                                              state=state_id, code_challenge=challenge, code_challenge_method="S256"))


async def exchange_token(d, provider, params):
    config, secret = oauth_config(provider, d["scope"])
    async with httpx.AsyncClient(trust_env=False, timeout=12) as client:
        reply = await client.post(OAUTH[provider][1], data=dict(config, client_secret=secret, **params))
        reply.raise_for_status()
        data = reply.json()
    if not isinstance(data, dict) or not data.get("access_token"):
        raise ValueError
    token = dict(access=data["access_token"], refresh=data.get("refresh_token") or params.get("refresh_token"),
                 expires=time.time()+int(data.get("expires_in", 3600)))
    return vault(d["scope"]).encrypt(json.dumps(token).encode()).decode()


async def finish(d, code):
    provider, _, digest = profiles(d["scope"])[d["key"]]
    if digest != d["_id"] or not code:
        raise ValueError
    verifier = vault(d["scope"]).decrypt(d["pending"]["verifier"].encode()).decode()
    token = await exchange_token(d, provider, dict(grant_type="authorization_code", code=code, code_verifier=verifier))
    await save(d, token=token, agents=[], binding=new_id(), check=None, pending=None)


async def credential(provider, d):
    if provider not in OAUTH:
        return key_for(d)
    t = json.loads(vault(d["scope"]).decrypt(d["token"].encode()))
    if t["expires"] <= time.time()+60:
        if not t["refresh"]:
            raise ValueError
        encrypted = await exchange_token(d, provider, dict(grant_type="refresh_token", refresh_token=t["refresh"]))
        result = await db.connection_vault.update_one({"_id":d["_id"], "rev":d["rev"], "token":d["token"]},
                                                        {"$set":{"token":encrypted}})
        if not result.matched_count:
            raise ValueError
        t = json.loads(vault(d["scope"]).decrypt(encrypted.encode()))
    return t["access"]


async def run(scope, row, args, aid=None, rev=None):
    provider, fixed, digest = profiles(scope)[row["id"]]
    if provider == "postgres":
        raise ValueError
    d = await state(scope, row["id"], digest)
    if not ready(provider, d) or (not aid and rev != d["rev"]):
        raise ValueError
    if aid and (aid not in d["agents"] or row != dict(fixed, revision=d["binding"])):
        raise ValueError
    if provider != "mcp":
        if args:
            raise ValueError
        args = READ[provider][1] if provider in READ else {"limit":10}
    async with asyncio.timeout(25):
        if private_routes.enabled() or digest.startswith("private-"):
            await current(d)
            route = private_route(d)
            if not route or provider != "postgrest":
                raise ValueError
            result = await private_routes.preview(route)
            await current(d)
            return result
        token = await credential(provider, d)
        if not token or (d["rev"] and not await db.connection_vault.find_one({"_id":digest, "rev":d["rev"]})):
            raise ValueError
        async with httpx.AsyncClient(trust_env=False, timeout=12) as client:
            raw = await connectors.exchange(client, fixed, args, credential=token, probe=not aid)
        if provider != "mcp":
            data = json.loads(raw)
            rows = data if provider=="postgrest" else data.get(READ[provider][2]) if isinstance(data, dict) else None
            if not isinstance(rows, list):
                raise ValueError
            raw = json.dumps(rows[:10], ensure_ascii=False)
        return raw.replace(token, "[redacted]")[:20000]


ERRORS = (InvalidToken, KeyError, TypeError, ValueError, TimeoutError, httpx.HTTPError, RecursionError)
