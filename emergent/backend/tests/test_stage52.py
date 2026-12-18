"""Exercise the guided designer against server policy without inference."""
from test_stage35 import app35  # noqa: F401
from test_stage45 import pilot  # noqa: F401
from test_stage49 import review


def test_guided_builder_denials(review):  # noqa: F811
    async def check(t):
        body = dict(kind="Builder", input="Draft a weekly returns summary")
        assert (await t.post(body, "Viewer")).status_code == 403
        assert (await t.post(dict(body, agentId=t.aid))).status_code == 400
        await t.act(**t.proposal(0))
        await t.act("approve", "Second")
        assert (await t.post(body)).status_code == 403
    review(check)
