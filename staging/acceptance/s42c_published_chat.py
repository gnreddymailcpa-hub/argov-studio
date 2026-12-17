"""Stage 42 published-agent dataset chat checks: real Clerk sessions, synthetic workbook, no model calls."""
import base64, json, sys
from dotenv import dotenv_values
from pymongo import MongoClient
sys.path.insert(0, "/app/backend/tests")
import e2e_live as E

R = []
def check(name, ok, detail=""):
    R.append({"check": name, "result": "PASS" if ok else "FAIL", "detail": str(detail)[:300]})
    print(("PASS " if ok else "FAIL ") + name, str(detail)[:220])

env = dotenv_values("/app/backend/.env"); db = MongoClient(env["MONGO_URL"])[env["DB_NAME"]]
I = json.load(open("/root/s42c/ids.json")); q = "?org=" + I["org"]; tenant = "org-" + I["org"]; did, aid = I["dataset"], I["agent"]
t = {k: E.login(E.user(f"{k}+clerk_test@example.com")["id"])[1] for k in ("alice", "bob", "sa-verify")}; c = E.call
A, Bo, O2 = t["alice"], t["bob"], t["sa-verify"]
pub = lambda inp, **k: dict(agentId=aid, mode="published", dataset=k.pop("dataset", {"id": did, "version": 1}), input=inp, **k)
ue = db.usage_events.count_documents({})
recs = list(db.execution_audit.find({"tenant_id": tenant, "capability": "dataset.calculate"}, {"_id": 0, "mode": 1, "agent_version": 1, "outcome": 1, "dataset": 1, "tool_name": 1}).sort("timestamp", -1).limit(5))
check("Browser chat wrote published dataset.calculate audit records", any(r.get("mode") == "published" for r in recs), recs[:2])
st, r = c(Bo, "POST", "/api/run" + q, pub("Average AGE in ADSL"))
check("Editor published answer: mean 30.5, v1 source", st == 200 and "30.5" in json.dumps(r) and "v1" in json.dumps(r), r.get("text", "")[:100])
st, g = c(Bo, "POST", "/api/run" + q, pub("What is the weather today?"))
check("Unsupported question returns guidance, no model request", st in (200, 400, 422) and db.usage_events.count_documents({}) == ue, (st, json.dumps(g)[:160]))
st, r2 = c(Bo, "POST", "/api/run" + q, pub("How many subjects had adverse events by arm?"))
st, p = c(Bo, "POST", "/api/run" + q, pub("How many subjects had adverse events by arm?", action="report.export", export=dict(format="csv", run=r2["executionId"], indices=[0], baseline=1)))
gid = (p.get("decision") or {}).get("approval_id")
check("Editor report from published chat needs independent review", st == 403 and gid, p.get("error"))
check("Other Owner approves; retry returns file", c(O2, "POST", f"/api/governance/approvals/{gid}" + q, {"decision": "approve"})[0] == 200 and c(Bo, "POST", "/api/run" + q, pub("How many subjects had adverse events by arm?", action="report.export", export=dict(format="csv", run=r2["executionId"], indices=[0], baseline=1)))[1].get("file"))
# draft-only link and new approved version
f = base64.b64encode(open("/root/s42c/Argov-41-synthetic.xlsx", "rb").read()).decode()
st, d2 = c(Bo, "POST", "/api/datasets" + q, {"action": "create", "name": "Second-synthetic.xlsx", "file": f, "sheets": ["ADSL"], "separate": True}); d2 = d2.get("id")
it = lambda who, i: next(x for x in c(t[who], "POST", "/api/datasets" + q, {"action": "list"})[1]["items"] if x["id"] == i)
c(Bo, "POST", "/api/datasets" + q, {"action": "submit", "id": d2, "revision": it("bob", d2)["revision"]}); c(A, "POST", "/api/datasets" + q, {"action": "approve", "id": d2, "revision": it("alice", d2)["revision"]})
ws = c(A, "GET", "/api/workspace" + q)[1]; ag = ws["data"]["agents"][0]
ag["datasetRefs"] = [{"id": did, "version": 1}, {"id": d2, "version": 1}]
st, sv = c(A, "PUT", "/api/workspace" + q, {"version": ws["version"], "data": {"agents": [ag]}})
check("Second dataset linked to draft only", st == 200, st)
check("Published agent cannot use draft-only link (409)", c(Bo, "POST", "/api/run" + q, pub("How many rows in ADSL?", dataset={"id": d2, "version": 1}))[0] == 409)
item = it("bob", did)
c(Bo, "POST", "/api/datasets" + q, {"action": "edit", "id": did, "revision": item["revision"], "name": "Argov-41-synthetic.xlsx", "file": f, "sheets": ["ADSL", "ADAE", "Exclude"]})
c(Bo, "POST", "/api/datasets" + q, {"action": "submit", "id": did, "revision": it("bob", did)["revision"]}); c(A, "POST", "/api/datasets" + q, {"action": "approve", "id": did, "revision": it("alice", did)["revision"]})
ws = c(A, "GET", "/api/workspace" + q)[1]; ag = ws["data"]["agents"][0]; ag["datasetRefs"] = [{"id": did, "version": 2}, {"id": d2, "version": 1}]
c(A, "PUT", "/api/workspace" + q, {"version": ws["version"], "data": {"agents": [ag]}})
st, r = c(Bo, "POST", "/api/run" + q, pub("Average AGE in ADSL"))
check("Published answer still uses v1 after approved v2 added to draft", st == 200 and "v1" in json.dumps(r) and c(Bo, "POST", "/api/run" + q, pub("Average AGE in ADSL", dataset={"id": did, "version": 2}))[0] == 409, r.get("text", "")[:80])
# publish both datasets, then explicit selection required
ws = c(A, "GET", "/api/workspace" + q)[1]; ag = ws["data"]["agents"][0]
ag["published"] = {**ag["published"], "datasetRefs": [{"id": did, "version": 2}, {"id": d2, "version": 1}]}
st, sv = c(A, "PUT", "/api/workspace" + q, {"version": ws["version"], "data": {"agents": [ag]}})
st, r = c(Bo, "POST", "/api/run" + q, dict(agentId=aid, mode="published", input="Average AGE in ADSL"))
check("Multiple published datasets require explicit selection", st in (400, 409) and db.usage_events.count_documents({}) == ue, (st, r.get("error")))
# governance denial and withdrawal without AI fallback
st, b = c(A, "POST", "/api/governance/policies" + q, {"name": "S42c block calculate", "effect": "DENY", "conditions": {"capability": "dataset.calculate"}})
st2, r = c(Bo, "POST", "/api/run" + q, pub("Average AGE in ADSL", dataset={"id": d2, "version": 1}))
c(A, "PATCH", f"/api/governance/policies/{b['policy_id']}" + q, {"enabled": False})
check("Calculate block denies published chat, no AI fallback", st2 == 403 and db.usage_events.count_documents({}) == ue, r.get("error"))
c(Bo, "POST", "/api/datasets" + q, {"action": "deprecate", "id": d2, "revision": it("bob", d2)["revision"]})
st, r = c(Bo, "POST", "/api/run" + q, pub("Average AGE in ADSL", dataset={"id": d2, "version": 1}))
check("Withdrawn published dataset refused, no AI fallback", st == 409 and db.usage_events.count_documents({}) == ue, r.get("error"))
conv = json.dumps(list(db.conversations.find({"tenant_id": tenant}, {"_id": 0}).limit(50)), default=str)
check("Dataset answers not stored in remembered chat", "30.5" not in conv and "6 of 10" not in conv, len(conv))
check("Zero AI usage across the run", db.usage_events.count_documents({}) == ue)
json.dump({"candidate": "8f670eb", "results": R}, open("/app/staging/evidence/s42c_published_chat.json", "w"), indent=1)
print("TOTAL", sum(r["result"] == "PASS" for r in R), "/", len(R))
