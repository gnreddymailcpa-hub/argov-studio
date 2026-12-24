"""Stage 59 hosted checks: only refusals that fail before inference, plus a SEEDED review linked to a workflow run. No model call."""
import asyncio, base64, json, os, sys, time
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
oid, q = org(A, "Stage 59", (("bob", "Editor"), ("carol", "Viewer"), ("sa-verify", "Owner")))
wb = base64.b64encode(open("/root/s47/wb.xlsx", "rb").read()).decode()
dl = lambda tok: {i["id"]: i for i in c(tok, "POST", "/api/datasets" + q, {"action": "list"})[1]["items"]}
did = c(Bo, "POST", "/api/datasets" + q, {"action": "create", "name": "Synthetic trial.xlsx", "file": wb, "sheets": ["ADSL", "ADAE"]})[1]["id"]
c(Bo, "POST", "/api/datasets" + q, {"action": "submit", "id": did, "revision": dl(Bo)[did]["revision"], "version": 1})
c(O2, "POST", "/api/datasets" + q, {"action": "approve", "id": did, "revision": dl(O2)[did]["revision"], "version": 1})
ws = c(Bo, "GET", "/api/workspace" + q)[1]
ag = [{"nameInput": n, "goal": "Synthetic " + n, "steps": ["Review"]} for n in ("Ticket router", "Manager", "Researcher", "Synthesis reviewer")]
ag[0]["datasetRefs"] = [{"id": did, "version": 1}]
sv = c(Bo, "PUT", "/api/workspace" + q, {"version": ws["version"], "data": {"agents": ag}})[1]; aids, ver = sv["ids"], sv["version"]
plan = lambda req, **k: c(Bo, "POST", "/api/workflows/plan" + q, {"agentId": aids[0], "version": ver, "request": req, **k})[1]["flow"]
urgent, inc = plan('Route tickets containing "urgent"'), plan("How many subjects had adverse events by arm?", dataset={"id": did, "version": 1})
data = c(Bo, "GET", "/api/workspace" + q)[1]["data"]
data["agents"][0]["flows"] = [dict(urgent, name="Priority routing", input="URGENT synthetic ticket"), dict(inc, name="Events by arm"), dict(urgent, name="Unapproved routing", input="URGENT pending")]
data["teams"] = [{"id": "t59", "name": "Support review", "objective": "Assess", "context": "", "parallel": False, "runs": [],
                  "manager": {"role": "Manager", "task": "Delegate", "agentId": aids[1]}, "members": [{"role": "Researcher", "task": "Research", "agentId": aids[2]}],
                  "reviewer": {"role": "Reviewer", "task": "Synthesize", "agentId": aids[3]}}]
sv = c(Bo, "PUT", "/api/workspace" + q, {"version": ver, "data": data})[1]; ver = sv["version"]
run = lambda tok, i, **k: c(tok, "POST", "/api/workflows/run" + q, {"agentId": aids[0], "version": ver, "index": i, **k})
held = {}
for i, approver in ((0, A), (1, A), (2, None)):
    st, r = run(Bo, i, requestId="s59-%d-%d" % (i, time.time()))
    held[i] = {"runId": r["runId"], "attemptId": r["attemptId"]}
    if approver: c(approver, "POST", f"/api/governance/approvals/{r['decision']['approval_id']}" + q, {"decision": "approve"})
check("Fixture: approved route, approved incidence, unapproved route, saved team", len(held) == 3, held)
team = lambda tok, i, **k: run(tok, i, resume=held[i], reviewTeam="t59", **k)
st, x = team(Bo, 0); check("Team handoff without confirmAI refused", st == 400, (st, x.get("error")))
st, x = run(Bo, 0, resume=held[0], reviewTeam="t59", confirmAI=True, extra=1); check("Extra fields refused", st == 400, st)
st, x = team(V, 0, confirmAI=True); check("Viewer refused before inference", st == 403, (st, x.get("error")))
st, x = team(A, 0, confirmAI=True); check("Non-requester Owner refused before inference", st == 409, (st, x.get("error")))
st, x = run(Bo, 0, resume=held[0], reviewTeam="missing", confirmAI=True); check("Unknown team refused", st == 400, (st, x.get("error")))
st, x = c(Bo, "POST", "/api/workflows/run" + q, {"agentId": aids[0], "version": "stale", "index": 0, "resume": held[0], "reviewTeam": "t59", "confirmAI": True})
check("Stale workspace refused", st == 409, (st, x.get("error")))
st, x = team(Bo, 2, confirmAI=True); check("Unapproved run refused before inference", st in (403, 409), (st, x.get("error")))
st, x = team(Bo, 1, confirmAI=True); check("Dataset calculation handoff refused (stays local)", st == 400 and "stay local" in x.get("error", ""), (st, x.get("error")))
st, x = run(Bo, 1, resume=held[1]); out = json.dumps(x, ensure_ascii=False)
check("Original incidence approval still usable locally: 11 of 20", st == 200 and "11 of 20" in out, out[:160])
st, x = run(Bo, 0, resume=held[0]); check("Normal resume of approved route completes", st == 200 and "Priority · URGENT synthetic ticket" in json.dumps(x, ensure_ascii=False), st)
st, x = team(Bo, 0, confirmAI=True); check("Replay: completed route cannot be handed to a team", st == 409, (st, x.get("error")))
check("Replay: second normal resume refused", run(Bo, 0, resume=held[0])[0] == 409)
check("Zero AI usage after refusals", db.usage_events.count_documents({}) == ue, db.usage_events.count_documents({}))
from core.identity import Identity
from core import team_reviews
import motor.motor_asyncio as M
async def seed():
    adb = M.AsyncIOMotorClient(env["MONGO_URL"])[env["DB_NAME"]]
    me = Identity(user_id=ids["bob"], session_id="seed", email="bob+clerk_test@example.com", email_verified=True, platform_role="user")
    return [await team_reviews.submit(adb, "org-" + oid, me, data["teams"][0], {"text": tx}, ver, held[0]["runId"]) for tx in
            ("SEEDED S59 answer A: escalate within one hour.", "SEEDED S59 answer B: reject path.")]
s = asyncio.run(seed()); ra, rb = s[0]["reviewId"], s[1]["reviewId"]
doc = db.team_reviews.find_one({"id": ra}, {"_id": 0})
check("SEEDED review linked to the workflow run", doc.get("workflowRunId") == held[0]["runId"], doc.get("workflowRunId"))
items = {i["id"]: i for i in c(Bo, "GET", "/api/teams/reviews" + q)[1]["items"]}
check("Requester sees ticket only", "text" not in items[ra] and items[ra]["status"] == "pending")
st, x = c(O2, "POST", "/api/teams/reviews" + q, {"id": rb, "decision": "rejected", "digest": {i["id"]: i for i in c(O2, "GET", "/api/teams/reviews" + q)[1]["items"]}[rb]["digest"]})
check("Independent Owner rejects B; text withheld", st == 200 and "text" not in {i["id"]: i for i in c(Bo, "GET", "/api/teams/reviews" + q)[1]["items"]}[rb])
check("Viewer cannot list reviews", c(V, "GET", "/api/teams/reviews" + q)[0] == 403)
json.dump({"org": oid, "aids": aids, "held": held, "reviewA": ra, "reviewB": rb}, open("/root/s59/ids.json", "w"))
json.dump({"commit": "e4e066e+Stage59.patch", "org": oid, "results": R}, open("/app/staging/evidence/s59_hosted_api.json", "w"), indent=1)
print("ORG", oid, "TOTAL", sum(r["result"] == "PASS" for r in R), "/", len(R))
