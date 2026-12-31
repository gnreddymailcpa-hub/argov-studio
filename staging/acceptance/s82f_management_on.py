"""Stage 82-F management-on denial tests. Synthetic unpinned accounts only; never signs in as a pinned person; no model calls."""
import json, os, sys, time
import httpx
sys.path.insert(0, "/app/backend"); sys.path.insert(0, "/app/backend/tests")
from dotenv import dotenv_values
for k, v in dotenv_values("/app/backend/.env").items():
    os.environ.setdefault(k, v)
import e2e_live as E

API = dotenv_values("/app/frontend/.env")["REACT_APP_BACKEND_URL"]
R = []
def rec(n, ok, d=""):
    R.append({"check": n, "result": "PASS" if ok else "FAIL", "detail": d}); print(("PASS " if ok else "FAIL ") + n, d)

with httpx.Client(timeout=30) as h:
    for path in ("/api/championship82/state", "/api/championship82/readiness", "/api/championship82/console"):
        r = h.get(API + path); rec("Signed out refused " + path, r.status_code == 401, str(r.status_code))
    r = h.post(API + "/api/championship82/command", json={"action": "join", "reason": "x"}); rec("Signed out command refused", r.status_code == 401, str(r.status_code))
    for who in ("alice", "bob", "carol", "sa-verify"):
        tok = E.login(E.user(who + "+clerk_test@example.com")["id"])[1]; H = {"Authorization": "Bearer " + tok}
        r = h.get(API + "/api/championship82/state", headers=H); rec(f"Unpinned {who}: state refused", r.status_code == 403, f"{r.status_code} {r.text[:60]}")
        r = h.get(API + "/api/championship82/readiness", headers=H); rec(f"Unpinned {who}: readiness refused", r.status_code == 403 and "ready" not in r.text, f"{r.status_code}")
        r = h.get(API + "/api/championship82/console", headers=H); rec(f"Unpinned {who}: console refused", r.status_code == 403, f"{r.status_code}")
        for action in ("join", "draft", "policy_propose", "policy_review", "approval_review", "billing", "model", "release", "publish"):
            r = h.post(API + "/api/championship82/command", headers={**H, "Origin": API, "Content-Type": "application/json"},
                       json={"action": action, "reason": "unpinned denial test", "data": {}})
            rec(f"Unpinned {who}: {action} refused", r.status_code == 403, f"{r.status_code} {r.text[:50]}")
        r = h.post(API + "/api/championship82/command?x=1", headers={**H, "Origin": API, "Content-Type": "application/json"}, json={"action": "join", "reason": "query parameter denial test", "data": {}})
        rec(f"Unpinned {who}: query-param command refused", r.status_code in (400, 403), str(r.status_code))
        for p in ("/status", "/run"):
            r = h.post(API + "/api/internal/triallens82" + p, headers=H, json={}); rec(f"{who}: signed service {p} refused (live off)", r.status_code == 403, str(r.status_code))
    r = h.get(API + "/api/readyz"); rec("Shared readiness unaffected", r.status_code == 200, str(r.status_code))
json.dump({"results": R}, open("/app/staging/evidence/s82f_management_on_denials.json", "w"), indent=1)
print("TOTAL", sum(x["result"] == "PASS" for x in R), "/", len(R))
