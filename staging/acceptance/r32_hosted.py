"""Hosted acceptance for Stages 28-32 (candidate 7448d77): real Clerk sessions on the preview, no model calls."""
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
st, o = c(ta, "POST", "/api/organizations", {"action": "create", "name": "Stage 32 %d" % int(time.time())})
oid = o.get("id") or o.get("org_id") or o.get("org", {}).get("org_id"); q = "?org=" + oid
_, inv = c(ta, "POST", "/api/organizations" + q, {"action": "invite", "email": "bob+clerk_test@example.com", "role": "Editor"})
c(tb, "POST", "/api/organizations" + q, {"action": "join", "code": inv["code"]})
review = {"type": "branch", "op": "starts", "value": "priority", "yes": [{"type": "review", "value": ""}, {"type": "text", "value": "Review {{input}}"}], "no": [{"type": "text", "value": "Normal"}]}
ws = c(ta, "GET", "/api/workspace" + q)[1]
st, sv = c(ta, "PUT", "/api/workspace" + q, {"version": ws["version"], "data": {"agents": [{"nameInput": "Router", "goal": "Route", "steps": ["Route"], "flows": [{"nodes": [review], "input": "Priority request"}]}]}})
aid, ver = sv["ids"][0], sv["version"]
check("Owner creates org, invites Editor, saves agent", st == 200, oid)
# independent approval and attribution
path = "/api/workflows/run" + q
st, pend = c(tb, "POST", path, {"agentId": aid, "version": ver, "index": 0, "requestId": "s32-1"})
gid = (pend.get("decision") or {}).get("approval_id")
reasons = json.dumps(pend.get("decision", {}).get("reasons", []))
check("Editor route withheld for independent review", st == 403 and gid, reasons)
check("Reason explains a saved server route (no 'Draft test run')", "Draft test run" not in reasons, reasons)
check("Requester cannot self-approve", c(tb, "POST", f"/api/governance/approvals/{gid}" + q, {"decision": "approve"})[0] == 403)
check("Independent Owner approves", c(ta, "POST", f"/api/governance/approvals/{gid}" + q, {"decision": "approve"})[0] == 200)
st, res = c(tb, "POST", path, {"agentId": aid, "version": ver, "index": 0, "requestId": "s32-2"})
check("Approved route runs once", st == 200 and res.get("output") == "Review Priority request", res.get("output"))
apv = next((a for a in c(ta, "GET", "/api/governance/approvals" + q)[1].get("approvals", []) if a.get("approval_id") == gid), {})
check("Attribution: approved by Owner, used by Editor", apv.get("used_by") == "bob+clerk_test@example.com" and "alice" in json.dumps(apv.get("decided_by") or apv.get("approver") or apv), {k: apv.get(k) for k in ("status", "used_by", "decided_by", "approver")})
# paused route
ctl = "/api/workflows/control" + q
pol = c(ta, "GET", ctl)[1]["policy"]
c(ta, "POST", ctl, {"mode": "paused", "revision": pol["revision"], "retries": 0})
check("Paused routing policy blocks runs", c(tb, "POST", path, {"agentId": aid, "version": ver, "index": 0, "requestId": "s32-3"})[0] == 403)
pol = c(ta, "GET", ctl)[1]["policy"]
c(ta, "POST", ctl, {"mode": "scheduled", "revision": pol["revision"], "retries": 1})
# saved skill and document
st, sk = c(tb, "POST", "/api/library" + q, {"action": "create", "kind": "skill", "content": {"name": "Escalation note", "body": "Escalate priority cases."}})
check("Editor saves a reusable skill", st == 200 and sk.get("id"), st)
st, dc = c(tb, "POST", "/api/knowledge" + q, {"action": "create", "name": "policy.txt", "file": "UmVmdW5kcyB3aXRoaW4gMzAgZGF5cy4="})
check("Editor saves a document", st == 200 and dc.get("id"), st)
lib = json.dumps(c(ta, "GET", "/api/library" + q)[1]); kn = json.dumps(c(ta, "POST", "/api/knowledge" + q, {"action": "list"})[1])
check("Skill and document visible in shared library", "Escalation note" in lib and "policy.txt" in kn)
# customer limits, operations, responsible AI
st, sub = c(ta, "GET", "/api/subscription" + q)
check("Owner sees plan limits and onboarding", st == 200 and sub.get("caps") and sub.get("onboarding", {}).get("Save an agent"), {k: sub.get(k) for k in ("plan", "caps", "payments")})
check("Editor cannot view subscription (403)", c(tb, "GET", "/api/subscription" + q)[0] == 403)
st, ops = c(ta, "GET", "/api/governance/operations" + q + "&days=7")
check("Owner operations dashboard", st == 200, list(ops)[:8])
st, exp = c(ta, "GET", "/api/governance/operations" + q + "&days=7&export=true")
check("Owner operations report export", st == 200, st)
check("Editor cannot open operations (403)", c(tb, "GET", "/api/governance/operations" + q)[0] == 403)
st, _ = c(ta, "POST", "/api/governance/operations/targets" + q, {"revision": 0, "success": 95, "latency": 5000})
check("Owner sets service targets", st == 200, st)
rp = "/api/governance/reviews" + q
items = c(ta, "GET", rp)[1]["items"]
model = next(i for i in items if i["subject"] == "model:default")
base = dict(subject=model["subject"], version=model["version"], accuracy=90, safety=90, relevance=90, reason="Acceptance incident")
check("Editor cannot record incidents (403)", c(tb, "POST", rp, dict(base, revision=model["revision"], action="open"))[0] == 403)
st, _ = c(ta, "POST", rp, dict(base, revision=model["revision"], action="open"))
blocked = c(tb, "POST", "/api/run" + q, {"agentId": aid, "agent": "Router", "kind": "Chat", "input": "hi", "session": "s32"})
check("Open model incident blocks AI runs", st == 200 and blocked[0] == 403, (st, blocked[0], str(blocked[1])[:120]))
st, _ = c(ta, "POST", rp, dict(base, revision=model["revision"] + 1, action="resolve"))
after = next(i for i in c(ta, "GET", rp)[1]["items"] if i["subject"] == "model:default")
check("Incident resolved (reversible)", st == 200 and after.get("incident") in (None, False, "resolved") or (after.get("incident") or {}).get("status") == "resolved", after.get("incident"))
check("Owner evidence export", c(ta, "GET", rp + "&evidence=true")[0] == 200)
# Viewer
c(ta, "POST", "/api/organizations" + q, {"action": "role", "uid": B, "role": "Viewer"})
check("Viewer reads governance inventory", c(tb, "GET", "/api/governance/agents" + q)[0] == 200)
check("Viewer cannot open operations (403)", c(tb, "GET", "/api/governance/operations" + q)[0] == 403)
check("Viewer cannot create library assets (403)", c(tb, "POST", "/api/library" + q, {"action": "create", "kind": "skill", "content": {"name": "x", "body": "y"}})[0] == 403)
check("Viewer reads reviews as non-owner only", c(tb, "GET", rp)[1].get("owner") is False)
check("Administrator tenant list requires MFA (403 without elevation)", c(ta, "GET", "/api/tenants")[0] == 403)
json.dump({"candidate": "7448d77", "org": oid, "results": R}, open("/app/staging/evidence/r32_hosted_api.json", "w"), indent=1)
print("TOTAL", sum(r["result"] == "PASS" for r in R), "/", len(R))
