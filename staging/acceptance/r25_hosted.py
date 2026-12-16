"""Hosted acceptance for candidate 15fe960: real Clerk sessions against the preview URL (no model calls)."""
import json, sys, time
sys.path.insert(0, "/app/backend/tests")
import e2e_live as E

R = []
def check(name, ok, detail=""):
    R.append({"check": name, "result": "PASS" if ok else "FAIL", "detail": str(detail)[:300]})
    print(("PASS " if ok else "FAIL ") + name, str(detail)[:160])

A = E.user("alice+clerk_test@example.com")["id"]; B = E.user("bob+clerk_test@example.com")["id"]
_, ta = E.login(A); _, tb = E.login(B)
c = E.call
st, o = c(ta, "POST", "/api/organizations", {"action": "create", "name": "Acceptance 15fe960 %d" % int(time.time())})
oid = o.get("org", o).get("org_id") or o.get("org_id") or o.get("id"); q = "?org=" + oid
check("Owner creates organization", st == 200, oid)
st, inv = c(ta, "POST", "/api/organizations" + q, {"action": "invite", "email": "bob+clerk_test@example.com", "role": "Editor"})
st, _ = c(tb, "POST", "/api/organizations" + q, {"action": "join", "code": inv["code"]})
check("Editor joins with invite code", st == 200)
st, ws = c(ta, "GET", "/api/workspace" + q)
flow = {"input": "urgent", "nodes": [{"type": "text", "value": "Route {{input}}"}]}
agent = {"nameInput": "Acceptance agent", "goal": "Answer policy questions.", "steps": ["Answer"], "flows": [flow]}
st, sv = c(ta, "PUT", "/api/workspace" + q, {"version": ws["version"], "data": {"agents": [agent]}})
aid = sv["ids"][0]
check("Owner saves agent", st == 200, aid)
def pub(tok):
    w = c(tok, "GET", "/api/workspace" + q)[1]
    a = w["data"]["agents"][0]
    snap = {k: v for k, v in a.items() if k not in ("agentId", "published", "flows", "draftChat", "liveChat", "recall", "chatRevision")}
    return w, {**a, "published": snap}
w, a = pub(ta)
st, o = c(ta, "PUT", "/api/workspace" + q, {"version": w["version"], "data": {**w["data"], "agents": [a]}})
check("Owner publishes v1", st == 200 and not o.get("notices"), o.get("notices"))
st, _ = c(tb, "PATCH", f"/api/governance/agents/{aid}" + q, {"suspended": True, "reason": "x"})
check("Editor cannot suspend (403)", st == 403, st)
st, pol = c(ta, "POST", "/api/governance/policies" + q, {"name": "Publishing needs approval", "effect": "REQUIRE_APPROVAL", "conditions": {"kind": "Publish"}})
check("Owner adds publish approval policy", st == 200, st)
# Editor chats privately, then requests republish
st, cv = c(tb, "PUT", "/api/conversations" + q, {"agents": [{"agentId": aid, "recall": True, "draftChat": [{"role": "user", "content": "Bob private note"}]}], "chatVersions": {}})
check("Editor private chat saved", st == 200, st)
w, a = pub(tb)
a = {**a, "goal": "Answer policy questions v2.", "published": {**a["published"], "goal": "Answer policy questions v2."}}
st, o = c(tb, "PUT", "/api/workspace" + q, {"version": w["version"], "data": {**w["data"], "agents": [{**a, "goal": "Answer policy questions v2."}]}, "chatVersions": cv.get("chatVersions", {})})
notice = (o.get("notices") or [{}])[0]
gid = (notice.get("decision") or {}).get("approval_id")
check("Republish requires approval", st == 200 and gid, notice.get("error"))
st, w2 = c(tb, "GET", "/api/workspace" + q)
check("After reload: Editor sees pending, not Published", w2.get("publishStatus", {}).get(aid) == "pending", w2.get("publishStatus"))
check("After reload: published v1 still live", (w2["data"]["agents"][0].get("published") or {}).get("goal") == "Answer policy questions.", (w2["data"]["agents"][0].get("published") or {}).get("goal"))
check("Owner cannot see Editor private chat", "Bob private note" not in json.dumps(c(ta, "GET", "/api/workspace" + q)[1]))
st, _ = c(ta, "POST", f"/api/governance/approvals/{gid}" + q, {"decision": "reject", "reason": "Not yet"})
st2, w3 = c(tb, "GET", "/api/workspace" + q)
check("After reject + reload: not shown as Published v2", w3.get("publishStatus", {}).get(aid) in ("rejected", "denied") and (w3["data"]["agents"][0].get("published") or {}).get("goal") == "Answer policy questions.", w3.get("publishStatus"))
# concurrent chat saving + activity persistence
ws = c(ta, "GET", "/api/workspace" + q)[1]
st, _ = c(ta, "PUT", "/api/workspace" + q, {"version": ws["version"], "data": {**ws["data"], "agents": [{**ws["data"]["agents"][0], "steps": ["Answer", "Cite policy"]}]}})
check("Owner saves shared edit", st == 200, st)
cur = c(tb, "GET", "/api/workspace" + q)[1]
st, cv2 = c(tb, "PUT", "/api/conversations" + q, {"agents": [{"agentId": aid, "recall": True, "draftChat": [{"role": "user", "content": "Bob after Alice saved"}]}],
                                                  "chatVersions": {aid: cur["data"]["agents"][0].get("chatRevision")} if cur["data"]["agents"][0].get("chatRevision") else {}, "activity": {"events": [{"t": "acceptance event", "at": int(time.time() * 1000)}], "logs": []}})
check("Editor chat saves after colleague's save (no 409)", st == 200, st)
w4 = c(tb, "GET", "/api/workspace" + q)[1]
check("Editor chat persists after reload", w4["data"]["agents"][0].get("draftChat", [{}])[0].get("content") == "Bob after Alice saved")
check("Editor activity persists after reload", any(e.get("t") == "acceptance event" for e in w4["data"].get("events", [])), len(w4["data"].get("events", [])))
check("Activity private to member", "acceptance event" not in json.dumps(c(ta, "GET", "/api/workspace" + q)[1]))
# timed schedule (no model calls)
ws = c(ta, "GET", "/api/workspace" + q)[1]
payload = {"agentId": aid, "version": ws["version"], "index": 0, "minutes": 1}
st, _ = c(tb, "POST", "/api/schedules" + q, payload)
check("Editor cannot create server schedule (403)", st == 403, st)
st, job = c(ta, "POST", "/api/schedules" + q, payload)
check("Owner creates 1-minute schedule", st == 200, job)
t0 = time.time(); ran = None
while time.time() - t0 < 170:
    time.sleep(10)
    st, jobs = c(ta, "GET", "/api/schedules" + q)
    lst = jobs.get("jobs", jobs if isinstance(jobs, list) else [])
    j = next((x for x in lst if x.get("aid") == aid), None)
    if j and j.get("finished") and j.get("runId"):
        ran = j; break
check("Schedule executed after due time", bool(ran), {k: ran.get(k) for k in ("started", "finished", "runId", "trace", "status", "due")} if ran else jobs)
if ran:
    st, _ = c(ta, "POST", "/api/schedules" + q, {"action": "stop", "id": ran.get("id")}) if True else (0, 0)
    check("Owner stops schedule", st in (200, 204), st)
# Viewer
st, _ = c(ta, "POST", "/api/organizations" + q, {"action": "role", "uid": B, "role": "Viewer"})
ws = c(tb, "GET", "/api/workspace" + q)[1]
st1, _ = c(tb, "PUT", "/api/workspace" + q, {"version": ws.get("version"), "data": ws.get("data", {})})
st2, _ = c(tb, "POST", "/api/run" + q, {"agentId": aid, "agent": "x", "kind": "Chat", "input": "hi"})
st3, inv3 = c(tb, "GET", "/api/governance/agents" + q)
check("Viewer cannot save (403)", st1 == 403, st1)
check("Viewer cannot run (403)", st2 == 403, st2)
check("Viewer can read governance inventory", st3 == 200, st3)
json.dump({"candidate": "15fe960", "org": oid, "results": R}, open("/app/staging/evidence/r25_hosted_api.json", "w"), indent=1)
print("TOTAL", sum(r["result"] == "PASS" for r in R), "/", len(R))
