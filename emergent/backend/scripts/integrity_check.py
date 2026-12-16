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
    # R1: every committed agent row references a live asset of the same workspace, and no asset points at a missing workspace
    async for w in d.workspaces.find({"saved": True}):
        async for r in d.agents.find({"workspace_id": w["workspace_id"], "version": w["version"]}):
            aid = r["config"].get("agentId")
            if not aid or not await d.assets.count_documents({"asset_id": aid, "workspace_id": w["workspace_id"], "lifecycle_status": {"$ne": "retired"}}):
                problems.append(f"agent row {r['_id']} in {w['workspace_id']} has no live asset")
    for wid in await d.assets.distinct("workspace_id"):
        if wid not in wss and not (wid.startswith("person-") and await d.users.count_documents({"user_id": wid[7:]})):
            problems.append(f"assets for missing workspace {wid}")
    async for r in d.agent_registry.find({}, {"agent_id": 1}):
        if not await d.assets.count_documents({"asset_id": r["agent_id"]}):
            problems.append(f"agent_registry {r['agent_id']} not migrated to assets")
    import hashlib
    fp = lambda o: hashlib.sha256(json.dumps(o, sort_keys=True, default=str).encode()).hexdigest()
    asset_ids = set(await d.assets.distinct("asset_id"))
    async for a in d.assets.find({"lifecycle_status": "published"}):
        w = await d.workspaces.find_one({"workspace_id": a["workspace_id"], "saved": True})
        row = await d.agents.find_one({"workspace_id": a["workspace_id"], "version": (w or {}).get("version"), "config.agentId": a["asset_id"]})
        if not row or not a.get("published_hash") or fp(row["config"].get("published")) != a["published_hash"]:
            problems.append(f"published asset {a['asset_id']} does not match its committed snapshot")
    for aid in await d.approval_requests.distinct("agent_id", {"status": {"$ne": "invalidated"}}):
        if aid != "builder" and aid not in asset_ids:
            problems.append(f"approvals reference missing asset {aid}")
    for aid in await d.execution_audit.distinct("agent_id"):
        if aid and aid not in asset_ids:
            problems.append(f"execution audit references missing asset {aid}")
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
