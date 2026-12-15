"""Data integrity checks: referential links, required documents and validator compliance.
Usage: python scripts/integrity_check.py [--db NAME]   (exit 1 on any problem)"""
import argparse, asyncio, json, os, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from dotenv import load_dotenv
load_dotenv(Path(__file__).resolve().parent.parent / ".env")
from motor.motor_asyncio import AsyncIOMotorClient  # noqa: E402
from core.db import COLLECTIONS  # noqa: E402


async def main(name):
    d = AsyncIOMotorClient(os.environ["MONGO_URL"])[name]
    problems = []
    orgs = {o["org_id"] async for o in d.organizations.find({}, {"org_id": 1})}
    async for m in d.memberships.find({}):
        if m["org_id"] not in orgs:
            problems.append(f"membership for missing org {m['org_id']}")
    for oid in orgs:
        if not await d.memberships.count_documents({"org_id": oid, "role": "Owner"}):
            problems.append(f"org {oid} has no Owner")
        if not await d.workspaces.count_documents({"workspace_id": "org-" + oid}):
            problems.append(f"org {oid} has no workspace")
    wss = {w["workspace_id"] async for w in d.workspaces.find({}, {"workspace_id": 1})}
    for coll in ["agents", "knowledge_docs", "teams", "custom_skills", "activity_events", "tool_logs"]:
        for wid in await d[coll].distinct("workspace_id"):
            if wid not in wss:
                problems.append(f"{coll} rows for missing workspace {wid}")
    for coll, (validator, _) in COLLECTIONS.items():
        bad = await d[coll].count_documents({"$nor": [validator]})
        if bad:
            problems.append(f"{coll}: {bad} documents fail validation")
    counts = {c: await d[c].count_documents({}) for c in COLLECTIONS}
    print(json.dumps({"database": name, "counts": counts, "problems": problems, "ok": not problems}, indent=1))
    sys.exit(1 if problems else 0)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--db", default=os.environ["DB_NAME"])
    asyncio.run(main(p.parse_args().db))
