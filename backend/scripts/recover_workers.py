"""Offline only. Stop every API, scheduler and maintenance process before applying a reviewed plan."""
import argparse
import asyncio
import hashlib
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))


async def inspect(database):
    maintenance = await database.platform_settings.find_one({"key":"maintenance","value.active":True})
    if await database.restore_journal.find_one({"state":"applying"}) or (
        maintenance and maintenance["value"].get("reason") != "startup usage reconciliation"
    ):
        raise RuntimeError("Restore or operator maintenance active. Use its recovery procedure.")
    rows = {}
    for name, criteria in (("leases",{"token":{"$ne":None}}),("inflight",{"expires_at":None})):
        rows[name] = await database[name].find(criteria).sort("_id",1).to_list(None)
    rows["startup"] = maintenance
    raw = json.dumps([database.name,rows],sort_keys=True,default=str).encode()
    return hashlib.sha256(raw).hexdigest(),rows


async def recover(database, approved):
    from core.process_owner import owner, exited
    digest, rows = await inspect(database)
    if digest != approved:
        raise RuntimeError("Recovery plan changed. Inspect again.")
    for row in rows["leases"]+rows["inflight"]+([rows["startup"]["value"]] if rows["startup"] else []):
        worker = row.get("worker") or {}
        if owner() and worker.get("boot")==owner()["boot"] and worker.get("namespace")==owner()["namespace"] and not exited(worker):
            raise RuntimeError("Local worker may still be active.")
    for row in rows["leases"]:
        await database.leases.update_one({"_id":row["_id"],"token":row["token"]},{"$set":{"token":None},"$unset":{"worker":""}})
    for row in rows["inflight"]:
        await database.inflight.delete_one({"_id":row["_id"],"rid":row["rid"],"expires_at":None})
    if rows["startup"]:
        await database.platform_settings.update_one({"key":"maintenance","value":rows["startup"]["value"]},{"$set":{"value.active":False}})
    from core.db import new_id, now_iso
    await database.audit_log.insert_one({"action":"offline_worker_recovery","detail":digest,"scope":"platform",
        "actor":"offline-operator","event_id":new_id(),"time":now_iso()})


async def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply")
    parser.add_argument("--all-workers-stopped",action="store_true")
    args = parser.parse_args()
    from core.db import db
    digest, rows = await inspect(db)
    print(json.dumps(dict(database=db.name,leases=len(rows["leases"]),requests=len(rows["inflight"]),
                          startup=bool(rows["startup"]),plan=digest)))
    if args.apply:
        if not args.all_workers_stopped:
            parser.error("Stop all workers first and confirm with --all-workers-stopped.")
        await recover(db,args.apply)


if __name__=="__main__":
    asyncio.run(main())
