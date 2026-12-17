"""Owner-only operational summaries. Never return run payloads or tool arguments."""
from datetime import datetime, timedelta, timezone

from pymongo.errors import DuplicateKeyError

from core import governance, routing, schedules, workflow
from core.db import Audit, Settings, db, now_iso


async def targets(scope):
    return await Settings.get("operations:"+scope, {"success":99,"latency":2000,"revision":0})


async def configure(scope, email, revision, success, latency):
    value = dict(success=success, latency=latency, revision=revision+1)
    try:
        res = await db.platform_settings.update_one({"key":"operations:"+scope, "value.revision":revision},
                                                    {"$set":{"value":value}}, upsert=revision==0)
    except DuplicateKeyError:
        return False
    if not res.modified_count and not res.upserted_id:
        return False
    await Audit.log(scope,email,"operations_targets",str(value))
    return True


async def resume(scope, ident, job_id, started):
    # Never replay an interrupted request. Only the original owner can schedule the next interval.
    query = {"scope":scope, "uid":ident.user_id, "id":job_id, "status":"paused", "started":started, "restored":{"$ne":True}}
    job = await db.schedules.find_one(query)
    if not job or not await schedules.enabled() or (await routing.policy(scope))["mode"] != "scheduled":
        return False
    ws = await db.workspaces.find_one({"workspace_id":scope,"saved":True})
    if not ws:
        return False
    row = await db.agents.find_one({"workspace_id":scope,"version":ws["version"],"config.agentId":job["aid"]})
    flows = (row or {}).get("config",{}).get("flows") or []
    i = job["index"]
    if not isinstance(flows,list) or not 0 <= i < len(flows) or not isinstance(flows[i],dict):
        return False
    flow = flows[i]
    if not workflow.schedulable(flow) or governance._hash([i,flow.get("nodes"),flow.get("input")]) != job["digest"]:
        return False
    result = await db.schedules.update_one(query, {"$set":{"status":"scheduled","due":schedules.now()+job["minutes"]*60,
                                                          "reason":""}, "$unset":{"started":""}})
    if result.modified_count:
        await Audit.log(scope,ident.email,"schedule_resumed",subject=job_id)
    return bool(result.modified_count)


def count_if(field, value):
    return {"$sum":{"$cond":[{"$eq":["$"+field,value]},1,0]}}


async def dashboard(scope, uid, days, export):
    end = datetime.now(timezone.utc)
    start = end-timedelta(days=days)
    window = {"$gte":start.isoformat(),"$lt":end.isoformat()}
    query = {"tenant_id":scope,"timestamp":window}
    rules = await targets(scope)
    groups = await db.execution_audit.aggregate([
        {"$match":query},{"$group":{"_id":"$agent_id",
            "completed":count_if("outcome","completed"),"failed":count_if("outcome","failed"),
            "denied":count_if("outcome","denied"),"pending":count_if("outcome","pending_approval"),
            "last":{"$max":"$timestamp"}}},{"$sort":{"failed":-1,"last":-1}}]).to_list(None)
    ids = [g["_id"] for g in groups if g["_id"]]
    agents = {r["asset_id"]:r async for r in db.assets.find({"tenant_id":scope,"asset_id":{"$in":ids}},
                                                           {"asset_id":1,"name":1,"version":1})}
    latest = db.ai_reviews.aggregate([{"$match":{"tenant_id":scope}},{"$sort":{"subject":1,"revision":-1}},
        {"$group":{"_id":"$subject","assessment":{"$first":"$assessment"},"incident":{"$first":"$incident"}}}])
    reviews = {r["_id"]:r async for r in latest}
    for g in groups:
        aid = g.pop("_id")
        asset = agents.get(aid,{})
        review = reviews.get("agent:"+str(aid),{}).get("assessment") or {}
        g.update(id=aid,name=asset.get("name","Unavailable agent" if aid else "No assigned agent"),
                 quality=review.get("score") if review.get("version")==str(asset.get("version")) else None)
    usage = await db.usage_events.aggregate([
        {"$match":{"scope":scope,"time":{"$gte":int(start.timestamp()*1000),"$lt":int(end.timestamp()*1000)},
                   "state":{"$in":["Completed","Failed","Unconfirmed"]}}},
        {"$group":{"_id":"$model","cost":{"$sum":"$cost"},"charged":{"$sum":"$charge"},
                   "input":{"$sum":"$input"},"output":{"$sum":"$output"},"uncertain":count_if("state","Unconfirmed"),
                   "ok":count_if("state","Completed"),"failed":count_if("state","Failed")}}]).to_list(None)
    for u in usage:
        u["model"] = u.pop("_id") or "Unknown"
    ok = sum(u["ok"] for u in usage)
    failed = sum(u["failed"] for u in usage)
    uncertain = sum(u["uncertain"] for u in usage)
    rate = 100*ok/(ok+failed) if ok+failed else None
    routes = await db.routing_runs.aggregate([
        {"$match":{"scope":scope,"started":window,"status":{"$in":["completed","failed"]}}},
        {"$group":{"_id":None,"failed":count_if("status","failed"),"count":{"$sum":1},
                   "slow":{"$sum":{"$cond":[{"$gt":["$elapsedMs",rules["latency"]]},1,0]}},
                   "average":{"$avg":"$elapsedMs"}}}]).to_list(1)
    route = routes[0] if routes else dict(count=0,slow=0,failed=0,average=None)
    route.pop("_id",None)
    jobs = []
    async for job in db.schedules.find({"scope":scope,"status":"paused"}):
        jobs.append(dict(id=job["id"], label=job.get("label","Workflow"), started=job.get("started"),
                         minutes=job["minutes"],mine=job["uid"]==uid and not job.get("restored")))
    alerts = []
    if rate is not None and rate < rules["success"]:
        alerts.append("AI success rate is below target. Review failed calls and model availability.")
    if uncertain:
        alerts.append(f"{uncertain} unconfirmed charges. Reconcile with provider records before retrying.")
    if route["slow"] or route["failed"]:
        alerts.append(f'{route["slow"]} slow routes and {route["failed"]} failures. Review Workflows.')
    incidents = sum(bool(r["incident"]) for r in reviews.values())
    if incidents:
        alerts.append(f"{incidents} open incidents. Review Responsible AI before resuming work.")
    if jobs:
        alerts.append(f"{len(jobs)} paused schedules. Check workflow and access before resuming.")
    result = dict(workspace=scope,generated=end.isoformat(),since=start.isoformat(),days=days,targets=rules,
                  agents=groups,models=usage,success=rate,routes=route,alerts=alerts,jobs=jobs)
    if export:
        fields = {"_id":0,"timestamp":1,"execution_id":1,"event_id":1,"step":1,"agent_id":1,
                  "agent_version":1,"outcome":1,"decision.effect":1}
        result["events"] = await db.execution_audit.find(query,fields).sort("timestamp",-1).to_list(500)
    return result
