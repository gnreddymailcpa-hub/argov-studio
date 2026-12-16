"""Offline regression tests. Requires mongomock-motor in the test environment only."""
import asyncio
import os
import unittest
from unittest.mock import patch

try:
    from mongomock_motor import AsyncMongoMockClient
except ImportError as exc:
    raise unittest.SkipTest("Install mongomock-motor==0.0.36 for isolated release tests") from exc

class ReleaseChecks(unittest.IsolatedAsyncioTestCase):
    @classmethod
    def setUpClass(cls):
        # Collection must not bind core.db to the offline URI before integration fixtures load.
        global storage, gate, meter, private_history, safe
        with patch.dict(os.environ, MONGO_URL=os.getenv("MONGO_URL", "mongodb://localhost:27017"),
                        DB_NAME=os.getenv("DB_NAME", "argov_offline")):
            from core import db as storage, gate, meter, private_history, safe

    async def asyncSetUp(self):
        self.db = AsyncMongoMockClient().offline
        for module in (storage, safe, meter):
            ctx = patch.object(module, "db", self.db)
            ctx.start()
            self.addCleanup(ctx.stop)
        for collection, key in (("leases", "key"), ("platform_settings", "key"), ("usage_events", "event_id")):
            await self.db[collection].create_index(key, unique=True)

    async def test_overdue_lease(self):
        async with safe.lease("workspace", ttl=-1):
            with self.assertRaises(safe.Busy):
                async with safe.lease("workspace", wait=0):
                    self.fail()
        async with safe.lease("workspace", wait=0):
            pass

    async def test_drain_and_maintenance(self):
        async with gate.request_slot(self.db):
            with self.assertRaises(gate.Locked):
                async with gate.exclusive(self.db, "restore", timeout=0):
                    self.fail()
        async with gate.exclusive(self.db, "restore", timeout=0):
            with self.assertRaises(gate.Locked):
                async with gate.request_slot(self.db):
                    self.fail()
        await self.db.restore_journal.insert_one({"state": "applying"})
        self.assertTrue(await gate.active(self.db))
        self.assertFalse(await gate.unlock(self.db))

    async def test_chat_conflict(self):
        chats = self.db.conversations
        fields = {"draftChat": ["new"]}
        await chats.insert_one(dict(workspace_id="w", agent_id="a", user_id="u", fields=fields))
        async def check(uid, versions):
            return await private_history.validate(chats, "w", uid, {"a": {"draftChat": []}}, versions)
        self.assertFalse(await check("u", {}))
        self.assertFalse(await check("u", {"a": "old"}))
        self.assertTrue(await check("u", {"a": private_history.revision(fields)}))
        self.assertTrue(await check("v", {}))

    async def test_budget_interrupt(self):
        t = await meter.reserve("s", "test", {"input": "hi"}, 20, 10**10)
        with patch.object(meter, "_apply_budget", side_effect=RuntimeError("interruption")):
            with self.assertRaises(RuntimeError):
                await meter.settle(t, dict(input=12, cached=3, output=2), "Completed")
        await meter.reconcile()
        await meter.reconcile()
        row = await self.db.usage_events.find_one({"event_id": t["id"]})
        self.assertEqual(row["cached"], 3)
        self.assertEqual(row["cost"], await meter._refresh_budget())
        self.assertTrue(row["budget_applied"])
        self.assertEqual((await meter.reserve("s", "test", {}, 20, row["cost"]))["status"], 402)

    async def test_adjust_once(self):
        t = await meter.reserve("s", "test", {}, 20, 10**10)
        await meter.settle(t, None, "Unconfirmed")
        async def adjust():
            return await meter.adjust_unconfirmed(t["id"], 10, 4, 2, "ops@example.invalid")
        results = await asyncio.gather(adjust(), adjust())
        self.assertEqual(len(list(filter(bool, results))), 1)
        self.assertEqual(await self.db.audit_log.count_documents({}), 1)
        self.assertEqual(await meter._refresh_budget(), next(filter(bool, results))["cost"])

    async def test_pending_holds(self):
        await self.db.usage_ledgers.insert_one({"pending": {"a": {"cost": 9}, "b": {"cost": 4}}})
        await self.db.usage_events.insert_one({"event_id": "a", "cost": 9})
        self.assertEqual(await meter._refresh_budget(), 13)

    async def test_unsent_vs_unknown(self):
        unsent = await meter.reserve("s", "test", {}, 20, 10**10)
        sent = await meter.reserve("s", "test", {}, 20, 10**10)
        self.assertTrue(await meter.mark_dispatch(sent))
        self.assertFalse(await meter.mark_dispatch(sent))
        await meter.reconcile(stale_ms=-1)
        async def event(ticket):
            return await self.db.usage_events.find_one({"event_id": ticket["id"]})
        self.assertEqual((await event(unsent))["state"], "Cancelled")
        self.assertEqual((await event(unsent))["cost"], 0)
        self.assertEqual((await event(sent))["state"], "Unconfirmed")
