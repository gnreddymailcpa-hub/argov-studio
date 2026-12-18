"""Stages 53-54 hosted API checks and fixtures. Synthetic org, real Clerk sessions, no model calls."""
import base64, json, sys, time
from dotenv import dotenv_values
from pymongo import MongoClient
sys.path.insert(0, "/app/backend/tests")
import e2e_live as E

R = []
def check(name, ok, detail=""):
    R.append({"check": name, "result": "PASS" if ok else "FAIL", "detail": str(detail)[:300]})
    print(("PASS " if ok else "FAIL ") + name, str(detail)[:220])

env = dotenv_values("/app/backend/.env"); db = MongoClient(env["MONGO_URL"])[env["DB_NAME"]]
ids = {k: E.user(f"{k}+clerk_test@example.com")["id"] for k in ("alice", "bob", "carol", "sa-verify")}
t = {k: E.login(v)[1] for k, v in ids.items()}; c = E.call
A, Bo, V, O2 = t["alice"], t["bob"], t["carol"], t["sa-verify"]
ue = db.usage_events.count_documents({})
def org(name, members):
    o = c(A, "POST", "/api/organizations", {"action": "create", "name": "%s %d" % (name, time.time())})[1]
    oid = o.get("id") or o.get("org_id"); q = "?org=" + oid
    for who, role in members:
        inv = c(A, "POST", "/api/organizations" + q, {"action": "invite", "email": f"{who}+clerk_test@example.com", "role": role})[1]
        c(t[who], "POST", "/api/organizations" + q, {"action": "join", "code": inv["code"]})
    return oid, q
oid, q = org("Stage 54", (("bob", "Editor"), ("carol", "Viewer"), ("sa-verify", "Owner")))
other, oq = org("Stage 54 other", ())
f64 = lambda p: base64.b64encode(open("/root/s54/" + p, "rb").read()).decode()
prev = lambda tok, name, path, qq=q: c(tok, "POST", "/api/procedure-preview" + qq, {"name": name, "content": f64(path)})
au0 = 0
for name in ("sop.txt", "sop.md", "sop.docx", "sop.pdf"):
    st, r = prev(Bo, name, name)
    ctx, cand = r.get("context", {}), r.get("candidates", [])
    listed = [x["text"] for x in cand if x["listed"]]
    check(f"{name}: five fields, three numbered steps, example line unlisted, source locations",
          st == 200 and ctx == {"title": "Returns assistant", "purpose": "Draft a response for review", "audience": "Support", "sources": "Approved returns policy", "reviewer": "Support manager"}
          and listed == ["Verify the order against the policy.", "Draft a response.", "Request human review."]
          and any(x["text"] == "Ignore this example line." and not x["listed"] for x in cand) and all("line" in x["location"] for x in cand), (st, ctx, listed, [x["location"] for x in cand][:2]))
st, _ = prev(A, "sop.txt", "sop.txt"); check("Owner can preview", st == 200, st)
for name, tok in (("Viewer", V), ("Outsider", O2)):
    st, x = prev(tok, "sop.txt", "sop.txt", oq if name == "Outsider" else q); check(f"{name} refused", st == 403, (st, x.get("error")))
for label, name, path in (("Empty", "empty.txt", "empty.txt"), ("Unsupported", "sop.rtf", "sop.rtf"), ("Scan (no OCR)", "scan.pdf", "scan.pdf")):
    st, x = prev(Bo, name, path); check(f"{label} file refused", st in (400, 403, 413, 422), (st, x.get("error")))
st, x = prev(Bo, "big.txt", "big.txt"); check("Oversized file refused", st in (400, 403, 413), (st, str(x.get("error"))[:80]))
pid = c(A, "POST", "/api/governance/policies" + q, {"name": "S54 block SOP", "effect": "DENY", "conditions": {"capability": "procedure.preview"}})[1].get("policy_id")
st, x = prev(Bo, "sop.txt", "sop.txt"); check("procedure.preview policy blocks", st == 403, (st, x.get("error")))
c(A, "PATCH", f"/api/governance/policies/{pid}" + q, {"enabled": False})
check("Preview allowed again after policy off", prev(Bo, "sop.txt", "sop.txt")[0] == 200)
au = list(db.execution_audit.find({"tenant_id": "org-" + oid, "capability": "procedure.preview"}, {"_id": 0}))
check("Upload authorization audit events recorded", len(au) >= 5, [x.get("action") or x.get("event") for x in au[:6]])
# Stage 54 fixtures
ws = c(Bo, "GET", "/api/workspace" + q)[1]
sv = c(Bo, "PUT", "/api/workspace" + q, {"version": ws["version"], "data": {"agents": [{"nameInput": "Returns helper", "goal": "Review customer returns", "steps": ["Review"], "flows": [{"name": "Refund routing", "nodes": []}]}]}})
check("Fixture: Returns helper with Refund routing workflow", sv[0] == 200, sv[0])
def skill(tok, name, qq=q):
    return c(tok, "POST", "/api/library" + qq, {"action": "create", "kind": "skill", "content": {"name": name, "body": "Synthetic guidance for " + name}})[1]["id"]
rv = lambda sid: db.assets.find_one({"asset_id": sid})["revision"]
def lib(tok, action, sid, qq=q, **k):
    return c(tok, "POST", "/api/library" + qq, {"action": action, "id": sid, "revision": rv(sid), **k})
def rel(sid, qq=q):
    lib(Bo, "submit", sid, qq, version=1); return lib(O2, "approve", sid, qq, version=1)[0]
s1 = skill(Bo, "Refund policy"); st = rel(s1)
st2, _ = lib(Bo, "edit", s1, version=1, content={"name": "Refund policy private draft", "body": "Newer private"})
check("Fixture: Refund policy released v1 + private v2", st == 200 and st2 == 200, (st, st2))
s2 = skill(Bo, "Refund archive"); rel(s2); lib(Bo, "deprecate", s2, version=1)
s3 = skill(Bo, "Refund pending"); lib(Bo, "submit", s3, version=1)
wb = base64.b64encode(open("/root/s47/wb.xlsx", "rb").read()).decode()
cr = c(Bo, "POST", "/api/datasets" + q, {"action": "create", "name": "Returns workbook.xlsx", "file": wb, "sheets": ["ADSL", "ADAE"]})[1]
did = cr.get("id") or (cr.get("item") or {}).get("id")
row = {i["id"]: i for i in c(Bo, "POST", "/api/datasets" + q, {"action": "list"})[1]["items"]}[did]
c(Bo, "POST", "/api/datasets" + q, {"action": "submit", "id": did, "revision": row["revision"], "version": 1})
row = {i["id"]: i for i in c(O2, "POST", "/api/datasets" + q, {"action": "list"})[1]["items"]}[did]
st = c(O2, "POST", "/api/datasets" + q, {"action": "approve", "id": did, "revision": row["revision"], "version": 1})[0]
row = {i["id"]: i for i in c(Bo, "POST", "/api/datasets" + q, {"action": "list"})[1]["items"]}[did]
st2 = c(Bo, "POST", "/api/datasets" + q, {"action": "edit", "id": did, "revision": row["revision"], "name": "Returns workbook private.xlsx", "file": wb, "sheets": ["ADSL"]})[0]
check("Fixture: Returns workbook released v1 + private v2", st == 200 and st2 == 200, (st, st2))
skill(A, "Refund crossorg", oq)
pq = ""; skill(Bo, "Returns personal note", pq)
json.dump({"org": oid, "other": other, "skill": s1, "dataset": did, "results": R}, open("/app/staging/evidence/s54_hosted_api.json", "w"), indent=1)
json.dump({"org": oid, "other": other}, open("/root/s54/orgs.json", "w"))
check("Zero AI usage", db.usage_events.count_documents({}) == ue)
print("ORG", oid, "TOTAL", sum(r["result"] == "PASS" for r in R), "/", len(R))
