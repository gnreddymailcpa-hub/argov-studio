"""Organization contracts are assigned by elevated administrators. No payment side effects."""
from datetime import datetime, timedelta, timezone
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from core import meter, safe
from core.db import Audit, Orgs, db, now_iso


class Contract(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid", str_strip_whitespace=True)
    revision: int = Field(ge=0, le=2147483647)
    plan: Literal["Pilot","Team","Enterprise"]
    status: Literal["active","trial","suspended","cancelled"]
    seats: int = Field(ge=1, le=100)
    limit: int = Field(ge=0, le=1000000)
    schedules: bool
    extend_days: int = Field(ge=0, le=366, default=0)
    trial_days: int = Field(ge=1, le=90, default=14)
    reason: str = Field(min_length=3,max_length=180)


def state(org):
    status = org.get("subscription","active")
    if status == "active" and org.get("term_end") and org["term_end"] <= now_iso():
        return "expired"
    if status == "trial" and (org.get("trial_end") or "") <= now_iso():
        return "expired"
    return status


def caps(org):
    return org.get("caps") or {"limit":max(500,org["limit"]), "seats":max(10,org["seats"])}


async def summary(org, *, database=None):
    database = db if database is None else database
    oid = org["org_id"]
    count = await database.memberships.count_documents({"org_id":oid})
    invites = await database.invites.count_documents({"org_id":oid,"expiry":{"$gt":int(datetime.now(timezone.utc).timestamp()*1000)}})
    return dict(id=oid,name=org["name"],revision=org.get("contract_revision",0),plan=org["plan"],
                status=state(org),term_end=org.get("term_end"),trial_end=org.get("trial_end"),caps=caps(org),seats=org["seats"],members=count,
                invites=invites,limit=org["limit"],used=org["used"] if org["month"]==meter.month() else 0,
                schedules=org.get("schedules_enabled",True),accessSuspended=bool(org.get("suspended")))


async def assign(oid, actor, body, *, database=None):
    database = db if database is None else database
    async with safe.lease("org:"+oid, database=database):
        org = await Orgs.get(oid, database=database)
        if not org or org.get("contract_revision",0)!=body.revision:
            return "Organization changed. Refresh and retry."
        info = await summary(org, database=database)
        if body.seats < info["members"]+info["invites"]:
            return "Remove members or revoke invitations before reducing seats."
        prior = caps(org)
        # Preserve stricter owner limits during upgrades, including a deliberate AI pause.
        limits = {k:min(getattr(body,k),org[k]) if org[k]<prior[k] or org[k]==0 else getattr(body,k)
                  for k in ("seats","limit")}
        end = None
        if body.status=="trial":
            end = org.get("trial_end") if state(org)=="trial" else (
                datetime.now(timezone.utc)+timedelta(days=body.trial_days)).isoformat()
        term = org.get("term_end")
        if body.extend_days:
            if body.status != "active":
                return "Renewals require active status."
            start = datetime.now(timezone.utc)
            if term:
                start = max(start, datetime.fromisoformat(term))
            term = (start + timedelta(days=body.extend_days)).isoformat()
        elif body.status == "active" and term and term <= now_iso():
            return "Set renewal days to reactivate an expired license."
        fields = dict(**limits,term_end=term,plan=body.plan,caps={"limit":body.limit,"seats":body.seats},
                      subscription=body.status,trial_end=end,schedules_enabled=body.schedules,
                      contract_revision=body.revision+1)
        event = dict(actor=actor,time=now_iso(),reason=body.reason,**fields)
        result = await database.organizations.update_one(
            {"org_id":oid,"$expr":{"$eq":[{"$ifNull":["$contract_revision",0]},body.revision]}},
            {"$set":fields,"$push":{"contract_history":{"$each":[event],"$slice":-50}}})
        if not result.modified_count:
            return "Contract changed. Refresh and retry."
        await Audit.log("platform",actor,"contract_"+body.status,body.reason,subject=oid, database=database)
    return None


async def reserve_call(oid, *, database=None):
    database = db if database is None else database
    result = await database.organizations.update_one({
        "org_id":oid,"month":meter.month(),"suspended":{"$ne":True},
        "$or":[{"subscription":{"$exists":False}},{"subscription":"active","$or":[{"term_end":None},{"term_end":{"$gt":now_iso()}}]},
               {"subscription":"trial","trial_end":{"$gt":now_iso()}}],
        "$expr":{"$and":[{"$lt":["$used","$limit"]},{"$lt":["$used",{"$ifNull":["$caps.limit","$limit"]}]}]}
    },{"$inc":{"used":1}})
    return result.modified_count == 1


async def refund_call(oid, month, *, database=None):
    database = db if database is None else database
    await database.organizations.update_one({"org_id":oid, "month":month,"used":{"$gt":0}}, {"$inc":{"used":-1}})
