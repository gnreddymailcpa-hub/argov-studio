"""Only an authorized server completion can change private review memory."""
import asyncio
from datetime import timedelta

import pytest
from fastapi import HTTPException

from test_stage35 import app35
from test_stage45 import pilot, workbook


def command(run, operation="status"):
    return dict(run, mode="draft", operation=operation)


def test_private_event_lifecycle(pilot):  # noqa: F811
    from core import shadow

    async def check(store, post, run):
        async def manage(op="status", who="Editor", **changes):
            r = await post({**command(run, op), **changes}, who, "shadow-memory")
            assert r.status_code == 200, r.text
            return r.json()

        assert (await manage()) == {"enabled": False}
        body = dict(run, shadow=True)
        assert not (await post(body)).json()["memory"]["enabled"]
        assert await store.review_memory.count_documents({}) == 0
        initial = await manage("enable")
        assert initial["count"] == 0 and initial["status"] == "waiting"
        assert (await manage("enable")) == initial
        assert (await post(run)).status_code == 200
        assert (await manage()) == initial
        assert (await post(body)).json()["memory"]["status"] == "first"
        result = (await post(body)).json()
        assert result["memory"]["status"] == "stable" and "_outcome" not in result["shadow"]
        assert (await manage())["count"] == 2
        assert not (await manage(who="Owner"))["enabled"]
        assert not (await manage(input=shadow.AGE))["enabled"]
        assert (await manage("enable", "Owner"))["count"] == 0
        assert (await manage("forget")) == {"enabled":False}
        assert (await manage(who="Owner"))["enabled"]
        assert (await post(body)).json()["memory"] == {"enabled":False}
        row = await store.review_memory.find_one({})
        assert set(row) == {"_id","user_id","generation","status","expires_at","count","seen"}
        assert not any(x in str(row) for x in [run["agentId"],run["dataset"]["id"],"ID-",shadow.ARMS,"fixture","Pilot"])
    pilot(check)


def test_changed_result_withheld(pilot):  # noqa: F811
    async def check(store, post, run):
        await post(command(run, "enable"), path="shadow-memory")
        body = dict(run, shadow=True)
        assert (await post(body)).json()["memory"]["status"] == "first"
        first = await store.review_memory.find_one({})
        assert not any(s in str(first) for s in ["Pilot", "Reference", "fixture.xlsx", "ID-", run["input"], "11 of 20"])
        # Simulate altered source contents without a corresponding version bump.
        for case in ("single", "original"):
            await store.assets.update_one({"asset_id":run["dataset"]["id"]},
                                          {"$set":{"revisions.0.content":workbook(case)}})
            result = await post(body)
            assert result.status_code == 409 and "Draft withheld" in result.text
            assert "shadow" not in result.json() and "Pilot" not in result.text
            row = await store.review_memory.find_one({})
            assert row["status"] == "changed" and row["reference"] == first["reference"]
    pilot(check)


def test_duplicate_and_late_events(pilot, monkeypatch):  # noqa: F811
    from core import review_memory as memory
    from scripts.backup import EXCLUDE
    assert "review_memory" in EXCLUDE

    async def check(store, post, run):
        await post(command(run, "enable"), path="shadow-memory")
        row = await store.review_memory.find_one({})
        results = await asyncio.gather(*(memory.verified(store, row, "same", "one") for _ in range(12)))
        assert all(r["count"] == 1 for r in results)
        assert (await memory.verified(store, row, "same", "forged"))["status"] == "first"
        monkeypatch.setattr(memory, "MAX_EVENTS", 1)
        with pytest.raises(HTTPException):
            await memory.verified(store, row, "second", "two")
        await post(command(run, "forget"), path="shadow-memory")
        await post(command(run, "enable"), path="shadow-memory")
        with pytest.raises(HTTPException):
            await memory.verified(store, row, "late", "one")
        fresh = await store.review_memory.find_one({})
        assert fresh["count"] == 0 and fresh["generation"] != row["generation"]
        later = memory.now()+timedelta(days=7, seconds=1)
        monkeypatch.setattr(memory, "now", lambda: later)
        assert (await post(command(run), path="shadow-memory")).json() == {"enabled":False}
        with pytest.raises(HTTPException):
            await memory.verified(store, fresh, "old", "one")
        assert (await post(command(run, "enable"), path="shadow-memory")).json()["count"] == 0
    pilot(check)


def test_read_revocation_and_erasure(pilot):  # noqa: F811
    async def check(store, post, run):
        async def call(body, who="Editor"):
            return await post(body, who, "shadow-memory")

        for role in ["Viewer","outsider"]:
            assert (await call(command(run, "enable"), role)).status_code == 403
        for bad in ({"event":"abc"}, {"executionId":"spoof"}, {"status":"matched"}, {"user_id":"Owner"},
                    {"tools":[]}, {"operation":"verified"}, {"expiresAt":"never"}):
            assert (await call({**command(run), **bad})).status_code == 400
        assert (await call(command(run, "enable"))).status_code == 200
        assert (await call(command(run, "enable"), "Owner")).status_code == 200
        await store.memberships.update_one({"user_id":"Editor"}, {"$set":{"role":"Viewer"}})
        assert (await call(command(run))).status_code == 403
        await store.memberships.update_one({"user_id":"Editor"}, {"$set":{"role":"Editor","created_at":"new"}})
        assert (await call(command(run))).json() == {"enabled":False}
        await store.memberships.delete_one({"user_id":"Editor"})
        assert (await call(command(run))).status_code == 403
        assert (await call({"operation":"forget_all"})).status_code == 200
        assert await store.review_memory.count_documents({"user_id":"Editor"}) == 0
        assert await store.review_memory.count_documents({"user_id":"Owner"}) == 1
        await store.assets.update_one({"asset_id":run["dataset"]["id"]},{"$set":{"approved_versions":[]}})
        assert (await call(command(run), "Owner")).status_code == 409
    pilot(check)


def test_approval_policy_does_not_auto_request(pilot):  # noqa: F811
    async def check(store, post, run):
        policy = dict(name="Review", effect="REQUIRE_APPROVAL", conditions=dict(capability="dataset.calculate"))
        await post(policy, "Owner", "governance/policies")
        for op in ["status","enable"]:
            assert (await post(command(run, op), path="shadow-memory")).status_code == 403
        assert await store.approval_requests.count_documents({}) == 0
        assert await store.review_memory.count_documents({}) == 0
    pilot(check)
