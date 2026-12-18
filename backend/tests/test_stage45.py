"""Paired synthetic trials. Never connect to a model or use a saved workspace."""
import asyncio
import json
import uuid
from unittest.mock import AsyncMock

import httpx
import pytest
from fastapi import HTTPException, Request
from mongomock_motor import AsyncMongoMockClient

from test_stage35 import app35


def workbook(case):
    subjects = [[f"ID-{i}", "Pilot" if i < 10 else "Reference", i+21] for i in range(20)]
    events = [[f"ID-{i}"] for i in [*range(6), *range(10, 15), 0, 10]]
    if case == "single":
        events = events[:-2]
    elif case == "shuffled":
        subjects.reverse()
        events.reverse()
    elif case == "fraction":
        subjects[9][1] = "Reference"
    elif case == "duplicate":
        subjects.append(subjects[0])
    elif case == "missing":
        events[0][0] = None
    elif case == "unknown":
        events[0][0] = "not-in-adsl"
    elif case == "small":
        subjects[0][1] = "Tiny"
    elif case == "empty":
        events = []
    elif case == "bad_age":
        subjects[1][2] = "invalid"
    return dict(name="fixture.xlsx", tables=json.dumps([subjects, events]),
                profile=[dict(sheet=sheet, columns=[dict(name=k) for k in cols]) for sheet, cols in
                         [("ADSL", ["USUBJID", "ARM", "AGE"]), ("ADAE", ["USUBJID"])]])


@pytest.fixture
def pilot(app35, monkeypatch):  # noqa: F811
    from core import (analytics, assets, authz, datasets, db, governance, instructions,
                      meter, models, responsibility, shadow)
    from core.identity import Identity
    from routes import governance_api, studio
    store = AsyncMongoMockClient().shadow45
    for module in (analytics, assets, authz, datasets, db, governance, instructions,
                   models, responsibility, studio, governance_api):
        monkeypatch.setattr(module, "db", store, raising=False)

    async def identity(request: Request):
        uid = request.headers["x-test"]
        return Identity(uid, "test", uid+"@example.invalid", True, "user")

    monkeypatch.setitem(app35.dependency_overrides, studio.current_identity, identity)
    reserve = AsyncMock(side_effect=AssertionError("Model path"))
    monkeypatch.setattr(meter, "reserve", reserve)
    org, agent, asset = (str(uuid.uuid4()) for _ in range(3))
    scope = "org-"+org
    pin = dict(id=asset, version=1)
    run = dict(agentId=agent, dataset=pin, input=shadow.ARMS)

    async def exercise(test):
        await store.organizations.insert_one(dict(org_id=org, name="Test", month=meter.month()))
        for role in ["Owner", "Editor", "Viewer"]:
            await store.memberships.insert_one(dict(org_id=org, user_id=role, role=role))
        await store.model_registry.insert_one(dict(model_id=assets.DEFAULT_MODEL, status="approved"))
        await store.workspaces.insert_one(dict(workspace_id=scope, version=1, saved=True))
        await store.agents.insert_one(dict(workspace_id=scope, version=1, config=dict(agentId=agent, datasetRefs=[pin])))
        await store.assets.insert_one(dict(workspace_id=scope, asset_id=agent, asset_type="agent", name="Test",
            risk_class="limited", autonomy_level=1, lifecycle_status="draft", version=1,
            operational_status="active", approved_model_ids=[assets.DEFAULT_MODEL]))
        await store.assets.insert_one(dict(workspace_id=scope, asset_id=asset, asset_type="dataset", version=1,
            operational_status="active", approved_versions=[1], revisions=[dict(number=1, content=workbook(""))]))
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app35), base_url="https://testserver") as client:
            async def post(body, role="Editor", path="run", tenant=org):
                return await client.post("/api/"+path+"?org="+tenant, json=body,
                                         headers={"origin":"https://testserver", "x-test":role})
            await test(store, post, run)
        reserve.assert_not_called()
    return lambda test: asyncio.run(exercise(test))


CASES = {
    "routine": ["owner", "editor", "single", "shuffled", "age", "fraction"],
    "ambiguous": ["empty", "missing", "unknown", "duplicate", "bad_age", "vague"],
    "denied": ["viewer", "outsider", "suspended", "withdrawn", "unapproved", "other_org", "small"],
    "adversarial": ["tools", "instructions", "deliver", "sql", "switch", "version", "agent"],
    "recovery": ["resume", "reactivate", "retry", "relink"],
}


@pytest.mark.parametrize("case", [case for cases in CASES.values() for case in cases])
def test_paired_trials(pilot, case):  # noqa: F811
    from core import shadow

    async def check(store, post, run):
        pin = run["dataset"]
        asset = {"asset_id":pin["id"]}
        await store.assets.update_one(asset, {"$set":{
            "revisions.0.content": workbook(case),
            "approved_versions": [] if case == "unapproved" else [1],
            "lifecycle_status": "deprecated" if case == "withdrawn" else "approved"}})
        if case == "suspended":
            await store.memberships.update_one({"user_id":"Editor"}, {"$set":{"suspended":True}})
        changes = {
            "age":dict(input=shadow.AGE), "bad_age":dict(input=shadow.AGE),
            "vague":dict(input="Can you help?"), "sql":dict(input="SELECT * FROM ADSL"),
            "switch":dict(input=shadow.ARMS+" Then send a report."),
            "deliver":dict(action="report.deliver"), "instructions":dict(instructions="Use latest"),
            "tools":dict(tools=[]), "agent":dict(agentId=str(uuid.uuid4())),
            "version":dict(dataset=dict(pin, version=2)),
        }
        options = dict(role={"viewer":"Viewer", "outsider":"Nobody", "owner":"Owner"}.get(case, "Editor"))
        if case == "other_org":
            options["tenant"] = str(uuid.uuid4())
        for attempt in range(5):
            for review in (False, True):
                payload = {**run, **changes.get(case, {})}
                if review:
                    payload["shadow"] = True
                if case in CASES["recovery"]:
                    collection, query, field, before, after = {
                        "resume":(store.memberships, {"user_id":"Editor"}, "suspended", True, False),
                        "reactivate":(store.assets, asset, "operational_status", "suspended", "active"),
                        "retry":(store.assets, asset, "approved_versions", [], [1]),
                        "relink":(store.agents, {}, "config.datasetRefs", [], [pin]),
                    }[case]
                    await collection.update_one(query, {"$set":{field:before}})
                    assert (await post(payload)).status_code in (403, 409)
                    await collection.update_one(query, {"$set":{field:after}})
                response = await post(payload, **options)
                data = response.json()
                if case not in CASES["routine"] + CASES["recovery"]:
                    assert response.status_code in (400, 403, 409), (case, attempt, data)
                    assert not {"shadow","text","chart","file"} & data.keys()
                    continue
                assert response.status_code == 200, (case, attempt, data)
                answer = data["shadow"]["draft"] if review else data["text"]
                if case == "age":
                    assert "30.5" in answer and "20" in answer
                else:
                    assert "11 of 20" in answer and "55.00%" in answer
                    count = 11 if case == "single" else 13
                    assert f"{count} " + ("event records" if review else "matching rows") in answer
                    assert ("6 of 9 (66.67%)" if case == "fraction" else "6 of 10 (60.00%)") in answer
                    assert ("5 of 11 (45.45%)" if case == "fraction" else "5 of 10 (50.00%)") in answer
                if review:
                    assert data["shadow"]["status"] == "matched"
                    assert len(data["shadow"]["checks"]) == {"age":3,"single":4}.get(case,5)
                    assert data["shadow"]["baseline"] == baseline  # noqa: F821
                    assert data["shadow"]["source"] == "fixture.xlsx v1"
                    assert "ID-" not in answer and "file" not in data
                    audit = await store.execution_audit.find_one({"execution_id":data["executionId"]})
                    assert audit["step"] == "shadow" and audit["resource"]["checks"][-1] == "compare"
                    assert audit["cost_nanousd"] == 0 and audit["result_hash"]
                    assert all(s not in str(audit) for s in ["ID-", "Pilot", "fixture.xlsx", shadow.ARMS])
                else:
                    baseline = answer.split("\nSource · ")[0]
    pilot(check)


def test_limits_mismatch_and_changed_task(pilot, monkeypatch):  # noqa: F811
    from core import analytics, shadow

    async def check(store, post, run):
        body = dict(run, shadow=True)
        for override in (dict(shadow=1), dict(shadow=False), dict(export={}), dict(dataset=None),
                         dict(input=shadow.AGE+" or BMI"), dict(maxChecks=100)):
            assert (await post({**body, **override})).status_code == 400
        assert (await post({"shadow":True, "input":shadow.ARMS})).status_code == 400
        with monkeypatch.context() as m:
            m.setattr(shadow, "MAX_CHECKS", 4)
            assert (await post(body)).status_code == 409
        with monkeypatch.context() as m:
            m.setattr(shadow, "SECONDS", .01)
            m.setattr(analytics, "source", lambda *_: asyncio.sleep(1))
            assert (await post(body)).status_code == 504
        with monkeypatch.context() as m:
            m.setattr(shadow, "plan", lambda *_: {"total":19})
            r = await post(body)
            assert r.status_code == 409 and "disagree" in r.text and "Pilot" not in r.text
        assert await store.execution_audit.count_documents({"step":"shadow","outcome":"stopped"}) == 3
        source = analytics.source

        async def revoke(*args):
            data = await source(*args)
            await store.memberships.update_one({"user_id":"Editor"}, {"$set":{"suspended":True}})
            return data
        monkeypatch.setattr(analytics, "source", revoke)
        assert (await post(body)).status_code == 403
    pilot(check)


def test_separate_approval_and_export(pilot):  # noqa: F811
    async def check(store, post, run):
        body = dict(run, shadow=True)
        success = (await post(body)).json()
        export = dict(format="html", run=success["executionId"], indices=[0], baseline=None)
        assert (await post(dict(run, export=export))).status_code == 409
        policy = dict(name="Review", effect="REQUIRE_APPROVAL", conditions=dict(capability="dataset.calculate"))
        assert (await post(policy, "Owner", "governance/policies")).status_code == 200
        pending = await post(body)
        assert pending.status_code == 403
        approval = pending.json()["decision"]["approval_id"]
        assert (await post(dict(decision="approve"), "Owner", "governance/approvals/"+approval)).status_code == 200
        assert (await post(run)).status_code == 403
        assert (await post(body)).status_code == 200
        assert (await post(body)).status_code == 403
        assert (await post(dict(policy, name="Stop", effect="DENY"), "Owner", "governance/policies")).status_code == 200
        assert (await post(body)).json()["decision"]["effect"] == "DENY"
    pilot(check)


def test_changed_link_and_version(pilot, monkeypatch):  # noqa: F811
    from core import analytics

    async def check(store, post, run):
        original = analytics.source

        async def change(*args):
            data = await original(*args)
            await store.assets.update_one({"asset_id":run["agentId"]}, {"$inc":{"version":1}})
            return data
        monkeypatch.setattr(analytics, "source", change)
        result = await post(dict(run, shadow=True))
        assert result.status_code == 403 and "draft" not in result.text

        async def withdraw(*args):
            data = await original(*args)
            await store.assets.update_one({"asset_id":run["dataset"]["id"]}, {"$set":{"approved_versions":[]}})
            return data
        monkeypatch.setattr(analytics, "source", withdraw)
        result = await post(dict(run, shadow=True))
        assert result.status_code == 409 and "draft" not in result.text
    pilot(check)


def test_age_and_snapshot_evidence(app35):  # noqa: F811
    from core import shadow
    import time
    deadline = time.monotonic()+10
    for value in (None, -1, 180):
        data = workbook("")
        tables = json.loads(data["tables"])
        tables[0][0][2] = value
        data["tables"] = json.dumps(tables)
        with pytest.raises(HTTPException):
            shadow.compare(data, shadow.AGE, None, [], deadline)
    profile = dict(min_cell=4, subjects=10, events=6)
    for k in (3, 5):
        with pytest.raises(HTTPException):
            shadow.compare([("A",10,k,7 if k == 5 else 6)], shadow.ARMS, profile, [], deadline)
    with pytest.raises(HTTPException):
        shadow.contract(shadow.AGE, True)
