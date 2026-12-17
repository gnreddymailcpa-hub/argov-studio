"""Private opt-in handler for verified shadow outcomes. No browser event ingestion."""
from datetime import datetime, timedelta, timezone

from pymongo import ReturnDocument
from pymongo.errors import DuplicateKeyError

from core.content_validation import require
from core.db import new_id
from core.governance import _hash

DAYS = 7
MAX_EVENTS = 100


def now():
    return datetime.now(timezone.utc)


def key(binding, membership):
    # Includes actor, tenant, role, agent/version, mode, pin, metric, policy and planner.
    return _hash(["review-v1", binding, membership])


def public(row):
    if not row:
        return {"enabled": False}
    until = row["expires_at"].replace(tzinfo=timezone.utc)
    return dict(enabled=True, count=row["count"], status=row["status"],
                expiresAt=until.isoformat(), lastAt=row.get("last_at"))


async def active(db, slot):
    return await db.review_memory.find_one({"_id":slot, "expires_at":{"$gt":now()}})


async def manage(db, slot, user_id, action):
    if action == "forget":
        await db.review_memory.delete_one({"_id":slot, "user_id":user_id})
        return public(None)
    if action == "enable":
        start = now()
        # Expired documents may still exist until the next MongoDB TTL sweep.
        await db.review_memory.delete_one({"_id":slot, "expires_at":{"$lte":start}})
        try:
            await db.review_memory.insert_one(dict(_id=slot, user_id=user_id, generation=new_id(),
                expires_at=start+timedelta(days=DAYS), count=0, status="waiting", seen=[]))
        except DuplicateKeyError:
            pass  # Repeated enable must not reset a reference or extend its lifetime.
    return public(await active(db, slot))


async def verified(db, subscription, execution_id, digest):
    """Atomically apply a server-generated event once within the original consent period."""
    slot = subscription["_id"]
    generation = subscription["generation"]
    event = _hash([generation, execution_id])
    fingerprint = _hash([generation, digest])
    for _ in range(4):
        row = await active(db, slot)
        require(row and row["generation"] == generation, "Review memory expired or was removed.", 409)
        if event in row["seen"]:
            return public(row)
        require(row["count"] < MAX_EVENTS, "Review memory is full. Inspect it before clearing.", 409)
        reference = row.get("reference", fingerprint)
        status = "first" if not row["count"] else "stable"
        if reference != fingerprint or row["status"] == "changed":
            status = "changed"  # Never silently accept a new reference after a mismatch.
        updated = await db.review_memory.find_one_and_update(
            {"_id":slot, "generation":generation, "count":row["count"], "seen":{"$ne":event},
             "expires_at":{"$gt":now()}},
            {"$inc":{"count":1}, "$push":{"seen":event},
             "$set":{"reference":reference, "status":status, "last_at":now().isoformat()}},
            return_document=ReturnDocument.AFTER)
        if updated:
            return public(updated)
    require(False, "Concurrent review. Reload the private check status.", 409)
