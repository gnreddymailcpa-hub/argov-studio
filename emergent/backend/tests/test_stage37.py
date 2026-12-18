import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from pydantic import ValidationError
from test_stage35 import app35


def test_commercial_preview(app35, monkeypatch):  # noqa: F811
    from mongomock_motor import AsyncMongoMockClient
    from core import commercial as c
    from routes import tenants as routes
    db = AsyncMongoMockClient().preview
    monkeypatch.setattr(c, "db", db)
    actor = SimpleNamespace(email="admin@example.invalid")
    elevated = AsyncMock(return_value=False)
    monkeypatch.setattr(routes, "mfa_elevated", elevated)
    monkeypatch.setattr(routes, "same_origin", lambda r: True)
    config = c.Catalog(Team=c.Rate(monthly=1000, seat=100, included=1, managed=10, byok=5),
                       gateway="Stripe", tax=1800, commission=500)
    update = c.Update(revision=0, catalog=config, reason="Test pricing")
    for invalid in ({"tax":10001}, {"commission":-1}, {"gateway":"live"}, {"payments":True},
                    {"apiKey":"secret"}, {"Pilot":{"seat":1.5}}):
        with pytest.raises(ValidationError):
            c.Catalog(**invalid)

    async def exercise():
        await db.platform_settings.create_index("key", unique=True)
        assert (await routes.commercial_settings(None, actor)).status_code == 403
        assert (await routes.commercial_update(update, None, actor)).status_code == 403
        elevated.return_value = True
        assert (await routes.commercial_update(update, None, actor)).status_code == 200
        assert (await routes.commercial_update(update, None, actor)).status_code == 409
        assert (await c.settings())["history"][0]["actor"] == actor.email
        org = dict(org_id="one", plan="Team")
        await db.organizations.insert_one(org.copy())
        await db.memberships.insert_many([dict(org_id="one"),dict(org_id="one")])
        for scope, state, own in [("org-one","Completed",False),("org-one","Completed",False),
                                  ("org-one","Completed",True),("org-one","Failed",False),
                                  ("org-one","Unconfirmed",False),("org-two","Completed",False)]:
            await db.usage_events.insert_one(dict(scope=scope, month=c.meter.month(),
                                                cost=100000000, state=state, byok=own))
        q = await c.customer(org, 2)
        assert q["subtotal"] == 1215 and q["tax"] == 219 and q["total"] == 1434
        assert q["pending"] == 1 and not q["payments"]
        assert not {"history","cost","catalog","actor"}.intersection(q)
        report = await c.overview()
        assert report["cost"] == 20 and report["contribution"] == 1195
        for status in ("trial", "cancelled", "suspended"):
            assert (await c.customer(dict(org,subscription=status,trial_end="2099"), 2))["total"] == 0
        monkeypatch.setattr(routes, "same_origin", lambda r: False)
        assert (await routes.commercial_update(update, None, actor)).status_code == 403
    asyncio.run(exercise())


def test_manual_renewal(app35, monkeypatch):  # noqa: F811
    from contextlib import asynccontextmanager
    from mongomock_motor import AsyncMongoMockClient
    from core import subscriptions as plans
    db = AsyncMongoMockClient().contracts
    monkeypatch.setattr(plans, "db", db)
    @asynccontextmanager
    async def lease(key):
        yield
    monkeypatch.setattr(plans.safe, "lease", lease)
    monkeypatch.setattr(plans.Audit, "log", AsyncMock())
    async def get(oid):
        return await db.organizations.find_one({"org_id": oid})
    monkeypatch.setattr(plans.Orgs, "get", get)
    async def exercise():
        await db.organizations.insert_one(dict(org_id="demo",name="demo",plan="Pilot",seats=10,
            limit=500, used=0, month=plans.meter.month(),subscription="active",term_end="2024-01-01T00:00:00+00:00"))
        assert plans.state(await get("demo")) == "expired"
        assert not await plans.reserve_call("demo")
        body = plans.Contract(revision=0,plan="Team",status="active",seats=10,limit=500,
                              schedules=True,reason="Renew pilot",extend_days=30)
        assert await plans.assign("demo", "admin", body) is None
        assert plans.state(await get("demo")) == "active"
        assert await plans.reserve_call("demo")
        assert await plans.assign("demo", "admin", body)
    asyncio.run(exercise())
