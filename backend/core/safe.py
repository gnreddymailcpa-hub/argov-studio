"""Safe-update service: short exclusive leases for changes that span several documents (ownership, workspace commit and
registry sync, publication). Only the holder releases. Startup can recover verified local process exits."""
import asyncio
import random
from contextlib import asynccontextmanager
from datetime import datetime, timedelta, timezone

from pymongo.errors import DuplicateKeyError
from core.process_owner import owner

from core.db import db, new_id


class Busy(Exception):
    pass


@asynccontextmanager
async def lease(key: str, ttl: int = 30, wait: float = 15, *, database=None):
    database = db if database is None else database
    token, loop = new_id(), asyncio.get_running_loop()
    deadline = loop.time() + wait
    while True:
        now = datetime.now(timezone.utc)
        try:
            await database.leases.update_one({"key": key, "token": None},
                                       {"$set": {"token": token, "worker": owner(), "review_after": now + timedelta(seconds=ttl)}}, upsert=True)
            break
        except DuplicateKeyError:
            if loop.time() > deadline:
                raise Busy(key)
            await asyncio.sleep(random.uniform(0.01, 0.05))
    try:
        yield token
    finally:
        await database.leases.update_one({"key": key, "token": token}, {"$set": {"token": None, "expires_at": datetime.now(timezone.utc)}})
