"""Stage 36 final checks on the hosted preview: one real AI retrieval and the suspended-Owner approval rule."""
import json, sys, time
from dotenv import dotenv_values
from pymongo import MongoClient
sys.path.insert(0, "/app/backend/tests")
import e2e_live as E

R = []
def check(name, ok, detail=""):
    R.append({"utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "check": name, "result": "PASS" if ok else "FAIL", "detail": detail})
    print(("PASS " if ok else "FAIL ") + name, json.dumps(detail)[:300])

env = dotenv_values("/app/backend/.env"); db = MongoClient(env["MONGO_URL"])[env["DB_NAME"]]
ids = {k: E.user(f"{k}+clerk_test@example.com")["id"] for k in ("alice", "bob", "sa-verify")}
tok = {k: E.login(v)[1] for k, v in ids.items()}
a, b, s = tok["alice"], tok["bob"], tok["sa-verify"]
c = E.call

# 1. one real AI knowledge retrieval with the published Returns agent (pilot organisation)
q = "?org=503cbda0-ca54-4333-9de1-e8307b723941"
ws = c(a, "GET", "/api/workspace" + q)[1]
agent = next(x for x in ws["data"]["agents"] if x.get("nameInput") == "Returns")
doc_id = agent["knowledgeRefs"][0]["id"]
before = db.usage_events.count_documents({})
st, reply = c(a, "POST", "/api/run" + q, {"agentId": agent["agentId"], "kind": "Chat", "mode": "published", "input": "What is the refund window for returns?", "session": "s36-final"})
ev = db.usage_events.find_one({}, sort=[("_id", -1)], projection={"_id": 0, "model": 1, "state": 1, "input": 1, "output": 1, "cached": 1, "cost": 1, "charge": 1, "event_id": 1})
text = reply.get("text") or reply.get("reply") or reply.get("output") or ""
cites = reply.get("citations") or []
check("Real AI answer contains '30 days'", st == 200 and "30 days" in text, {"status": st, "answer": text[:300]})
check("Citation is the approved returns.csv version 1", any(x.get("name") == "returns.csv" and x.get("version") == 1 and x.get("location") == "CSV row 2" for x in cites), cites)
check("Usage recorded", db.usage_events.count_documents({}) == before + 1 and ev and ev.get("state") == "Completed" and ev.get("cost", 0) > 0,
      dict(ev or {}, cost_usd=(ev or {}).get("cost", 0) / 1e9))

# 2. suspended Owner cannot approve (temporary organisation and second Owner)
st, o = c(a, "POST", "/api/organizations", {"action": "create", "name": "Suspension test %d" % int(time.time())})
oid = o.get("id") or o.get("org_id"); q2 = "?org=" + oid
for who, role, t in (("sa-verify", "Owner", s), ("bob", "Editor", b)):
    inv = c(a, "POST", "/api/organizations" + q2, {"action": "invite", "email": f"{who}+clerk_test@example.com", "role": role})[1]
    check(f"Temporary {role} joins", c(t, "POST", "/api/organizations" + q2, {"action": "join", "code": inv.get("code")})[0] == 200, inv.get("error", ""))
flow = {"input": "case-s36", "nodes": [{"type": "review", "value": ""}, {"type": "text", "value": "Ready for review"}]}
ws = c(a, "GET", "/api/workspace" + q2)[1]
st, sv = c(a, "PUT", "/api/workspace" + q2, {"version": ws["version"], "data": {"agents": [{"nameInput": "Returns", "goal": "Route", "steps": ["Review"], "flows": [flow]}]}})
route = {"agentId": sv["ids"][0], "version": sv["version"], "index": 0}
st, held = c(b, "POST", "/api/workflows/run" + q2, {**route, "requestId": "susp-1"})
gid = (held.get("decision") or {}).get("approval_id")
check("Editor request held", st == 403 and bool(gid), st)
filt = {"org_id": oid, "user_id": ids["sa-verify"]}
db.memberships.update_one(filt, {"$set": {"suspended": True}})
st, res = c(s, "POST", f"/api/governance/approvals/{gid}" + q2, {"decision": "approve"})
check("Suspended Owner cannot approve", st == 403, {"status": st, "error": res.get("error")})
check("Request still pending after suspended attempt", next(x for x in c(a, "GET", "/api/governance/approvals" + q2)[1]["approvals"] if x["approval_id"] == gid)["status"] == "pending")
db.memberships.update_one(filt, {"$unset": {"suspended": ""}})
check("Reinstated independent Owner approves once", c(s, "POST", f"/api/governance/approvals/{gid}" + q2, {"decision": "approve"})[0] == 200)
check("Approved run succeeds once", c(b, "POST", "/api/workflows/run" + q2, {**route, "requestId": "susp-2"})[1].get("output") == "Ready for review")
for who in ("sa-verify", "bob"):
    c(a, "POST", "/api/organizations" + q2, {"action": "remove", "uid": ids[who]})
check("Temporary accounts removed from the test organisation", db.memberships.count_documents({"org_id": oid}) == 1)
json.dump({"candidate": "832117f + Stage 36 header fix", "results": R}, open("/app/staging/evidence/r36_final_hosted.json", "w"), indent=1, default=str)
print("TOTAL", sum(r["result"] == "PASS" for r in R), "/", len(R))
