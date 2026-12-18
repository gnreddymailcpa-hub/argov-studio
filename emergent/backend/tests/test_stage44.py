"""Recovery boundaries. No outbound actions or model requests."""
import asyncio
from datetime import datetime, timedelta, timezone
import uuid

from fastapi import Request
import httpx
from mongomock_motor import AsyncMongoMockClient
import pytest
from test_stage35 import app35


def ref(row):
    return {field: row[field] for field in ("runId","attemptId")}


def test_claim_fencing_and_cancellation():
    from core import recovery as r

    async def exercise():
        database = AsyncMongoMockClient().pilot
        store = database.routing_runs
        args = (store, "event1", "org-one", "requester", "agent", "digest", 0, False, 0)
        first = await r.begin(*args)
        with pytest.raises(r.Conflict):
            await r.begin(*args)
        await r.interrupt(database)
        for params in (("org-two","requester","digest"), ("org-one","other","digest"), ("org-one","requester","edited")):
            with pytest.raises(r.Conflict):
                await r.reclaim(database, ref(first), *params)
        async def race():
            return await r.reclaim(database, ref(first), "org-one", "requester", "digest")
        results = await asyncio.gather(race(),race(),return_exceptions=True)
        second, = [x for x in results if isinstance(x,dict)]
        assert sum(isinstance(x,r.Conflict) for x in results) == 1
        assert second["claimNo"] == 2 and first["runId"] == second["runId"]
        assert second["attemptId"] != first["attemptId"]
        with pytest.raises(r.Conflict):
            await r.transition(store, first, "completed", "completed")
        with pytest.raises(r.Conflict):
            await r.cancel(database, ref(first), "org-one", "requester")
        await r.cancel(database, ref(second), "org-one", "requester")
        with pytest.raises(r.Conflict):
            await r.transition(store, second, "completed", "completed")
        assert (await store.find_one({}))["status"] == "cancelled"
        await r.interrupt(database)
        assert (await store.find_one({}))["status"] == "cancelled"
    asyncio.run(exercise())


def test_restored_and_uncertain_runs_cannot_replay():
    from core import recovery as r

    async def exercise():
        db = AsyncMongoMockClient().pilot
        for i, kind in enumerate([r.ROUTE, r.SIMULATION, r.SIMULATION, r.ROUTE]):
            row = await r.begin(db.routing_runs, str(i), "scope", "user", "a", "d", 0, i==3, 0, kind=kind)
            if i == 2:
                await r.transition(db.routing_runs, row, "dispatching")
        await r.interrupt(db)
        assert [row["status"] async for row in db.routing_runs.find().sort("_id",1)] == [
            "interrupted", "interrupted", "reconciliation", "interrupted"]
        job = await db.routing_runs.find_one({"scheduled":True})
        with pytest.raises(r.Conflict):
            await r.reclaim(db, ref(job), "scope", "user", "d")
        await r.interrupt(db, restored=True)
        assert [row["status"] async for row in db.routing_runs.find().sort("_id",1)] == [
            "restored", "reconciliation", "reconciliation", "restored"]
        async for row in db.routing_runs.find():
            with pytest.raises(r.Conflict):
                await r.reclaim(db, ref(row), "scope", "user", "d")
        row = await db.routing_runs.find_one({"_id":"2"})
        proof = dict(operation="2", definition="d", receipt="synthetic")
        for invalid in ({}, dict(proof, operation="1"), dict(proof, definition="other")):
            with pytest.raises(r.Conflict):
                await r.receipt(db.routing_runs, row, invalid, "operator")
        await r.receipt(db.routing_runs, row, proof, "operator")
        with pytest.raises(r.Conflict):
            await r.receipt(db.routing_runs, row, proof, "operator")
        assert (await db.routing_runs.find_one({"_id":"2"}))["verifiedBy"] == "operator"
    asyncio.run(exercise())


def test_delayed_review_and_identity(app35, monkeypatch):  # noqa: F811
    from core import assets, authz, db, governance, meter, models, responsibility, routing
    from core.identity import Identity
    from routes import studio, governance_api
    store = AsyncMongoMockClient().pilot44
    for mod in (assets,authz,db,governance,models,responsibility,routing,studio,governance_api):
        monkeypatch.setattr(mod, "db", store, raising=False)
    org, agent = str(uuid.uuid4()), str(uuid.uuid4())
    scope = "org-"+org

    async def identity(request: Request):
        uid = request.headers["x-test"]
        return Identity(uid, "test", uid+"@example.invalid", True, "user")

    monkeypatch.setitem(app35.dependency_overrides, studio.current_identity, identity)

    async def exercise():
        await store.organizations.insert_one(dict(org_id=org, name="Test", month=meter.month()))
        for role in ("Owner","Editor","Viewer"):
            await store.memberships.insert_one(dict(org_id=org,user_id=role,role=role))
        await store.model_registry.insert_one(dict(model_id=assets.DEFAULT_MODEL,status="approved"))
        await store.workspaces.insert_one(dict(workspace_id=scope,version=1,saved=True))
        flow = dict(input="private-data",nodes=[dict(type="review",value=""),dict(type="text",value="{{input}}")])
        await store.agents.insert_one(dict(workspace_id=scope,version=1,config=dict(agentId=agent,flows=[flow])))
        await store.assets.insert_one(dict(workspace_id=scope,asset_id=agent,asset_type="agent",name="Test",
            risk_class="limited",autonomy_level=1,lifecycle_status="draft",version=1,
            operational_status="active",approved_model_ids=[assets.DEFAULT_MODEL]))
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app35),base_url="https://testserver") as client:
            async def call(path, body=None, role="Editor", status=200):
                reply = await client.request("GET" if body is None else "POST", "/api/"+path+"?org="+org, json=body,
                                             headers={"origin":"https://testserver","x-test":role})
                assert reply.status_code == status, reply.text[:300]
                return reply.json()

            async def hold(key):
                body = dict(agentId=agent,index=0,version=1,requestId=key)
                held = await call("workflows/run",body,status=403)
                repeat = await call("workflows/run",body,status=409)
                assert held["runId"] == repeat["runId"]
                return ref(held), held["decision"]["approval_id"]

            async def approve(aid):
                await call("governance/approvals/"+aid,dict(decision="approve"),"Owner")

            async def resume(ticket, status, role="Editor"):
                return await call("workflows/run",dict(agentId=agent,index=0,version=1,resume=ticket),role,status)

            ticket, aid = await hold("one")
            await resume(ticket,409)
            await approve(aid)
            visible, = (await call("workflows/control",role="Owner"))["runs"]
            assert not visible.get("canResume") and not visible.get("canCancel")
            await resume(ticket,409,"Owner")
            await resume(ticket,403,"Viewer")
            await store.agents.update_one({}, {"$set":{"config.flows.0.input":"edited"}})
            await resume(ticket,409)
            await store.agents.update_one({}, {"$set":{"config.flows.0.input":"private-data"}})
            result = await resume(ticket,200)
            assert result["runId"] == ticket["runId"] and result["attemptId"] != ticket["attemptId"]
            assert result["output"] == "private-data"
            await resume(ticket,409)
            history = (await call("workflows/control"))["runs"]
            assert len(history)==1 and "private-data" not in str(history) and "definition" not in str(history)
            assert not history[0]["canResume"] and history[0]["claimNo"] == 2
            visible, = (await call("workflows/control",role="Owner"))["runs"]
            assert visible["runId"] == result["runId"] and "user" not in visible
            expired, aid = await hold("two")
            await approve(aid)
            await store.approval_requests.update_one({"approval_id":aid},{"$set":{
                "expires_at":datetime.now(timezone.utc)-timedelta(seconds=1)}})
            await resume(expired,409)
            ticket, aid = await hold("three")
            await approve(aid)
            await store.memberships.update_one({"role":"Owner"},{"$set":{"suspended":True}})
            await resume(ticket,403)
            await store.memberships.update_one({"role":"Owner"},{"$set":{"suspended":False}})
            ticket, aid = await hold("four")
            await call("workflows/cancel",ticket,"Owner",409)
            await call("workflows/cancel",ticket)
            await resume(ticket,409)
            assert (await store.approval_requests.find_one({"approval_id":aid}))["status"] == "invalidated"
            # Hold a worker just after authorization. Interruption and cancellation
            # must both fence the old worker before it can return a result.
            from core import recovery
            original = recovery.transition
            async def race(cancel):
                ticket, aid = await hold("cancel" if cancel else "recover")
                await approve(aid)
                held, release = asyncio.Event(), asyncio.Event()

                async def delayed(collection, row, phase, *args, **kwargs):
                    await original(collection, row, phase, *args, **kwargs)
                    if phase == "executing":
                        held.set()
                        await release.wait()
                with monkeypatch.context() as patch:
                    patch.setattr(recovery, "transition", delayed)
                    task = asyncio.create_task(resume(ticket,409))
                    await asyncio.wait_for(held.wait(),2)
                    live = await store.routing_runs.find_one({"runId":ticket["runId"]})
                    current = ref(live)
                    if cancel:
                        await call("workflows/cancel",current)
                    else:
                        await recovery.interrupt(store)
                    release.set()
                    assert "output" not in await task
                if cancel:
                    await resume(current,409)
                else:
                    done = await resume(current,200)
                    assert done["runId"] == ticket["runId"] and done["output"] == "private-data"
            await race(False)
            await race(True)
            ticket, aid = await hold("five")
            await approve(aid)
            await call("workflows/control",dict(mode="paused",revision=0,retries=1),"Owner")
            await resume(ticket,409)
            assert await store.routing_runs.count_documents({"status":"completed"}) == 2
    asyncio.run(exercise())
