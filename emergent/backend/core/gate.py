"""Recovery gate: one maintenance lock plus an in-flight request register, shared by the API, database restore and
operator reconciliation. Functions take the database explicitly so offline scripts can gate any target database."""
import asyncio
import uuid
from contextlib import asynccontextmanager
from datetime import datetime, timezone

from pymongo.errors import DuplicateKeyError
from core.process_owner import owner

def pending():
    # Mongo TTL ignores null. Keep compatibility with old workers while upgrading.
    return {"$or": [{"expires_at": None}, {"expires_at": {"$gt": _now()}}]}

# every versioned workspace collection: a restore brings these back together, never a subset (restore checklist)
RESTORE_CONTENT = ["workspaces", "agents", "knowledge_docs", "teams", "custom_skills", "activity_events", "tool_logs", "workspace_activity"]


class Locked(Exception):
    pass


def _now():
    return datetime.now(timezone.utc)


async def active(database) -> bool:
    return bool(await database.platform_settings.find_one({"key": "maintenance", "value.active": True}) or await journal_applying(database))


@asynccontextmanager
async def request_slot(database):
    """Registers an API request; it is refused if maintenance is on before or right after registering."""
    if await active(database):
        raise Locked()
    rid = str(uuid.uuid4())
    await database.inflight.insert_one({"rid": rid, "worker":owner(), "started": _now().isoformat(), "expires_at": None})
    try:
        if await active(database):
            raise Locked()
        yield
    finally:
        await database.inflight.update_one({"rid": rid}, {"$set": {"expires_at": _now()}})  # released; the TTL index removes it


async def journal_applying(database):
    return await database.restore_journal.find_one({"state": "applying"})


async def lock(database, reason):
    """Never assume a paused worker has died based on elapsed time."""
    value = {"active": True, "worker":owner(), "reason": reason, "since": _now().isoformat()}
    try:
        await database.platform_settings.update_one({"key": "maintenance", "value.active": {"$ne": True}}, {"$set": {"value": value}}, upsert=True)
        return
    except DuplicateKeyError:
        raise Locked("Maintenance already active")


async def drain(database, timeout=120):
    loop = asyncio.get_running_loop()
    end = loop.time() + timeout
    while await database.inflight.count_documents(pending()):
        if loop.time() > end:
            raise Locked("requests still running")
        await asyncio.sleep(0.2)


async def unlock(database) -> bool:
    """Never unlocks while a restore journal is still applying: the database may be partially restored."""
    if await journal_applying(database):
        return False
    await database.platform_settings.update_one({"key": "maintenance"}, {"$set": {"value.active": False}})
    return True


@asynccontextmanager
async def exclusive(database, reason, timeout=120):
    await lock(database, reason)
    try:
        await drain(database, timeout)
    except Exception:
        await unlock(database)
        raise
    try:
        yield
    finally:
        await unlock(database)
