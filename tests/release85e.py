"""Offline synthetic release lifecycle. Run from repository root with PYTHONPATH=backend and mongomock-motor."""
import asyncio
import os
import unittest
from unittest.mock import patch

from fastapi import HTTPException
from mongomock_motor import AsyncMongoMockClient


class ReleaseBootstrap(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        with patch.dict(os.environ, MONGO_URL="mongodb://localhost:27017", DB_NAME="offline"):
            from core import releases
        self.r = releases
        self.db = AsyncMongoMockClient().offline
        self.store = self.db.platform_settings
        self.scope = "org:demo"
        self.key = {"key": "models:" + self.scope}
        await self.store.create_index("key", unique=True)
        self.profile = dict(id="fixture", provider="test", model="fake", ready=True,
                            region="test", fingerprint="a"*64)
        self.pin = dict(agent="demo", version=1)
        await self.db.assets.insert_one(dict(tenant_id=self.scope, asset_type="agent", asset_id="demo"))
        await self.db.memberships.insert_one(dict(org_id="demo", user_id="owner", role="Owner"))
        with patch.object(releases.models, "catalog", return_value={"fixture": self.profile}):
            self.assertTrue(await releases.models.configure(self.scope, "owner",
                dict(id="fixture", agents=["demo"], region="test", revision=0, fingerprint="a"*64),
                database=self.db))
        for obj, name, value in [
            (releases, "options", [self.profile]),
            (releases, "inventory", [dict(digest="b"*64, pin=self.pin)]),
            (releases, "published", self.pin),
            (releases.assets, "get", dict(operational_status="active", risk_class="low",
                                          approved_model_ids=["test:fake"])),
        ]:
            stub = patch.object(obj, name, return_value=value)
            stub.start()
            self.addCleanup(stub.stop)
        self.proposal = releases.Proposal(action="propose", revision=0, routeRevision=1,
            profile="a"*64, pins=["b"*64], category="generative", intendedUse="Offline fixture",
            evaluator="fixture", cohort="fixture", baseline={"score": 50}, threshold=5, reason="Unit test")

    async def change(self, body, actor="owner"):
        return await self.r.change(self.scope, actor, body, database=self.db)

    async def test_route_first(self):
        before = await self.store.find_one(self.key)
        self.assertNotIn("revision", before.get("release", {}))
        self.assertEqual(await self.change(self.proposal), {"revision": 1})
        with self.assertRaises(HTTPException) as stale:
            await self.change(self.proposal)
        self.assertEqual(stale.exception.status_code, 409)
        approve = self.r.Decision(action="approve", revision=1, routeRevision=1, reason="Unit test")
        with self.assertRaises(HTTPException) as own:
            await self.change(approve)
        self.assertEqual(own.exception.status_code, 403)
        self.assertEqual(await self.change(approve, "reviewer"), {"revision": 2})
        doc = await self.store.find_one(self.key)
        self.assertEqual(doc["value"]["revision"], 2)
        self.assertEqual([e["actor"] for e in doc["release"]["history"]], ["owner", "reviewer"])

    async def test_initial_states(self):
        for control in ({}, {"active": None, "pending": None}, {"revision": 0}, None):
            update = {"$unset": {"release": ""}} if control is None else {"$set": {"release": control}}
            await self.store.update_one(self.key, update)
            before = await self.store.find_one(self.key)
            view = await self.r.view(self.scope, "owner", database=self.db)
            self.assertEqual(view["control"]["revision"], 0)
            self.assertEqual(await self.store.find_one(self.key), before)
            self.assertEqual(await self.change(self.proposal), {"revision": 1})

    async def test_compare_and_set(self):
        await self.store.update_one(self.key, {"$set": {"release": {"pending": None}}})
        snapshot = await self.store.find_one(self.key)
        async def save():
            return await self.r.ReleaseStore.replace(self.scope, snapshot, snapshot["value"],
                {"revision": 1}, 1, 0, database=self.db)
        self.assertEqual(sorted(await asyncio.gather(save(), save())), [False, True])
        await self.store.update_one(self.key, {"$set": {"value.revision": 2, "release": {}}})
        self.assertFalse(await save())

    async def test_first_enrollment_and_changed_placeholder(self):
        replace = self.r.ReleaseStore.replace
        await self.store.delete_one(self.key)
        route = {"revision": 0}
        self.assertTrue(await replace(self.scope, {}, route, {"revision": 1}, 0, 0, database=self.db))
        self.assertFalse(await replace(self.scope, {}, route, {"revision": 1}, 0, 0, database=self.db))
        await self.store.update_one(self.key, {"$set": {"release": {"active": None}}})
        snapshot = await self.store.find_one(self.key)
        self.assertFalse(await replace(self.scope, snapshot, route, {"revision": 2}, 0, 1, database=self.db))
        await self.store.update_one(self.key, {"$set": {"release.pending": {"id": "other"}}})
        self.assertFalse(await replace(self.scope, snapshot, route, {"revision": 1}, 0, 0, database=self.db))
        self.assertEqual((await self.store.find_one(self.key))["release"]["pending"]["id"], "other")

    async def test_invalid_states(self):
        for control in (None, {"revision": None}, {"revision": False}, {"active": {"id": "prior"}},
                        {"pending": {"id": "prior"}}, {"history": [{"revision": 3}]}):
            await self.store.update_one(self.key, {"$set": {"release": control}})
            with self.assertRaises(HTTPException) as conflict:
                await self.change(self.proposal)
            self.assertEqual(conflict.exception.status_code, 409)
            self.assertEqual((await self.store.find_one(self.key))["release"], control)


if __name__ == "__main__":
    unittest.main()
