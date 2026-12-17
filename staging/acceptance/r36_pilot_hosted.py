"""Stage 36 pilot journey on the hosted preview: real Clerk sessions, fictional data, no model calls."""
import base64, json, sys, time, urllib.request, urllib.error
sys.path.insert(0, "/app/backend/tests")
import e2e_live as E

R = []
def check(name, ok, detail=""):
    R.append({"utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "check": name, "result": "PASS" if ok else "FAIL", "detail": str(detail)[:300]})
    print(("PASS " if ok else "FAIL ") + name, str(detail)[:200])

ids = {k: E.user(f"{k}+clerk_test@example.com")["id"] for k in ("alice", "bob", "carol")}
tok = {k: E.login(v)[1] for k, v in ids.items()}
a, b, v = tok["alice"], tok["bob"], tok["carol"]
c = E.call
def org(name):
    o = c(a, "POST", "/api/organizations", {"action": "create", "name": name})[1]
    return o.get("id") or o.get("org_id")
oid = org("Pilot Returns %d" % int(time.time())); other = org("Pilot Separate %d" % int(time.time()))
q, q2 = "?org=" + oid, "?org=" + other
for who, role, t in (("bob", "Editor", b), ("carol", "Viewer", v)):
    inv = c(a, "POST", "/api/organizations" + q, {"action": "invite", "email": f"{who}+clerk_test@example.com", "role": role})[1]
    st, _ = c(t, "POST", "/api/organizations" + q, {"action": "join", "code": inv["code"]})
    check(f"{role} joins by invitation", st == 200, st)
st, sub = c(a, "GET", "/api/subscription" + q)
check("Owner alone reads plan limits", st == 200 and sub["caps"]["limit"] == 500 and c(b, "GET", "/api/subscription" + q)[0] == 403 and c(v, "GET", "/api/subscription" + q)[0] == 403, sub.get("caps"))
csv = open("/app/staging/pilot/returns.csv", "rb").read()
st, doc = c(b, "POST", "/api/knowledge" + q, {"action": "create", "name": "returns.csv", "file": base64.b64encode(csv).decode()})
ref = {"id": doc.get("id"), "version": 1}
check("Editor imports returns.csv", st == 200 and doc.get("id"), st)
check("Editor submits", c(b, "POST", "/api/knowledge" + q, {**ref, "action": "submit", "revision": 1})[0] == 200)
check("Editor cannot approve own document (403)", c(b, "POST", "/api/knowledge" + q, {**ref, "action": "approve", "revision": 2})[0] == 403)
check("Owner approves version one", c(a, "POST", "/api/knowledge" + q, {**ref, "action": "approve", "revision": 2})[0] == 200)
check("Separate organisation cannot read it (404)", c(a, "POST", "/api/knowledge" + q2, {**ref, "action": "read"})[0] == 404)
flow = {"input": "case-36-private", "nodes": [{"type": "review", "value": ""}, {"type": "text", "value": "Ready for review"}]}
agent = {"nameInput": "Returns", "goal": "Apply return policy", "steps": ["Review"], "knowledgeRefs": [ref], "flows": [flow]}
ws = c(a, "GET", "/api/workspace" + q)[1]
st, d1 = c(a, "PUT", "/api/workspace" + q, {"version": ws["version"], "data": {"agents": [agent]}})
agent["agentId"] = d1["ids"][0]; agent["published"] = {k: x for k, x in agent.items() if k not in ("agentId", "flows")}
st, saved = c(a, "PUT", "/api/workspace" + q, {"version": d1["version"], "data": {"agents": [agent]}})
check("Owner links approved document and publishes Returns", st == 200 and not saved.get("notices"), saved.get("notices"))
chat = {"agentId": agent["agentId"], "kind": "Chat", "mode": "published", "input": "What is the refund window?"}
check("Viewer cannot run (403)", c(v, "POST", "/api/run" + q, chat)[0] == 403)
R.append({"check": "AI answer with citation (expect 30 days)", "result": "BLOCKED", "detail": "AI usage not authorised for this run; no model call made"})
route = {"agentId": agent["agentId"], "version": saved["version"], "index": 0}
st, held = c(b, "POST", "/api/workflows/run" + q, {**route, "requestId": "pilot-hold"})
gid = (held.get("decision") or {}).get("approval_id")
check("Editor refund review is held (403)", st == 403 and gid, st)
check("Self-approval denied (403)", c(b, "POST", f"/api/governance/approvals/{gid}" + q, {"decision": "approve"})[0] == 403)
check("Viewer cannot approve (403)", c(v, "POST", f"/api/governance/approvals/{gid}" + q, {"decision": "approve"})[0] == 403)
check("Owner approves once", c(a, "POST", f"/api/governance/approvals/{gid}" + q, {"decision": "approve"})[0] == 200)
st, out = c(b, "POST", "/api/workflows/run" + q, {**route, "requestId": "pilot-use"})
check("Approved route runs: Ready for review", st == 200 and out.get("output") == "Ready for review", out.get("output"))
check("Replay rejected (409)", c(b, "POST", "/api/workflows/run" + q, {**route, "requestId": "pilot-use"})[0] == 409)
rec = next(x for x in c(a, "GET", "/api/governance/approvals" + q)[1]["approvals"] if x["approval_id"] == gid)
check("Audit identifies requester, approver and executor", rec.get("decided_by") == "alice+clerk_test@example.com" and rec.get("used_by") == "bob+clerk_test@example.com", {k: rec.get(k) for k in ("requested_by", "decided_by", "used_by")})
ws = c(v, "GET", "/api/workspace" + q)[1]
check("Viewer cannot edit (403)", c(v, "PUT", "/api/workspace" + q, {"version": ws.get("version"), "data": ws.get("data")})[0] == 403)
check("Viewer cannot open Operations (403)", c(v, "GET", "/api/governance/operations" + q)[0] == 403)
st, rep = c(a, "GET", "/api/governance/operations" + q + "&export=true")
check("Operations export omits private input", st == 200 and "case-36-private" not in json.dumps(rep), st)
for t, n in ((b, "Editor"), (v, "Viewer")):
    check(f"{n} cannot read the separate organisation", c(t, "GET", "/api/workspace" + q2)[0] in (403, 404))
# membership removal stops access immediately
st, _ = c(a, "POST", "/api/organizations" + q, {"action": "remove", "uid": ids["carol"]})
check("Removing Viewer stops access immediately", st == 200 and c(v, "GET", "/api/workspace" + q)[0] in (403, 404), st)
# response headers
req = urllib.request.Request(E.BASE + "/api/healthz", headers={"User-Agent": "argov-acceptance"})
h = dict(urllib.request.urlopen(req).headers)
try:
    studio = dict(urllib.request.urlopen(urllib.request.Request(E.BASE + "/api/studio", headers={"User-Agent": "argov-acceptance"})).headers)
except urllib.error.HTTPError as err:
    studio = dict(err.headers)
R.append({"check": "Response headers recorded", "result": "INFO", "detail": json.dumps({k: v for k, v in {**h, **{"studio:" + k: x for k, x in studio.items()}}.items() if k.lower().replace("studio:", "") in ("content-security-policy", "x-frame-options", "strict-transport-security", "x-content-type-options", "referrer-policy", "cache-control")})})
st, _ = c(a, "GET", "/api/readyz")
check("Readiness endpoint healthy", st == 200, st)
json.dump({"candidate": "832117f", "baseline": "5f50311", "env": "Emergent preview", "orgs": [oid, other], "results": R}, open("/app/staging/evidence/r36_pilot_hosted.json", "w"), indent=1)
print("TOTAL PASS", sum(r["result"] == "PASS" for r in R), "of", sum(r["result"] in ("PASS", "FAIL") for r in R))
