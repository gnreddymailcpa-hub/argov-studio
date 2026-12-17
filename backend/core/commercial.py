"""Current-month USD simulations. No payment or ledger mutations."""
from typing import Annotated, Literal
from pydantic import BaseModel, ConfigDict, Field
from pymongo.errors import DuplicateKeyError
from core import meter, subscriptions
from core.db import db, now_iso

KEY = "commercial_preview"
Cents = Annotated[int, Field(ge=0, le=100000000)]
Points = Annotated[int, Field(ge=0, le=10000)]


class Strict(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid", str_strip_whitespace=True)


class Rate(Strict):
    monthly: Cents = 0
    seat: Cents = 0
    included: int = Field(default=0, ge=0, le=1000000)
    managed: Cents = 0
    byok: Cents = 0


class Catalog(Strict):
    Pilot: Rate = Field(default_factory=Rate)
    Team: Rate = Field(default_factory=Rate)
    Enterprise: Rate = Field(default_factory=Rate)
    tax: Points = 0
    commission: Points = 0
    gateway: Literal["Disabled", "Stripe", "Razorpay"] = "Disabled"


class Update(Strict):
    revision: int = Field(ge=0, le=2147483647)
    catalog: Catalog
    reason: str = Field(min_length=3, max_length=180)


async def settings():
    row = await db.platform_settings.find_one({"key": KEY})
    return row["value"] if row else dict(revision=0, catalog=Catalog().model_dump(), history=[])


async def save(body, actor):
    current = await settings()
    if current["revision"] != body.revision:
        return False
    revision = body.revision + 1
    catalog = body.catalog.model_dump()
    event = dict(revision=revision, actor=actor, time=now_iso(), reason=body.reason,
                 before=current["catalog"], after=catalog)
    value = dict(revision=revision, catalog=catalog, history=(current["history"]+[event])[-50:])
    try:
        result = await db.platform_settings.update_one(
            {"key": KEY, "value.revision": body.revision},
            {"$set": {"value": value}}, upsert=body.revision == 0)
    except DuplicateKeyError:
        return False
    return bool(result.modified_count or result.upserted_id is not None)


def quote(org, members, usage, config, month):
    catalog = config["catalog"]
    rate = catalog.get(org["plan"]) if org["plan"] in ("Pilot","Team","Enterprise") else None
    eligible = bool(rate and subscriptions.state(org) == "active" and not org.get("suspended"))
    rate = rate or Rate().model_dump()
    managed = usage.get("managed", 0)
    byok = usage.get("byok", 0)
    lines = dict(base=rate["monthly"], seats=members*rate["seat"],
                 managed=max(0, managed-rate["included"])*rate["managed"], byok=byok*rate["byok"])
    if not eligible:
        lines = dict.fromkeys(lines, 0)
    subtotal = sum(lines.values())
    tax = (subtotal*catalog["tax"]+5000)//10000
    return dict(month=month, revision=config["revision"], lines=lines, tax=tax,
                subtotal=subtotal, total=subtotal+tax, managedCalls=managed, byokCalls=byok,
                included=rate["included"], pending=usage.get("pending", 0), payments=False)


async def usage_by_scope(month, scope=None):
    match = {"month": month, "scope": scope or {"$regex": "^org-"}}
    completed = {"$eq": ["$state", "Completed"]}
    own = {"$ifNull": ["$byok", False]}
    managed = {"$and": [completed, {"$eq": [own, False]}]}
    def total(condition, value=1):
        return {"$sum": {"$cond": [condition, value, 0]}}
    group = {"_id": "$scope", "managed": total(managed), "cost": total(managed, "$cost"),
             "byok": total({"$and": [completed, own]}),
             "pending": total({"$in": ["$state", ["InFlight", "Unconfirmed", "Adjusting"]]})}
    return {r["_id"]: r async for r in db.usage_events.aggregate([{"$match": match}, {"$group": group}])}


async def customer(org, members):
    month = meter.month()
    scope = "org-" + org["org_id"]
    usage = await usage_by_scope(month, scope)
    return quote(org, members, usage.get(scope, {}), await settings(), month)


async def overview():
    config = await settings()
    month = meter.month()
    usage = await usage_by_scope(month)
    counts = {r["_id"]: r["n"] async for r in db.memberships.aggregate([
        {"$group": {"_id": "$org_id", "n": {"$sum": 1}}}])}
    revenue = tax = cost = pending = tenants = 0
    async for org in db.organizations.find({}, {"org_id":1,"plan":1,"subscription":1,"trial_end":1,"term_end":1,"suspended":1}):
        oid = org["org_id"]
        row = usage.get("org-"+oid, {})
        q = quote(org, counts.get(oid, 0), row, config, month)
        revenue += q["subtotal"]
        tax += q["tax"]
        cost += row.get("cost", 0)
        pending += q["pending"]
        tenants += 1
    cents = (cost+5000000)//10000000
    return dict(**config, payments=False, month=month, tenants=tenants, revenue=revenue,
                tax=tax, cost=cents, contribution=revenue-cents, pending=pending)
