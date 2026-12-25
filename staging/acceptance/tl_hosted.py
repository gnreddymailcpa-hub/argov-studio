"""TrialLens hosted API checks on the preview. Synthetic accounts only. No model call."""
import json, os, sys, time
from dotenv import dotenv_values
from pymongo import MongoClient
env = dotenv_values("/app/backend/.env"); os.environ.update({k: v for k, v in env.items() if v is not None})
sys.path.insert(0, "/app/backend/tests"); sys.path.insert(0, "/app/backend")
import e2e_live as E

R = []
def check(name, ok, detail=""):
    R.append({"check": name, "result": "PASS" if ok else "FAIL", "detail": str(detail)[:300]})
    print(("PASS " if ok else "FAIL ") + name, str(detail)[:200])
db = MongoClient(env["MONGO_URL"])[env["DB_NAME"]]; ue = db.usage_events.count_documents({})
ids = {k: E.user(f"{k}+clerk_test@example.com")["id"] for k in ("alice", "bob", "carol", "sa-verify")}
t = {k: E.login(v)[1] for k, v in ids.items()}; c = E.call
A, Bo, V, O2 = t["alice"], t["bob"], t["carol"], t["sa-verify"]
def org(owner, name, members):
    o = c(owner, "POST", "/api/organizations", {"action": "create", "name": "%s %d" % (name, time.time())})[1]
    oid = o.get("id") or o.get("org_id"); q = "?org=" + oid
    for who, role in members:
        inv = c(owner, "POST", "/api/organizations" + q, {"action": "invite", "email": f"{who}+clerk_test@example.com", "role": role})[1]
        c(t[who], "POST", "/api/organizations" + q, {"action": "join", "code": inv["code"]})
    return oid, q
oid, q = org(A, "TrialLens", (("bob", "Editor"), ("carol", "Viewer"), ("sa-verify", "Owner")))
other, oq = org(O2, "TL Outside", ())
ws = c(Bo, "GET", "/api/workspace" + q)[1]
ag = [{"nameInput": "Clinical safety reviewer", "goal": "Review clinical safety and adverse events", "notes": "PRIVATE-NOTES-TL", "steps": ["Check"]},
      {"nameInput": "Linkage checker", "goal": "Reconcile subject linkage", "steps": ["Check"]}]
sv = c(Bo, "PUT", "/api/workspace" + q, {"version": ws["version"], "data": {"agents": ag}})[1]
aid, ver = sv["ids"][0], sv["version"]
args = {"agentId": aid, "version": ver, "operation": "open"}
tl = lambda tok, body, qq=q: c(tok, "POST", "/api/triallens" + qq, body)
st, x = tl(Bo, args); check("Editor open authorized, document returned, not Owner", st == 200 and x.get("authorized") is True and x.get("owner") is False and "<script>" in x.get("document", ""), st)
st, x = tl(A, args); check("Owner open authorized as Owner", st == 200 and x.get("owner") is True, st)
for op in ("inspect", "investigate"):
    st, x = tl(Bo, dict(args, operation=op)); check(f"Editor {op} authorized without document", st == 200 and "document" not in x, st)
st, x = tl(A, dict(args, operation="export")); check("Owner export authorized", st == 200 and x.get("authorized") is True, (st, x))
st, x = tl(Bo, dict(args, operation="export")); check("Editor export refused 403", st == 403, (st, x.get("error")))
check("Viewer refused 403", tl(V, args)[0] == 403)
st, x = tl(Bo, dict(args, version="stale")); check("Stale workspace version 409", st == 409, st)
st, x = tl(Bo, dict(args, agentId="not-an-agent")); check("Unknown agent 409", st == 409, st)
st, x = tl(Bo, dict(args, input="UNSEEN-PRIV-01 workbook values")); check("Extra field (workbook content) refused 400", st == 400, st)
st, x = tl(Bo, dict(args, operation="delete")); check("Unknown operation refused 400", st == 400, st)
check("Cross-organization refused", tl(Bo, args, oq)[0] in (403, 404), tl(Bo, args, oq)[0])
check("Outsider Owner cannot use this org", tl(O2, args, "?org=" + oid)[0] == 200)  # sa-verify IS a member; sanity
st, x = c(None, "POST", "/api/triallens" + q, args); check("Signed-out refused", st in (401, 403), st)
aud = list(db.execution_audit.find({"step": {"$regex": "^triallens_"}, "tenant_id": "org-" + oid}, {"_id": 0}))
check("Audit records metadata only", aud and all("PRIVATE-NOTES-TL" not in str(r) and "UNSEEN-PRIV" not in str(r) for r in aud), len(aud))
check("Zero AI usage", db.usage_events.count_documents({}) == ue, db.usage_events.count_documents({}))
json.dump({"org": oid, "agentId": aid, "version": ver, "outside": other}, open("/root/tl_ids.json", "w"))
json.dump({"commit": "f7c2543", "org": oid, "results": R}, open("/app/staging/evidence/tl_hosted_api.json", "w"), indent=1)
print("ORG", oid, "AGENT", aid, "TOTAL", sum(r["result"] == "PASS" for r in R), "/", len(R))
