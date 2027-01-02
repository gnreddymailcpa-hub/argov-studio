"""Offline only. Mock principals, isolated Mongo storage and stub transport. No provider traffic."""
import asyncio
import json
import os
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace as NS
from unittest.mock import MagicMock, patch

from fastapi import HTTPException
from mongomock_motor import AsyncMongoMockClient

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
sys.modules["core.authz"] = MagicMock()
sys.modules["core.identity"] = MagicMock()
with patch.dict(os.environ, MONGO_URL="mongodb://localhost:1", DB_NAME="offline"):
    from routes import stage82_service as svc, stage82_management as management
    from triallens82 import evaluation85 as ev, safety83
    from core import releases, models, instructions

OID = "00000000-0000-4000-8000-000000000001"
AID = "00000000-0000-4000-8000-000000000002"
PINS = {"OWNER": "owner", "REVIEWER": "reviewer", "SERVICE": "svc"}
SCOPE = "org-" + OID
URL = "https://example.invalid/chat/completions"
PROFILE = dict(workspace=SCOPE, id=ev.policies.PROFILE, model="gpt-5.4-mini",
               provider="openai", url=URL, region="test", keyEnv="EMERGENT_LLM_KEY", billing="managed",
               releaseVersion="test", input=1, cached=1, output=2)
FP = models.digest(PROFILE)


class Checks(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.db = AsyncMongoMockClient().argov_stage82_offline
        db = self.db
        self.params = (db, OID, AID, PINS)
        env = dict(APP_ENV="staging", STUDIO82_MODEL_LIMIT="4", STUDIO82D_BUDGET_USD="1.00",
                   STUDIO82D_RECOVERY_VERIFIED="yes", STUDIO82_BILLING_APPROVED="yes",
                   STUDIO82D_MANAGEMENT_ENABLED="preview", STUDIO85F_EVALUATION="preview",
                   STUDIO82_ORG_ID=OID, STUDIO82_AGENT_ID=AID, STUDIO82_SERVICE_USER_ID="svc",
                   STUDIO82D_OWNER_USER_ID="owner", STUDIO82D_REVIEWER_USER_ID="reviewer",
                   STUDIO82_EXPECTED_DB_NAME=db.name, DB_NAME="isolated", STUDIO82_MANAGED_MODEL_URL=URL,
                   STUDIO82_MODEL_PROFILE=PROFILE["id"], STUDIO82_MODEL_ID=PROFILE["model"],
                   EMERGENT_LLM_KEY="offline", ARGOV_MODELS=json.dumps([PROFILE]))
        self.enterContext(patch.dict(os.environ, env, clear=True))
        self.enterContext(patch.object(ev.policies, "FINGERPRINT", FP))
        self.enterContext(patch("httpx.AsyncClient.post", side_effect=AssertionError("network forbidden")))
        self.post = self.enterContext(patch.object(models, "_post", side_effect=self.respond))
        self.bad = False
        self.rate = 0
        await db.platform_settings.create_index("key", unique=True)
        await db.platform_settings.insert_many([
            dict(key="stage82d:schema", value=dict(status="verified", version="stage82d3")),
            dict(key="stage82d:billing", value=dict(approved_by="owner", cap_nanousd=10**9, attempt_limit=4)),
            dict(key="models:"+SCOPE, release=dict(active=None, pending=None),
                 value=dict(id=PROFILE["id"], agents=[AID], region="test", fingerprint=FP, revision=1))])
        for uid in ("owner", "reviewer"):
            await db.memberships.insert_one(dict(org_id=OID, user_id=uid, role="Owner"))
        for name, effect in ev.policies.EXPECTED.items():
            await db.governance_policies.insert_one(dict(tenant_id=SCOPE, policy_id=name, name=name, priority=100, enabled=True,
                version=2, effect=effect, conditions=dict(role="Editor", capability=name),
                stage82_requester="owner", stage82_reviewer="reviewer"))
        await db.model_registry.insert_one({"model_id":"openai:gpt-5.4-mini","status":"approved"})
        snapshot = dict(management.PROMPT)
        pub = dict(snapshot=snapshot, version=1, hash="test", instructions=instructions.build_prompt(snapshot)[0],
                   tool_permissions={})
        self.pin = releases.pin(AID, pub)
        agent = dict(asset_id=AID, asset_type="agent", version=1, autonomy_level="assisted", tenant_id=SCOPE, lifecycle_status="published", operational_status="active",
                     risk_class="low", approved_model_ids=["openai:gpt-5.4-mini"])
        for obj, name, result in [
            (svc, "identity", (dict(name="test", month="test"), NS(user_id="svc", email="test"), dict(role="Editor"))),
            (svc.instructions, "published_config", (pub, None)), (svc.assets, "get", agent),
            (svc.subscriptions, "reserve_call", True), (svc.subscriptions, "refund_call", None),
            (releases, "inventory", [dict(pin=self.pin, digest=models.digest(self.pin))]),
        ]:
            self.enterContext(patch.object(obj, name, return_value=result))

    async def respond(self, profile, messages, tools, stage82):
        self.assertEqual(profile, PROFILE)
        self.assertEqual(tools, [])
        self.assertEqual(len(messages), 2)
        self.assertEqual(json.loads(messages[1]["content"]), dict(required=list(ev.CASES[self.rate]), optional=["population"]))
        plan = list(ev.CASES[self.rate])
        self.rate += 1
        return NS(response_id="fixture-"+str(self.rate), response_model=getattr(self, "reported", PROFILE["model"]),
                  finish_reason="stop", tool_calls=[], usage=NS(input_tokens=20, output_tokens=10),
                  raw=NS(usage=NS(prompt_tokens_details=NS(cached_tokens=0))),
                  content=json.dumps({"plan": plan[::-1] if self.bad else plan}))

    async def lock(self):
        await ev.command(*self.params, "reviewer", {"threshold": 8}, "Test threshold")
        self.binding = (await ev.read(self.db, OID))["binding"]

    async def run_case(self, i, actor="owner", **extras):
        await ev.command(*self.params, actor, dict(case=i, confirm=True, binding=self.binding, **extras), "Test plan")

    async def test_release(self):
        await self.lock()
        await self.run_case(1)
        self.assertIsNone(ev.evidence(await ev.read(self.db, OID)))
        await self.run_case(2)
        summary = await ev.summary(self.db, OID)
        item = releases.Proposal(action="propose", revision=0, routeRevision=1, reason="Offline",
            profile=FP, pins=[models.digest(self.pin)], **summary["evidence"])
        for bad in [dict(threshold=7), dict(cohort="other"), dict(profile="c"*64), dict(baseline={"score":30})]:
            with self.assertRaises(HTTPException):
                await ev.require_evidence(*self.params, releases.Proposal(**{**item.model_dump(), **bad}))
        await ev.require_evidence(*self.params, item)
        await releases.change(SCOPE, "owner", item, database=self.db)
        decision = releases.Decision(action="approve", revision=1, routeRevision=1, reason="Test approval")
        await ev.require_evidence(*self.params, decision)
        await releases.change(SCOPE, "reviewer", decision, database=self.db)
        self.assertEqual(self.post.await_count, 2)
        self.assertEqual((await self.db.stage82_budget.find_one({}))["attempts"], 2)

    async def test_snapshot_release(self):
        self.reported = "gpt-5.4-mini-2026-03-17"
        await self.test_release()
        for row in (await ev.read(self.db, OID))["results"]:
            self.assertEqual(row["configured_model"], "gpt-5.4-mini")
            self.assertEqual(row["provider_model"], self.reported)
            audit = await self.db.execution_audit.find_one({"event_id": row["audit"]})
            self.assertEqual(audit["provider_model"], self.reported)
            self.assertEqual(audit["model"], "openai:gpt-5.4-mini")

    def test_exact_models(self):
        alias = "gpt-5.4-mini"
        for name in (None, "", [], alias+" ", alias+"-2026-03-18", alias+"-2026-03-17-extra",
                     "gpt-5.4-nano", "openai:"+alias, alias.upper()):
            self.assertFalse(svc.compatible_response_model(alias, name))
        self.assertFalse(svc.compatible_response_model("other", alias))
        receipt = dict(configured_model=alias, model=alias+"-2026-03-17")
        held = svc.safe_outcome(dict(state="HOLD", model=receipt, results={"unsafe": True}))
        self.assertEqual(held["model"], receipt)
        self.assertFalse(held["results"])

    async def test_unknown_snapshot_metered(self):
        self.reported = "gpt-5.4-mini-2099-01-01"
        await self.assert_withheld()
        self.assertFalse((await ev.read(self.db, OID))["results"][0]["passed"])

    async def test_invalid_metered(self):
        self.bad = True
        await self.assert_withheld()

    async def assert_withheld(self):
        await self.lock()
        with self.assertRaises(HTTPException):
            await self.run_case(1)
        self.assertTrue(await self.db.usage_events.find_one({"state": "Completed"}))
        self.assertTrue(await self.db.execution_audit.find_one({"outcome":"withheld"}))
        with self.assertRaises(HTTPException):
            await self.run_case(2)
        self.assertEqual(self.post.await_count, 1)

    async def test_replay(self):
        await self.lock()
        results = await asyncio.gather(self.run_case(1), self.run_case(1), return_exceptions=True)
        self.assertEqual(results.count(None), 1, results)
        self.assertEqual(self.post.await_count, 1)

    async def test_closed(self):
        await self.lock()
        for call in (self.lock(), self.run_case(2), self.run_case(1,"reviewer"), self.run_case(1,"svc"),
                     self.run_case(1, text="unsafe")):
            with self.assertRaises(HTTPException):
                await call
        with patch.dict(os.environ, STUDIO82_ENABLED="preview"):
            with self.assertRaises(HTTPException):
                await self.run_case(1)
        await self.db.governance_policies.update_one({}, {"$set":{"enabled":False}})
        with self.assertRaises(svc.Hold):
            await self.run_case(1)
        self.post.assert_not_called()

    async def test_policy_denial(self):
        await self.lock()
        await self.db.governance_policies.insert_one(dict(tenant_id="platform", policy_id="deny", priority=1,
            effect="DENY", enabled=True, name="stop", version=1, conditions={"capability": "triallens.plan"}))
        with self.assertRaises(HTTPException):
            await self.run_case(1)
        self.assertTrue(await self.db.execution_audit.find_one({"outcome":"denied"}))
        self.post.assert_not_called()

    async def test_control_and_receipt(self):
        await self.lock()
        await self.run_case(1)
        await self.run_case(2)
        evidence = ev.evidence(await ev.read(self.db, OID))
        item = releases.Proposal(action="propose", revision=0, routeRevision=1, reason="Offline",
            profile=FP, pins=[models.digest(self.pin)], **evidence)
        query = {"provider_receipt": "fixture-1"}
        await self.db.execution_audit.update_one(query, {"$set": {"provider_model": "gpt-5.4-mini-2026-03-17"}})
        with self.assertRaises(HTTPException):
            await ev.require_evidence(*self.params, item)
        await self.db.execution_audit.delete_one(query)
        with self.assertRaises(HTTPException):
            await ev.require_evidence(*self.params, item)

    async def test_disabled_and_attempt_limit(self):
        with patch.dict(os.environ, STUDIO85F_EVALUATION=""):
            with self.assertRaises(HTTPException):
                await self.lock()
        with self.assertRaises(svc.Hold):
            await svc.Runtime(dict(ORG_ID=OID), "trial", self.db).init()
        await self.lock()
        await self.db.stage82_budget.insert_one({"_id":"stage82:"+SCOPE, "attempts":2})
        with self.assertRaises(HTTPException):
            await self.run_case(1)
        self.post.assert_not_called()

    async def test_threshold_tampering(self):
        await self.lock()
        await self.db.platform_settings.update_one({"key":ev.key(OID)}, {"$set":{"value.threshold":9}})
        with self.assertRaises(HTTPException):
            await self.run_case(1)
        self.post.assert_not_called()

    async def test_timeout(self):
        await self.lock()
        self.post.side_effect = TimeoutError()
        with self.assertRaises(HTTPException):
            await self.run_case(1)
        self.assertTrue(await self.db.usage_events.find_one({"state":"Unconfirmed"}))
        with self.assertRaises(HTTPException):
            await self.run_case(1)
        self.assertEqual(self.post.await_count, 1)

    def test_order(self):
        for task in ("safety","serious_events","event_count","efficacy","survival","discontinuation"):
            for p in ([task,"quality"], [task,"population"], ["population","quality",task]):
                with self.assertRaises(ValueError):
                    safety83.plan_ids({"plan":p}, [task], ["quality","population"])
            for p in ([task], ["population",task], ["quality","population",task]):
                self.assertEqual(safety83.plan_ids({"plan":p}, [task], ["quality","population"]), p)


if __name__ == "__main__":
    unittest.main()
