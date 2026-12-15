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
import hashlib  # noqa: E402
from datetime import datetime, timedelta, timezone  # noqa: E402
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
        for step_shape in (s["shape"],):
            for a in (step_shape.get("data") or {}).get("agents", []) if isinstance(step_shape.get("data"), dict) else []:
                a.pop("agentId", None)  # additive governance field
        if isinstance(s["shape"], dict):
            s["shape"].pop("ids", None)  # additive: immutable agent ids returned on save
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
    st, body = call_as(client)("POST", "/api/run", "A", {"input": "hi", "kind": "Builder", "agent": "Draft"})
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


def test_admin_session_revocation_and_role_withdrawal(client):
    """Milestone 1 regression: server-side revocation of MFA elevation, and role withdrawal when SUPER_ADMIN_EMAIL changes."""
    call = call_as(client)
    mc = MongoClient(os.environ["MONGO_URL"])["argov_pytest_22a"]
    mc.rate_limits.delete_many({})
    secret = __import__("cryptography.fernet", fromlist=["Fernet"]).Fernet(os.environ["MFA_ENCRYPTION_KEY"].encode()).decrypt(mc.admin_mfa.find_one({"user_id": "user_admin"})["secret_enc"].encode()).decode()
    client.cookies.clear()
    mc.admin_mfa.update_one({"user_id": "user_admin"}, {"$unset": {"last_step": ""}})
    code = pyotp.TOTP(secret).now()
    assert call("POST", "/api/admin-security/verify", "ADMIN", {"code": code})[0] == 200
    assert call("POST", "/api/admin-security/verify", "ADMIN", {"code": code})[0] == 400  # TOTP replay rejected
    stolen = client.cookies.get("argov_admin_mfa")
    assert call("GET", "/api/workspace", "ADMIN", None)[1]["admin"] is True
    # 1) ending the session revokes it server-side: replaying the old cookie no longer elevates
    call("POST", "/api/admin-security/end", "ADMIN", {})
    client.cookies.set("argov_admin_mfa", stolen, domain="testserver.local")
    client.cookies.clear()
    r = client.get("/api/workspace", headers={"x-test-user": "user_admin", "cookie": f"argov_admin_mfa={stolen}"})
    assert r.json()["admin"] is False
    assert mc.admin_sessions.count_documents({"user_id": "user_admin", "revoked": False}) == 0
    # 2) re-verify to hold an active elevated session before the role is withdrawn
    mc.rate_limits.delete_many({})
    mc.admin_mfa.update_one({"user_id": "user_admin"}, {"$set": {"recovery_hashes": [__import__("hashlib").sha256(b"TESTCODE").hexdigest()]}})
    assert call("POST", "/api/admin-security/verify", "ADMIN", {"code": "TESTCODE"})[0] == 200
    assert mc.admin_sessions.count_documents({"user_id": "user_admin", "revoked": False}) == 1
    # 3) removing the email from SUPER_ADMIN_EMAIL withdraws the role and ends elevated sessions at the next request
    os.environ["SUPER_ADMIN_EMAIL"] = "someone-else@staging.argov.test"
    try:
        st, status = call("GET", "/api/admin-security/status", "ADMIN", None)
        assert st == 403  # no longer an authorized staging user at all
        assert mc.users.find_one({"user_id": "user_admin"})["platform_role"] == "user"
        assert mc.admin_sessions.count_documents({"user_id": "user_admin", "revoked": False}) == 0
        assert call("GET", "/api/admin-security/audit", "ADMIN", None)[0] == 403
        assert "super_admin_revoked" in [e["action"] for e in mc.audit_log.find({"scope": "platform"})]
    finally:
        os.environ["SUPER_ADMIN_EMAIL"] = "superadmin@staging.argov.test"
    # restored email re-grants the role, but admin powers still need a fresh MFA verification
    st, status = call("GET", "/api/admin-security/status", "ADMIN", None)
    assert status["super_admin"] is True and status["elevated"] is False


# ---------------- Milestone 2 governance regression ----------------
DB = lambda: MongoClient(os.environ["MONGO_URL"])["argov_pytest_22a"]


def _setup_org(call, name, editor=None):
    _, org = call("POST", "/api/organizations", "A", {"action": "create", "name": name})
    q = f"?org={org['id']}"
    if editor:
        _, inv = call("POST", f"/api/organizations{q}", "A", {"action": "invite", "email": USERS[editor][1], "role": "Editor"})
        call("POST", f"/api/organizations{q}", editor, {"action": "join", "code": inv["code"]})
    return org["id"], q


def _save(call, q, agents):
    _, ws = call("GET", f"/api/workspace{q}", "A", None)
    st, out = call("PUT", f"/api/workspace{q}", "A", {"version": ws["version"], "data": {"agents": agents}})
    return st, out


def test_m2_governance(client):
    db = DB()
    db.platform_settings.update_one({"key": "ai_budget"}, {"$set": {"value.reserved": 0}}, upsert=True)
    db.rate_limits.delete_many({})
    call = call_as(client)
    oid, q = _setup_org(call, "M2 Org", editor="B")
    agent = {"nameInput": "M2 agent", "goal": "Reply OK.", "steps": ["Reply"], "notes": "", "permissions": {"calculate": "Allow", "statistics": "Disabled"}}
    st, out = _save(call, q, [agent])
    assert st == 200 and len(out["ids"]) == 1
    aid = out["ids"][0]
    reg = db.assets.find_one({"asset_id": aid})
    assert reg["asset_type"] == "agent" and reg["version"] == 1 and reg["operational_status"] == "active" and reg["tool_permissions"] == {"calculate": "Allow"}
    # immutable id survives a rename; a second agent with the same name gets its own id and both remain runnable by id
    _, ws = call("GET", f"/api/workspace{q}", "A", None)
    saved = ws["data"]["agents"][0]
    st, out = _save(call, q, [{**saved, "nameInput": "Renamed"}, {**agent, "nameInput": "Renamed"}])
    assert out["ids"][0] == aid and out["ids"][1] != aid
    assert db.assets.find_one({"asset_id": aid})["name"] == "Renamed" and db.assets.find_one({"asset_id": aid})["version"] == 2

    run = {"agentId": aid, "agent": "Renamed", "kind": "Chat", "input": "Say OK", "instructions": "Reply OK."}
    # unregistered / missing-id executions are denied, including Team roles; drafting cannot use tools
    assert call("POST", f"/api/run{q}", "B", {**run, "agentId": None})[1]["decision"]["effect"] == "DENY"
    assert call("POST", f"/api/run{q}", "B", {**run, "agentId": None, "kind": "Team"})[1]["decision"]["effect"] == "DENY"
    assert call("POST", f"/api/run{q}", "B", {**run, "agentId": "00000000-0000-0000-0000-000000000000"})[1]["decision"]["effect"] == "DENY"
    tool = {"type": "function", "name": "calculate", "description": "", "parameters": {"type": "object", "properties": {}}}
    assert call("POST", f"/api/run{q}", "B", {**run, "agentId": None, "kind": "Builder", "tools": [tool]})[1]["decision"]["effect"] == "DENY"

    # server-side tool permissions (evaluated with the registered asset, not the browser list)
    from core import governance as gov  # noqa: E402
    ctx = lambda **k: {"tenant_id": "org-" + oid, "workspace_id": "org-" + oid, "user_id": "user_b", "role": "Editor", "kind": "Chat", "asset_id": aid,
                       "model": "openai:gpt-4.1-mini", "input_hash": "h", **k}
    ev = lambda c: client.portal.call(gov.evaluate, c)[0].effect
    assert ev(ctx(tool="calculate", tool_args="{}")) in ("ALLOW", "MONITOR")
    assert ev(ctx(tool="statistics", tool_args="{}")) == "DENY"          # disabled for this agent
    assert ev(ctx(tool="send_email", tool_args="{}")) == "DENY"          # external actions disabled
    assert ev(ctx(role="Viewer")) == "DENY"

    # suspension: owner suspends with reason, enforced server-side, audited with responsible admin
    h = {"x-test-user": "user_a", "origin": BASE}
    assert client.patch(f"/api/governance/agents/{aid}{q}", headers=h, json={"suspended": True}).status_code == 400  # reason required
    assert client.patch(f"/api/governance/agents/{aid}{q}", headers={"x-test-user": "user_b", "origin": BASE}, json={"suspended": True, "reason": "x"}).status_code == 403
    assert client.patch(f"/api/governance/agents/{aid}{q}", headers=h, json={"suspended": True, "reason": "Incident review"}).status_code == 200
    st, out = call("POST", f"/api/run{q}", "B", run)
    assert st == 403 and "suspended" in out["error"]
    inv = call("GET", f"/api/governance/agents{q}", "A", None)[1]["agents"]
    s = next(a for a in inv if a["asset_id"] == aid)
    assert s["operational_status"] == "suspended" and s["suspension"]["by"] == USERS["A"][1] and s["suspension"]["reason"] == "Incident review"
    client.patch(f"/api/governance/agents/{aid}{q}", headers=h, json={"suspended": False})
    hist = [e["action"] for e in call("GET", f"/api/governance/agents/{aid}/history{q}", "A", None)[1]["events"]]
    assert "agent_suspended" in hist and "agent_resumed" in hist
    assert call("GET", f"/api/governance/agents{q}&q=Renamed", "A", None)[1]["agents"][0]["name"] == "Renamed"

    # approvals: bound to requester, agent version, action, input and policy version; single use; no self-approval
    call("POST", f"/api/governance/policies{q}", "A", {"name": "Chats need approval", "effect": "REQUIRE_APPROVAL", "conditions": {"kind": "Chat"}})
    st, out = call("POST", f"/api/run{q}", "B", run)
    assert st == 403 and out["decision"]["effect"] == "REQUIRE_APPROVAL"
    a1 = out["decision"]["approval_id"]
    assert call("POST", f"/api/run{q}", "B", run)[1]["decision"]["approval_id"] == a1          # no duplicate, nothing executed
    assert call("POST", f"/api/governance/approvals/{a1}{q}", "B", {"decision": "approve"})[0] == 403  # requester cannot decide
    assert call("POST", f"/api/governance/approvals/{a1}{q}", "A", {"decision": "reject"})[0] == 400   # reason required
    assert call("POST", f"/api/governance/approvals/{a1}{q}", "A", {"decision": "approve", "reason": "Synthetic test"})[1]["status"] == "approved"
    st, out = call("POST", f"/api/run{q}", "A", run)                                           # other user cannot consume B's grant
    assert out["decision"]["effect"] in ("REQUIRE_APPROVAL", "DENY") and out["decision"].get("approval_id") != a1
    st, out = call("POST", f"/api/run{q}", "B", {**run, "input": "Say something else"})       # changed action -> new request
    assert out["decision"]["approval_id"] != a1
    st, out = call("POST", f"/api/run{q}", "B", run)                                           # exact binding -> executes (real model)
    assert st == 200 and out.get("text"), out
    st, out = call("POST", f"/api/run{q}", "B", run)                                           # consumed -> new request
    a2 = out["decision"]["approval_id"]
    assert a2 != a1
    call("POST", f"/api/governance/approvals/{a2}{q}", "A", {"decision": "approve"})
    _, ws = call("GET", f"/api/workspace{q}", "A", None)
    _save(call, q, [{**ws["data"]["agents"][0], "goal": "Reply OK, changed."}, ws["data"]["agents"][1]])   # agent changed -> version 3
    assert call("POST", f"/api/run{q}", "B", run)[1]["decision"]["approval_id"] != a2           # approval invalidated by change
    pend = db.approval_requests.find_one({"tenant_id": "org-" + oid, "status": "pending", "requested_by": "user_b"})
    db.approval_requests.update_one({"approval_id": pend["approval_id"]}, {"$set": {"expires_at": datetime.now(timezone.utc) - timedelta(minutes=1)}})
    assert call("POST", f"/api/governance/approvals/{pend['approval_id']}{q}", "A", {"decision": "approve"})[0] == 409  # expired
    lst = call("GET", f"/api/governance/approvals{q}", "A", None)[1]["approvals"]
    assert {"pending", "approved", "used", "expired"} <= {r["status"] for r in lst}
    assert all("binding_hash" not in r and "input_hash" not in r for r in lst)
    pol = db.governance_policies.find_one({"tenant_id": "org-" + oid})
    client.patch(f"/api/governance/policies/{pol['policy_id']}{q}", headers=h, json={"enabled": False})

    # cross-organization isolation: B is not a member of A's second org
    oid2, q2 = _setup_org(call, "M2 Other")
    assert call("GET", f"/api/governance/agents{q2}", "B", None)[0] == 403
    assert call("GET", f"/api/governance/approvals{q2}", "B", None)[0] == 403
    assert client.patch(f"/api/governance/agents/{aid}{q2}", headers=h, json={"suspended": True, "reason": "x"}).status_code == 404  # wrong tenant

    # single-owner org without fallback and personal workspace: blocked with an actionable explanation
    st, out2 = _save(call, q2, [agent])
    call("POST", f"/api/governance/policies{q2}", "A", {"name": "All chats", "effect": "REQUIRE_APPROVAL", "conditions": {"kind": "Chat"}})
    st, out = call("POST", f"/api/run{q2}", "A", {**run, "agentId": out2["ids"][0]})
    assert st == 403 and out["decision"]["effect"] == "DENY" and "independent approver" in out["error"]
    _, pws = call("GET", "/api/workspace", "A", None)
    _, pout = call("PUT", "/api/workspace", "A", {"version": pws["version"], "data": {"agents": (pws["data"] or {}).get("agents", []) + [agent]}})
    call("POST", "/api/governance/policies", "A", {"name": "Personal chats", "effect": "REQUIRE_APPROVAL", "conditions": {"kind": "Chat"}})
    st, out = call("POST", "/api/run", "A", {**run, "agentId": pout["ids"][-1]})
    assert st == 403 and "independent approver" in out["error"]

    # Super Admin fallback approver only for explicitly authorized synthetic staging orgs, never for self
    os.environ["STAGING_FALLBACK_APPROVAL_ORGS"] = oid2
    try:
        st, out = call("POST", f"/api/run{q2}", "A", {**run, "agentId": out2["ids"][0]})
        assert out["decision"]["effect"] == "REQUIRE_APPROVAL"
        fid = out["decision"]["approval_id"]
        db.rate_limits.delete_many({})
        db.admin_mfa.update_one({"user_id": "user_admin"}, {"$set": {"recovery_hashes": [hashlib.sha256(b"FALLBACK1").hexdigest()]}})
        client.cookies.clear()
        assert call("POST", "/api/admin-security/verify", "ADMIN", {"code": "FALLBACK1"})[0] == 200
        assert [r["approval_id"] for r in call("GET", "/api/governance/fallback-approvals", "ADMIN", None)[1]["approvals"]] == [fid]
        assert call("GET", f"/api/governance/approvals{q}", "ADMIN", None)[0] == 403      # not an authorized fallback org
        assert call("POST", f"/api/governance/approvals/{fid}{q2}", "ADMIN", {"decision": "approve", "reason": "Synthetic staging"})[1]["status"] == "approved"
        assert db.approval_requests.find_one({"approval_id": fid})["decided_as"] == "FallbackApprover"
    finally:
        os.environ.pop("STAGING_FALLBACK_APPROVAL_ORGS", None)
        client.cookies.clear()

    # single authoritative publishing status: registry decides; high risk needs approval before publishing
    _, ws = call("GET", f"/api/workspace{q}", "A", None)
    ags = ws["data"]["agents"]
    st, _ = _save(call, q, [{**ags[0], "published": {"goal": ags[0]["goal"]}}, ags[1]])
    assert st == 200 and db.assets.find_one({"asset_id": aid})["lifecycle_status"] == "published"
    client.patch(f"/api/governance/agents/{ags[1]['agentId']}{q}", headers=h, json={"risk_class": "high"})
    _, ws = call("GET", f"/api/workspace{q}", "A", None)
    ags = ws["data"]["agents"]
    st, out = _save(call, q, [ags[0], {**ags[1], "published": {"goal": "x"}}])
    assert st == 403 and "approval" in out["error"].lower()
    assert db.assets.find_one({"asset_id": ags[1]["agentId"]})["lifecycle_status"] == "draft"

    # every consequential action is attributable: user, org, agent, version, decision
    ev = call("GET", f"/api/governance/audit{q}", "A", None)[1]["events"]
    done = next(e for e in ev if e["outcome"] == "completed")
    assert done["agent_id"] == aid and done["user_id"] == "user_b" and done["agent_version"] >= 2 and done["decision"]["approval_id"] == a1 and done["cost_nanousd"] > 0
    assert "Say OK" not in json.dumps(ev)
