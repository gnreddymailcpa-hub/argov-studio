"""Restore a backup folder into a target database after verifying checksums.
Default target is a separate verification database. Restoring into the live DB requires --target <DB_NAME> --force.
Safety after any restore:
  - Collections missing from an older backup are emptied, never left stale.
  - Admin MFA sessions are revoked, and unconsumed approvals are invalidated so a restored grant cannot run.
  - The schema, indexes and R1 migration are applied so older backups get assets with their original IDs.
  - Into the live DB: current MFA secrets and recovery state are kept, not rolled back. Members or invites removed
    since the backup are not re-added unless --accept-access-changes is given.
Usage: python scripts/restore.py /app/backups/argov-<stamp> [--target argov_restore_check] [--force] [--accept-access-changes]"""
import argparse, asyncio, gzip, hashlib, json, os, sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from dotenv import load_dotenv
load_dotenv(Path(__file__).resolve().parent.parent / ".env")
from bson import json_util  # noqa: E402
from motor.motor_asyncio import AsyncIOMotorClient  # noqa: E402

KEEP_LIVE = {"admin_mfa", "rate_limits"}  # security state is never rolled back on a live restore


def access_keys(docs, kind):
    return {(d["org_id"], d.get("user_id") or d.get("email")) if kind == "memberships" else (d["org_id"], d.get("code")) for d in docs}


async def main(folder, target, force, accept_access):
    live = target == os.environ["DB_NAME"]
    folder = Path(folder)
    manifest = json.loads((folder / "manifest.json").read_text())
    payloads = {}
    for name, meta in manifest["collections"].items():
        raw = gzip.decompress((folder / f"{name}.json.gz").read_bytes())
        if hashlib.sha256(raw).hexdigest() != meta["sha256"]:
            raise SystemExit(f"Checksum mismatch in {name}. Restore aborted; nothing written.")
        payloads[name] = json_util.loads(raw)
    tdb = AsyncIOMotorClient(os.environ["MONGO_URL"])[target]
    present = [n for n in await tdb.list_collection_names() if not n.startswith("system.")]
    existing = [n for n in present if await tdb[n].estimated_document_count()]
    if existing and not force:
        raise SystemExit(f"Target {target} is not empty ({', '.join(existing)}). Use --force to replace it.")
    if live:
        for kind in ("memberships", "invites"):
            regained = access_keys(payloads.get(kind, []), kind) - access_keys(await tdb[kind].find({}).to_list(None), kind)
            if regained and not accept_access:
                raise SystemExit(f"Backup would re-add {len(regained)} {kind} removed since it was taken. Nothing written. "
                                 "Review them, then re-run with --accept-access-changes.")
    result = {}
    for name in sorted(set(present) | set(payloads)):
        if live and name in KEEP_LIVE:
            continue
        await tdb[name].delete_many({})  # also empties collections an older backup does not contain
        docs = payloads.get(name, [])
        if docs:
            await tdb[name].insert_many(docs)
        result[name] = await tdb[name].count_documents({})
        if name in payloads and result[name] != manifest["collections"][name]["count"]:
            raise SystemExit(f"Count mismatch after restoring {name}.")
    stamp = datetime.now(timezone.utc).isoformat()
    revoked = (await tdb.admin_sessions.update_many({"revoked": False}, {"$set": {"revoked": True, "revoked_reason": "database restore"}})).modified_count
    invalid = (await tdb.approval_requests.update_many({"status": {"$in": ["pending", "approved"]}},
                                                       {"$set": {"status": "invalidated", "invalidated_reason": "database restore", "invalidated_at": stamp}})).modified_count
    os.environ["DB_NAME"] = target
    from core import db as dbm
    from core.governance import backfill_inventory
    await dbm.ensure_schema()
    await backfill_inventory()
    await dbm.Audit.log("platform", "system:restore", "database_restored", f"from {folder.name}; sessions revoked {revoked}; approvals invalidated {invalid}")
    print(json.dumps({"restored_into": target, "counts": result, "verified": True, "admin_sessions_revoked": revoked,
                      "approvals_invalidated": invalid, "assets_after_migration": await tdb.assets.count_documents({})}))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("folder")
    p.add_argument("--target", default="argov_restore_check")
    p.add_argument("--force", action="store_true")
    p.add_argument("--accept-access-changes", action="store_true")
    a = p.parse_args()
    asyncio.run(main(a.folder, a.target, a.force, a.accept_access_changes))
