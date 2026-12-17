"""Governed saved routing. Runs store metadata only, never workflow input or output."""
import asyncio
import time
from pymongo.errors import DuplicateKeyError, AutoReconnect

from fastapi import HTTPException
from core import governance as gov, workflow, actions, analytics, postgres, recovery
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
    settings = await policy(scope)
    rows = await db.routing_runs.find(query,{"_id":0,"scope":0,"definition":0,"receipt":0,"verifiedBy":0}).sort("started",-1).to_list(30)
    await gov.expire_approvals(scope)
    ids = [row["approval"] for row in rows if row.get("approval")]
    decisions = {r["approval_id"]:r["status"] async for r in db.approval_requests.find(
        {"tenant_id":scope,"approval_id":{"$in":ids}},{"status":1,"approval_id":1})}
    for row in rows:
        if row.get("approval"):
            row["approvalStatus"] = decisions.get(row["approval"],"unavailable")
        if row["status"] in ("pending_approval", "interrupted") and row.get("approval"):
            if row["approvalStatus"] == "approved":
                row["operator"] = recovery.REQUESTER
            elif row["approvalStatus"] != "pending":
                row["operator"] = recovery.REVIEW
        if row.pop("user",None) == uid and row.get("kind") == recovery.ROUTE and not row["scheduled"]:
            row["canResume"] = (row["status"] in ("interrupted","pending_approval")
                                and (not row.get("approval") or row.get("approvalStatus") == "approved")
                                and row["policyRevision"] == settings["revision"]
                                and row["claimNo"] < recovery.MAX_CLAIMS)
            row["canCancel"] = row["status"] in ("running","interrupted","pending_approval")
    return {"owner":owner,"policy":settings,"runs":rows}


async def dispatch(ctx, flow, request_id, scheduled, resume=None):
    try:
        return await _dispatch(ctx, flow, request_id, scheduled, resume)
    except recovery.Conflict as exc:
        result = {"error":exc.args[0]}
        if len(exc.args)>1:
            result["runId"] = exc.args[1]
        return result, 409


async def _dispatch(ctx, flow, request_id, scheduled, resume):
    scope, user = ctx["tenant_id"], ctx["user_id"]
    settings = await policy(scope)
    started = time.monotonic()
    definition = gov._hash([ctx["asset_id"], ctx["input_hash"], ctx["role"], settings, scheduled])
    if resume is None:
        key = gov._hash([scope,user,scheduled,request_id])
        row = await recovery.begin(db.routing_runs, key, scope, user, ctx["asset_id"], definition,
                                   settings["revision"], scheduled, ctx["flow_index"])
    else:
        row = await recovery.reclaim(db, resume, scope, user, definition)
    eid = row["runId"]

    async def checkpoint(phase, **changes):
        await recovery.transition(db.routing_runs, row, phase, **changes)

    async def finish(status, payload, code, **details):
        if status == "pending_approval":
            details["operator"] = "Independent approver"
        elif status in ("failed","blocked","refused"):
            details["operator"] = recovery.REVIEW
        await recovery.transition(db.routing_runs, row, status, status,
                                  elapsedMs=round((time.monotonic()-started)*1000), **details)
        return {**payload, "runId":eid, "attemptId":row["attemptId"]}, code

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
        await checkpoint("routing", attempts=attempt+1)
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
    await checkpoint("authorizing")
    decision, agent = await gov.evaluate(ctx,consume=False)
    if decision.effect in ("DENY","REQUIRE_APPROVAL"):
        state = "denied" if decision.effect=="DENY" else "pending_approval"
        await gov.audit(eid,ctx,agent,"workflow",decision,state)
        return await finish(state,{"error":decision.reasons[-1],"decision":decision.as_dict()},403,
                            attempts=attempt+1,approval=decision.approval_id)
    if row.get("approval") and row["approval"] != decision.grant_id:
        return await finish("blocked", {"error":"Approval changed. Request a new review."}, 409)
    await checkpoint("executing", approval=decision.grant_id)
    if pin:
        try:
            result["output"] = await analytics.answer(scope, ctx["asset_id"], None, pin, postgres.QUESTION)
            result["trace"].append("Adverse events by arm")
            ctx["result_hash"] = gov._hash(result["output"])
        except HTTPException as exc:
            await gov.audit(eid, ctx, agent, "workflow", decision, "refused")
            return await finish("refused", {"error":exc.detail}, exc.status_code)
    await checkpoint("verifying")
    if settings!=await policy(scope):
        return await finish("blocked",{"error":"Workspace policy changed. Reload."},409)
    if scope.startswith("org-") and not await db.memberships.find_one(
            {"org_id":scope[4:], "user_id":user, "role":ctx["role"], "suspended":{"$ne":True}}):
        return await finish("blocked", {"error":"Workspace access changed."}, 403)
    if pin or resume or decision.grant_id:
        # A delayed read or approval must still match the current authorization.
        original = gov.binding(ctx, agent)
        verified, latest = await gov.evaluate(ctx, consume=False)
        if (verified.effect in ("REQUIRE_APPROVAL", "DENY") or verified.grant_id != decision.grant_id
                or gov.binding(ctx, latest) != original):
            return await finish("blocked", {"error":"Authorization changed. Review the route again."}, 403)
    if not await db.workspaces.find_one({"workspace_id":scope, "version":ctx["workspace_version"]}, {"_id":1}):
        return await finish("blocked", {"error":"Workflow changed. Reload."}, 409)
    await checkpoint("releasing")
    if decision.grant_id and not await gov.consume_grant(decision.grant_id, actor=ctx):
        return await finish("blocked",{"error":"Approval expired or already used."},409)
    response = await finish("completed", result, 200, attempts=attempt+1, trace=result["trace"], approval=decision.grant_id)
    await gov.audit(eid,ctx,agent,"workflow",decision,"completed")
    return response
