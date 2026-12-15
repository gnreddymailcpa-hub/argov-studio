"""Live Stage 22A end-to-end check against the preview URL with real Clerk sessions and a real AI call.
Usage: python tests/e2e_live.py setup   -> runs the flow, saves state
       python tests/e2e_live.py verify  -> after a backend restart / redeploy, re-reads the saved agent with a new session"""
import json, os, sys, time, urllib.parse, urllib.request
from pathlib import Path

import httpx

BASE = [l.split("=", 1)[1].strip() for l in open("/app/frontend/.env") if l.startswith("REACT_APP_BACKEND_URL=")][0]
BASE = os.environ.get("E2E_BASE", BASE)
STATE = Path("/app/staging/evidence/e2e_state.json")
OUT = Path("/app/staging/evidence")


def secret(name="CLERK_SECRET_KEY"):
    if os.environ.get(name):
        return os.environ[name]
    for line in open("/app/backend/.env"):
        if line.startswith(name + "="):
            return line.split("=", 1)[1].strip().strip('"')
    raise SystemExit("CLERK_SECRET_KEY missing")


SK = secret()


def bapi(path, body=None, method="POST"):
    req = urllib.request.Request("https://api.clerk.com/v1" + path, data=json.dumps(body or {}).encode(), method=method,
                                 headers={"Authorization": "Bearer " + SK, "Content-Type": "application/json", "User-Agent": "argov-e2e"})
    return json.load(urllib.request.urlopen(req))


def user(email):
    found = json.load(urllib.request.urlopen(urllib.request.Request(f"https://api.clerk.com/v1/users?email_address={urllib.parse.quote(email)}", headers={"Authorization": "Bearer " + SK, "User-Agent": "argov-e2e"})))
    return found[0] if found else bapi("/users", {"email_address": [email], "password": "Staging-Only-Pass-2026!", "skip_password_checks": True})


def login(uid):
    s = bapi("/sessions", {"user_id": uid})
    return s["id"], bapi(f"/sessions/{s['id']}/tokens", {"expires_in_seconds": 600})["jwt"]


def call(token, method, path, body=None):
    h = {"origin": BASE, "content-type": "application/json"}
    if token:
        h["authorization"] = "Bearer " + token
    r = httpx.request(method, BASE + path, headers=h, json=body, timeout=90)
    try:
        return r.status_code, r.json()
    except Exception:
        return r.status_code, {"_text": r.text[:100]}


results = []


def check(name, ok, detail=""):
    results.append({"check": name, "pass": bool(ok), "detail": detail})
    print(("PASS " if ok else "FAIL ") + name, detail)


AGENT = {"nameInput": "Returns helper (E2E)", "goal": "Answer return-policy questions in one sentence.", "steps": ["Read the question", "Check the policy", "Answer briefly"],
         "notes": "Unused items can be returned within 30 days of purchase.", "sample": "", "tone": "Warm and concise", "review": False}


def setup():
    a, b = user("alice+clerk_test@example.com"), user("bob+clerk_test@example.com")
    check("no token -> 401", call(None, "GET", "/api/workspace")[0] == 401)
    sid, tok = login(a["id"])
    st, me = call(tok, "GET", "/api/me")
    check("signed in, verified email", st == 200 and me["verified"] and me["environment"] == "staging", me.get("email"))
    check("regular user is not super admin", me["super_admin"] is False)
    st, org = call(tok, "POST", "/api/organizations", {"action": "create", "name": "Acme Synthetic Ltd"})
    check("organization created", st == 200, org)
    oid = org["id"]
    st, ws = call(tok, "GET", f"/api/workspace?org={oid}")
    st, saved = call(tok, "PUT", f"/api/workspace?org={oid}", {"version": ws["version"], "data": {"agents": [AGENT]}})
    check("agent saved to org workspace", st == 200, saved)
    bapi(f"/sessions/{sid}/revoke")
    sid2, tok2 = login(a["id"])
    st, ws2 = call(tok2, "GET", f"/api/workspace?org={oid}")
    check("logout + login: agent retrieved", st == 200 and ws2["data"]["agents"][0]["nameInput"] == AGENT["nameInput"])
    instructions = "\n".join([AGENT["nameInput"], AGENT["goal"], "Tone: " + AGENT["tone"], *[f"{i+1}. {s}" for i, s in enumerate(AGENT["steps"])], "Reference notes:", AGENT["notes"]])
    t0 = time.time()
    st, out = call(tok2, "POST", f"/api/run?org={oid}", {"agent": AGENT["nameInput"], "agentId": saved["ids"][0], "kind": "Chat", "input": [{"role": "user", "content": "Can I return an unused item purchased 12 days ago?"}], "instructions": instructions, "tools": []})
    check("real AI response", st == 200 and bool(out.get("text")), f"{round(time.time()-t0,1)}s · {str(out)[:200]}")
    st, cost = call(tok2, "GET", f"/api/costs?org={oid}")
    u = cost.get("usage", {})
    check("tokens and cost recorded", st == 200 and u.get("calls", 0) >= 1 and u.get("input", 0) > 0 and u.get("output", 0) > 0 and cost["history"][0]["cost"] > 0,
          f"calls={u.get('calls')} input={u.get('input')} output={u.get('output')} cost_nanousd={cost['history'][0]['cost'] if cost.get('history') else None}")
    _, tb = login(b["id"])
    check("other user: org workspace denied", call(tb, "GET", f"/api/workspace?org={oid}")[0] == 403)
    check("other user: run denied", call(tb, "POST", f"/api/run?org={oid}", {"input": "hi"})[0] == 403)
    check("other user: costs denied", call(tb, "GET", f"/api/costs?org={oid}")[0] == 403)
    check("other user: org not listed", all(o["id"] != oid for o in call(tb, "GET", "/api/organizations")[1]["organizations"]))
    STATE.write_text(json.dumps({"user": a["id"], "org": oid, "agent": AGENT["nameInput"], "calls": u.get("calls")}))
    (OUT / "e2e_setup_results.json").write_text(json.dumps(results, indent=1))


def verify():
    s = json.loads(STATE.read_text())
    _, tok = login(s["user"])
    st, ws = call(tok, "GET", f"/api/workspace?org={s['org']}")
    check("persisted after restart/redeploy: agent", st == 200 and ws["data"]["agents"][0]["nameInput"] == s["agent"], BASE)
    st, cost = call(tok, "GET", f"/api/costs?org={s['org']}")
    check("persisted after restart/redeploy: usage", st == 200 and cost["usage"]["calls"] >= s["calls"])
    (OUT / f"e2e_verify_results_{int(time.time())}.json").write_text(json.dumps(results, indent=1))


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    {"setup": setup, "verify": verify}[sys.argv[1]]()
    sys.exit(0 if all(r["pass"] for r in results) else 1)
