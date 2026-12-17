"""Source and authorization contract tests. The separate pilot drill executes the actual SQL."""
import asyncio
from datetime import datetime, timezone, timedelta
import json
from unittest.mock import AsyncMock
import uuid

from fastapi import HTTPException, Request
import httpx
from mongomock_motor import AsyncMongoMockClient
import pytest
from test_stage35 import app35


def profile(scope):
    cutoff = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    return dict(id="lib_safety", scope=scope, provider="postgres", host="private.invalid",
                port=5432, database="demo", user="restricted", ca="/etc/example.pem",
                study="TEST", snapshot="s1", cutoff=cutoff, label="Safety", version=1,
                subjects=20, events=13, min_cell=4, max_age_hours=24)


ROWS = [("Pilot", 10, 6, 7, "sig1"), ("Reference", 10, 5, 6, "sig2")]


def test_profile_boundaries(app35, monkeypatch):  # noqa: F811
    from core import connections, postgres
    p = profile("org-a")
    assert postgres.valid(p)
    for overrides in ({"host":"/tmp"}, {"password":"bad"}, {"version":True}, {"min_cell":1},
                      {"sql":"custom"}, {"cutoff":"bad"}, {"subjects":100001}, {"ca":""}):
        assert not postgres.valid({**p, **overrides})
    monkeypatch.setenv("ARGOV_CONNECTIONS", json.dumps([p, dict(p, scope="org-b")]))
    assert not connections.profiles("org-a") and not connections.profiles("org-b")


def test_read_fails_closed(app35, monkeypatch):  # noqa: F811
    from core import postgres

    async def exercise():
        p = profile("org-test")
        fetch = AsyncMock(return_value=ROWS)
        monkeypatch.setattr(postgres, "fetch", fetch)
        for hours in (-25, 1):
            cutoff = (datetime.now(timezone.utc)+timedelta(hours=hours)).strftime("%Y-%m-%dT%H:%M:%SZ")
            with pytest.raises(HTTPException, match="stale"):
                await postgres.read(dict(p, cutoff=cutoff), "test")
        fetch.assert_not_called()
        for changes in ({"min_cell":5}, {"events":14}, {"subjects":19}):
            with pytest.raises(HTTPException):
                await postgres.read(dict(p, **changes), "test")
        fetch.return_value = [("Pilot",10,2,7,"a"), ROWS[1]]
        with pytest.raises(HTTPException, match="withheld"):
            await postgres.read(p, "test")
        fetch.side_effect = ValueError("secret-error")
        with pytest.raises(HTTPException) as exc:
            await postgres.read(p, "test")
        assert exc.value.status_code == 503 and "secret" not in exc.value.detail

        async def slow(*_):
            await asyncio.sleep(1)
        monkeypatch.setattr(postgres, "TIMEOUT", .01)
        monkeypatch.setattr(postgres, "fetch", slow)
        with pytest.raises(HTTPException) as exc:
            await postgres.read(p, "test")
        assert exc.value.status_code == 504 and not postgres.LIMIT.locked()
    asyncio.run(exercise())


def test_postgres_agent_and_routes(app35, monkeypatch):  # noqa: F811
    from core import (analytics, assets, authz, connections, datasets, db, governance, instructions,
                      meter, models, postgres, responsibility, routing, workflow)
    from core.identity import Identity
    from routes import studio, governance_api
    store = AsyncMongoMockClient().pilot43
    for module in (analytics, assets, authz, connections, datasets, db, governance, instructions,
                   models, responsibility, routing, studio, governance_api):
        monkeypatch.setattr(module, "db", store, raising=False)
    org, agent = str(uuid.uuid4()), str(uuid.uuid4())
    scope = "org-"+org
    p = profile(scope)
    monkeypatch.setenv("ARGOV_CONNECTIONS", json.dumps([p]))
    monkeypatch.setenv("ARGOV_KEY_LIB_SAFETY", "secret-value")
    fetch = AsyncMock(return_value=ROWS)
    monkeypatch.setattr(postgres, "fetch", fetch)

    async def identity(request: Request):
        uid = request.headers["x-test"]
        return Identity(uid, "test", uid+"@example.invalid", True, "user")

    monkeypatch.setitem(app35.dependency_overrides, studio.current_identity, identity)

    async def exercise():
        await store.organizations.insert_one(dict(org_id=org, name="Test", month=meter.month()))
        for role in ("Owner", "Editor", "Viewer"):
            await store.memberships.insert_one(dict(org_id=org, user_id=role, role=role))
        await store.model_registry.insert_one(dict(model_id=assets.DEFAULT_MODEL, status="approved"))
        await store.workspaces.insert_one(dict(workspace_id=scope, version=1, saved=True))
        await store.assets.insert_one(dict(workspace_id=scope, asset_id=agent, asset_type="agent",
            name="Test", risk_class="limited", autonomy_level=1, lifecycle_status="published", version=1,
            operational_status="active", approved_model_ids=[assets.DEFAULT_MODEL]))
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app35), base_url="https://testserver") as client:
            async def post(role, body, status=200, path="run"):
                reply = await client.post("/api/"+path+"?org="+org, json=body,
                                          headers={"origin":"https://testserver", "x-test":role})
                assert reply.status_code == status, reply.text[:250]
                return reply.json()

            async def change(action, role="Owner", status=200):
                row = (await connections.listing(scope))[p["id"]]
                assert not any(key in str(row) for key in ("private.invalid","secret-value","restricted"))
                return await post(role, dict(action=action, id=p["id"], rev=row["rev"], agentId=agent),
                                  status, "connections")

            await change("grant", "Editor", 403)
            fetch.assert_not_called()
            await change("check")
            await change("grant")
            assert not await connections.listing(scope, agent)
            with pytest.raises(ValueError):
                await connections.run(scope, {"id":p["id"]}, {}, agent)
            listed = await post("Editor", {"action":"list"}, path="datasets")
            item, = listed["items"]
            assert item["kind"] == "postgres" and "private.invalid" not in str(listed)
            pin = dict(id=item["id"], version=1)
            for where, who in ((scope, "other"), ("org-other", agent)):
                with pytest.raises(HTTPException):
                    await datasets.check(where, [pin], agent_id=who)
            await datasets.check(scope, [pin], agent_id=agent)
            snap = dict(nameInput="Analyst", goal="Report", steps=["Count"], datasetRefs=[pin])
            step = dict(type="incidence", value="", dataset=pin)
            review = dict(type="review", value="")
            flows = [dict(nodes=[step]), dict(nodes=[review, step]), dict(nodes=[step, review])]
            assert not workflow.schedulable(flows[0])
            cfg = dict(**snap, agentId=agent, published=snap, flows=flows)
            await store.agents.insert_one(dict(workspace_id=scope, version=1, config=cfg))
            await store.assets.update_one({}, {"$set":dict(published_hash=assets.fingerprint(snap), published_version=1)})
            run = dict(agentId=agent, dataset=pin, input=postgres.QUESTION, mode="published")
            # Stage 46. Only a timed-out read permits one fresh attempt.
            async def delayed(*_):
                raise asyncio.TimeoutError
            before = fetch.await_count
            fetch.side_effect = [asyncio.TimeoutError(), ROWS]
            result = await post("Editor", dict(run, shadow=True))
            assert result["shadow"]["path"] == "timeout_retry" and result["shadow"]["attempts"] == 2
            assert fetch.await_count == before + 2
            fetch.side_effect = delayed
            await post("Editor", dict(run, shadow=True), 504)
            assert fetch.await_count == before + 4
            fetch.side_effect = ValueError("unavailable")
            await post("Editor", dict(run, shadow=True), 503)
            assert fetch.await_count == before + 5
            fetch.side_effect = None

            await post("Viewer", run, 403)
            await post("Owner", dict(run, dataset=dict(pin, version=2)), 409)
            await post("Owner", dict(run, input="List subject IDs"), 400)
            report = await post("Owner", run)
            assert "11 of 20" in report["text"] and p["cutoff"] in report["text"]
            assert (await post("Editor", dict(run, mode="draft")))["text"] == report["text"]
            export = dict(run, action="report.export", export=dict(run=report["executionId"],
                          format="csv", indices=[0,1], baseline=None))
            assert p["cutoff"] in (await post("Owner", export))["file"]
            record = await store.execution_audit.find_one({"execution_id":report["executionId"]})
            assert record["cost_nanousd"] == 0 and record["resource"]["source"] == "postgres"
            assert "sig1" not in str(record) and "Pilot" not in str(record)

            async def route(index, expected=200):
                return await post("Editor", dict(index=index, agentId=agent, version=1), expected, "workflows/run")

            assert (await route(0))["output"] == report["text"]
            await route(2, 400)
            before = fetch.await_count
            waiting = await route(1, 403)
            assert fetch.await_count == before
            aid = waiting["decision"]["approval_id"]
            await post("Owner", {"decision":"approve"}, path="governance/approvals/"+aid)
            assert (await route(1))["output"] == report["text"]
            await route(1, 403)
            assert "Pilot" not in str(await store.routing_runs.find({}).to_list(None))

            fetch.return_value = [(*ROWS[0][:4], "changed"), ROWS[1]]
            await post("Owner", export, 409)
            fetch.return_value = [("Pilot",10,7,7,"small-complement"), ROWS[1]]
            await post("Owner", export, 403)
            await route(0, 403)

            async def revoke_during_query(*_):
                await change("revoke")
                return ROWS
            fetch.side_effect = revoke_during_query
            await post("Owner", run, 409)
            fetch.side_effect = None
            fetch.return_value = [(*ROWS[0][:4], "changed"), ROWS[1]]
            await change("grant", status=409)
            await change("check", status=409)
            fetch.return_value = ROWS
            await change("grant")
            before = fetch.await_count
            await post("Owner", run, 409)
            await post("Owner", export, 409)
            await route(0, 409)
            assert fetch.await_count == before
            await change("disconnect")
            assert not await postgres.catalog(scope)
    asyncio.run(exercise())
