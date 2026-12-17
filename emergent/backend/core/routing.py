"""Governed saved routing. Runs store metadata only, never workflow input or output."""
import asyncio
import time
from pymongo.errors import DuplicateKeyError, AutoReconnect

from fastapi import HTTPException
from core import governance as gov, workflow, actions, analytics, postgres
from core.db import Audit, Settings, db, new_id, now_iso


async def policy(scope):
    return await Settings.get("routing:"+scope, {"mode":"scheduled","retries":1,"revision":0})


async def configure(scope, actor, body):
    rev = body.get("revision")
    retries = body.get("retries")
    mode = body.get("mode")
    if (mode not in ("paused","manual","review","scheduled") or type(retries) is not int or
            not 0<=retries<=2 or type(rev) is not int or rev<0):
        return False
    value = dict(mode=mode,retries=retries,revision=rev+1)
    try:
        result = await db.platform_settings.update_one({"key":"routing:"+scope,"value.revision":rev},
                                                       {"$set":{"value":value}},upsert=rev==0)
    except DuplicateKeyError:
        return False
    if not result.modified_count and not result.upserted_id:
        return False
    await Audit.log(scope,actor,"routing_policy",f"{mode}, retries {retries}, revision {rev+1}")
    return True


async def history(scope, uid, owner):
    query = {"scope":scope}
    if not owner:
        query["user"] = uid
    rows = await db.routing_runs.find(query,{"_id":0,"scope":0,"user":0}).sort("started",-1).to_list(30)
    await gov.expire_approvals(scope)
    ids = [row["approval"] for row in rows if row.get("approval")]
    decisions = {r["approval_id"]:r["status"] async for r in db.approval_requests.find(
        {"tenant_id":scope,"approval_id":{"$in":ids}},{"status":1,"approval_id":1})}
    for row in rows:
        if row.get("approval"):
            row["approvalStatus"] = decisions.get(row["approval"],"unavailable")
    return {"owner":owner,"policy":await policy(scope),"runs":rows}


async def dispatch(ctx, flow, request_id, scheduled):
    scope = ctx["tenant_id"]
    settings = await policy(scope)
    eid = new_id()
    key = gov._hash([scope,ctx["user_id"],scheduled,request_id])
    started = time.monotonic()
    try:
        await db.routing_runs.insert_one({"_id":key,"scope":scope,"user":ctx["user_id"],"runId":eid,
            "agentId":ctx["asset_id"],"started":now_iso(),"status":"running","scheduled":scheduled,
            "policyRevision":settings["revision"],"costNanoUsd":0,"attempts":0})
    except DuplicateKeyError:
        prior = await db.routing_runs.find_one({"_id":key})
        return {"error":"Request already recorded. Check run history.","runId":prior["runId"]},409

    async def finish(status, payload, code, **details):
        await db.routing_runs.update_one({"_id":key},{"$set":dict(status=status,finished=now_iso(),
            elapsedMs=round((time.monotonic()-started)*1000),**details)})
        return {**payload,"runId":eid},code

    if settings["mode"]=="paused" or (scheduled and settings["mode"]!="scheduled"):
        return await finish("blocked",{"error":"Workspace policy blocks this routing mode."},403)
    # The final calculation has no user-supplied query or downstream consumers.
    # The original flow (including the pin) remains in the approval hash.
    nodes = flow.get("nodes")
    pin = None
    if isinstance(nodes, list) and nodes and isinstance(nodes[-1], dict) and nodes[-1].get("type") == "incidence":
        pin = nodes[-1].get("dataset")
        if (scheduled or not isinstance(pin, dict) or set(pin) != {"id", "version"}
                or not isinstance(pin["id"], str) or not 0 < len(pin["id"]) <= 100
                or type(pin["version"]) is not int or pin["version"] < 1 or len(nodes) > 100):
            return await finish("invalid", {"error":"Choose a linked dataset for a manual run."}, 400)
        nodes = nodes[:-1]
        ctx.update(actions.describe(actions.CALCULATE, {**analytics.resource(pin), "metric":"adverse_events_by_arm"}))
    if not (pin and not nodes) and not workflow.schedulable({"nodes":nodes}, allow_review=not scheduled):
        return await finish("invalid",{"error":"Use only routing steps for server execution."},400)
    ctx["input_hash"] = gov._hash([ctx["input_hash"],settings["revision"],scheduled])
    for attempt in range(settings["retries"]+1):
        try:
            # A pure local traversal determines the matched checkpoints. No output is
            # released and no approval consumed during this retryable phase.
            if await policy(scope)!=settings or not await db.workspaces.find_one(
                    {"workspace_id":scope,"version":ctx["workspace_version"]},{"_id":1}):
                return await finish("blocked",{"error":"Settings or workflow changed. Reload."},409)
            result = workflow.run(nodes,flow.get("input",""))
            break
        except ValueError as exc:
            return await finish("invalid",{"error":str(exc)},400,attempts=attempt+1)
        except (AutoReconnect,TimeoutError,BlockingIOError):
            if attempt==settings["retries"]:
                return await finish("failed",{"error":"Routing temporarily unavailable."},503,attempts=attempt+1)
            await asyncio.sleep(0.2*2**attempt)
    ctx["route_review"] = settings["mode"]=="review" or "Owner review" in result["trace"]
    decision, agent = await gov.evaluate(ctx,consume=False)
    if decision.effect in ("DENY","REQUIRE_APPROVAL"):
        state = "denied" if decision.effect=="DENY" else "pending_approval"
        await gov.audit(eid,ctx,agent,"workflow",decision,state)
        return await finish(state,{"error":decision.reasons[-1],"decision":decision.as_dict()},403,
                            attempts=attempt+1,approval=decision.approval_id)
    if pin:
        try:
            result["output"] = await analytics.answer(scope, ctx["asset_id"], None, pin, postgres.QUESTION)
            result["trace"].append("Adverse events by arm")
            ctx["result_hash"] = gov._hash(result["output"])
        except HTTPException as exc:
            await gov.audit(eid, ctx, agent, "workflow", decision, "refused")
            return await finish("refused", {"error":exc.detail}, exc.status_code)
        if not await db.workspaces.find_one({"workspace_id":scope, "version":ctx["workspace_version"]}, {"_id":1}):
            return await finish("blocked", {"error":"Workflow changed. Reload."}, 409)
    if settings!=await policy(scope):
        return await finish("blocked",{"error":"Workspace policy changed. Reload."},409)
    if decision.grant_id and not await gov.consume_grant(decision.grant_id, actor=ctx):
        return await finish("blocked",{"error":"Approval expired or already used."},409)
    await gov.audit(eid,ctx,agent,"workflow",decision,"completed")
    return await finish("completed",result,200,attempts=attempt+1,trace=result["trace"],approval=decision.grant_id)
