import json
import unittest
from datetime import datetime, timedelta, timezone
from core.publication_status import request_status


class Requests:
    def __init__(self, rows):
        self.rows = rows

    def find(self, query, fields):
        self.query = query
        return self

    async def sort(self, field, direction):
        assert (field, direction) == ("created_at", -1)
        for row in self.rows:
            if all(row[k] == v for k, v in self.query.items() if k != "agent_id"):
                yield row


class PublicationTests(unittest.IsolatedAsyncioTestCase):
    async def test_reload(self):
        draft = {"agentId": "a", "goal": "next"}
        key = lambda obj: json.dumps(obj, sort_keys=True)
        agent = {**draft, "published": {"goal": "old"}, "liveChat": ["private"], "chatRevision": "private-revision"}
        row = dict(tenant_id="org", workspace_id="org", requested_by="user", action="Publish",
                   agent_id="a", input_hash=key(draft), status="pending",
                   expires_at=datetime.now(timezone.utc) + timedelta(days=1))
        async def status(*rows, actor="user"):
            return await request_status(Requests(rows), "org", actor, [agent], key)
        self.assertEqual(await status(row), {"a": "pending"})
        self.assertEqual(await status(row, actor="other"), {})
        self.assertEqual(await status(dict(row, workspace_id="other")), {})
        self.assertEqual(await status(dict(row, status="rejected"), row), {"a": "rejected"})
        self.assertEqual(await status(dict(row, status="used"), row), {})
        self.assertEqual(await status(dict(row, expires_at=datetime(2000, 1, 1))), {"a": "expired"})
        self.assertEqual(await status(dict(row, status="approved")), {"a": "approved"})
        agent["goal"] = "changed"
        self.assertEqual(await status(row), {})
        agent.update(draft, published=draft)
        self.assertEqual(await status(row), {})
