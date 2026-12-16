"""Recover only proven dead workers in the same visible Linux PID namespace."""
import os
from functools import lru_cache
from pathlib import Path


def start_ticks(pid):
    # Field 22 follows the parenthesized command, which can itself contain spaces.
    return Path(f"/proc/{pid}/stat").read_text().rsplit(")",1)[1].split()[19]


@lru_cache(maxsize=4)
def identity(pid):
    try:
        return {"pid":pid, "start":start_ticks(pid),
                "namespace":os.readlink("/proc/self/ns/pid"),
                "boot":Path("/proc/sys/kernel/random/boot_id").read_text().strip(),
                "uid":os.geteuid()}
    except (OSError, IndexError, ValueError):
        return None


def owner():
    return identity(os.getpid())


def exited(record):
    here = owner()
    if not here or not isinstance(record,dict) or any(record.get(k)!=here[k] for k in ("namespace","boot","uid")):
        return False
    pid = record.get("pid")
    if type(pid) is not int or pid<=0 or not str(record.get("start","")).isdigit():
        return False
    try:
        os.kill(pid,0)
        return start_ticks(pid) != record["start"]
    except ProcessLookupError:
        return True
    except (OSError, IndexError, ValueError):
        return False


async def recover(database):
    if await database.restore_journal.find_one({"state":"applying"}):
        return
    maintenance = await database.platform_settings.find_one({"key":"maintenance","value.active":True})
    if maintenance:
        value = maintenance["value"]
        if value.get("reason") != "startup usage reconciliation" or not exited(value.get("worker")):
            return
        await database.platform_settings.update_one({"key":"maintenance","value":value},{"$set":{"value.active":False}})
    async for row in database.inflight.find({"expires_at":None,"worker.pid":{"$exists":True}}):
        if exited(row["worker"]):
            await database.inflight.delete_one({"_id":row["_id"],"worker":row["worker"],"expires_at":None})


async def release_orphans(database):
    # Only called inside the drained startup gate, before reconciliation.
    async for row in database.leases.find({"token":{"$ne":None},"worker.pid":{"$exists":True}}):
        if exited(row["worker"]):
            await database.leases.update_one({"_id":row["_id"],"token":row["token"],"worker":row["worker"]},
                                             {"$set":{"token":None},"$unset":{"worker":""}})
