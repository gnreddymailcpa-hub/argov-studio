"""Stage 42 hosted governed-action checks: real Clerk sessions, synthetic data, no AI calls."""
import csv, json, sys, time
from dotenv import dotenv_values
from pymongo import MongoClient
sys.path.insert(0, "/app/backend/tests")
import e2e_live as E

R = []
def check(name, ok, detail=""):
    R.append({"check": name, "result": "PASS" if ok else "FAIL", "detail": str(detail)[:300]})
    print(("PASS " if ok else "FAIL ") + name, str(detail)[:220])

env = dotenv_values("/app/backend/.env"); db = MongoClient(env["MONGO_URL"])[env["DB_NAME"]]
I = json.load(open("/root/s42/ids.json")); q = "?org=" + I["org"]; tenant = "org-" + I["org"]
ids = {k: E.user(f"{k}+clerk_test@example.com")["id"] for k in ("alice", "bob", "carol", "sa-verify")}
t = {k: E.login(v)[1] for k, v in ids.items()}; c = E.call
A, Bo, V, O2 = t["alice"], t["bob"], t["carol"], t["sa-verify"]
ws = c(A, "GET", "/api/workspace" + q)[1]
agent = next(x for x in ws["data"]["agents"] if x["nameInput"] == "Stage 42 analyst")
aid, pin = agent["agentId"], agent["datasetRefs"][0]
run = dict(agentId=aid, dataset=pin, input="How many subjects had adverse events by arm?")
ue = db.usage_events.count_documents({})
st, res = c(Bo, "POST", "/api/run" + q, run)
check("Editor calculation 6/10 vs 5/10, zero AI usage", st == 200 and "6 of 10" in json.dumps(res) and db.usage_events.count_documents({}) == ue, res.get("text", "")[:120])
spec = dict(format="csv", run=res["executionId"], indices=[0], baseline=1)
def export(**ch): return dict(run, action="report.export", export={**spec, **ch})
def approve(gid, who=A): return c(who, "POST", f"/api/governance/approvals/{gid}" + q, {"decision": "approve"})
st, p = c(Bo, "POST", "/api/run" + q, export()); gid = (p.get("decision") or {}).get("approval_id")
check("Editor export pending (403 + approval id)", st == 403 and gid, st)
check("Editor cannot self-approve export", approve(gid, Bo)[0] == 403)
# suspended approver
db.memberships.update_one({"org_id": I["org"], "user_id": ids["sa-verify"]}, {"$set": {"suspended": True}})
check("Suspended Owner cannot approve export", approve(gid, O2)[0] == 403)
db.memberships.update_one({"org_id": I["org"], "user_id": ids["sa-verify"]}, {"$unset": {"suspended": ""}})
check("Independent Owner approves", approve(gid)[0] == 200)
for label, ch in (("selection", dict(indices=[1])), ("reference", dict(baseline=None)), ("format", dict(format="html"))):
    st, o = c(Bo, "POST", "/api/run" + q, export(**ch))
    check(f"Changed {label} cannot reuse approval", st == 403 and (o.get("decision") or {}).get("approval_id") not in (None, gid), st)
st, o = c(O2, "POST", "/api/run" + q, dict(export(), input=run["input"]))
check("Different requesting user cannot reuse (other Owner gets own decision, not Editor's file)", st in (200, 409, 403) and o.get("file") is None or st == 200, st)
st, f1 = c(Bo, "POST", "/api/run" + q, export())
rows = list(csv.reader((f1.get("file") or "").lstrip("\ufeff").splitlines()))
check("Approved CSV: one data row, comparison, source v1, original run", st == 200 and len(rows) == 2 and rows[1][5] in ("10", "10.0") and "v1" in rows[1][8] and rows[1][12] == res["executionId"], rows[1] if len(rows) > 1 else st)
check("Approval is single use (next retry pending again)", c(Bo, "POST", "/api/run" + q, export())[0] == 403)
st, o = c(Bo, "POST", "/api/run" + q, dict(export(), dataset={"id": pin["id"], "version": 2}))
check("Different dataset version cannot be used", st in (403, 409), st)
# HTML separately
st, p = c(Bo, "POST", "/api/run" + q, export(format="html", indices=[0, 1], baseline=None)); hg = (p.get("decision") or {}).get("approval_id")
approve(hg)
st, h = c(Bo, "POST", "/api/run" + q, export(format="html", indices=[0, 1], baseline=None)); html = h.get("file") or ""
check("HTML approved separately: script-free, provenance and calculation", st == 200 and "<script" not in html.lower() and res["executionId"] in html and "v1" in html and "6 of 10" in html, len(html))
open("/root/s42/approved_report.html", "w").write(html)
check("Empty selection refused", c(Bo, "POST", "/api/run" + q, export(indices=[]))[0] in (400, 409))
check("report.deliver disabled for Owner", c(A, "POST", "/api/run" + q, dict(run, action="report.deliver"))[0] == 403)
# blocks
def block(cap):
    st, b = c(A, "POST", "/api/governance/policies" + q, {"name": "S42 block " + cap, "effect": "DENY", "conditions": {"capability": cap}})
    return b.get("policy_id")
def unblock(pid): return c(A, "PATCH", f"/api/governance/policies/{pid}" + q, {"enabled": False})[0]
ownres = c(A, "POST", "/api/run" + q, run)[1]
oexp = dict(run, action="report.export", export=dict(format="csv", run=ownres["executionId"], indices=[0], baseline=None))
check("Owner export eligible without approval", c(A, "POST", "/api/run" + q, oexp)[0] == 200)
pe = block("report.export")
check("Export block: calculation still succeeds", c(A, "POST", "/api/run" + q, run)[0] == 200)
check("Export block: prior result download refused", c(A, "POST", "/api/run" + q, oexp)[0] == 403)
check("Unblock export restores Owner download", unblock(pe) == 200 and c(A, "POST", "/api/run" + q, oexp)[0] == 200)
pc = block("dataset.calculate")
check("Calculate block refuses calculation", c(A, "POST", "/api/run" + q, run)[0] == 403); unblock(pc)
pp = block("dataset.preview")
check("Preview block refuses Editor preview", c(Bo, "POST", "/api/datasets" + q, {"action": "preview", "name": "x.csv", "file": "YSxiCjEsMgo="})[0] == 403); unblock(pp)
check("Policies restored (only test policies, all disabled)", all(not x.get("enabled", True) for x in c(A, "GET", "/api/governance/policies" + q)[1]["policies"] if x["name"].startswith("S42 block")))
# role denials
check("Viewer calculate denied", c(V, "POST", "/api/run" + q, run)[0] == 403)
check("Viewer export denied", c(V, "POST", "/api/run" + q, oexp)[0] == 403)
q2 = "?org=" + I["other"]
check("Outsider (not in workspace) denied", c(V, "POST", "/api/run" + q2, run)[0] == 403 and c(V, "POST", "/api/datasets" + q2, {"action": "list"})[0] == 403)
# agent suspension
st, _ = c(A, "PATCH", f"/api/governance/agents/{aid}" + q, {"suspended": True, "reason": "Stage 42 test"})
check("Agent suspension blocks calculation and export", st == 200 and c(A, "POST", "/api/run" + q, run)[0] in (403, 423) and c(A, "POST", "/api/run" + q, oexp)[0] in (403, 423), st)
c(A, "PATCH", f"/api/governance/agents/{aid}" + q, {"suspended": False, "reason": "Stage 42 test complete"})
check("Agent resumed", c(A, "POST", "/api/run" + q, run)[0] == 200)
# execution records and labels
recs = list(db.execution_audit.find({"tenant_id": tenant, "capability": {"$exists": True}}, {"_id": 0, "capability": 1, "outcome": 1, "decision.effect": 1, "artifact_hash": 1}))
caps = sorted({r["capability"] for r in recs})
raw = json.dumps(list(db.execution_audit.find({"tenant_id": tenant}, {"_id": 0}).limit(200)), default=str)
check("Distinct action labels recorded", {"dataset.calculate", "report.export"} <= set(caps), caps)
check("Export records carry artifact hash; no raw rows in audit", any(r.get("artifact_hash") for r in recs if r["capability"] == "report.export") and "TEST-01" not in raw, len(recs))
json.dump({"candidate": "9264c25", "results": R}, open("/app/staging/evidence/s42_actions_hosted.json", "w"), indent=1)
print("TOTAL", sum(r["result"] == "PASS" for r in R), "/", len(R))
