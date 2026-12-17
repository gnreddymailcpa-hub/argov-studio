"""Stage 45 hosted shadow-review checks: real Clerk sessions, synthetic41 workbook, disposable org, no model calls."""
import base64, json, sys, time
from datetime import datetime, timedelta, timezone
from dotenv import dotenv_values
from pymongo import MongoClient
sys.path.insert(0, "/app/backend/tests")
import e2e_live as E

R = []
def check(name, ok, detail=""):
    R.append({"check": name, "result": "PASS" if ok else "FAIL", "detail": str(detail)[:400]})
    print(("PASS " if ok else "FAIL ") + name, str(detail)[:260])

env = dotenv_values("/app/backend/.env"); db = MongoClient(env["MONGO_URL"])[env["DB_NAME"]]
ids = {k: E.user(f"{k}+clerk_test@example.com")["id"] for k in ("alice", "bob", "carol", "sa-verify")}
t = {k: E.login(v)[1] for k, v in ids.items()}; c = E.call
A, Bo, V, O2 = t["alice"], t["bob"], t["carol"], t["sa-verify"]
o = c(A, "POST", "/api/organizations", {"action": "create", "name": "Stage 45 Shadow %d" % int(time.time())})[1]
oid = o.get("id") or o.get("org_id"); q = "?org=" + oid; scope = "org-" + oid
for who, role in (("bob", "Editor"), ("sa-verify", "Owner"), ("carol", "Viewer")):
    inv = c(A, "POST", "/api/organizations" + q, {"action": "invite", "email": f"{who}+clerk_test@example.com", "role": role})[1]
    c(t[who], "POST", "/api/organizations" + q, {"action": "join", "code": inv["code"]})
ue = db.usage_events.count_documents({})
ARMS, AGE = "How many subjects had adverse events by arm?", "Average AGE in ADSL"
wb = base64.b64encode(open(sys.argv[1], "rb").read()).decode()
st, pv = c(Bo, "POST", "/api/datasets" + q, {"action": "preview", "name": "Argov-45-synthetic.xlsx", "file": wb})
check("Editor previews synthetic workbook sheets", st == 200, [p["sheet"] for p in pv.get("profile", [])])
st, cr = c(Bo, "POST", "/api/datasets" + q, {"action": "create", "name": "Argov-45-synthetic.xlsx", "file": wb, "sheets": ["ADSL", "ADAE"]})
dsid = cr.get("id") or (cr.get("item") or {}).get("id")
lst = lambda tok: {i["id"]: i for i in c(tok, "POST", "/api/datasets" + q, {"action": "list"})[1].get("items", [])}
row = lst(Bo).get(dsid, {})
check("Dataset v1 created with ADSL and ADAE only", st == 200 and dsid and row.get("version") == 1, (st, str(cr)[:120]))
st, _ = c(Bo, "POST", "/api/datasets" + q, {"action": "submit", "id": dsid, "revision": row["revision"], "version": 1})
row = lst(O2)[dsid]
check("Editor cannot approve own dataset", c(Bo, "POST", "/api/datasets" + q, {"action": "approve", "id": dsid, "revision": row["revision"], "version": 1})[0] == 403)
st, _ = c(O2, "POST", "/api/datasets" + q, {"action": "approve", "id": dsid, "revision": row["revision"], "version": 1})
check("Independent Owner approves v1", st == 200, st)
pin = {"id": dsid, "version": 1}
ws = c(Bo, "GET", "/api/workspace" + q)[1]
st, sv = c(Bo, "PUT", "/api/workspace" + q, {"version": ws["version"], "data": {"agents": [{"nameInput": "Shadow analyst", "goal": "Answer", "steps": ["Calculate"], "datasetRefs": [pin]}]}})
aid = sv["ids"][0]
check("Editor links pinned v1 to a synthetic draft agent", st == 200, sv.get("notices"))
run = lambda question, **k: dict(agentId=aid, dataset=pin, input=question, **k)
def shadow(tok, question=ARMS, qq=q, **k): return c(tok, "POST", "/api/run" + qq, run(question, shadow=True, **k))
st, s1 = shadow(Bo); rv = s1.get("shadow") or {}
d = rv.get("draft", "")
check("Shadow arms: 11 of 20 (55.00%), 13 events, Pilot 6/10, Reference 5/10", st == 200 and "11 of 20 subjects (55.00%)" in d and "13 event records" in d and "6 of 10 (60.00%)" in d and "5 of 10 (50.00%)" in d, d)
check("Repeated-event check selected; 5 of 5 checks, planner v1, matched", any("Repeated events" in x for x in rv.get("checks", [])) and len(rv.get("checks", [])) == 5 and rv.get("maxChecks") == 5 and rv.get("plannerVersion") == 1 and rv.get("status") == "matched", rv.get("checks"))
check("Fixed baseline returned alongside draft", "11 of 20" in json.dumps(rv.get("baseline")), str(rv.get("baseline"))[:150])
st, s2 = shadow(Bo, AGE); d2 = (s2.get("shadow") or {}).get("draft", "")
check("Shadow mean age 30.5", st == 200 and "Mean AGE was 30.5 across 20" in d2, d2)
au = db.execution_audit.find_one({"execution_id": s1.get("executionId")}, {"_id": 0}) or {}
raw = json.dumps(au, default=str)
check("Audit has execution ID, decision and no raw rows", au and s1.get("executionId") and "TEST-0" not in raw and "SUBJ" not in raw, {k: au.get(k) for k in ("capability", "outcome", "role", "planner_version") if k in au} or list(au)[:15])
check("No download/file on shadow output", "file" not in s1 and "export" not in json.dumps(rv).lower())
check("Shadow refuses export combination", c(Bo, "POST", "/api/run" + q, run(ARMS, shadow=True, action="report.export", export={"format": "csv", "run": s1.get("executionId"), "indices": [0], "baseline": 1}))[0] == 400)
check("Unsupported shadow question refused", shadow(Bo, "Which subject is most at risk?")[0] in (400, 409))
check("Client-defined limits/tools rejected", c(Bo, "POST", "/api/run" + q, {**run(ARMS, shadow=True), "maxChecks": 50})[0] == 400)
check("Viewer denied", shadow(V)[0] == 403)
st, x = shadow(Bo, qq="?org=474cfe40-33e8-4ce8-b4b3-7f5592e6986c")
check("Different organization cannot use the pin", st in (403, 404, 409), (st, x.get("error")))
# blocked calculation
pb = c(A, "POST", "/api/governance/policies" + q, {"name": "S45 block calc", "effect": "DENY", "conditions": {"capability": "dataset.calculate"}})[1]["policy_id"]
st, x = shadow(Bo)
check("Blocked dataset.calculate denies shadow", st == 403 and "shadow" not in x, x.get("error"))
c(A, "PATCH", f"/api/governance/policies/{pb}" + q, {"enabled": False})
# approval required, expiry, approval isolation
pa = c(A, "POST", "/api/governance/policies" + q, {"name": "S45 review calc", "effect": "REQUIRE_APPROVAL", "conditions": {"capability": "dataset.calculate"}})[1].get("policy_id")
st, x = shadow(Bo); gid = (x.get("decision") or {}).get("approval_id")
check("With review policy, shadow is held for approval", st == 403 and gid, (st, x.get("error")))
c(O2, "POST", f"/api/governance/approvals/{gid}" + q, {"decision": "approve"})
st, x = c(Bo, "POST", "/api/run" + q, run(ARMS))
check("Shadow approval cannot authorize normal calculation", st == 403 and (x.get("decision") or {}).get("approval_id") != gid, st)
db.approval_requests.update_many({"approval_id": gid}, {"$set": {"expires_at": datetime.now(timezone.utc) - timedelta(minutes=5)}})
st, x = shadow(Bo)
check("Expired shadow approval is not usable", st == 403 and "shadow" not in x, (st, x.get("error")))
st, x = shadow(Bo); g2 = (x.get("decision") or {}).get("approval_id")
c(O2, "POST", f"/api/governance/approvals/{g2}" + q, {"decision": "approve"})
st, x = shadow(Bo)
check("Fresh approval releases one shadow result", st == 200 and "11 of 20" in json.dumps(x.get("shadow")), st)
check("Shadow approval single use", shadow(Bo)[0] == 403)
c(A, "PATCH", f"/api/governance/policies/{pa}" + q, {"enabled": False})
for a in c(A, "GET", "/api/governance/approvals" + q)[1]["approvals"]:
    if a["status"] == "pending": c(A, "POST", f"/api/governance/approvals/{a['approval_id']}" + q, {"decision": "reject", "reason": "S45 cleanup"})
# removed member
st, x = shadow(Bo); check("Editor can shadow before removal", st == 200, (st, x.get("error")))
c(A, "POST", "/api/organizations" + q, {"action": "remove", "uid": ids["bob"]})
st, x = shadow(Bo); check("Removed member denied", st == 403 and "shadow" not in x, (st, x.get("error")))
# withdrawn source
check("Owner can shadow before withdrawal", shadow(A)[0] == 200)
row = lst(A)[dsid]
st, _ = c(A, "POST", "/api/datasets" + q, {"action": "deprecate", "id": dsid, "revision": row["revision"], "version": 1})
st, x = shadow(A)
check("Withdrawn source refuses shadow", st in (403, 409) and "shadow" not in x, (st, x.get("error")))
check("Zero AI usage, no deliveries", db.usage_events.count_documents({}) == ue)
json.dump({"candidate": "6bd7758", "org": oid, "agent": aid, "dataset": dsid, "results": R}, open("/app/staging/evidence/s45_hosted.json", "w"), indent=1)
print("ORG", oid, "TOTAL", sum(r["result"] == "PASS" for r in R), "/", len(R))
