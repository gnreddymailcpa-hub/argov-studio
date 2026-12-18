"""Exercise proposed steps through the real routing and approval handlers."""
import pytest
from fastapi import HTTPException
from test_stage35 import app35  # noqa: F401
from test_stage45 import pilot


def test_intents():
    from core.planning import compile_request
    assert compile_request('Route tickets containing "Refund"') == ("priority", "Refund")
    assert compile_request("Please prepare a review handoff.") == ("handoff", None)
    assert compile_request("How many subjects had adverse events by arm?") == ("incidence", None)
    for text in ('Route tickets containing "{{input}}"', "Send the report", "Route urgent tickets and delete", None):
        with pytest.raises(HTTPException):
            compile_request(text)


def test_planned_execution(pilot, monkeypatch):  # noqa: F811
    from core import routing

    async def check(store, post, run):
        monkeypatch.setattr(routing, "db", store)
        body = dict(version=1, agentId=run["agentId"], request="Route urgent tickets")

        async def plan(role="Editor", **changes):
            return await post({**body, **changes}, role, "workflows/plan")

        for role in ("Viewer", "Outsider", "Owner"):
            assert (await plan(role)).status_code in (403, 404)
        assert (await plan(version=2)).status_code == 409
        assert (await plan(agentId="wrong")).status_code == 403
        assert (await plan(nodes=[])).status_code == 400
        question = "Count adverse events by treatment arm"
        assert (await plan(request=question, dataset={"id": "wrong", "version": 1})).status_code == 409
        calc = await plan(request=question, dataset=run["dataset"])
        assert calc.status_code == 200, calc.text
        assert [n["type"] for n in calc.json()["flow"]["nodes"]] == ["review", "incidence"]
        await store.governance_policies.insert_one(dict(tenant_id="platform", policy_id="block-calc",
            enabled=True, conditions={"capability":"dataset.calculate"}, effect="DENY", name="Block", version=1))
        assert (await plan(request=question, dataset=run["dataset"])).status_code == 403
        response = await plan()
        assert response.status_code == 200, response.text
        assert await store.routing_runs.count_documents({}) == 0
        assert await store.approval_requests.count_documents({}) == 0
        flow = response.json()["flow"]
        assert flow["input"] == ""
        flow["input"] = "Urgent: help"
        await store.agents.update_one({}, {"$set": {"config.flows": [flow]}})
        args = dict(agentId=body["agentId"], version=1, index=0)
        held = await post(dict(**args, requestId="plan55"), path="workflows/run")
        assert held.status_code == 403, held.text
        ticket = held.json()
        assert "output" not in ticket
        path = "governance/approvals/"+ticket["decision"]["approval_id"]
        assert (await post(dict(decision="approve"), "Editor", path)).status_code == 403
        assert (await post(dict(decision="approve"), "Owner", path)).status_code == 200
        args["resume"] = {key: ticket[key] for key in ("runId", "attemptId")}
        result = await post(args, path="workflows/run")
        assert result.status_code == 200, result.text
        assert result.json()["output"] == "Priority · Urgent: help"
        assert (await post(args, path="workflows/run")).status_code == 409
        await store.assets.update_one({"asset_type":"agent"}, {"$set":{"operational_status":"suspended"}})
        assert (await plan()).status_code == 403
    pilot(check)
