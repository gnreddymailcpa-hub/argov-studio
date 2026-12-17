"""In-process API checks with generated records and no provider access."""
import asyncio
import csv
import json
import uuid

from fastapi import Request
import httpx
from mongomock_motor import AsyncMongoMockClient
from test_stage35 import app35


def test_controlled_exports(app35, monkeypatch):  # noqa: F811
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


def test_report_integrity(app35):  # noqa: F811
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


def test_capability_defaults(app35):  # noqa: F811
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


def test_import_identity(app35, monkeypatch):  # noqa: F811
    """Retries, version decisions and author boundaries use only synthetic data."""
    import base64
    from types import SimpleNamespace
    import pytest
    from fastapi import HTTPException
    from core import datasets, db, library, safe

    store = AsyncMongoMockClient().imports
    for module in (db, library, datasets, safe):
        monkeypatch.setattr(module, "db", store)

    async def inline(fn, *args):
        return fn(*args)
    monkeypatch.setattr(asyncio, "to_thread", inline)

    async def exercise():
        await store.leases.create_index("key", unique=True)

        async def send(action="create", name="Sample.csv", value="001", scope="org-test", user="alice", **kwargs):
            tenant = SimpleNamespace(tenant_id=scope, personal=False, role="Editor")
            ident = SimpleNamespace(user_id=user, email=user+"@example.invalid")
            file = base64.b64encode(f"code,value\n{value},A\n".encode()).decode()
            return await datasets.manage(tenant, ident, dict(action=action, name=name, file=file,
                                                             sheets=["CSV"], **kwargs))

        # Force actual contention at the insert, even with an in-memory driver.
        original = store.assets.insert_one

        async def delayed(*args, **kwargs):
            await asyncio.sleep(0.02)
            return await original(*args, **kwargs)
        monkeypatch.setattr(store.assets, "insert_one", delayed)
        results = await asyncio.gather(send(), send(), send())
        assert sum(bool(r.get("duplicate")) for r in results) == 2
        aid = results[0]["id"]
        assert all(r["id"] == aid for r in results)
        assert await store.assets.count_documents({}) == 1
        same = dict(id=aid, duplicate=True, version=1)
        assert await send(name="renamed.csv", separate=True) == same
        assert await send("edit", id=aid, revision=1) == same
        assert await store.assets.count_documents({"revision": 1, "version": 1}) == 1
        assert (await send(user="bob"))["id"] != aid
        assert (await send(scope="org-other"))["id"] != aid
        # Same counts, headers, filename and data types, different cell.
        choice = (await send(name="sample.CSV", value="002"))["chooseVersion"]
        assert len(choice) == 1 and choice[0]["id"] == aid
        assert choice[0]["version"] == 1 and choice[0]["created"]
        assert await store.assets.count_documents({}) == 3
        await send("edit", id=aid, revision=choice[0]["revision"], value="002")
        assert await send() == same
        assert await send(value="002") == dict(same, version=2)
        with pytest.raises(HTTPException) as stale:
            await send("edit", id=aid, revision=1, value="003")
        assert stale.value.status_code == 409
        history = (await send("list"))["items"][0]["history"]
        assert [r["number"] for r in history] == [1, 2]
        assert all(r["uploadedAt"] and "tables" not in r for r in history)
        assert (await send(value="003", separate=True))["id"] != aid
        await send("deprecate", id=aid, revision=2)
        assert (await send(name="new.csv"))["id"] != aid
        assert not await store.leases.count_documents({"token": {"$ne": None}})
    asyncio.run(exercise())
