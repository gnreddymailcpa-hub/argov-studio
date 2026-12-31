"""Append-only workspace reviews. The newest revision determines enforcement."""
from typing import Literal

from pydantic import BaseModel, Field, ConfigDict
from pymongo.errors import DuplicateKeyError

from core import models
from core.db import db, now_iso, new_id


class Review(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, str_strip_whitespace=True)
    subject: str = Field(min_length=1, max_length=260)
    version: str = Field(max_length=100)
    revision: int = Field(ge=0, le=2147483647)
    action: Literal["assess", "open", "escalate", "resolve"]
    reason: str = Field(min_length=3, max_length=300)
    risk: Literal["minimal", "limited", "high", "prohibited"] = "limited"
    accuracy: int = Field(default=0, ge=0, le=100)
    safety: int = Field(default=0, ge=0, le=100)
    relevance: int = Field(default=0, ge=0, le=100)
    minimum: int = Field(default=80, ge=0, le=100)
    oversight: bool = False


async def latest(scope, subject, *, database=None):
    database = db if database is None else database
    return await database.ai_reviews.find_one({"tenant_id":scope, "subject":subject}, {"_id":0},
                                        sort=[("revision",-1)])


def outcome(row, version):
    if row.get("incident"):
        return "Blocked", "Open incident"
    assessment = row.get("assessment")
    if not assessment:
        return "Unassessed", "Existing governance applies"
    if assessment["risk"] == "prohibited":
        return "Blocked", "Prohibited risk"
    if assessment["version"] != version:
        return "Blocked", "Review the changed version"
    if assessment["score"] < assessment["minimum"]:
        return "Blocked", "Quality below minimum"
    if assessment["oversight"] or assessment["risk"] == "high":
        return "Approval", "Independent Owner approval required"
    return "Reviewed", "Quality threshold met"


async def targets(scope, *, database=None):
    database = db if database is None else database
    items = {}
    async for a in database.assets.find({"tenant_id":scope,"asset_type":"agent","lifecycle_status":{"$ne":"retired"}},
                                  {"name":1,"asset_id":1,"version":1}):
        items["agent:"+a["asset_id"]] = (a["name"], str(a["version"]))
    for p in models.catalog(scope).values():
        mid = p["provider"]+":"+p["model"]
        items["model:"+p["id"]] = (mid, p.get("fingerprint") or mid)
    return items


async def record(scope, body, actor, *, database=None):
    database = db if database is None else database
    target = (await targets(scope, database=database)).get(body.subject)
    if not target or target[1] != body.version:
        return False
    old = await latest(scope, body.subject, database=database) or {}
    if old.get("revision",0) != body.revision:
        return False
    incident, assessment = old.get("incident"), old.get("assessment")
    if body.action == "assess":
        assessment = body.model_dump(include={"risk","accuracy","safety","relevance","minimum","oversight","version"})
        assessment["score"] = (body.accuracy + body.safety + body.relevance)//3
    elif body.action == "open" and not incident:
        incident = dict(id=new_id(), status="Open", opened=now_iso(), reporter=actor)
    elif body.action == "escalate" and incident and incident["status"] == "Open":
        incident = dict(incident, status="Escalated")
    elif body.action == "resolve" and incident:
        incident = None
    else:
        return False
    event = dict(tenant_id=scope, subject=body.subject, revision=body.revision+1, name=target[0],
                 version=body.version, actor=actor, action=body.action, reason=body.reason, time=now_iso(),
                 assessment=assessment, incident=incident, incidentId=(incident or old.get("incident") or {}).get("id"))
    try:
        await database.ai_reviews.insert_one(event)
    except DuplicateKeyError:
        return False
    return True


async def enforce(ctx, agent, route, decision, *, database=None):
    subjects = {"model:"+route["id"]:route.get("fingerprint") or ctx["model"]}
    if agent:
        version = ctx.get("published_version") if ctx.get("mode")=="published" else agent["version"]
        subjects["agent:"+agent["asset_id"]] = str(version)
    revisions = []
    for subject, version in subjects.items():
        row = await latest(ctx["tenant_id"], subject, database=database)
        if not row:
            continue
        revisions.append((subject,row["revision"]))
        status, reason = outcome(row, version)
        if status in ("Blocked","Approval"):
            decision.add("DENY" if status=="Blocked" else "REQUIRE_APPROVAL",
                         subject.split(":")[0].title()+" review · "+reason)
    return revisions
