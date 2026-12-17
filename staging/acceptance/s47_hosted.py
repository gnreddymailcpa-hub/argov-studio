"""Stage 46-47 hosted private-memory checks: real Clerk sessions, synthetic41 workbook, disposable org, no model calls."""
import asyncio, base64, json, sys, time
from datetime import datetime, timedelta, timezone
from dotenv import dotenv_values
from pymongo import MongoClient
sys.path.insert(0, "/app/backend/tests"); sys.path.insert(0, "/app/backend")
import e2e_live as E

R = []
def check(name, ok, detail=""):
    R.append({"check": name, "result": "PASS" if ok else "FAIL", "detail": str(detail)[:400]})
    print(("PASS " if ok else "FAIL ") + name, str(detail)[:260])

import os
env = dotenv_values("/app/backend/.env"); os.environ.update({k: v for k, v in env.items() if v is not None}); db = MongoClient(env["MONGO_URL"])[env["DB_NAME"]]
ids = {k: E.user(f"{k}+clerk_test@example.com")["id"] for k in ("alice", "bob", "carol", "sa-verify")}
t = {k: E.login(v)[1] for k, v in ids.items()}; c = E.call
A, Bo, V, O2 = t["alice"], t["bob"], t["carol"], t["sa-verify"]
MODE = sys.argv[2] if len(sys.argv) > 2 else "full"

def setup(label):
    o = c(A, "POST", "/api/organizations", {"action": "create", "name": "Stage 47 %s %d" % (label, int(time.time()))})[1]
    oid = o.get("id") or o.get("org_id"); q = "?org=" + oid
    for who, role in (("bob", "Editor"), ("sa-verify", "Owner"), ("carol", "Viewer")):
        inv = c(A, "POST", "/api/organizations" + q, {"action": "invite", "email": f"{who}+clerk_test@example.com", "role": role})[1]
        c(t[who], "POST", "/api/organizations" + q, {"action": "join", "code": inv["code"]})
    wb = base64.b64encode(open(sys.argv[1], "rb").read()).decode()
    cr = c(Bo, "POST", "/api/datasets" + q, {"action": "create", "name": "Argov-47-synthetic.xlsx", "file": wb, "sheets": ["ADSL", "ADAE"]})[1]
    dsid = cr.get("id") or (cr.get("item") or {}).get("id")
    row = {i["id"]: i for i in c(Bo, "POST", "/api/datasets" + q, {"action": "list"})[1]["items"]}[dsid]
    c(Bo, "POST", "/api/datasets" + q, {"action": "submit", "id": dsid, "revision": row["revision"], "version": 1})
    row = {i["id"]: i for i in c(O2, "POST", "/api/datasets" + q, {"action": "list"})[1]["items"]}[dsid]
    st, _ = c(O2, "POST", "/api/datasets" + q, {"action": "approve", "id": dsid, "revision": row["revision"], "version": 1})
    ws = c(Bo, "GET", "/api/workspace" + q)[1]
    sv = c(Bo, "PUT", "/api/workspace" + q, {"version": ws["version"], "data": {"agents": [{"nameInput": "Private check analyst", "goal": "Answer", "steps": ["Calculate"], "datasetRefs": [{"id": dsid, "version": 1}]}]}})[1]
    return oid, q, dsid, sv["ids"][0], st

oid, q, dsid, aid, st = setup("Browser" if MODE == "browser" else "API")
check("Setup: Editor import, independent Owner approval, pinned v1 linked to draft", st == 200 and aid, oid)
if MODE == "browser":
    json.dump({"org": oid, "agent": aid, "dataset": dsid}, open("/root/s47/browser_org.json", "w")); sys.exit()
pin = {"id": dsid, "version": 1}
ARMS, AGE = "How many subjects had adverse events by arm?", "Average AGE in ADSL"
mem = lambda tok, op, question=ARMS, qq=q: c(tok, "POST", "/api/shadow-memory" + qq, {"agentId": aid, "mode": "draft", "dataset": pin, "input": question, "operation": op})
shadow = lambda tok, question=ARMS, **k: c(tok, "POST", "/api/run" + q, dict(agentId=aid, dataset=pin, input=question, shadow=True, **k))
c(Bo, "POST", "/api/shadow-memory", {"operation": "forget_all"}); c(A, "POST", "/api/shadow-memory", {"operation": "forget_all"})
ue = db.usage_events.count_documents({}); audits = lambda: db.execution_audit.count_documents({"tenant_id": "org-" + oid})
st, m = mem(Bo, "status"); check("Private check starts off", st == 200 and m == {"enabled": False}, m)
st, s0 = shadow(Bo); check("Shadow without opt-in returns no reference", st == 200 and s0.get("memory") == {"enabled": False}, s0.get("memory"))
st, m = mem(Bo, "enable"); exp = datetime.fromisoformat(m.get("expiresAt"))
check("Enable for 7 days: count 0, expiry 7 days", st == 200 and m.get("enabled") and m.get("count") == 0 and abs((exp - datetime.now(timezone.utc)).total_seconds() - 7 * 86400) < 120, m)
st, m2 = mem(Bo, "enable"); check("Repeated enable does not extend expiry", m2.get("expiresAt") == m.get("expiresAt"), m2)
st, s1 = shadow(Bo); d = (s1.get("shadow") or {}).get("draft", "")
check("First review: Reference saved, 11/20 (55.00%), 13 events, 6/10, 5/10", st == 200 and s1["memory"].get("status") == "first" and s1["memory"]["count"] == 1 and "11 of 20 subjects (55.00%)" in d and "13 event records" in d and "6 of 10 (60.00%)" in d and "5 of 10 (50.00%)" in d, (s1.get("memory"), d[:120]))
st, m = mem(Bo, "status"); check("Status persists (reload)", m.get("count") == 1 and m.get("status") == "first", m)
st, s2 = shadow(Bo); check("Second review matches the first", st == 200 and s2["memory"].get("status") == "stable" and s2["memory"]["count"] == 2, s2.get("memory"))
st, s3 = shadow(Bo, AGE); check("Mean age 30.5; other question has no reference", st == 200 and "Mean AGE was 30.5 across 20" in (s3.get("shadow") or {}).get("draft", "") and s3.get("memory") == {"enabled": False}, s3.get("memory"))
st, m = mem(A, "status"); check("Owner cannot see Editor's reference", st == 200 and m == {"enabled": False}, m)
check("Viewer denied", mem(V, "status")[0] == 403)
check("Client-supplied event rejected", c(Bo, "POST", "/api/run" + q, dict(agentId=aid, dataset=pin, input=ARMS, shadow=True, executionId="fake", memory={"status": "first"}))[0] == 400)
check("Client-supplied memory operation shape rejected", c(Bo, "POST", "/api/shadow-memory" + q, {"agentId": aid, "mode": "draft", "dataset": pin, "input": ARMS, "operation": "enable", "count": 0})[0] == 400)
rows = list(db.review_memory.find({"user_id": ids["bob"]}))
raw = json.dumps(rows, default=str)
check("Stored record: fingerprint, hashed IDs, count only; no answer text or rows", len(rows) == 1 and "subjects" not in raw and "TEST-" not in raw and "SUBJ" not in raw and ARMS not in raw and set(rows[0]) <= {"_id", "user_id", "generation", "expires_at", "count", "status", "seen", "reference", "last_at"}, sorted(rows[0]) if rows else rows)
ix = db.review_memory.index_information()
check("TTL index on expires_at", any(v.get("expireAfterSeconds") == 0 and v["key"][0][0] == "expires_at" for v in ix.values()), ix)
# 12 concurrent copies of one internal event on the hosted database
from motor.motor_asyncio import AsyncIOMotorClient
from core import review_memory
async def dup():
    mdb = AsyncIOMotorClient(env["MONGO_URL"])[env["DB_NAME"]]
    sub = await mdb.review_memory.find_one({"user_id": ids["bob"]})
    digest = None
    out = await asyncio.gather(*[review_memory.verified(mdb, sub, "s47-dup-event", "digest-x") for _ in range(12)], return_exceptions=True)
    after = await mdb.review_memory.find_one({"_id": sub["_id"]})
    second = await review_memory.verified(mdb, sub, "s47-dup-event-2", "digest-y")
    return out, after, second
out, after, second = asyncio.run(dup())
check("12 concurrent copies of one event counted once", after["count"] == 3 and after["seen"].count(after["seen"][-1]) == 1 and len(after["seen"]) == 3, [after["count"], [type(x).__name__ if isinstance(x, Exception) else x.get("count") for x in out]])
check("Second distinct event counted; differing digest flagged changed", second["count"] == 4 and second["status"] == "changed", second)
st, s4 = shadow(Bo); check("Changed reference blocks shadow draft", st == 409 and "shadow" not in s4, (st, s4.get("error")))
st, s5 = shadow(Bo); check("Subsequent shadow drafts stay blocked", st == 409, st)
st, n = c(Bo, "POST", "/api/run" + q, dict(agentId=aid, dataset=pin, input=ARMS))
check("Ordinary calculation path unchanged", st == 200, (st, str(n)[:100]))
a0 = audits()
st, m = mem(Bo, "forget"); check("Forget and turn off clears this reference", m == {"enabled": False} and db.review_memory.count_documents({"user_id": ids["bob"]}) == 0, m)
check("Execution audit intact after forget", audits() == a0, a0)
mem(Bo, "enable"); st, s6 = shadow(Bo); check("Re-enable starts a fresh reference", s6.get("memory", {}).get("status") == "first" and s6["memory"]["count"] == 1, s6.get("memory"))
async def stale():
    mdb = AsyncIOMotorClient(env["MONGO_URL"])[env["DB_NAME"]]
    try:
        await review_memory.verified(mdb, {"_id": rows[0]["_id"], "generation": rows[0]["generation"]}, "old-event", "digest-z"); return "accepted"
    except Exception as e: return type(e).__name__
check("Old event cannot update a later enrollment", asyncio.run(stale()) != "accepted" and db.review_memory.find_one({"user_id": ids["bob"]})["count"] == 1)
# expiry
db.review_memory.update_one({"user_id": ids["bob"]}, {"$set": {"expires_at": datetime.now(timezone.utc) - timedelta(minutes=1)}})
st, m = mem(Bo, "status"); st2, s7 = shadow(Bo)
check("Expired reference unavailable immediately; shadow continues without it", m == {"enabled": False} and st2 == 200 and s7.get("memory") == {"enabled": False}, (m, s7.get("memory")))
# count limit
c(Bo, "POST", "/api/shadow-memory", {"operation": "forget_all"}); mem(Bo, "enable")
db.review_memory.update_one({"user_id": ids["bob"]}, {"$set": {"count": 100}})
st, s8 = shadow(Bo); check("At 100 events further comparisons withheld", st == 409 and "full" in str(s8.get("error")), (st, s8.get("error")))
mem(Bo, "forget")
# forget all across workspaces
mem(Bo, "enable"); mem(Bo, "enable", AGE)
st, _ = c(Bo, "POST", "/api/shadow-memory", {"operation": "forget_all"})
check("Forget all my review references", st == 200 and db.review_memory.count_documents({"user_id": ids["bob"]}) == 0)
# policy requiring approval
pa = c(A, "POST", "/api/governance/policies" + q, {"name": "S47 review calc", "effect": "REQUIRE_APPROVAL", "conditions": {"capability": "dataset.calculate"}})[1].get("policy_id")
na = db.approval_requests.count_documents({"tenant_id": "org-" + oid})
st, m = mem(Bo, "status")
check("Controls unavailable under approval policy; no grant submitted", st == 403 and db.approval_requests.count_documents({"tenant_id": "org-" + oid}) == na, (st, m.get("error")))
c(A, "PATCH", f"/api/governance/policies/{pa}" + q, {"enabled": False})
check("Owner enables own reference after policy off", mem(A, "enable")[1].get("enabled") is True)
# withdrawn version and removed member
row = {i["id"]: i for i in c(A, "POST", "/api/datasets" + q, {"action": "list"})[1]["items"]}[dsid]
c(A, "POST", "/api/datasets" + q, {"action": "deprecate", "id": dsid, "revision": row["revision"], "version": 1})
st, m = mem(A, "status"); check("Withdrawn version denies private check", st in (403, 409), (st, m.get("error")))
c(A, "POST", "/api/organizations" + q, {"action": "remove", "uid": ids["bob"]})
check("Removed member denied", mem(Bo, "status")[0] == 403)
check("Zero AI usage, no deliveries", db.usage_events.count_documents({}) == ue)
json.dump({"candidate": "fd72cb7", "org": oid, "agent": aid, "dataset": dsid, "results": R}, open("/app/staging/evidence/s47_hosted.json", "w"), indent=1)
print("ORG", oid, "TOTAL", sum(r["result"] == "PASS" for r in R), "/", len(R))
