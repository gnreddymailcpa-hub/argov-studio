"""Synthetic organization, in-process HTTP, no credentials or model calls."""
import json
from types import SimpleNamespace
from unittest.mock import AsyncMock

import httpx
import pytest
from test_stage35 import app35
from test_stage45 import pilot


@pytest.fixture
def review(pilot, app35, monkeypatch):  # noqa: F811
    from core import assets, knowledge, meter, models, releases, subscriptions

    def execute(case):
        async def test(store, post, run):
            monkeypatch.setattr(knowledge, "db", store)
            org = (await store.organizations.find_one({}))["org_id"]
            scope, aid = "org-"+org, run["agentId"]
            profiles = [dict(workspace=scope, id=k, provider="fixture", region="lab", billing="local",
                             model="example-"+k, releaseVersion="build-"+k, input=0, output=0, cached=0,
                             url="http://127.0.0.1:9876/"+k) for k in ["a", "b"]]
            for profile in profiles:
                await store.model_registry.insert_one(dict(model_id="fixture:"+profile["model"], status="approved"))
            monkeypatch.setenv("ARGOV_MODELS", json.dumps(profiles))
            monkeypatch.delenv("ARGOV_ROUTE_ALLOWLIST", raising=False)
            await store.platform_settings.create_index("key", unique=True)
            await store.memberships.insert_one(dict(org_id=org, user_id="Second", role="Owner"))
            snap = dict(goal="private prompt", skills=[dict(name="read", body="private skill")])
            await store.assets.update_one(dict(asset_id=aid), {"$set":dict(tenant_id=scope,
                lifecycle_status="published", published_hash=assets.fingerprint(snap), published_version=1)})
            await store.agents.update_one({}, {"$set":{"config.published":snap}})
            initial = await releases.view(scope, "Owner")

            def proposal(index=0):
                return dict(action="propose", pins=[initial["agents"][0]["digest"]],
                            profile=initial["profiles"][index]["fingerprint"],
                            evaluator="quality-v3", cohort="test-1", category="generative",
                            intendedUse="Summarize fictional invoices", threshold=5, baseline={"score":90})

            async def act(action, who="Owner", expect=200, **fields):
                doc = await releases.read(scope)
                data = dict(revision=doc.get("release", {}).get("revision", 0),
                            routeRevision=doc.get("value", {}).get("revision", 0), reason="Synthetic test", action=action)
                r = await post({**data, **fields}, who, "governance/releases")
                assert r.status_code == expect, r.text

            async def get(path="releases", role="Owner", expected=200):
                async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app35), base_url="https://testserver") as c:
                    r = await c.get("/api/governance/"+path+"?org="+org+"&evidence=true", headers={"x-test":role})
                    assert r.status_code == expected, r.text
                    return r.json()

            await case(SimpleNamespace(store=store, post=post, run=run, act=act, get=get, aid=aid, scope=scope, initial=initial,
                                       proposal=proposal, models=models, meter=meter, subscriptions=subscriptions,
                                       chat=dict(agentId=aid, mode="published", input="private question")))
        pilot(test)
    return execute


def test_roles_and_freshness(review):
    async def check(t):
        for role in ["Editor", "Viewer"]:
            await t.get(role=role, expected=403)
            await t.act(**t.proposal(), who=role, expect=403)
        await t.act(**t.proposal(), actor="Second", expect=422)
        await t.act(**{**t.proposal(), "pins":["0"*64]}, expect=409)
        await t.act(**t.proposal())
        assert not (await t.get())["independent"] and (await t.get(role="Second"))["independent"]
        await t.act("approve", expect=403)
        await t.act("approve", "Second", revision=0, expect=409)
        await t.store.memberships.update_one(dict(user_id="Owner"), {"$set":dict(suspended=True)})
        await t.act("approve", "Second", expect=409)
        await t.store.memberships.update_one(dict(user_id="Owner"), {"$set":dict(suspended=False)})
        await t.store.assets.update_one(dict(asset_id=t.aid), {"$set":dict(published_version=2)})
        await t.act("approve", "Second", expect=409)
        await t.act("reject", "Second")
        assert "active" not in (await t.get())["control"]
        assert (await t.models.active(t.scope))["id"] == "default"
    review(check)


def test_drift_and_rollback(review, monkeypatch):
    async def check(t):
        for i in [0, 1]:
            await t.act(**t.proposal(i))
            await t.act("approve", "Second")
        await t.act("approve", "Second", expect=409)
        assert (await t.models.active(t.scope))["id"] == "b"
        profile = t.models.catalog(t.scope)["a"]
        assert not await t.models.configure(t.scope, "Owner", dict(**profile, agents=[t.aid], revision=2))
        sample = dict(cohort="test-1", evaluator="quality-v3")
        await t.act("observe", **sample, observed=dict(score=86))
        assert not (await t.get())["control"]["blocked"]
        await t.act(**t.proposal(1))
        await t.act("observe", **sample, observed=dict(score=85))
        await t.act("observe", **sample, observed=dict(score=99))
        state = (await t.get())["control"]
        assert state["blocked"] and state["pending"] is None
        assert (await t.post(t.chat)).status_code == 403
        local = await t.post(t.run)
        assert local.status_code == 200, local.text
        await t.act("rollback")
        await t.act("approve", expect=403)
        monkeypatch.setenv("ARGOV_ROUTE_ALLOWLIST", json.dumps({t.scope:["b"]}))
        await t.act("approve", "Second", expect=409)
        monkeypatch.delenv("ARGOV_ROUTE_ALLOWLIST")
        await t.act("approve", "Second")
        assert (await t.models.active(t.scope))["id"] == "a"
        state = (await t.get())["control"]
        assert not state["blocked"] and not state["previous"]
        assert state["history"][-1]["kind"] == "rollback"
        await t.act("rollback", expect=409)
        assert (await t.post({**t.chat, "mode":"draft"})).status_code == 403
        await t.store.assets.update_one(dict(asset_id=t.aid), {"$set":dict(published_version=2)})
        assert (await t.post(t.chat)).status_code == 403
    review(check)


@pytest.mark.parametrize("metric", ["calibration", "groups"])
def test_predictive(review, metric):
    async def check(t):
        baseline = dict(score=91, calibration=4, groups=[dict(label="X", score=88), dict(label="Y", score=92)])
        body = {**t.proposal(), "category":"predictive"}
        await t.act(**body, expect=422)
        body["baseline"] = baseline
        await t.act(**body)
        await t.act("approve", "Second")
        sample = dict(evaluator="quality-v3", cohort="test-1")
        await t.act("observe", observed={"score":True}, **sample, expect=422)
        await t.act("observe", observed={"score":92}, **sample, expect=409)
        await t.act("observe", observed=baseline, evaluator="v4", cohort="test-1", expect=409)
        if metric == "calibration":
            baseline["calibration"] += 5
        else:
            baseline["groups"][1]["score"] -= 5
        await t.act("observe", observed=baseline, **sample)
        state = (await t.get())["control"]
        assert state["blocked"] and state["last"]["worst"] == 5
    review(check)


def test_model_dispatch_and_withholding(review, monkeypatch):
    async def check(t):
        await t.act(**t.proposal())
        await t.act("approve", "Second")
        for target, fn, result in [(t.meter, "reserve", {"id":"ticket"}), (t.meter, "settle", {}),
                                    (t.meter, "mark_dispatch", True), (t.subscriptions, "reserve_call", True)]:
            monkeypatch.setattr(target, fn, AsyncMock(return_value=result))
        response = SimpleNamespace(content="synthetic answer", tool_calls=[])
        monkeypatch.setattr(t.models, "send", AsyncMock(return_value=response))
        r = await t.post(t.chat)
        assert r.status_code == 200 and r.json()["text"] == response.content, r.text
        evidence = await t.get("reviews")
        record = evidence["latestExecutions"][0]["release_evidence"]
        assert record["release"] == evidence["releaseControl"]["active"]["id"]
        assert record["pin"] == t.initial["agents"][0]["pin"]
        assert all(s not in json.dumps(evidence) for s in ["private prompt", "private skill", "private question",
                                                             "127.0.0.1", response.content])

        async def pause(*args):
            await t.act("observe", evaluator="quality-v3", cohort="test-1", observed=dict(score=70))
            return response
        monkeypatch.setattr(t.models, "send", pause)
        r = await t.post(t.chat)
        assert r.status_code == 409 and response.content not in r.text
        assert t.meter.settle.await_count == 2
    review(check)


def test_adding_an_agent_needs_fresh_release(review):
    async def check(t):
        from core import assets
        await t.act(**t.proposal())
        await t.act("approve", "Second")
        other = "new-agent"
        snap = {"goal":"New instructions"}
        await t.store.assets.insert_one(dict(workspace_id=t.scope, tenant_id=t.scope, asset_id=other,
            asset_type="agent", name="New agent", version=1, operational_status="active", lifecycle_status="draft",
            risk_class="limited", autonomy_level="L1", approved_model_ids=[assets.DEFAULT_MODEL]))
        profile = t.models.catalog(t.scope)["a"]
        body = dict(**profile, revision=1, agents=[other])
        assert not await t.models.configure(t.scope, "Owner", body)
        assert await t.models.configure(t.scope, "Owner", dict(body, agents=[t.aid, other]))
        await t.store.agents.insert_one(dict(workspace_id=t.scope, version=1, config=dict(agentId=other, published=snap)))
        await t.store.assets.update_one(dict(asset_id=other), {"$set":dict(lifecycle_status="published",
                                           published_hash=assets.fingerprint(snap), published_version=1)})
        assert (await t.post(dict(t.chat, agentId=other))).status_code == 403
        pins = [entry["digest"] for entry in (await t.get())["agents"]]
        await t.act(**{**t.proposal(), "pins":pins})
        await t.act("approve", "Second")
        proof = next(p for p in (await t.get())["control"]["active"]["pins"] if p["agent"] == other)
        from core import releases
        assert await releases.check(dict(asset_id=other, tenant_id=t.scope, request_pin=proof,
                                         mode="published"), await t.models.active(t.scope))
    review(check)


def test_stale_profile_and_cross_tenant(review, monkeypatch):
    async def check(t):
        import uuid
        other = str(uuid.uuid4())
        r = await t.post(dict(**t.proposal(), revision=0, routeRevision=0, reason="Test"),
                         "Owner", "governance/releases", other)
        assert r.status_code == 403
        await t.act(**t.proposal())
        import os
        profiles = json.loads(os.environ["ARGOV_MODELS"])
        profiles[0]["releaseVersion"] = "new-provider-build"
        monkeypatch.setenv("ARGOV_MODELS", json.dumps(profiles))
        await t.act("approve", "Second", expect=409)
        assert (await t.models.active(t.scope))["id"] == "default"
    review(check)


def test_skill_change_and_fresh_evaluation(review):
    async def check(t):
        from core import assets
        await t.act(**t.proposal())
        await t.act("approve", "Second")
        await t.act("observe", evaluator="quality-v3", cohort="test-1", observed=dict(score=70))
        changed = {"skills":[{"name":"read","body":"new skill"}], "goal":"private prompt"}
        await t.store.agents.update_one({}, {"$set":{"config.published":changed}})
        await t.store.assets.update_one(dict(asset_id=t.aid), {"$set":dict(published_hash=assets.fingerprint(changed))})
        current = (await t.get())["agents"][0]
        assert current["pin"]["skills"] != t.initial["agents"][0]["pin"]["skills"]
        await t.act(**t.proposal(), expect=409)
        await t.act(**{**t.proposal(), "pins":[current["digest"]], "evaluator":"quality-v4"})
        assert (await t.get())["control"]["blocked"]
        await t.act("approve", "Second")
        state = (await t.get())["control"]
        assert state["active"]["evaluator"] == "quality-v4" and not state["blocked"]
        assert not state["previous"]
    review(check)


def test_stale_write_cannot_override_review(review, monkeypatch):
    async def check(t):
        from core.db import ReleaseStore
        await t.act(**t.proposal())
        replace = ReleaseStore.replace

        async def interleave(scope, doc, route, state, route_revision, revision):
            monkeypatch.setattr(ReleaseStore, "replace", staticmethod(replace))
            await t.act("reject", "Owner")
            return await replace(scope, doc, route, state, route_revision, revision)

        monkeypatch.setattr(ReleaseStore, "replace", staticmethod(interleave))
        await t.act("approve", "Second", expect=409)
        state = (await t.get())["control"]
        assert state["history"][-1]["action"] == "reject" and not state.get("active")
        assert (await t.models.active(t.scope))["id"] == "default"
    review(check)


def test_unregistered_and_restricted_profiles(review):
    async def check(t):
        await t.act(**t.proposal())
        await t.store.model_registry.update_one({"model_id":"fixture:example-a"}, {"$set":{"status":"restricted"}})
        await t.store.model_registry.delete_one({"model_id":"fixture:example-b"})
        assert not (await t.get())["profiles"]
        await t.act("approve", "Second", expect=409)
        assert (await t.models.active(t.scope))["id"] == "default"
    review(check)
