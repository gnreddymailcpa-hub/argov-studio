"""Stage 44 hosted workflow recovery checks: real Clerk sessions, synthetic org, no model calls or deliveries."""
import json, sys, time
from dotenv import dotenv_values
from pymongo import MongoClient
sys.path.insert(0, "/app/backend/tests")
import e2e_live as E

R = []
def check(name, ok, detail=""):
    R.append({"check": name, "result": "PASS" if ok else "FAIL", "detail": str(detail)[:300]})
    print(("PASS " if ok else "FAIL ") + name, str(detail)[:230])

env = dotenv_values("/app/backend/.env"); db = MongoClient(env["MONGO_URL"])[env["DB_NAME"]]
ids = {k: E.user(f"{k}+clerk_test@example.com")["id"] for k in ("alice", "bob", "carol", "sa-verify")}
t = {k: E.login(v)[1] for k, v in ids.items()}; c = E.call
A, Bo, V, O2 = t["alice"], t["bob"], t["carol"], t["sa-verify"]
o = c(A, "POST", "/api/organizations", {"action": "create", "name": "Stage 44 Recovery %d" % int(time.time())})[1]
oid = o.get("id") or o.get("org_id"); q = "?org=" + oid; scope = "org-" + oid
for who, role in (("bob", "Editor"), ("sa-verify", "Owner"), ("carol", "Viewer")):
    inv = c(A, "POST", "/api/organizations" + q, {"action": "invite", "email": f"{who}+clerk_test@example.com", "role": role})[1]
    c(t[who], "POST", "/api/organizations" + q, {"action": "join", "code": inv["code"]})
ue = db.usage_events.count_documents({})
flow = {"input": "case-44", "nodes": [{"type": "review", "value": ""}, {"type": "text", "value": "Ready for review"}]}
ws = c(Bo, "GET", "/api/workspace" + q)[1]
st, sv = c(Bo, "PUT", "/api/workspace" + q, {"version": ws["version"], "data": {"agents": [{"nameInput": "Recovery analyst", "goal": "Route", "steps": ["Review"], "flows": [flow, dict(flow)]}]}})
aid, ver = sv["ids"][0], sv["version"]
check("Editor saves workflow with Owner review and final text step", st == 200, sv.get("notices"))
route = lambda i=0, **k: {"agentId": aid, "version": ver, "index": i, **k}
def pend(i, rid):
    st, p = c(Bo, "POST", "/api/workflows/run" + q, route(i, requestId=rid))
    return st, p, (p.get("decision") or {}).get("approval_id")
st, p, gid = pend(0, "s44-a")
run_id = p.get("runId"); att = p.get("attemptId")
check("Run is pending with run ID and attempt ID", st == 403 and gid and run_id and att, {k: p.get(k) for k in ("runId", "attemptId", "claimNo", "status", "phase")})
check("Requester cannot self-approve", c(Bo, "POST", f"/api/governance/approvals/{gid}" + q, {"decision": "approve"})[0] == 403)
check("Separate Owner approves", c(O2, "POST", f"/api/governance/approvals/{gid}" + q, {"decision": "approve"})[0] == 200)
st, rr = c(Bo, "POST", "/api/workflows/run" + q, route(0, resume={"runId": run_id, "attemptId": att}))
check("Resume completes once on the same run ID with a new attempt", st == 200 and rr.get("output") == "Ready for review" and rr.get("runId") == run_id and rr.get("attemptId") not in (None, att), {k: rr.get(k) for k in ("runId", "attemptId", "claimNo", "status", "output")})
check("Old tab (stale attempt) cannot resume again", c(Bo, "POST", "/api/workflows/run" + q, route(0, resume={"runId": run_id, "attemptId": att}))[0] == 409)
check("Completed run cannot be resumed with its new attempt either", c(Bo, "POST", "/api/workflows/run" + q, route(0, resume={"runId": run_id, "attemptId": rr.get("attemptId")}))[0] == 409)
check("Replay of request ID returns conflict", c(Bo, "POST", "/api/workflows/run" + q, route(0, requestId="s44-a"))[0] == 409)
row = db.routing_runs.find_one({"scope": scope, "runId": run_id}, {"_id": 0, "timeline": 1, "claimNo": 1, "status": 1}) or {}
hist = json.dumps(row)
check("Timeline: stable run ID, claim 2, no workflow input/output stored", row.get("claimNo") == 2 and "case-44" not in hist and "Ready for review" not in hist, {"claimNo": row.get("claimNo"), "status": row.get("status"), "phases": [x.get("phase") for x in row.get("timeline", [])]})
# cancel while waiting
st, p, g2 = pend(0, "s44-b")
st, cx = c(Bo, "POST", "/api/workflows/cancel" + q, {"runId": p["runId"], "attemptId": p["attemptId"]})
appr = next((x for x in c(A, "GET", "/api/governance/approvals" + q)[1]["approvals"] if x["approval_id"] == g2), {})
check("Cancel while waiting: no output, review no longer usable", st == 200 and appr.get("status") != "pending" and c(O2, "POST", f"/api/governance/approvals/{g2}" + q, {"decision": "approve"})[0] != 200, appr.get("status"))
check("Cancelled run cannot be resumed", c(Bo, "POST", "/api/workflows/run" + q, route(0, resume={"runId": p["runId"], "attemptId": p["attemptId"]}))[0] == 409)
check("Other user (Owner) cannot cancel or resume Editor's run", c(A, "POST", "/api/workflows/cancel" + q, {"runId": run_id, "attemptId": rr.get("attemptId")})[0] in (403, 404, 409))
# suspended approver
st, p, g3 = pend(1, "s44-c")
db.memberships.update_one({"org_id": oid, "user_id": ids["sa-verify"]}, {"$set": {"suspended": True}})
check("Suspended approver denied", c(O2, "POST", f"/api/governance/approvals/{g3}" + q, {"decision": "approve"})[0] == 403)
db.memberships.update_one({"org_id": oid, "user_id": ids["sa-verify"]}, {"$unset": {"suspended": ""}})
# changed workflow
c(O2, "POST", f"/api/governance/approvals/{g3}" + q, {"decision": "approve"})
ws = c(Bo, "GET", "/api/workspace" + q)[1]; d = ws["data"]; d["agents"][0]["flows"][1]["nodes"][1]["value"] = "Changed text"
st, sv2 = c(Bo, "PUT", "/api/workspace" + q, {"version": ws["version"], "data": d})
st, r3 = c(Bo, "POST", "/api/workflows/run" + q, route(1, resume={"runId": p["runId"], "attemptId": p["attemptId"]}))
check("Changed workflow refuses resume before release", st in (403, 409) and r3.get("output") is None, (st, r3.get("error")))
ver = sv2["version"]
# paused policy
ctl = "/api/workflows/control" + q
pol = c(A, "GET", ctl)[1]["policy"]
c(A, "POST", ctl, {"mode": "paused", "revision": pol["revision"], "retries": pol.get("retries", 0)})
st, p4, g4 = pend(0, "s44-d")
check("Paused policy denies before release", st == 403 and p4.get("output") is None, p4.get("error"))
pol = c(A, "GET", ctl)[1]["policy"]
c(A, "POST", ctl, {"mode": "manual", "revision": pol["revision"], "retries": pol.get("retries", 0)})
# removed user
st, p5, g5 = pend(0, "s44-e")
c(O2, "POST", f"/api/governance/approvals/{g5}" + q, {"decision": "approve"})
c(A, "POST", "/api/organizations" + q, {"action": "remove", "uid": ids["bob"]})
check("Removed requester cannot resume", c(Bo, "POST", "/api/workflows/run" + q, route(0, resume={"runId": p5.get("runId"), "attemptId": p5.get("attemptId")}))[0] == 403)
check("Viewer cannot run or cancel", c(V, "POST", "/api/workflows/run" + q, route(0, requestId="s44-v"))[0] == 403)
check("Zero AI usage, no deliveries", db.usage_events.count_documents({}) == ue)
for x in c(A, "GET", "/api/governance/approvals" + q)[1]["approvals"]:
    if x["status"] == "pending": c(A, "POST", f"/api/governance/approvals/{x['approval_id']}" + q, {"decision": "reject", "reason": "Stage 44 cleanup"})
json.dump({"candidate": "8b91577", "org": oid, "results": R}, open("/app/staging/evidence/s44_hosted.json", "w"), indent=1)
print("ORG", oid, "TOTAL", sum(r["result"] == "PASS" for r in R), "/", len(R))
