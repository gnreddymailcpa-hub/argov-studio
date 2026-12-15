"""Stage 22A in-process tests: Node contract parity, tenant isolation and Super Admin MFA.
Uses a separate test database. Identity is injected only through FastAPI dependency_overrides inside this test
process; the running server has no test bypass."""
import json
import os
import sys
from pathlib import Path

os.environ["DB_NAME"] = "argov_pytest_22a"
os.environ["SUPER_ADMIN_EMAIL"] = "superadmin@staging.argov.test"
os.environ["STAGING_ALLOWED_EMAILS"] = "owner@staging.argov.test,b@staging.argov.test,first@staging.argov.test"
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from dotenv import load_dotenv  # noqa: E402
load_dotenv(Path(__file__).resolve().parent.parent / ".env")
import pyotp  # noqa: E402
import pytest  # noqa: E402
from fastapi import Request  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from pymongo import MongoClient  # noqa: E402

from clerk_auth import require_user  # noqa: E402
from contract_scenario import run  # noqa: E402

USERS = {"A": ("user_a", "owner@staging.argov.test"), "B": ("user_b", "b@staging.argov.test"),
         "ADMIN": ("user_admin", "superadmin@staging.argov.test"), "FIRST": ("user_first", "first@staging.argov.test")}
BASE = "https://testserver"


@pytest.fixture(scope="module")
def client():
    mc = MongoClient(os.environ["MONGO_URL"])
    mc.drop_database("argov_pytest_22a")  # dedicated throwaway test database only
    for uid, email in USERS.values():
        mc["argov_pytest_22a"].users.insert_one({"user_id": uid, "email": email, "email_verified": True, "env": "preview", "platform_role": "user", "created_at": "2026-12-15"})
    import server
    def fake_session(request: Request):
        uid = request.headers["x-test-user"]
        return {"user_id": uid, "session_id": "sess-" + uid, "claims": {}}
    server.app.dependency_overrides[require_user] = fake_session
    with TestClient(server.app, base_url=BASE) as c:
        yield c
    mc.drop_database("argov_pytest_22a")


def call_as(c):
    def call(method, path, user, body):
        h = {"x-test-user": USERS[user][0], "origin": BASE, "content-type": "application/json"}
        r = c.request(method, path, headers=h, content=json.dumps(body) if body is not None else None)
        try:
            return r.status_code, r.json()
        except Exception:
            return r.status_code, {"_text": r.text[:80]}
    return call


# Shape differences that are intentional and documented in the compatibility report.
ALLOWED = {"workspace_get_empty": {"release"}, "workspace_get_saved": {"release"}, "costs": {"etag", "changes", "pending", "priceVersion", "scope"}}


def test_contract_parity_with_node(client):
    node = {s["step"]: s for s in json.load(open(Path(__file__).parent / "node_fixtures.json"))}
    mismatches = []
    for s in run(call_as(client)):
        n = node[s["step"]]
        ignore = ALLOWED.get(s["step"], set())
        strip = lambda d: {k: v for k, v in d.items() if k not in ignore} if isinstance(d, dict) else d
        if s["step"] == "costs":
            s["shape"].pop("usage", None); n["shape"].pop("usage", None)
        if s["status"] != n["status"] or strip(s["shape"]) != strip(n["shape"]):
            mismatches.append((s["step"], s["status"], n["status"], s["shape"], n["shape"]))
    assert not mismatches, mismatches


def test_tenant_isolation(client):
    call = call_as(client)
    _, org = call("POST", "/api/organizations", "A", {"action": "create", "name": "Isolation Org"})
    st, ws = call("GET", f"/api/workspace?org={org['id']}", "A", None)
    st, saved = call("PUT", f"/api/workspace?org={org['id']}", "A", {"version": ws["version"], "data": {"agents": [{"nameInput": "Secret agent", "goal": "g", "steps": ["s"]}]}})
    assert st == 200
    assert call("GET", f"/api/workspace?org={org['id']}", "B", None)[0] == 403
    assert call("GET", f"/api/organizations?org={org['id']}", "B", None)[0] == 403
    assert call("GET", f"/api/costs?org={org['id']}", "B", None)[0] == 403
    assert call("POST", f"/api/run?org={org['id']}", "B", {"input": "hi"})[0] == 403
    assert all(o["id"] != org["id"] for o in call("GET", "/api/organizations", "B", None)[1]["organizations"])
    st, a_personal = call("GET", "/api/workspace", "A", None)
    st, b_personal = call("GET", "/api/workspace", "B", None)
    assert b_personal["data"] is None and a_personal["data"]["agents"]
    # invite B as Viewer: Viewer sees names only and cannot write or run
    _, inv = call("POST", f"/api/organizations?org={org['id']}", "A", {"action": "invite", "email": USERS["B"][1], "role": "Viewer"})
    assert call("POST", f"/api/organizations?org={org['id']}", "B", {"action": "join", "code": inv["code"]})[0] == 200
    st, view = call("GET", f"/api/workspace?org={org['id']}", "B", None)
    assert st == 200 and view["data"]["agents"] == [{"nameInput": "Secret agent", "published": False}]
    assert call("PUT", f"/api/workspace?org={org['id']}", "B", {"version": view["version"], "data": {"agents": []}})[0] == 403
    assert call("POST", f"/api/run?org={org['id']}", "B", {"input": "hi"})[0] == 403


def test_origin_and_validation(client):
    h = {"x-test-user": "user_a", "origin": "https://evil.example", "content-type": "application/json"}
    assert client.put("/api/workspace", headers=h, content='{"version":"","data":{"agents":[]}}').status_code == 403
    call = call_as(client)
    assert call("POST", "/api/run", "A", {"input": ""})[0] == 400
    assert call("POST", "/api/run", "A", {"input": "hi", "key": "sk-user"})[0] == 403
    assert call("GET", "/api/billing", "A", None)[0] == 501


def test_staging_allowlist_and_budget(client):
    from pymongo import MongoClient as MC
    MC(os.environ["MONGO_URL"])["argov_pytest_22a"].users.insert_one({"user_id": "user_x", "email": "stranger@example.com", "email_verified": True, "env": "preview", "platform_role": "user", "created_at": "x"})
    USERS["X"] = ("user_x", "stranger@example.com")
    assert call_as(client)("GET", "/api/workspace", "X", None)[0] == 403
    MC(os.environ["MONGO_URL"])["argov_pytest_22a"].platform_settings.update_one({"key": "ai_budget"}, {"$set": {"value.reserved": 5 * 10**9}}, upsert=True)
    st, body = call_as(client)("POST", "/api/run", "A", {"input": "hi"})
    assert st == 402 and "budget" in body["error"]


def test_failed_save_keeps_previous_agents(client):
    call = call_as(client)
    st, ws = call("GET", "/api/workspace", "A", None)
    before = ws["data"]["agents"]
    # a stale writer stages rows but loses the compare-and-swap: committed data must be unchanged
    assert call("PUT", "/api/workspace", "A", {"version": "stale-version", "data": {"agents": [{"nameInput": "X"}]}})[0] == 409
    after = call("GET", "/api/workspace", "A", None)[1]
    assert after["data"]["agents"] == before and after["version"] == ws["version"]
    st, ok = call("PUT", "/api/workspace", "A", {"version": ws["version"], "data": {"agents": before + [{"nameInput": "Second"}]}})
    assert st == 200 and len(call("GET", "/api/workspace", "A", None)[1]["data"]["agents"]) == len(before) + 1


def test_first_user_is_not_admin(client):
    call = call_as(client)
    st, ws = call("GET", "/api/workspace", "FIRST", None)
    assert ws["admin"] is False
    assert call("GET", "/api/admin-security/status", "FIRST", None)[1]["super_admin"] is False
    assert call("POST", "/api/admin-security/enroll", "FIRST", {})[0] == 403


def test_super_admin_mfa_flow(client):
    call = call_as(client)
    st, status = call("GET", "/api/admin-security/status", "ADMIN", None)
    assert status["super_admin"] and not status["enrolled"] and not status["elevated"]
    assert call("GET", "/api/workspace", "ADMIN", None)[1]["admin"] is False  # no admin before MFA
    st, enr = call("POST", "/api/admin-security/enroll", "ADMIN", {})
    assert st == 200 and enr["qr_svg"].startswith("data:image/svg+xml")
    assert call("POST", "/api/admin-security/confirm", "ADMIN", {"code": "000000"})[0] == 400
    st, conf = call("POST", "/api/admin-security/confirm", "ADMIN", {"code": pyotp.TOTP(enr["secret"]).now()})
    assert st == 200 and len(conf["recovery_codes"]) == 10
    assert call("GET", "/api/workspace", "ADMIN", None)[1]["admin"] is True  # elevated cookie set
    assert call("GET", "/api/admin-security/audit", "ADMIN", None)[0] == 200
    call("POST", "/api/admin-security/end", "ADMIN", {})
    client.cookies.clear()
    assert call("GET", "/api/workspace", "ADMIN", None)[1]["admin"] is False
    assert call("POST", "/api/admin-security/verify", "ADMIN", {"code": conf["recovery_codes"][0]})[0] == 200
    client.cookies.clear()
    assert call("POST", "/api/admin-security/verify", "ADMIN", {"code": conf["recovery_codes"][0]})[0] == 400  # single use
    for _ in range(4):
        call("POST", "/api/admin-security/verify", "ADMIN", {"code": "123456"})
    assert call("POST", "/api/admin-security/verify", "ADMIN", {"code": pyotp.TOTP(enr["secret"]).now()})[0] == 429  # locked
    actions = [e["action"] for e in MongoClient(os.environ["MONGO_URL"])["argov_pytest_22a"].audit_log.find({"scope": "platform"})]
    for a in ["super_admin_granted", "mfa_enrolled", "mfa_recovery_code_used", "mfa_failed", "mfa_locked"]:
        assert a in actions
