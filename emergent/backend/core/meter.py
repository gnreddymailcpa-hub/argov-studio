"""Port of meter.mjs: reservation holds, settlement, totals and the /api/costs report (nanodollar accounting)."""
import asyncio
import random
import time
from datetime import datetime, timezone

from core.db import Ledgers, Settings, new_id

PRICE_DEFAULTS = {"input": 0.4, "cached": 0.1, "output": 1.6, "markup": 0}
POLICY_DEFAULTS = {"budget": None, "credits": None, "threshold": 80, "keys": "either", "tokens": None}


def month() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m")


def new_period():
    return {"input": 0, "cached": 0, "output": 0, "byok": 0, "managed": 0, "charge": 0, "calls": 0, "errors": 0, "missing": 0}


def ledger_for(scope, name):
    return {"scope": scope, "name": name, "version": new_id(), "policy": dict(POLICY_DEFAULTS), "periods": {}, "pending": {}, "changes": []}


def price_of(r, inp, cached, out):
    return round(((inp - cached) * r["input"] + cached * r["cached"] + out * r["output"]) * 1000)


def totals(ledger, m=None):
    m = m or month()
    p = {**new_period(), **ledger["periods"].get(m, {})}
    pol = ledger["policy"]
    holds = list(ledger["pending"].values())
    active = [h for h in holds if h["month"] == m]
    held, held_tokens, held_credits = sum(h["cost"] for h in active), sum(h["tokens"] for h in active), sum(h["charge"] for h in holds)
    warnings = []
    for label, value, limit in [("Monthly spend", p["byok"] + p["managed"] + held, pol["budget"]), ("Monthly tokens", p["input"] + p["output"] + held_tokens, pol["tokens"])]:
        if limit is not None and value >= limit * pol["threshold"] / 100:
            warnings.append(label + (" limit reached" if value >= limit else " approaching limit"))
    if pol["credits"] is not None and pol["credits"] <= held_credits:
        warnings.append("Managed credits exhausted")
    if any(time.time() * 1000 - h["time"] > 180000 for h in holds):
        warnings.append("Unresolved usage · contact the platform owner")
    return {**p, "held": held, "heldTokens": held_tokens, "heldCredits": held_credits, "warnings": warnings}


async def mutate(scope, name, update):
    for attempt in range(40):
        if attempt:
            await asyncio.sleep(random.uniform(0.005, 0.03) * min(attempt, 8))
        cur = await Ledgers.get(scope)
        if cur is None:
            await Ledgers.create(ledger_for(scope, name))
            continue
        stop = update(cur)
        if stop:
            return stop
        version = cur["version"]
        cur["version"] = new_id()
        if await Ledgers.cas(scope, version, cur):
            return None
    raise RuntimeError("Concurrent usage updates")


async def estimate_usd(body):
    rates = await Settings.get("pricing", PRICE_DEFAULTS)
    import json as _j
    size = len(_j.dumps({"input": body.get("input"), "instructions": body.get("instructions"), "tools": body.get("tools")}).encode())
    return price_of(rates, size + 2048, 0, 1800) / 1e9


async def reserve(scope, name, body, per_minute, staging_cap):
    rates = await Settings.get("pricing", PRICE_DEFAULTS)
    import json as _j
    size = len(_j.dumps({"input": body.get("input"), "instructions": body.get("instructions"), "tools": body.get("tools")}).encode())
    ceiling = min(1047576, size + 2048 + (len(body["input"]) * 128 if isinstance(body.get("input"), list) else 0) + len(body.get("tools") or []) * 512)
    cost = price_of(rates, ceiling, 0, 1800)
    if not await Ledgers.budget_reserve(cost, staging_cap):
        return {"error": "Staging AI budget reached. No AI request sent.", "status": 402}
    hid = new_id()
    agent = body.get("agent") if isinstance(body.get("agent"), str) else "Agent"
    kind = body.get("kind") if body.get("kind") in ["Workflow", "Team", "Chat", "Builder"] else "Chat"
    hold = {"time": int(time.time() * 1000), "month": month(), "tokens": ceiling + 1800, "cost": cost, "charge": round(cost * (1 + rates["markup"] / 100)),
            "byok": False, "rates": rates, "agent": agent[:100], "kind": kind}

    def upd(l):
        p, t = l["policy"], totals(l, hold["month"])
        if p["keys"] in ("paused", "customer"):
            return {"error": "This API key type is disabled by the workspace policy.", "status": 403}
        if p["budget"] is not None and t["managed"] + t["byok"] + t["held"] + cost > p["budget"]:
            return {"error": "Insufficient monthly budget for the maximum estimated request. Check AI costs.", "status": 402}
        if p["tokens"] is not None and t["input"] + t["output"] + t["heldTokens"] + hold["tokens"] > p["tokens"]:
            return {"error": "Monthly token allowance cannot cover this request. Check AI costs.", "status": 402}
        if p["credits"] is not None and p["credits"] < t["heldCredits"] + hold["charge"]:
            return {"error": "Insufficient managed credits. Check AI costs.", "status": 402}
        if len(l["pending"]) >= 100:
            return {"error": "Too many outstanding requests.", "status": 503}
        minute = int(time.time() // 60)
        if (l.get("window") or {}).get("minute") != minute:
            l["window"] = {"minute": minute, "count": 0}
        if l["window"]["count"] >= per_minute:
            return {"error": "Request limit reached. Wait for the next minute.", "status": 429}
        l["window"]["count"] += 1
        l["pending"][hid] = hold

    try:
        blocked = await mutate(scope, name, upd)
    except Exception:
        await Ledgers.budget_adjust(-cost)  # release the platform hold; nothing was sent to the model
        raise
    if blocked:
        await Ledgers.budget_adjust(-cost)
    return blocked or {"scope": scope, "name": name, "id": hid}


async def settle(ticket, usage, state):
    record = {}

    def upd(l):
        h = l["pending"].get(ticket["id"])
        if not h:
            return True
        if state == "cancelled":
            del l["pending"][ticket["id"]]
            record["delta"] = -h["cost"]
            return
        p = l["periods"].setdefault(h["month"], new_period())
        inp, out, cached = (usage or {}).get("input"), (usage or {}).get("output"), (usage or {}).get("cached", 0)
        st = state
        valid = all(isinstance(n, int) and n >= 0 for n in [inp, out, cached]) and cached <= inp
        if not valid:
            inp = out = cached = 0
            if st != "Failed":
                st = "Unconfirmed"
                p["missing"] += 1
        cost = price_of(h["rates"], inp, cached, out)
        charge = round(cost * (1 + h["rates"]["markup"] / 100))
        p["calls"] += 1; p["input"] += inp; p["cached"] += cached; p["output"] += out; p["charge"] += charge; p["managed"] += cost
        if st == "Failed":
            p["errors"] += 1
        if l["policy"]["credits"] is not None:
            l["policy"]["credits"] -= charge
        if st != "Unconfirmed":
            del l["pending"][ticket["id"]]
        record["delta"] = cost - h["cost"]
        record.update({"event_id": ticket["id"], "scope": ticket["scope"], "time": h["time"], "agent": h["agent"], "kind": h["kind"], "byok": False,
                       "input": inp, "cached": cached, "output": out, "cost": cost, "charge": charge, "state": st})

    try:
        await mutate(ticket["scope"], ticket["name"], upd)
    except Exception:
        # Ledger unreachable after the model answered: keep the hold (it stays visible as "Unresolved usage") and record
        # the observed usage once, so it can be reconciled; the platform reservation is not released early.
        if usage:
            await Ledgers.add_event({"event_id": ticket["id"], "scope": ticket["scope"], "time": int(time.time() * 1000), "agent": "", "kind": "",
                                     "byok": False, "input": int(usage.get("input") or 0), "cached": int(usage.get("cached") or 0),
                                     "output": int(usage.get("output") or 0), "cost": 0, "charge": 0, "state": "Unreconciled"})
        return {}
    if "delta" in record:
        await Ledgers.budget_adjust(record.pop("delta"))
    if record:
        await Ledgers.add_event(record)
    return record


async def report(scope, name, owner: bool):
    l = await Ledgers.get(scope) or ledger_for(scope, name)
    rates = await Settings.get("pricing", PRICE_DEFAULTS)
    hist = [{"id": e["event_id"], **{k: v for k, v in e.items() if k != "event_id"}} for e in await Ledgers.history(scope)]
    out = {"name": l["name"], "month": month(), "policy": l["policy"], "pricing": rates, "usage": totals(l), "history": hist, "periods": l["periods"]}
    if owner:
        out.update({"etag": l["version"], "priceVersion": "", "changes": l.get("changes", []), "pending": l["pending"], "scope": l["scope"]})
    return out
