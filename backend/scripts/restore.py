"""Restore a backup folder into a target database after verifying checksums.
Default target is a separate verification database; restoring into the live DB requires --target <DB_NAME> --force.
Usage: python scripts/restore.py /app/backups/argov-<stamp> [--target argov_restore_check] [--force]"""
import argparse, asyncio, gzip, hashlib, json, os, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from dotenv import load_dotenv
load_dotenv(Path(__file__).resolve().parent.parent / ".env")
from bson import json_util  # noqa: E402
from motor.motor_asyncio import AsyncIOMotorClient  # noqa: E402


async def main(folder, target, force):
    folder = Path(folder)
    manifest = json.loads((folder / "manifest.json").read_text())
    payloads = {}
    for name, meta in manifest["collections"].items():
        raw = gzip.decompress((folder / f"{name}.json.gz").read_bytes())
        if hashlib.sha256(raw).hexdigest() != meta["sha256"]:
            raise SystemExit(f"Checksum mismatch in {name}. Restore aborted; nothing written.")
        payloads[name] = json_util.loads(raw)
    tdb = AsyncIOMotorClient(os.environ["MONGO_URL"])[target]
    existing = [n for n in await tdb.list_collection_names() if await tdb[n].estimated_document_count()]
    if existing and not force:
        raise SystemExit(f"Target {target} is not empty ({', '.join(existing)}). Use --force to replace it.")
    result = {}
    for name, docs in payloads.items():
        if force:
            await tdb[name].delete_many({})
        if docs:
            await tdb[name].insert_many(docs)
        result[name] = await tdb[name].count_documents({})
        if result[name] != manifest["collections"][name]["count"]:
            raise SystemExit(f"Count mismatch after restoring {name}.")
    print(json.dumps({"restored_into": target, "counts": result, "verified": True}))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("folder")
    p.add_argument("--target", default="argov_restore_check")
    p.add_argument("--force", action="store_true")
    a = p.parse_args()
    asyncio.run(main(a.folder, a.target, a.force))
