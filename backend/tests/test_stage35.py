"""In-process security regression checks, with synthetic identities and data."""
import asyncio
import json
import os
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import httpx
import pytest

ORG = "11111111-1111-1111-1111-111111111111"


@pytest.fixture
def app35(monkeypatch):
    from cryptography.fernet import Fernet
    defaults = dict(MONGO_URL="mongodb://localhost:27017", DB_NAME="offline35",
                    APP_ENV="staging", STUDIO_FRAME_ANCESTORS="'self'",
                    MFA_ENCRYPTION_KEY=Fernet.generate_key().decode(),
                    MFA_SESSION_SECRET=Fernet.generate_key().decode())
    for key, value in defaults.items():
        if key not in os.environ:
            monkeypatch.setenv(key, value)
    monkeypatch.setenv("STAGING_FALLBACK_APPROVAL_ORGS", "")
    import server
    return server.app


def test_api_privacy(app35):
    async def check():
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app35),
                                     base_url="https://testserver") as client:
            for path, status in [("/api/healthz", 200),
                                 ("/api/workspace?org=one&org=two", 400),
                                 ("/api/run?org=one&%6frg=two", 400)]:
                r = await client.get(path)
                assert r.status_code == status
                assert r.headers["cache-control"] == "no-store"
                assert r.headers["referrer-policy"] == "no-referrer"
                assert r.headers["x-content-type-options"] == "nosniff"
    asyncio.run(check())


def test_membership_and_independence(app35, monkeypatch):
    from core import authz
    ident = SimpleNamespace(user_id="editor")
    request = SimpleNamespace(query_params={"org": ORG})
    org = dict(month=authz.meter.month())
    member = dict(role="Editor")
    monkeypatch.setattr(authz.Orgs, "get", AsyncMock(return_value=org))
    membership = AsyncMock(return_value=member)
    monkeypatch.setattr(authz.Orgs, "membership", membership)
    async def check():
        tenant, error = await authz.resolve(request, ident)
        assert not error and tenant.tenant_id == "org-" + ORG and tenant.role == "Editor"
        member["suspended"] = True
        assert (await authz.resolve(request, ident))[1].status_code == 403
        membership.return_value = None
        assert (await authz.resolve(request, ident, allow_fallback=True))[1].status_code == 403
        owners = [dict(user_id="editor", role="Owner"), dict(user_id="other", role="Owner", suspended=True)]
        monkeypatch.setattr(authz.Orgs, "members", AsyncMock(return_value=owners))
        assert await authz.eligible_approvers(tenant.tenant_id, "editor") is None
        owners[1]["suspended"] = False
        assert await authz.eligible_approvers(tenant.tenant_id, "editor") == "an organization owner"
    asyncio.run(check())


def test_governance_and_audit(app35, monkeypatch):
    from core import governance, models
    monkeypatch.setattr(models, "active", AsyncMock(return_value=dict(revision=1, provider="test", model="local")))
    audit = AsyncMock()
    monkeypatch.setattr(governance, "db", SimpleNamespace(execution_audit=audit))
    async def check():
        ctx = dict(role="Viewer", tenant_id="org-"+ORG, user_id="viewer", kind="Chat",
                   input_hash="digest", input="sensitive-text", tool_args={"key": "sensitive-value"})
        decision, _ = await governance.evaluate(ctx)
        assert decision.effect == "DENY"
        await governance.audit("test", ctx, None, "decision", decision, "denied")
        event = audit.insert_one.call_args.args[0]
        assert event["tenant_id"] == ctx["tenant_id"] and event["user_id"] == "viewer"
        assert "sensitive-" not in json.dumps(event)
        ctx.update(role="Editor", kind="Builder", tools_offered=["tool"])
        assert (await governance.evaluate(ctx))[0].effect == "DENY"
    asyncio.run(check())


def test_release_evidence(app35, monkeypatch):
    from routes import tenants
    from core import gate, db, assurance
    worker = Mock()
    worker.done.return_value = False
    state = SimpleNamespace(jobs=worker, reconciled=True)
    request = SimpleNamespace(app=SimpleNamespace(state=state))
    fake = AsyncMock()
    fake.list_collection_names.return_value = list(db.COLLECTIONS)
    monkeypatch.setattr(tenants, "db", fake)
    monkeypatch.setattr(gate, "active", AsyncMock(return_value=False))
    elevated = AsyncMock(return_value=False)
    monkeypatch.setattr(tenants, "mfa_elevated", elevated)
    monkeypatch.setenv("ARGOV_RELEASE_SHA", "a"*40)
    monkeypatch.setenv("SUPER_ADMIN_EMAIL", "admin@example.invalid")
    monkeypatch.setenv("STUDIO_FRAME_ANCESTORS", "'self' https://preview.example.invalid")
    monkeypatch.setenv("MFA_SESSION_SECRET", "synthetic"*6)
    assert not assurance.valid_frames("'self' https://*.invalid")
    async def check():
        assert (await tenants.release_check(request, None)).status_code == 403
        fake.command.assert_not_called()
        elevated.return_value = True
        result = await tenants.release_check(request, None)
        assert json.loads(result.body)["ready"]
        assert b"synthetic" not in result.body and b"admin@example" not in result.body
        monkeypatch.setenv("STAGING_FALLBACK_APPROVAL_ORGS", ORG)
        assert not json.loads((await tenants.release_check(request, None)).body)["ready"]
    asyncio.run(check())


def test_suspended_owner_cannot_decide(app35, monkeypatch):
    from core import authz
    from routes import governance_api as api
    request = SimpleNamespace(query_params={"org": ORG})
    ident = SimpleNamespace(user_id="second-owner")
    monkeypatch.setattr(authz.Orgs, "get", AsyncMock(return_value=dict(month=authz.meter.month())))
    monkeypatch.setattr(authz.Orgs, "membership", AsyncMock(return_value=dict(role="Owner", suspended=True)))
    monkeypatch.setattr(api, "same_origin", lambda request: True)
    storage = AsyncMock()
    monkeypatch.setattr(api, "db", storage)
    for action in ("approve", "reject"):
        response = asyncio.run(api.decide("pending", api.DecisionIn(decision=action, reason="review"),
                                          request, ident))
        assert response.status_code == 403 and b"suspended" in response.body
    storage.approval_requests.find_one.assert_not_called()
    storage.approval_requests.update_one.assert_not_called()
