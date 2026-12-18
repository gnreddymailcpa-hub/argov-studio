"""Stage 43 hosted checks for the Excel path (PostgreSQL connector not provisioned): real Clerk sessions, synthetic data, no model calls."""
import json, time, sys
from dotenv import dotenv_values
from pymongo import MongoClient
sys.path.insert(0, "/app/backend/tests")
import e2e_live as E

R = []
def check(name, ok, detail=""):
    R.append({"check": name, "result": "PASS" if ok else "FAIL", "detail": str(detail)[:300]})
    print(("PASS " if ok else "FAIL ") + name, str(detail)[:220])

env = dotenv_values("/app/backend/.env"); db = MongoClient(env["MONGO_URL"])[env["DB_NAME"]]
I = json.load(open("/root/s42c/ids.json")); q = "?org=" + I["org"]
ids = {k: E.user(f"{k}+clerk_test@example.com")["id"] for k in ("alice", "bob", "carol", "sa-verify")}
t = {k: E.login(v)[1] for k, v in ids.items()}; c = E.call
A, Bo, V, O2 = t["alice"], t["bob"], t["carol"], t["sa-verify"]
inv = c(A, "POST", "/api/organizations" + q, {"action": "invite", "email": "carol+clerk_test@example.com", "role": "Viewer"})[1]
c(V, "POST", "/api/organizations" + q, {"action": "join", "code": inv["code"]})
ue = db.usage_events.count_documents({})
st, conn = c(A, "GET", "/api/connections" + q)
check("Connection library lists no PostgreSQL profile (unprovisioned)", st == 200 and "postgres" not in json.dumps(conn).lower(), json.dumps(conn)[:160])
ws = c(A, "GET", "/api/workspace" + q)[1]; ag = ws["data"]["agents"][0]
pin = next(r for r in ag["published"]["datasetRefs"] if r["id"] == I["dataset"])
step = {"type": "incidence", "value": "", "dataset": pin}; review = {"type": "review", "value": ""}
ag["flows"] = [{"nodes": [step], "input": ""}, {"nodes": [review, step], "input": ""}]
st, sv = c(A, "PUT", "/api/workspace" + q, {"version": ws["version"], "data": {"agents": [ag]}})
check("Owner saves two routes ending in 'Adverse events by arm' (Excel source)", st == 200, sv.get("notices"))
route = lambda i: {"agentId": ag["agentId"], "version": sv["version"], "index": i}
st, r = c(Bo, "POST", "/api/workflows/run" + q, {**route(0), "requestId": "s43-plain-%d" % time.time()})
out = json.dumps(r)
check("Manual route returns 11 of 20, Pilot 6/10, Reference 5/10", st == 200 and "11 of 20" in out and "6 of 10" in out and "5 of 10" in out, r.get("output", "")[:160])
st, h = c(Bo, "POST", "/api/workflows/run" + q, {**route(1), "requestId": "s43-held-%d" % time.time()})
gid = (h.get("decision") or {}).get("approval_id")
check("Owner-review route held for Editor", st == 403 and gid, st)
check("Editor cannot self-approve", c(Bo, "POST", f"/api/governance/approvals/{gid}" + q, {"decision": "approve"})[0] == 403)
check("Other Owner approves", c(O2, "POST", f"/api/governance/approvals/{gid}" + q, {"decision": "approve"})[0] == 200)
st, r = c(Bo, "POST", "/api/workflows/run" + q, {**route(1), "resume": {"runId": h.get("runId"), "attemptId": h.get("attemptId")}})
check("Approved route reruns once with the same result", st == 200 and "11 of 20" in json.dumps(r), st)
check("Replay refused", c(Bo, "POST", "/api/workflows/run" + q, {**route(1), "resume": {"runId": h.get("runId"), "attemptId": h.get("attemptId")}})[0] == 409)
check("Viewer cannot run route", c(V, "POST", "/api/workflows/run" + q, {**route(0), "requestId": "s43-viewer-%d" % time.time()})[0] == 403)
st, s2 = c(A, "POST", "/api/schedules" + q, {"agentId": ag["agentId"], "index": 0, "every": 60})
check("Route with incidence step cannot be scheduled", st in (400, 403, 409, 422), (st, s2.get("error")))
st, r = c(Bo, "POST", "/api/run" + q, dict(agentId=ag["agentId"], mode="published", dataset=pin, input="How many subjects had adverse events by arm?"))
check("Published chat on Excel still answers 11 of 20 (Stage 42 regression)", st == 200 and "11 of 20" in json.dumps(r), st)
check("Unapproved question refused without model fallback", c(Bo, "POST", "/api/run" + q, dict(agentId=ag["agentId"], mode="published", dataset=pin, input="Which subject is most at risk?"))[0] == 400 and db.usage_events.count_documents({}) == ue)
check("Zero AI usage across all checks", db.usage_events.count_documents({}) == ue)
c(A, "POST", "/api/organizations" + q, {"action": "remove", "uid": ids["carol"]})
json.dump({"candidate": "f2394af", "results": R}, open("/app/staging/evidence/s43_hosted_excel.json", "w"), indent=1)
print("TOTAL", sum(r["result"] == "PASS" for r in R), "/", len(R))
