"""Port of meter.mjs: reservation holds, settlement, totals and the /api/costs report (nanodollar accounting)."""
import asyncio
import random
import time
from datetime import datetime, timezone

from core.db import Ledgers, Settings, db, new_id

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
    held_credits += sum(ledger.get("unconfirmed_holds", {}).values())
    warnings = []
    for label, value, limit in [("Monthly spend", p["byok"] + p["managed"] + held, pol["budget"]), ("Monthly tokens", p["input"] + p["output"] + held_tokens, pol["tokens"])]:
        if limit is not None and value >= limit * pol["threshold"] / 100:
            warnings.append(label + (" limit reached" if value >= limit else " approaching limit"))
    if pol["credits"] is not None and pol["credits"] <= held_credits:
        warnings.append("Managed credits exhausted")
    if any(time.time() * 1000 - h["time"] > 180000 for h in holds):
        warnings.append("Unresolved usage · contact the platform owner")
    return {**p, "held": held, "heldTokens": held_tokens, "heldCredits": held_credits, "warnings": warnings}


async def mutate(scope, name, update, *, database=None):
    for attempt in range(40):
        if attempt:
            await asyncio.sleep(random.uniform(0.005, 0.03) * min(attempt, 8))
        cur = await Ledgers.get(scope, database=database)
        if cur is None:
            await Ledgers.create(ledger_for(scope, name), database=database)
            continue
        stop = update(cur)
        if stop:
            return stop
        version = cur["version"]
        cur["version"] = new_id()
        if await Ledgers.cas(scope, version, cur, database=database):
            return None
    raise RuntimeError("Concurrent usage updates")


async def estimate_usd(body, rates=None, *, database=None):
    rates = rates or await Settings.get("pricing", PRICE_DEFAULTS, database=database)
    import json as _j
    size = len(_j.dumps({"input": body.get("input"), "instructions": body.get("instructions"), "tools": body.get("tools")}).encode())
    return price_of(rates, size + 2048, 0, 1800) / 1e9


async def reserve(scope, name, body, per_minute, staging_cap, rates=None, model="openai:gpt-4.1-mini", *, database=None):
    from core import safe
    try:
        async with safe.lease("platform:budget", database=database):
            await _refresh_budget(database=database)
            return await _reserve(scope, name, body, per_minute, staging_cap, rates, model, database=database)
    except safe.Busy:
        return {"error": "Usage reconciliation busy. Retry later.", "status": 503}


async def _reserve(scope, name, body, per_minute, staging_cap, rates=None, model="openai:gpt-4.1-mini", *, database=None):
    rates = rates or await Settings.get("pricing", PRICE_DEFAULTS, database=database)
    import json as _j
    size = len(_j.dumps({"input": body.get("input"), "instructions": body.get("instructions"), "tools": body.get("tools")}).encode())
    ceiling = min(1047576, size + 2048 + (len(body["input"]) * 128 if isinstance(body.get("input"), list) else 0) + len(body.get("tools") or []) * 512)
    cost = price_of(rates, ceiling, 0, 1800)
    if not await Ledgers.budget_reserve(cost, staging_cap, database=database):
        return {"error": "Staging AI budget reached. No AI request sent.", "status": 402}
    hid = new_id()
    agent = body.get("agent") if isinstance(body.get("agent"), str) else "Agent"
    kind = body.get("kind") if body.get("kind") in ["Workflow", "Team", "Chat", "Builder"] else "Chat"
    hold = {"requires_dispatch": True, "time": int(time.time() * 1000), "month": month(), "tokens": ceiling + 1800, "cost": cost, "charge": 0 if rates.get("byok") else round(cost * (1 + rates["markup"] / 100)),
            "byok": rates.get("byok", False), "model": model, "rates": rates, "agent": agent[:100], "kind": kind}

    def upd(l):
        p, t = l["policy"], totals(l, hold["month"])
        if p["keys"] in ("paused", "managed" if hold["byok"] else "customer"):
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
        blocked = await mutate(scope, name, upd, database=database)
    except Exception:
        await Ledgers.budget_adjust(-cost, database=database)  # release the platform hold; nothing was sent to the model
        raise
    if blocked:
        await Ledgers.budget_adjust(-cost, database=database)
        return blocked
    ticket = {"scope": scope, "name": name, "id": hid}
    # A crash before the dispatch marker means the provider was never contacted.
    await Ledgers.add_event(_event(ticket, hold, "InFlight", dispatched=False), database=database)
    return ticket


async def mark_dispatch(ticket, *, database=None):
    database = db if database is None else database
    res = await database.usage_events.update_one(
        {"event_id": ticket["id"], "state": "InFlight", "dispatched": False},
        {"$set": {"dispatched": True}})
    return bool(res.modified_count)


def _event(ticket, h, state, **extra):
    return {"event_id": ticket["id"], "scope": ticket["scope"], "name": ticket["name"], "time": h["time"], "agent": h["agent"], "kind": h["kind"],
            "byok": h.get("byok", False), "model": h.get("model"), "input": 0, "cached": 0, "output": 0, "cost": h["cost"], "charge": h["charge"], "state": state, "rates": h["rates"],
            "hold_cost": h["cost"], "month": h["month"], "budget_applied": False, **extra}


async def settle(ticket, usage, state, *, database=None):
    """Journal first: the provider outcome is written onto the InFlight event (retried) before the ledger moves, so journaled
    usage survives ledger retries. state: Completed | Failed (definitely not charged) | Unconfirmed (provider
    outcome uncertain, reserved pending review) | cancelled. reconcile() completes any interrupted step once."""
    database = db if database is None else database
    for attempt in range(4):
        try:
            res = await database.usage_events.update_one({"event_id": ticket["id"], "state": "InFlight"},
                                                   {"$set": {"state": "Settling", "pending_usage": usage, "pending_state": state}})
            break
        except Exception:
            if attempt == 3:
                return {}  # stays InFlight at the reserved maximum; reconcile() settles it as Unconfirmed
            await asyncio.sleep(0.2 * 2 ** attempt)
    if not res.matched_count and not await database.usage_events.find_one({"event_id": ticket["id"]}):
        led = await Ledgers.get(ticket["scope"], database=database)
        h = ((led or {}).get("pending") or {}).get(ticket["id"])
        if not h:
            return {}
        await Ledgers.add_event(_event(ticket, h, "Settling", pending_usage=usage, pending_state=state), database=database)  # hold written before its event (older records)
    return await _apply(ticket, usage, state, database=database)


def _final(h_cost, rates, usage, state):
    """Single rule for turning a provider outcome into recorded usage (used by settlement and by reconciliation)."""
    u = usage or {}
    inp, out, cached = u.get("input"), u.get("output"), u.get("cached", 0)
    if state == "cancelled":
        return {"state": "Cancelled", "input": 0, "output": 0, "cached": 0, "cost": 0, "charge": 0}
    if state == "Failed":
        return {"state": "Failed", "input": 0, "output": 0, "cached": 0, "cost": 0, "charge": 0}
    if state == "Completed" and all(isinstance(n, int) and n >= 0 for n in [inp, out, cached]) and cached <= inp and rates:
        cost = price_of(rates, inp, cached, out)
        return {"state": "Completed", "input": inp, "output": out, "cached": cached, "cost": cost, "charge": 0 if rates.get("byok") else round(cost * (1 + rates["markup"] / 100))}
    return {"state": "Unconfirmed", "input": 0, "output": 0, "cached": 0, "cost": h_cost,  # uncertain: never release spend we cannot rule out
            "charge": 0}


async def _apply(ticket, usage, state, *, database=None):
    record = {}

    def upd(l):
        h = l["pending"].get(ticket["id"])
        if not h:
            return True
        del l["pending"][ticket["id"]]
        f = _final(h["cost"], h["rates"], usage, state)
        if f["state"] == "Unconfirmed":
            # Preserve purchasing power as a hold, not a finalized debit.
            l.setdefault("unconfirmed_holds", {})[ticket["id"]] = h["charge"]
        if f["state"] != "Cancelled":
            p = l["periods"].setdefault(h["month"], new_period())
            p["calls"] += 1; p["input"] += f["input"]; p["cached"] += f["cached"]; p["output"] += f["output"]; p["charge"] += f["charge"]; p["byok" if h.get("byok") else "managed"] += f["cost"]
            p["errors"] += f["state"] == "Failed"; p["missing"] += f["state"] == "Unconfirmed"
            if l["policy"]["credits"] is not None:
                l["policy"]["credits"] -= f["charge"]
        record.clear()
        record.update({**f, "delta": f["cost"] - h["cost"]})

    try:
        await mutate(ticket["scope"], ticket["name"], upd, database=database)
    except Exception:
        return {}  # the Settling event keeps the provider outcome and the platform hold stays; reconcile() finishes it
    if not record:
        return {}
    await _finalize_event(ticket["id"], record, database=database)
    return {} if record["state"] == "Cancelled" else {"event_id": ticket["id"], **{k: v for k, v in record.items() if k != "delta"}}


async def _finalize_event(event_id, record, *, database=None):
    database = db if database is None else database
    await database.usage_events.update_one({"event_id": event_id, "state": "Settling"}, {"$set": record, "$unset": {"pending_usage": "", "pending_state": ""}})
    await _apply_budget(event_id, record["delta"], database=database)


async def _apply_budget(event_id, delta, flag="budget_applied", *, database=None):
    """Refresh from durable events instead of replaying a delta across two documents."""
    database = db if database is None else database
    from core import safe
    async with safe.lease("platform:budget", database=database):
        await _refresh_budget(database=database)
        await database.usage_events.update_one({"event_id": event_id}, {"$set": {flag: True}})


async def reconcile(stale_ms=600000, rebuild=False, *, database=None):
    """Startup and operator command: finish interrupted settlements and adjustments, settle abandoned holds at their reserved
    maximum. rebuild=True also recomputes the platform budget and must run inside the recovery gate (no live requests)."""
    database = db if database is None else database
    done = 0
    async for e in database.usage_events.find({"state": "Settling"}):
        led = await Ledgers.get(e["scope"], database=database)
        if e["event_id"] in ((led or {}).get("pending") or {}):
            await _apply({"id": e["event_id"], "scope": e["scope"], "name": e.get("name") or led["name"]}, e.get("pending_usage"), e.get("pending_state") or "Unconfirmed", database=database)
        else:  # ledger already moved: finalize from the recorded provider usage (never discard real figures)
            f = _final(e.get("hold_cost", e["cost"]), e.get("rates"), e.get("pending_usage"), e.get("pending_state") or "Unconfirmed")
            await _finalize_event(e["event_id"], {**f, "delta": f["cost"] - e.get("hold_cost", e["cost"])}, database=database)
        done += 1
    async for e in database.usage_events.find({"state": "Adjusting"}):
        await _finish_adjustment(e["event_id"], database=database)
        done += 1
    async for e in database.usage_events.find({"budget_applied": False, "state": {"$nin": ["Settling", "InFlight"]}}):
        await _apply_budget(e["event_id"], e.get("delta", 0), database=database)
        done += 1
    now = time.time() * 1000
    async for led in database.usage_ledgers.find({"pending": {"$ne": {}}}):
        for hid, h in list(led["pending"].items()):
            if now - h["time"] > stale_ms:
                event = await database.usage_events.find_one({"event_id": hid})
                unsent = h.get("requires_dispatch") and not (event or {}).get("dispatched")
                await settle({"id": hid, "scope": led["scope"], "name": led["name"]}, None,
                             "cancelled" if unsent else "Unconfirmed", database=database)
                done += 1
    if rebuild:
        await recompute_budget(database=database)
    return done


async def recompute_budget(*, database=None):
    """Platform reservation rebuilt from the records themselves (every event at its recorded cost, plus open holds without an
    event). Overwrites the live total, so it is only allowed while the recovery gate holds and requests are drained."""
    database = db if database is None else database
    from core import gate
    if not await gate.active(database) or await database.inflight.count_documents(gate.pending()):
        raise RuntimeError("Budget rebuild needs the maintenance gate with no requests in flight.")
    return await _refresh_budget(database=database)


async def _refresh_budget(*, database=None):
    # Include pending holds without an event (interrupted admission). During correction
    # keep the higher amount reserved until the final event update is durable.
    database = db if database is None else database
    total = 0
    unmatched = {}
    async for led in database.usage_ledgers.find({"pending": {"$ne": {}}}, {"pending": 1}):
        unmatched.update(led.get("pending", {}))
    async for e in database.usage_events.find({}, {"event_id": 1, "cost": 1, "state": 1, "adjustment.cost": 1}):
        unmatched.pop(e["event_id"], None)
        cost = int(e.get("cost") or 0)
        if e.get("state") == "Adjusting":
            cost = max(cost, e["adjustment"]["cost"])
        total += cost
    total += sum(int(h["cost"]) for h in unmatched.values())
    await database.platform_settings.update_one({"key": "ai_budget"}, {"$set": {"value.reserved": total}}, upsert=True)
    return total


async def adjust_unconfirmed(event_id, input_tokens, output_tokens, cached, operator, not_charged=False, *, database=None):
    """Operator-only reconciliation of an uncertain charge with the provider's actual usage. Journaled: the adjustment is
    recorded first, then ledger, budget and audit are applied idempotently, and the event is finalized last, so an
    interrupted adjustment is always completed by a retry or by reconcile()."""
    database = db if database is None else database
    e = await database.usage_events.find_one({"event_id": event_id, "state": "Unconfirmed"})
    if not e or not e.get("rates") or not operator:
        return None
    usage = {"input": input_tokens, "output": output_tokens, "cached": cached}
    f = _final(e["cost"], e["rates"], None if not_charged else usage, "Failed" if not_charged else "Completed")
    # A correction may release the reservation but cannot increase the authorized spend.
    if f["state"] == "Unconfirmed" or f["cost"] > e["cost"]:
        return None
    adj = {**f, "prev_cost": e["cost"], "prev_charge": e["charge"], "operator": operator, "at": int(time.time() * 1000)}
    res = await database.usage_events.update_one({"event_id": event_id, "state": "Unconfirmed"}, {"$set": {"state": "Adjusting", "adjustment": adj}})
    if not res.modified_count:
        return None
    await _finish_adjustment(event_id, database=database)
    return {"event_id": event_id, "cost": f["cost"], "previous": e["cost"]}


async def _finish_adjustment(event_id, *, database=None):
    database = db if database is None else database
    e = await database.usage_events.find_one({"event_id": event_id, "state": "Adjusting"})
    if not e:
        return
    a, mkey = e["adjustment"], e.get("month") or month()

    def upd(l):
        done = l.setdefault("adjusted", [])
        if event_id in done:
            return "already applied"
        l.get("unconfirmed_holds", {}).pop(event_id, None)
        p = l["periods"].setdefault(mkey, new_period())
        p["byok" if e.get("byok") else "managed"] += a["cost"] - a["prev_cost"]; p["charge"] += a["charge"] - a["prev_charge"]; p["missing"] = max(0, p["missing"] - 1)
        p["input"] += a["input"]; p["output"] += a["output"]; p["cached"] += a["cached"]; p["errors"] += a["state"] == "Failed"
        if l["policy"]["credits"] is not None:
            l["policy"]["credits"] -= a["charge"] - a["prev_charge"]
        done.append(event_id)

    await mutate(e["scope"], e.get("name") or e["scope"], upd, database=database)

    await database.audit_log.update_one({"event_id": "usage-adjust-" + event_id}, {"$setOnInsert": {
        "event_id": "usage-adjust-" + event_id, "time": datetime.now(timezone.utc).isoformat(), "scope": "platform", "actor": a["operator"],
        "action": "usage_reconciled", "detail": f"{event_id}: {a['prev_cost']} -> {a['cost']} nano-USD ({a['state']})", "subject": e["scope"]}}, upsert=True)
    await database.usage_events.update_one({"event_id": event_id, "state": "Adjusting"}, {"$set": {
        "state": a["state"], "cost": a["cost"], "charge": a["charge"], "input": a["input"], "output": a["output"], "cached": a["cached"],
        "reconciled_by": a["operator"], "reconciled_at": a["at"], "budget_applied": False}})
    await _apply_budget(event_id, 0, database=database)


async def report(scope, name, owner: bool, *, database=None):
    l = await Ledgers.get(scope, database=database) or ledger_for(scope, name)
    rates = await Settings.get("pricing", PRICE_DEFAULTS, database=database)
    hist = [{"id": e["event_id"], **{k: v for k, v in e.items() if k != "event_id"}} for e in await Ledgers.history(scope, database=database)]
    out = {"name": l["name"], "month": month(), "policy": l["policy"], "pricing": rates, "usage": totals(l), "history": hist, "periods": l["periods"]}
    if owner:
        out.update({"etag": l["version"], "priceVersion": "", "changes": l.get("changes", []), "pending": l["pending"], "scope": l["scope"]})
    return out
