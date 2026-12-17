"""Export every Studio collection to a gzip JSON archive with a manifest of counts and SHA-256 checksums.
Usage: python scripts/backup.py [--out /root/argov-secure-backups] (outside the repository; never commit backups)"""
import argparse, asyncio, gzip, hashlib, json, os, sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from dotenv import load_dotenv
load_dotenv(Path(__file__).resolve().parent.parent / ".env")
from bson import json_util  # noqa: E402
from core.db import COLLECTIONS, db  # noqa: E402

from scripts.portable import code_root

EXCLUDE = {"review_memory", "connection_vault", "rate_limits", "leases", "inflight"}


async def main(out):
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    folder = Path(out) / f"argov-{stamp}"
    if folder.resolve().is_relative_to(code_root(__file__)):
        raise ValueError("Keep backups outside the repository")
    folder.mkdir(mode=0o700, parents=True, exist_ok=False)
    manifest = {"created": stamp, "database": os.environ["DB_NAME"], "collections": {}}
    for name in COLLECTIONS:
        if name in EXCLUDE:
            continue
        docs = await db[name].find({}).to_list(None)
        raw = json_util.dumps(docs).encode()
        (folder / f"{name}.json.gz").write_bytes(gzip.compress(raw))
        manifest["collections"][name] = {"count": len(docs), "sha256": hashlib.sha256(raw).hexdigest()}
    (folder / "manifest.json").write_text(json.dumps(manifest, indent=1))
    os.chmod(folder, 0o700)
    print(json.dumps({"backup": str(folder), "counts": {k: v["count"] for k, v in manifest["collections"].items()}}))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--out", default="/root/argov-secure-backups")
    asyncio.run(main(p.parse_args().out))
