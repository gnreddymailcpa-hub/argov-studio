"""One atomic run record. Only a matching live claim may release results."""
from datetime import datetime, timezone
from uuid import uuid4

from pymongo import ReturnDocument
from pymongo.errors import DuplicateKeyError


# Restore imports this before selecting the temporary DB. Never initialize a DB client here.
def now_iso():
    return datetime.now(timezone.utc).isoformat()


def new_id():
    return str(uuid4())


ROUTE = "saved_route"
SIMULATION = "simulated_delivery"
STALE = "This attempt is no longer current. Refresh run history."
MAX_CLAIMS = 10
REVIEW = "Workspace Owner"
RECONCILER = "Delivery reconciler"
REQUESTER = "Original requester"


class Conflict(Exception):
    pass


def marker(phase, attempt, claim):
    return dict(phase=phase, attemptId=attempt, claimNo=claim, at=now_iso())


def selector(row):
    return {k:row[k] for k in ("_id", "scope", "user", "runId", "attemptId", "claimNo", "status", "phase")}


async def begin(store, key, scope, user, agent, definition, revision, scheduled, index, *, kind=ROUTE):
    attempt = new_id()
    row = dict(_id=key, scope=scope, user=user, runId=new_id(), agentId=agent, started=now_iso(),
               definition=definition, policyRevision=revision, scheduled=scheduled, index=index,
               kind=kind, status="running", phase="validating", costNanoUsd=0, attempts=0,
               claimNo=1, attemptId=attempt, timeline=[marker("validating", attempt, 1)])
    try:
        await store.insert_one(row)
        return row
    except DuplicateKeyError:
        prior = await store.find_one({"_id":key, "scope":scope, "user":user})
        if not prior or prior.get("definition") != definition:
            raise Conflict("Request ID already used. Check the original run.") from None
        raise Conflict("Request already recorded. Check run history.", prior["runId"]) from None


async def transition(store, row, phase, status="running", **changes):
    if row["status"] != "running":
        raise Conflict(STALE)
    event = marker(phase, row["attemptId"], row["claimNo"])
    values = dict(changes, phase=phase, status=status)
    if status != "running":
        values["finished"] = event["at"]
    result = await store.update_one(selector(row), {"$set":values, "$push":{"timeline":event}})
    if not result.matched_count:
        raise Conflict(STALE)
    row.update(values)


def reference(value):
    if (not isinstance(value, dict) or set(value) != {"runId", "attemptId"}
            or not all(isinstance(v, str) and len(v) == 36 for v in value.values())):
        raise Conflict(STALE)
    return value


async def reclaim(database, ref, scope, user, definition):
    """Explicit retry only. Never replay a schedule, delivery, restored or terminal run."""
    store = database.routing_runs
    prior = await store.find_one({**reference(ref), "scope":scope, "user":user, "kind":ROUTE,
                                  "definition":definition, "scheduled":False,
                                  "status":{"$in":["pending_approval", "interrupted"]}})
    if not prior:
        raise Conflict("Run unavailable or changed. Check the current workflow and policy.")
    if prior.get("approval"):
        active = await database.approval_requests.find_one(
            {"tenant_id":scope, "requested_by":user, "approval_id":prior["approval"],
             "status":"approved", "expires_at":{"$gt":datetime.now(timezone.utc)}})
        if not active:
            raise Conflict("An active approval is required. Check Governance before starting another run.")
    attempt = new_id()
    claim = prior["claimNo"]+1
    if claim > MAX_CLAIMS:
        raise Conflict("Recovery limit reached. Ask the workspace Owner to review this run.")
    row = await store.find_one_and_update(selector(prior), {
        "$set":{"status":"running", "phase":"validating", "attemptId":attempt},
        "$inc":{"claimNo":1}, "$unset":{"finished":"", "operator":"", "elapsedMs":""},
        "$push":{"timeline":marker("validating", attempt, claim)}}, return_document=ReturnDocument.AFTER)
    if not row:
        raise Conflict(STALE)
    return row


async def cancel(database, ref, scope, user):
    store = database.routing_runs
    row = await store.find_one({**reference(ref), "scope":scope, "user":user, "kind":ROUTE,
                                "scheduled":False, "status":{"$in":["interrupted","pending_approval","running"]}})
    if not row:
        raise Conflict(STALE)
    event = marker("cancelled", row["attemptId"], row["claimNo"])
    result = await store.update_one(selector(row), {
        "$set":{"status":"cancelled", "phase":"cancelled", "finished":event["at"]},
        "$unset":{"operator":""}, "$push":{"timeline":event}})
    if not result.matched_count:
        raise Conflict(STALE)
    if row.get("approval"):
        await database.approval_requests.update_one(
            {"tenant_id":scope, "requested_by":user, "approval_id":row["approval"],
             "status":{"$in":["pending","approved"]}},
            {"$set":{"status":"invalidated","invalidated_reason":"Workflow cancelled"}})


async def interrupt(database, *, restored=False):
    """Called only inside the drained startup gate or on a staged restore copy."""
    store = database.routing_runs
    stamp = now_iso()

    async def stop(query, state, operator):
        await store.update_many(query, {"$set":dict(status=state, phase=state, operator=operator, finished=stamp),
                                       "$push":{"timeline":dict(phase=state, at=stamp)}})

    # The simulator is never a live connector. A restored copy can predate acceptance.
    simulation = {"kind":SIMULATION, "status":"running"}
    if not restored:
        await stop({**simulation, "phase":"validating"}, "interrupted", REVIEW)
    await stop(simulation, "reconciliation", RECONCILER)
    if restored:
        await stop({"kind":SIMULATION, "status":"interrupted"}, "reconciliation", RECONCILER)
        await stop({"status":{"$in":["running","interrupted","pending_approval"]}}, "restored", REVIEW)
    else:
        await stop({"status":"running","kind":ROUTE,"scheduled":False}, "interrupted", REQUESTER)
        await stop({"status":"running"}, "interrupted", REVIEW)


async def receipt(store, row, evidence, operator_id):
    """Record verified simulator evidence without creating a second delivery attempt."""
    if (row.get("kind") != SIMULATION or row.get("status") != "reconciliation"
            or not operator_id or evidence.get("operation") != row["_id"]
            or evidence.get("definition") != row["definition"] or not evidence.get("receipt")):
        raise Conflict("No matching confirmation. Keep this operation in reconciliation.")
    event = marker("verified", row["attemptId"], row["claimNo"])
    result = await store.update_one(selector(row), {
        "$set":{"phase":"verified","status":"completed","finished":event["at"],
                "receipt":evidence["receipt"], "verifiedBy":operator_id},
        "$unset":{"operator":""}, "$push":{"timeline":event}})
    if not result.matched_count:
        raise Conflict(STALE)
