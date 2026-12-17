"""In-process API checks with generated records and no provider access."""
import asyncio
import csv
import json
import uuid

from fastapi import Request
import httpx
from mongomock_motor import AsyncMongoMockClient
from test_stage35 import app35


def test_controlled_exports(app35, monkeypatch):
    from core import assets, authz, db, governance, models, analytics, datasets, responsibility, meter
    from core.identity import Identity
    from routes import studio, governance_api
    store = AsyncMongoMockClient().actiontest
    for mod in (assets, authz, db, governance, models, analytics, datasets, responsibility, studio, governance_api):
        monkeypatch.setattr(mod, "db", store, raising=False)

    async def identity(request: Request):
        uid = request.headers["x-test"]
        return Identity(uid, "test", uid+"@example.invalid", True, "user")

    monkeypatch.setitem(app35.dependency_overrides, studio.current_identity, identity)

    async def exercise():
        org, agent, asset = [str(uuid.uuid4()) for _ in range(3)]
        scope = "org-"+org
        await store.organizations.insert_one(dict(org_id=org, name="Test", month=meter.month()))
        for role in ["Owner","Editor","Viewer"]:
            await store.memberships.insert_one(dict(org_id=org,user_id=role,role=role))
        await store.model_registry.insert_one(dict(model_id=assets.DEFAULT_MODEL,status="approved"))
        pin = dict(id=asset,version=1)
        await store.workspaces.insert_one(dict(workspace_id=scope,version=1,saved=True))
        await store.agents.insert_one(dict(workspace_id=scope,version=1,config=dict(agentId=agent,datasetRefs=[pin])))
        await store.assets.insert_one(dict(workspace_id=scope,asset_id=agent,asset_type="agent",name="Test",risk_class="limited",
            autonomy_level=1,lifecycle_status="draft",version=1,operational_status="active",approved_model_ids=[assets.DEFAULT_MODEL]))
        data = dict(name="sample.xlsx",profile=[dict(sheet="Data",columns=[dict(name="Label")])],
                    tables=json.dumps([[["=1+1"]]*6+[["<script>"]]*5]))
        await store.assets.insert_one(dict(workspace_id=scope,asset_id=asset,asset_type="dataset",version=1,
            operational_status="active",approved_versions=[1],revisions=[dict(number=1,content=data)]))
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app35), base_url="https://testserver") as client:
            async def post(role, body, status=200, path="run"):
                response = await client.post("/api/"+path+"?org="+org,json=body,
                                             headers={"origin":"https://testserver","x-test":role})
                assert response.status_code == status, response.text[:200]
                return response.json()

            run = dict(agentId=agent, dataset=pin, input="Count by Label in Data")
            await post("Viewer",run,403)
            await post("Owner",dict(run,action="report.deliver"),403)
            await post("Editor",dict(input="x",action="unknown"),400)
            result = await post("Editor",run)
            spec = dict(format="csv",run=result["executionId"],indices=[0],baseline=1)
            def export(**changes):
                return dict(run,action="report.export",export={**spec,**changes})
            await post("Owner",export(),409)
            await post("Editor",dict(export(),input="Summary"),409)
            await post("Editor",export(indices=[True]),400)
            pending = await post("Editor",export(),403)
            aid = pending["decision"]["approval_id"]
            path = "governance/approvals/"+aid
            await post("Editor",dict(decision="approve"),403,path)
            await post("Owner",dict(decision="approve"),200,path)
            for change in (dict(indices=[1]),dict(format="html"),dict(baseline=None)):
                other = await post("Editor",export(**change),403)
                assert other["decision"]["approval_id"] != aid
            saved = await post("Editor",export())
            rows = list(csv.reader(saved["file"].lstrip("\ufeff").splitlines()))
            assert len(rows)==2 and rows[1][0]=="'=1+1" and rows[1][5]=="1"
            await post("Editor",export(),403)
            record = await store.execution_audit.find_one({"execution_id":saved["executionId"]})
            assert record["capability"]=="report.export" and record["artifact_hash"]
            assert "Count by Label" not in str(record) and "<script>" not in str(record)
            owner = await post("Owner",run)
            html = export(format="html",run=owner["executionId"],indices=[0,1])
            report = (await post("Owner",html))["file"]
            assert "<script>" not in report and "&lt;script&gt;" in report
            async def block(action):
                return await post("Owner",dict(name="Test",effect="DENY",conditions=dict(capability=action)),200,"governance/policies")
            await store.assets.update_one({"asset_id":agent},{"$inc":{"version":1}})
            await post("Owner",html,403)
            await store.assets.update_one({"asset_id":agent},{"$set":{"version":1}})
            await store.assets.update_one({"asset_id":asset},{"$set":{"lifecycle_status":"deprecated"}})
            await post("Owner",html,409)
            await store.assets.update_one({"asset_id":asset},{"$set":{"lifecycle_status":"approved"}})
            renewed = await post("Editor",export(),403)
            await post("Owner",dict(decision="approve"),200,"governance/approvals/"+renewed["decision"]["approval_id"])
            await store.memberships.update_one({"user_id":"Owner"},{"$set":{"suspended":True}})
            await post("Editor",export(),403)
            await store.memberships.update_one({"user_id":"Owner"},{"$set":{"suspended":False}})
            await block("report.export")
            await post("Owner",html,403)
            await post("Owner",run)
            await block("dataset.calculate")
            await post("Owner",run,403)
            await block("dataset.preview")
            for action in ("preview","create","edit"):
                await post("Editor",dict(action=action),403,"datasets")
    asyncio.run(exercise())


def test_report_integrity(app35):
    from core import report_export, governance
    from fastapi import HTTPException
    import pytest

    chart = {"points":[{"label":"B","value":20}], "unit":"%", "note":"source"}
    row = {"result_hash":governance._hash(["original",chart])}
    spec = {"indices":[0], "baseline":None, "format":"csv"}
    with pytest.raises(HTTPException) as error:
        report_export.render(row,spec,"question","changed",chart)
    assert error.value.status_code == 409
    with pytest.raises(HTTPException):
        report_export.render(row,{**spec,"indices":[]},"question","original",chart)


def test_capability_defaults(app35):
    from core import actions, governance
    for key, role, expected in [
        (actions.EXPORT,"Editor","REQUIRE_APPROVAL"),
        (actions.EXPORT,"Owner","MONITOR"),
        (actions.DELIVER,"Owner","DENY"),
        (actions.CALCULATE,"Viewer","DENY"),
        (actions.PREVIEW,"Editor","MONITOR"),
        ("other","Owner","DENY")
    ]:
        decision = governance.Decision()
        actions.apply({"capability":key,"role":role,"resource":{"format":"csv","selected":1,"run":"test"}}, decision)
        assert decision.effect == expected
