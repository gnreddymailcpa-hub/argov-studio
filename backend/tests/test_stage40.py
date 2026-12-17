import asyncio
import json
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from fastapi import HTTPException
from test_stage35 import app35


def sample():
    return dict(name="sample.xlsx", profile=[
        dict(sheet="ADSL", columns=[dict(name="USUBJID"), dict(name="AGE")]),
        dict(sheet="ADAE", columns=[dict(name="USUBJID")])],
        tables=json.dumps([[["001", 0], ["002", 42], ["003", None]], [["001"], ["001"], ["002"]]]))


def test_analytics(app35):  # noqa: F811
    from core.analytics import calculate
    data = sample()
    assert "2 of 3" in calculate(data, "How many subjects had adverse events?")
    assert "3 matching rows" in calculate(data, "Match ADSL and ADAE on USUBJID")
    assert "mean 21" in calculate(data, "What is the average AGE in ADSL?")
    assert "median 21" in calculate(data, "Summary AGE in ADSL")
    assert "1 missing" in calculate(data, "Missing AGE in ADSL")
    assert "3 rows" in calculate(data, "How many rows in ADAE?")
    for bad in ["Sum USUBJID in ADAE where age > 65", "List records", "Count by AGE in ADSL"]:
        with pytest.raises(HTTPException):
            calculate(data, bad)
    data["tables"] = json.dumps([[["001", "N/A"]], [["002"]]])
    for bad in ["Mean AGE in ADSL", "How many subjects had adverse events?"]:
        with pytest.raises(HTTPException):
            calculate(data, bad)


def test_agent_calculation(app35, monkeypatch):  # noqa: F811
    from mongomock_motor import AsyncMongoMockClient
    from core import analytics, datasets
    from routes import studio as s
    db = AsyncMongoMockClient().offline
    for module in (analytics, datasets, s.gov):
        monkeypatch.setattr(module, "db", db)
    monkeypatch.setattr(s, "run_scope", AsyncMock(return_value=((None, {"role":"Editor"}, "org-x", "x", "x"), None)))
    monkeypatch.setattr(s.models, "active", AsyncMock(return_value=dict(provider="test", model="offline", ready=False, revision=1)))
    decision = s.gov.Decision()
    monkeypatch.setattr(s.gov, "evaluate", AsyncMock(return_value=(decision, None)))
    reserve = AsyncMock()
    monkeypatch.setattr(s.meter, "reserve", reserve)
    pin = dict(id="one", version=1)
    actor = SimpleNamespace(user_id="user", email="user@example.invalid")
    payload = dict(agentId="a", input="Average AGE in ADSL", dataset=pin)

    async def run():
        await db.assets.insert_one(dict(workspace_id="org-x", asset_id="one", asset_type="dataset",
                                        version=2, operational_status="active", approved_versions=[1],
                                        revisions=[dict(number=1, content=sample()), dict(number=2, content={})]))
        await db.workspaces.insert_one(dict(workspace_id="org-x", version=1, saved=True))
        await db.agents.insert_one(dict(workspace_id="org-x", version=1, config=dict(agentId="a",datasetRefs=[pin])))
        result = await s.execute_agent(None, actor, payload)
        assert result.status_code == 200 and "sample.xlsx v1" in json.loads(result.body)["text"]
        assert (await db.execution_audit.find_one({}))["cost_nanousd"] == 0
        assert (await s.execute_agent(None, actor, dict(payload,dataset=dict(id="one",version=2)))).status_code == 409
        pub = dict(snapshot={"datasetRefs":[]}, instructions="", reference="<reference>notes</reference>",
                   tool_permissions={}, hash="test", version=1)
        monkeypatch.setattr(s.instr, "published_config", AsyncMock(return_value=(pub,None)))
        assert (await s.execute_agent(None, actor, dict(payload,mode="published"))).status_code == 409
        pub["snapshot"]["datasetRefs"] = [pin]
        live = dict(payload,mode="published")
        response = await s.execute_agent(None, actor, live)
        assert response.status_code == 200 and "mean 21" in json.loads(response.body)["text"]
        assert (await s.execute_agent(None, actor, dict(live,dataset=dict(id="one",version=2)))).status_code == 409
        assert (await s.execute_agent(None, actor, dict(live,input="List records"))).status_code == 400
        await db.assets.update_one({}, {"$set":{"lifecycle_status":"deprecated"}})
        assert (await s.execute_agent(None, actor, live)).status_code == 409
        assert (await s.execute_agent(None, actor, payload)).status_code == 409
        decision.add("DENY", "Suspended")
        assert (await s.execute_agent(None, actor, live)).status_code == 403
        assert (await s.execute_agent(None, actor, payload)).status_code == 403
        reserve.assert_not_awaited()
    asyncio.run(run())


def test_by_arm(app35):  # noqa: F811
    from core.analytics import calculate
    data = sample()
    data["profile"][0]["columns"].append(dict(name="ARM"))
    data["tables"] = json.dumps([[[i, 30, "A" if i < 5 else "B"] for i in range(10)], [[0],[0],[1],[6]]])
    text = calculate(data, "How many subjects had adverse events by arm?")
    assert "3 of 10" in text and "A · 2 of 5" in text and "B · 1 of 5" in text
    assert calculate(data, "How many subjects had at least one adverse event by treatment arm?") == text
    with pytest.raises(HTTPException):
        calculate(data, "How many subjects had serious adverse events by arm?")
