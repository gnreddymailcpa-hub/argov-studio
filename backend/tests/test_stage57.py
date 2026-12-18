"""Team synthesis visibility and independent decisions."""
import asyncio
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

from fastapi import HTTPException
from mongomock_motor import AsyncMongoMockClient
import pytest


def test_review_visibility():
    from core.team_reviews import manage, submit

    async def exercise():
        db = AsyncMongoMockClient(tz_aware=True).stage57
        alice = SimpleNamespace(user_id="a", email="a@example.invalid")
        bob = SimpleNamespace(user_id="b", email="b@example.invalid")
        ticket = await submit(db, "org-first", alice, {"name":"Returns"},
                              {"text":"draft", "plan":["secret"], "contributions":["private"]}, 1)
        assert "secret" not in str(await db.team_reviews.find_one({}))
        assert not (await manage(db, "org-second", "Owner", bob))["items"]
        assert not (await manage(db, "org-first", "Editor", bob))["items"]
        mine, = (await manage(db, "org-first", "Owner", alice))["items"]
        assert not mine["canDecide"] and "text" not in mine
        vote = dict(id=ticket["reviewId"], decision="rejected", digest=mine["digest"])
        for scope, user in [("org-second", bob), ("org-first", alice)]:
            with pytest.raises(HTTPException):
                await manage(db, scope, "Owner", user, vote)
        await manage(db, "org-first", "Owner", bob, vote)
        rejected, = (await manage(db, "org-first", "Owner", alice))["items"]
        assert rejected["status"] == "rejected" and "text" not in rejected
        await db.team_reviews.update_one({}, {"$set":{"status":"pending",
            "expires_at":datetime.now(timezone.utc)-timedelta(seconds=5)}})
        assert not (await manage(db, "org-first", "Owner", bob))["items"]
        with pytest.raises(HTTPException):
            await manage(db, "org-first", "Owner", bob, vote)
    asyncio.run(exercise())
