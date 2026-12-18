"""Stages 55-57 hosted API checks with synthetic orgs. No model inference. Stage 57 review record is SEEDED via core.team_reviews.submit."""
import asyncio, base64, json, sys, time
from dotenv import dotenv_values
from pymongo import MongoClient
sys.path.insert(0, "/app/backend/tests"); sys.path.insert(0, "/app/backend")
import e2e_live as E

R = []
def check(name, ok, detail=""):
    R.append({"check": name, "result": "PASS" if ok else "FAIL", "detail": str(detail)[:300]})
    print(("PASS " if ok else "FAIL ") + name, str(detail)[:220])

env = dotenv_values("/app/backend/.env"); import os; os.environ.update({k: v for k, v in env.items() if v is not None}); db = MongoClient(env["MONGO_URL"])[env["DB_NAME"]]
ids = {k: E.user(f"{k}+clerk_test@example.com")["id"] for k in ("alice", "bob", "carol", "sa-verify")}
t = {k: E.login(v)[1] for k, v in ids.items()}; c = E.call
A, Bo, V, O2 = t["alice"], t["bob"], t["carol"], t["sa-verify"]
ue = db.usage_events.count_documents({})
def org(owner, name, members):
    o = c(owner, "POST", "/api/organizations", {"action": "create", "name": "%s %d" % (name, time.time())})[1]
    oid = o.get("id") or o.get("org_id"); q = "?org=" + oid
    for who, role in members:
        inv = c(owner, "POST", "/api/organizations" + q, {"action": "invite", "email": f"{who}+clerk_test@example.com", "role": role})[1]
        c(t[who], "POST", "/api/organizations" + q, {"action": "join", "code": inv["code"]})
    return oid, q
oid, q = org(A, "Stage 57", (("bob", "Editor"), ("carol", "Viewer"), ("sa-verify", "Owner")))
oidB, qB = org(Bo, "Stage 57 solo", ())
# dataset fixture
wb = base64.b64encode(open("/root/s47/wb.xlsx", "rb").read()).decode()
def dlist(tok): return {i["id"]: i for i in c(tok, "POST", "/api/datasets" + q, {"action": "list"})[1]["items"]}
did = c(Bo, "POST", "/api/datasets" + q, {"action": "create", "name": "Synthetic trial.xlsx", "file": wb, "sheets": ["ADSL", "ADAE"]})[1].get("id")
c(Bo, "POST", "/api/datasets" + q, {"action": "submit", "id": did, "revision": dlist(Bo)[did]["revision"], "version": 1})
c(O2, "POST", "/api/datasets" + q, {"action": "approve", "id": did, "revision": dlist(O2)[did]["revision"], "version": 1})
pin = {"id": did, "version": 1}
slot = lambda role, i: {"role": role, "task": "Synthetic task " + role}
ws = c(Bo, "GET", "/api/workspace" + q)[1]
agents = [{"nameInput": n, "goal": "Synthetic " + n, "steps": ["Review"]} for n in ("Ticket router", "Manager", "Researcher", "Writer", "Synthesis reviewer")]
agents[0]["datasetRefs"] = [pin]
st, sv = c(Bo, "PUT", "/api/workspace" + q, {"version": ws["version"], "data": {"agents": agents}})
aids, ver = sv["ids"], sv["version"]
team = {"id": "team-s57", "name": "Decision brief", "objective": "Synthetic objective", "context": "", "parallel": False, "runs": [],
        "manager": {"role": "Manager", "task": "Delegate", "agentId": aids[1]},
        "members": [{"role": "Researcher", "task": "Research", "agentId": aids[2]}, {"role": "Writer", "task": "Write", "agentId": aids[3]}],
        "reviewer": {"role": "Reviewer", "task": "Synthesize", "agentId": aids[4]}}
data = c(Bo, "GET", "/api/workspace" + q)[1]["data"]; data["teams"] = [team]
st, sv = c(Bo, "PUT", "/api/workspace" + q, {"version": ver, "data": data}); ver = sv["version"]
check("Fixture: 5 saved agents, linked approved workbook, saved team", st == 200, (st, aids[:2]))
json.dump({"org": oid, "orgB": oidB, "aids": aids, "dataset": did}, open("/root/s57/ids.json", "w"))
plan = lambda tok, req, qq=q, **k: c(tok, "POST", "/api/workflows/plan" + qq, {"agentId": aids[0], "version": k.pop("version", ver), "request": req, **k})
# Stage 55
st, p = plan(Bo, 'Route tickets containing "urgent"')
br = p.get("flow", {}).get("nodes", [{}])[0]
check("Preview: Priority/Standard branches + independent approval", st == 200 and br.get("type") == "branch" and br.get("value") == "urgent" and p["flow"]["nodes"][1]["type"] == "review", p.get("steps"))
check("Preview stored no workflow, run or approval", not any(a.get("flows") for a in c(Bo, "GET", "/api/workspace" + q)[1]["data"]["agents"])
      and db.approval_requests.count_documents({"tenant_id": "org-" + oid}) == 0)
st, h = plan(Bo, "Prepare a review handoff")
check("Handoff plan formats a case, no delivery node", st == 200 and [n["type"] for n in h["flow"]["nodes"]] == ["text", "review"] and "No external delivery" in h["steps"][-1], h.get("steps"))
for name, tok, qq, want in (("Viewer", V, q, 403), ("Outsider (other org)", V, qB, 403)):
    st, x = plan(tok, "Prepare a review handoff", qq); check(f"{name} cannot plan", st == want, (st, x.get("error")))
st, x = c(Bo, "POST", "/api/workflows/plan" + qB, {"agentId": "x", "version": 1, "request": "Prepare a review handoff"})
check("Missing independent approver / agent refused (solo org)", st in (403, 409), (st, x.get("error")))
st, x = plan(Bo, "Prepare a review handoff", version="stale-" + str(ver)); check("Stale workspace refused", st == 409, (st, x.get("error")))
st, x = plan(Bo, "Email the customer and issue a refund"); check("Unsupported action refused", st == 400, (st, x.get("error")))
db.assets.update_one({"workspace_id": "org-" + oid, "asset_id": aids[0], "asset_type": "agent"}, {"$set": {"operational_status": "suspended"}})
st, x = plan(Bo, "Prepare a review handoff"); check("Suspended agent refused", st == 403, (st, x.get("error")))
db.assets.update_one({"workspace_id": "org-" + oid, "asset_id": aids[0], "asset_type": "agent"}, {"$set": {"operational_status": "active"}})
ctl = "/api/workflows/control" + q; pol = c(A, "GET", ctl)[1]["policy"]; orig = pol["mode"]
c(A, "POST", ctl, {"mode": "paused", "revision": pol["revision"], "retries": pol.get("retries", 0)})
st, x = plan(Bo, "Prepare a review handoff"); check("Paused routes refused", st == 403, (st, x.get("error")))
pol = c(A, "GET", ctl)[1]["policy"]; c(A, "POST", ctl, {"mode": orig, "revision": pol["revision"], "retries": pol.get("retries", 0)})
st, x = plan(Bo, "Prepare a review handoff"); check("Routes restored", st == 200, (st, x.get("error")))
st, inc = plan(Bo, "How many subjects had adverse events by arm?", dataset=pin)
check("Incidence plan pins exact dataset with approval first", st == 200 and inc["flow"]["nodes"][0]["type"] == "review" and inc["flow"]["nodes"][1].get("dataset") == pin, inc.get("steps"))
st, x = plan(Bo, "How many subjects had adverse events by arm?", dataset={"id": did, "version": 2}); check("Unrelated pin refused", st == 409, (st, x.get("error")))
# save urgent + incidence flows as the UI does (addFlow), then run
data = c(Bo, "GET", "/api/workspace" + q)[1]["data"]
data["agents"][0]["flows"] = [dict(p["flow"], input="URGENT customer issue"), dict(inc["flow"])]
st, sv = c(Bo, "PUT", "/api/workspace" + q, {"version": ver, "data": data}); ver = sv["version"]
route = lambda i, **k: {"agentId": aids[0], "version": ver, "index": i, **k}
st, r = c(Bo, "POST", "/api/workflows/run" + q, route(0, requestId="s57-u-%d" % time.time()))
gid = (r.get("decision") or {}).get("approval_id")
check("Run held, nothing released", st == 403 and gid and r.get("output") is None, (st, r.get("status")))
check("Requester self-approval refused", c(Bo, "POST", f"/api/governance/approvals/{gid}" + q, {"decision": "approve"})[0] == 403)
check("Independent Owner approves", c(A, "POST", f"/api/governance/approvals/{gid}" + q, {"decision": "approve"})[0] == 200)
st, rr = c(Bo, "POST", "/api/workflows/run" + q, route(0, resume={"runId": r["runId"], "attemptId": r["attemptId"]}))
check("Resume: same run ID, Priority output", st == 200 and rr.get("runId") == r["runId"] and "Priority · URGENT customer issue" in json.dumps(rr, ensure_ascii=False), (st, str(rr.get("output"))[:120]))
check("Repeat resume refused", c(Bo, "POST", "/api/workflows/run" + q, route(0, resume={"runId": r["runId"], "attemptId": r["attemptId"]}))[0] == 409)
data = c(Bo, "GET", "/api/workspace" + q)[1]["data"]; data["agents"][0]["flows"][0]["input"] = "other question"
st, sv = c(Bo, "PUT", "/api/workspace" + q, {"version": ver, "data": data}); ver = sv["version"]
st, r = c(Bo, "POST", "/api/workflows/run" + q, route(0, requestId="s57-s-%d" % time.time())); gid = (r.get("decision") or {}).get("approval_id")
check("Changed input needs fresh approval", st == 403 and gid, st)
c(O2, "POST", f"/api/governance/approvals/{gid}" + q, {"decision": "approve"})
st, rr = c(Bo, "POST", "/api/workflows/run" + q, route(0, resume={"runId": r["runId"], "attemptId": r["attemptId"]}))
check("Non-matching input gives Standard", st == 200 and "Standard · other question" in json.dumps(rr, ensure_ascii=False), str(rr.get("output"))[:120])
st, r = c(Bo, "POST", "/api/workflows/run" + q, route(1, requestId="s57-i-%d" % time.time())); gid = (r.get("decision") or {}).get("approval_id")
check("Incidence held before calculation", st == 403 and gid and r.get("output") is None, st)
c(A, "POST", f"/api/governance/approvals/{gid}" + q, {"decision": "approve"})
st, rr = c(Bo, "POST", "/api/workflows/run" + q, route(1, resume={"runId": r["runId"], "attemptId": r["attemptId"]}))
out = json.dumps(rr)
check("Incidence after approval matches fixture (11/20, 6/10, 5/10)", st == 200 and "11 of 20" in out and "6 of 10" in out and "5 of 10" in out, out[:300])
pid = c(A, "POST", "/api/governance/policies" + q, {"name": "S57 deny calc", "effect": "DENY", "conditions": {"capability": "dataset.calculate"}})[1].get("policy_id")
st, x = plan(Bo, "How many subjects had adverse events by arm?", dataset=pin); check("dataset.calculate DENY blocks plan", st == 403, (st, x.get("error")))
c(A, "PATCH", f"/api/governance/policies/{pid}" + q, {"enabled": False})
# Stage 56 (no inference)
ai = lambda tok, qq=q, **k: c(tok, "POST", "/api/workflows/plan-ai" + qq, {"agentId": aids[0], "version": ver, "request": "Flag tickets starting with billing as Billing and those containing urgent as Priority, then prepare a review handoff.", **k})
st, x = ai(Bo); check("Plan with AI without confirmation refused (dismiss path)", st == 400, (st, x.get("error")))
st, x = ai(V, confirmAI=True); check("Viewer cannot plan with AI", st == 403, (st, x.get("error")))
st, x = ai(Bo, dataset={"id": did, "version": 9}, confirmAI=True); check("Unavailable pin denied before inference", st == 409, (st, x.get("error")))
st, x = ai(Bo, qB, confirmAI=True); check("Solo org (no other Owner) denied before inference", st in (403, 409), (st, x.get("error")))
check("Zero AI usage so far", db.usage_events.count_documents({}) == ue)
# withdrawn pin
c(Bo, "POST", "/api/datasets" + q, {"action": "deprecate", "id": did, "revision": dlist(Bo)[did]["revision"], "version": 1})
st, x = plan(Bo, "How many subjects had adverse events by arm?", dataset=pin); check("Withdrawn pin refused", st in (403, 409), (st, x.get("error")))
# Stage 57 run guards (no inference)
tr = lambda tok, qq=q, **k: c(tok, "POST", "/api/teams/run" + qq, {"teamId": "team-s57", "version": ver, "objective": "Synthetic", **k})
st, x = tr(V, humanReview=True); check("Viewer cannot run team for review", st == 403, (st, x.get("error")))
db.assets.update_one({"workspace_id": "org-" + oid, "asset_id": aids[2], "asset_type": "agent"}, {"$set": {"operational_status": "suspended"}})
st, x = tr(Bo, humanReview=True); check("Inactive team agent refused before inference", st in (403, 409), (st, x.get("error")))
db.assets.update_one({"workspace_id": "org-" + oid, "asset_id": aids[2], "asset_type": "agent"}, {"$set": {"operational_status": "active"}})
db.memberships.update_many({"org_id": oid, "user_id": {"$in": [ids["sa-verify"], ids["alice"]]}}, {"$set": {"suspended": True}})
st, x = tr(Bo, humanReview=True); check("No independent Owner available refused before inference", st == 403, (st, x.get("error")))
db.memberships.update_many({"org_id": oid, "user_id": {"$in": [ids["sa-verify"], ids["alice"]]}}, {"$unset": {"suspended": ""}})
check("Zero AI usage after run guards", db.usage_events.count_documents({}) == ue)
# Seeded Stage 57 reviews (server module, NOT a team execution)
from core.identity import Identity
import motor.motor_asyncio as M
from core import team_reviews
adb = M.AsyncIOMotorClient(env["MONGO_URL"])[env["DB_NAME"]]
def ident(u): return Identity(user_id=ids[u], session_id="seed", email=f"{u}+clerk_test@example.com", email_verified=True, platform_role="user")
async def seed():
    return [await team_reviews.submit(adb, "org-" + oid, ident(u), team, {"text": txt}, ver) for u, txt in
            (("bob", "SEEDED synthesis A: recommend email support."), ("bob", "SEEDED synthesis B: recommend live chat."), ("alice", "SEEDED synthesis C: Owner-requested."))]
seeded = asyncio.run(seed())
json.dump({"org": oid, "orgB": oidB, "aids": aids, "dataset": did, "reviews": seeded}, open("/root/s57/ids.json", "w"))
rv = lambda tok, qq=q: c(tok, "GET", "/api/teams/reviews" + qq)
items = {i["id"]: i for i in rv(Bo)[1]["items"]}; ra, rb, rc = [s["reviewId"] for s in seeded]
check("SEEDED: requester sees only own tickets, no text while pending", set(items) == {ra, rb} and all("text" not in items[k] for k in (ra, rb)), list(items.values())[:1])
check("Viewer cannot list reviews", rv(V)[0] == 403)
check("Other organization cannot see submissions", all(i["id"] not in (ra, rb, rc) for i in (rv(Bo, qB)[1].get("items") or [])))
ow = {i["id"]: i for i in rv(O2)[1]["items"]}
check("Independent Owner sees submitted text and can decide", ow[ra]["text"].startswith("SEEDED synthesis A") and ow[ra]["canDecide"], ow[ra].get("canDecide"))
dec = lambda tok, rid, d, dig=None: c(tok, "POST", "/api/teams/reviews" + q, {"id": rid, "decision": d, "digest": dig or ow[rid]["digest"]})
check("Editor requester cannot decide", dec(Bo, ra, "approved")[0] == 403)
check("Owner requester cannot decide own", dec(A, rc, "approved")[0] == 409 and not {i["id"]: i for i in rv(A)[1]["items"]}[rc]["canDecide"])
check("Changed digest refused", dec(O2, rb, "approved", "0" * 64)[0] == 409)
check("Reject A", dec(O2, ra, "rejected")[0] == 200)
check("Approve B (other Owner)", dec(A, rb, "approved")[0] == 200)
check("Repeat decision refused", dec(O2, rb, "rejected")[0] == 409)
items = {i["id"]: i for i in rv(Bo)[1]["items"]}
check("Rejected text withheld from requester", items[ra]["status"] == "rejected" and "text" not in items[ra])
check("Approved exact text released to requester", items[rb]["status"] == "approved" and items[rb].get("text") == "SEEDED synthesis B: recommend live chat.")
doc = db.team_reviews.find_one({"id": rb}, {"_id": 0})
check("Review record holds only synthesis + metadata; no run grant created", set(doc) <= {"id", "scope", "team", "requester", "author", "created", "status", "text", "digest", "workspaceVersion", "expires_at", "reviewer", "reviewerId", "decided"}
      and db.approval_requests.count_documents({"tenant_id": "org-" + oid, "payload.reviewId": rb}) == 0, sorted(doc))
check("Zero AI usage overall", db.usage_events.count_documents({}) == ue, db.usage_events.count_documents({}))
json.dump({"candidate": "4ae4582", "org": oid, "orgB": oidB, "results": R}, open("/app/staging/evidence/s57_hosted_api.json", "w"), indent=1)
print("ORG", oid, "TOTAL", sum(r["result"] == "PASS" for r in R), "/", len(R))
