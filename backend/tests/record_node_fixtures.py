"""Records the ORIGINAL Node 1.9.1 responses (via staging/baseline_harness.mjs) into node_fixtures.json."""
import json, sys
import httpx
sys.path.insert(0, "/app/backend/tests")
from contract_scenario import run

BASE = sys.argv[1] if len(sys.argv) > 1 else "http://localhost:8001"
USERS = {"A": ("uid-owner", "owner@staging.argov.test"), "B": ("uid-b", "b@staging.argov.test")}


def call(method, path, user, body):
    uid, email = USERS[user]
    h = {"x-test-uid": uid, "x-test-email": email, "origin": BASE, "content-type": "application/json"}
    r = httpx.request(method, BASE + path, headers=h, json=body, timeout=20)
    try:
        return r.status_code, r.json()
    except Exception:
        return r.status_code, {"_text": r.text[:80]}


steps = run(call)
json.dump(steps, open("/app/backend/tests/node_fixtures.json", "w"), indent=1)
for s in steps:
    print(s["step"], s["status"], json.dumps(s["shape"])[:160])
