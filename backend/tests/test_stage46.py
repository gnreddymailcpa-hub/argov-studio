"""A complete, verified end state is required for release."""
from test_stage35 import app35
from test_stage45 import pilot


def test_withhold_incomplete_outcome(pilot, monkeypatch):  # noqa: F811
    from core import shadow

    async def exercise(store, post, run):
        body = dict(run, shadow=True)
        direct = (await post(dict(body, input=shadow.AGE))).json()["shadow"]
        assert direct["path"] == "direct" and direct["attempts"] == 1
        grouped = (await post(body)).json()["shadow"]
        assert grouped["path"] == "group_repeated_events" and grouped["attempts"] == 1
        compare = shadow.compare
        for change in (dict(status="partial"), dict(draft=""), dict(checks=[]), dict(plannerVersion=0)):
            monkeypatch.setattr(shadow, "compare", lambda *a: {**compare(*a), **change})
            response = await post(body)
            assert response.status_code == 409 and "Pilot" not in response.text
            evidence = await store.execution_audit.find_one({"execution_id":response.json()["executionId"]})
            assert evidence["outcome"] == "stopped" and evidence["resource"]["attempts"] == 1
    pilot(exercise)
