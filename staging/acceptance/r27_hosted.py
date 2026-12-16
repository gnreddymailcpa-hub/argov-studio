"""Hosted acceptance for Stages 26-27 (candidate 9c980f1): real Clerk sessions against the preview, no model calls."""
import json, sys, time
sys.path.insert(0, "/app/backend/tests")
import e2e_live as E

R = []
def check(name, ok, detail=""):
    R.append({"check": name, "result": "PASS" if ok else "FAIL", "detail": str(detail)[:300]})
    print(("PASS " if ok else "FAIL ") + name, str(detail)[:200])

A = E.user("alice+clerk_test@example.com")["id"]; B = E.user("bob+clerk_test@example.com")["id"]
_, ta = E.login(A); _, tb = E.login(B)
c = E.call
st, o = c(ta, "POST", "/api/organizations", {"action": "create", "name": "Stage 26-27 %d" % int(time.time())})
print("create", st, str(o)[:200]); oid = o.get("org", o).get("org_id") or o.get("org_id") or o.get("id"); q = "?org=" + oid
_, inv = c(ta, "POST", "/api/organizations" + q, {"action": "invite", "email": "bob+clerk_test@example.com", "role": "Editor"})
c(tb, "POST", "/api/organizations" + q, {"action": "join", "code": inv["code"]})
review = {"type": "branch", "op": "starts", "value": "priority", "yes": [{"type": "review", "value": ""}, {"type": "text", "value": "Review {{input}}"}], "no": [{"type": "text", "value": "Normal"}]}
plain = {"type": "branch", "op": "contains", "value": "urgent", "yes": [{"type": "text", "value": "Fast lane {{input}}"}], "no": [{"type": "text", "value": "Standard"}]}
ws = c(ta, "GET", "/api/workspace" + q)[1]
agent = {"nameInput": "Router", "goal": "Route", "steps": ["Route"], "flows": [{"nodes": [review], "input": "Priority request"}, {"nodes": [plain], "input": "an urgent case"}]}
st, sv = c(ta, "PUT", "/api/workspace" + q, {"version": ws["version"], "data": {"agents": [agent]}})
aid, ver = sv["ids"][0], sv["version"]
check("Owner saves routing workflows", st == 200, aid)
path, ctl = "/api/workflows/run" + q, "/api/workflows/control" + q
body = {"agentId": aid, "version": ver, "index": 0}
st, pend = c(tb, "POST", path, {**body, "requestId": "acc-1"})
gid = (pend.get("decision") or {}).get("approval_id")
check("Editor run with Owner review is withheld (403, no output)", st == 403 and "output" not in pend and gid, st)
st, _ = c(tb, "POST", path, {**body, "requestId": "acc-1"})
check("Repeated request ID rejected (409)", st == 409, st)
st, _ = c(tb, "POST", f"/api/governance/approvals/{gid}" + q, {"decision": "approve"})
check("Requester cannot self-approve (403)", st == 403, st)
st, _ = c(ta, "POST", f"/api/governance/approvals/{gid}" + q, {"decision": "approve"})
check("Independent Owner approves", st == 200, st)
st, res = c(tb, "POST", path, {**body, "requestId": "acc-2"})
check("Approved route runs once with deterministic output", st == 200 and res.get("output") == "Review Priority request", res.get("output"))
st, _ = c(tb, "POST", path, {**body, "requestId": "acc-3"})
check("Grant consumed once (next run withheld again)", st == 403, st)
st, h = c(tb, "GET", ctl)
runs = h.get("runs", [])
check("Editor sees own run history without inputs", st == 200 and runs and "Priority request" not in json.dumps(runs), [{k: r.get(k) for k in ("status", "attempts", "trigger")} for r in runs[:3]])
st, _ = c(tb, "POST", ctl, {"mode": "paused", "revision": h.get("policy", {}).get("revision", 0), "retries": 0})
check("Editor cannot change routing policy (403)", st == 403, st)
pol = c(ta, "GET", ctl)[1].get("policy", {})
st, _ = c(ta, "POST", ctl, {"mode": "paused", "revision": pol.get("revision", 0), "retries": 0})
check("Owner pauses server routing", st == 200, st)
st, _ = c(tb, "POST", path, {"agentId": aid, "version": ver, "index": 1, "requestId": "acc-4"})
check("Paused policy blocks runs (403)", st == 403, st)
pol = c(ta, "GET", ctl)[1].get("policy", {})
st, _ = c(ta, "POST", ctl, {"mode": "scheduled", "revision": pol.get("revision", 0), "retries": 1})
check("Owner restores scheduled policy", st == 200, st)
st, r1 = c(tb, "POST", path, {"agentId": aid, "version": ver, "index": 1, "requestId": "acc-5"})
check("Condition route (contains, case-insensitive) runs", st == 200 and r1.get("output") == "Fast lane an urgent case", r1.get("output"))
st, _ = c(ta, "POST", "/api/schedules" + q, {"agentId": aid, "version": ver, "index": 0, "minutes": 1})
check("Review checkpoint cannot be scheduled (400)", st == 400, st)
st, job = c(ta, "POST", "/api/schedules" + q, {"agentId": aid, "version": ver, "index": 1, "minutes": 1})
check("Owner schedules text+condition route", st == 200, job)
t0, ran = time.time(), None
while time.time() - t0 < 170:
    time.sleep(10)
    jobs = c(ta, "GET", "/api/schedules" + q)[1].get("jobs", [])
    j = next((x for x in jobs if x.get("aid") == aid), None)
    if j and j.get("finished") and j.get("runId"):
        ran = j; break
check("Scheduled route executed after due time", bool(ran), {k: ran.get(k) for k in ("finished", "runId", "trace", "status")} if ran else "")
hist = c(ta, "GET", ctl)[1].get("runs", [])
check("Owner history shows scheduled trigger", any((r.get("trigger") or "").lower().startswith("sched") for r in hist), [r.get("trigger") for r in hist[:5]])
if ran:
    check("Owner stops schedule", c(ta, "POST", "/api/schedules" + q, {"action": "stop", "id": ran["id"]})[0] == 200)
# Stage 27 connection library, ARGOV_CONNECTIONS unset
st, lib = c(ta, "GET", "/api/connections" + q)
check("Owner: connection library disabled without configuration", st == 200 and not (lib.get("connections") or lib.get("items") or []), lib)
st, _ = c(tb, "POST", "/api/connections" + q, {"id": "lib_crm", "action": "grant", "agentId": aid})
check("Editor cannot grant connection access (403)", st == 403, st)
st, _ = c(ta, "POST", "/api/connections" + q, {"id": "lib_crm", "action": "grant", "agentId": aid})
check("Owner cannot grant an unprovisioned connection", st in (400, 404, 409), st)
# Viewer
c(ta, "POST", "/api/organizations" + q, {"action": "role", "uid": B, "role": "Viewer"})
st, _ = c(tb, "POST", path, {"agentId": aid, "version": ver, "index": 1, "requestId": "acc-6"})
check("Viewer cannot run server routes (403)", st == 403, st)
st, _ = c(tb, "GET", "/api/connections" + q)
check("Viewer cannot open connection management (403)", st == 403, st)
json.dump({"candidate": "9c980f1", "org": oid, "results": R}, open("/app/staging/evidence/r27_hosted_api.json", "w"), indent=1)
print("TOTAL", sum(r["result"] == "PASS" for r in R), "/", len(R))
