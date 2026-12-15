"""R1 migration CLI (idempotent): agent_registry -> assets with identical IDs, then registers any unregistered saved agents.
Source collection is never modified. Usage: python scripts/migrate_r1.py [--db NAME]"""
import argparse, asyncio, json, os, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from dotenv import load_dotenv
load_dotenv(Path(__file__).resolve().parent.parent / ".env")


async def main():
    from core import db as dbm
    from core.governance import backfill_inventory
    await dbm.ensure_schema()
    before = await dbm.db.assets.count_documents({})
    await backfill_inventory()
    after = await dbm.db.assets.count_documents({})
    src = await dbm.db.agent_registry.count_documents({})
    missing = [r["agent_id"] async for r in dbm.db.agent_registry.find({}, {"agent_id": 1}) if not await dbm.db.assets.count_documents({"asset_id": r["agent_id"]})]
    print(json.dumps({"database": os.environ["DB_NAME"], "agent_registry": src, "assets_before": before, "assets_after": after, "unmigrated_ids": missing, "ok": not missing}))
    sys.exit(1 if missing else 0)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--db")
    a = p.parse_args()
    if a.db:
        os.environ["DB_NAME"] = a.db
    asyncio.run(main())
