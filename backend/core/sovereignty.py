"""Workspace model boundaries and deployment-provided key references."""
import json
import os
import re
from typing import Literal
from urllib.parse import urlsplit

from cryptography.fernet import Fernet, MultiFernet
from pydantic import BaseModel, ConfigDict, Field
from pymongo.errors import DuplicateKeyError

from core.db import Audit, Settings, db, now_iso


class Boundary(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    revision: int = Field(ge=0, le=2147483647)
    provider: str = Field(max_length=120)
    region: str = Field(max_length=120)
    mode: Literal["any", "customer", "local"]


async def policy(scope, *, database=None):
    return await Settings.get("boundary:"+scope, dict(revision=0, provider="", region="", mode="any"), database=database)


def permits(rule, profile):
    if not profile:
        return False
    return (all(not rule[k] or rule[k] == profile[k] for k in ("provider","region"))
            and (rule["mode"] == "any" or rule["mode"] == profile["billing"])
            and (rule["mode"] != "local" or profile.get("loopback") is True))


def loopback(url):
    return urlsplit(url).hostname in ("127.0.0.1", "::1", "localhost")


async def update(scope, actor, body, profiles, *, database=None):
    database = db if database is None else database
    value = body.model_dump()
    if body.region == "unspecified" or not any(permits(value,p) for p in profiles):
        return False
    value.update(revision=body.revision+1, actor=actor, time=now_iso())
    try:
        result = await database.platform_settings.update_one(
            {"key":"boundary:"+scope,"value.revision":body.revision},
            {"$set":{"value":value}}, upsert=body.revision==0)
    except DuplicateKeyError:
        return False
    if not result.modified_count and not result.upserted_id:
        return False
    await Audit.log(scope, actor, "model_boundary", json.dumps(value), database=database)
    return True


def key_refs(scope):
    configs = json.loads(os.getenv("ARGOV_VAULT_KEYS","{}"))
    if not isinstance(configs,dict):
        raise ValueError("Invalid vault configuration")
    refs = configs.get(scope, [])
    if (not isinstance(refs,list) or (scope in configs and not refs)
            or not all(isinstance(k,str) and re.fullmatch("ARGOV_CMK_[A-Z0-9_]+",k) for k in refs)):
        raise ValueError("Invalid key references")
    return refs


def vault(scope):
    refs = key_refs(scope) or ["ARGOV_OAUTH_ENCRYPTION_KEY"]
    return MultiFernet([Fernet(os.environ[k].encode()) for k in refs])
