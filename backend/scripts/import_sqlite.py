"""One-way, non-destructive migration from the Argov Studio 1.9.1 SQLite `objects` store.
Reads accounts/<uid>/studio.json, organizations/<id> and meter/* keys; never modifies the source file.
Identity note: 1.9.1 user IDs come from Cloudflare Access; pass --map old_uid=new_clerk_id pairs, unmapped users
are imported under 'legacy:<old uid>' and linked on first sign-in in a later stage.
Usage: python scripts/import_sqlite.py /path/argov.sqlite [--db TARGET] [--apply] [--map OLD=NEW ...]"""
import argparse, asyncio, json, os, sqlite3, sys
from pathlib import Path
from urllib.parse import unquote

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from dotenv import load_dotenv
load_dotenv(Path(__file__).resolve().parent.parent / ".env")


async def main(src, target, apply, mapping):
    os.environ["DB_NAME"] = target
    from core import db as dbm
    con = sqlite3.connect(f"file:{src}?mode=ro", uri=True)
    rows = con.execute("SELECT key, value FROM objects").fetchall()
    uid = lambda old: mapping.get(old, "legacy:" + old)
    plan = {"personal_workspaces": 0, "agents": 0, "organizations": 0, "memberships": 0, "skipped_keys": 0}
    work = []
    for key, value in rows:
        if key.startswith("accounts/") and key.endswith("/studio.json"):
            owner = uid(unquote(key.split("/")[1]))
            data = json.loads(value)
            plan["personal_workspaces"] += 1; plan["agents"] += len(data.get("agents", []))
            work.append(("ws", "person-" + owner, data, "person", None, owner))
        elif key.startswith("organizations/"):
            o = json.loads(value)
            plan["organizations"] += 1; plan["memberships"] += len(o["members"]); plan["agents"] += len(o["data"].get("agents", []))
            work.append(("org", o))
        else:
            plan["skipped_keys"] += 1
    print(json.dumps({"source": src, "target": target, "mode": "apply" if apply else "dry-run", "plan": plan}))
    if not apply:
        return
    await dbm.ensure_schema()
    for item in work:
        if item[0] == "ws":
            _, wid, data, scope, org_id, owner = item
            await dbm.Workspaces.save(wid, "", data, scope, org_id=org_id, owner_id=owner)
        else:
            o = item[1]
            await dbm.db.organizations.update_one({"org_id": o["id"]}, {"$setOnInsert": {"org_id": o["id"], "name": o["name"], "plan": o.get("plan", "Pilot"), "limit": o["limit"],
                                                                                         "seats": o["seats"], "month": o["month"], "used": o["used"], "migrated_from": "sqlite-1.9.1"}}, upsert=True)
            for m in o["members"]:
                await dbm.db.memberships.update_one({"org_id": o["id"], "user_id": uid(m["uid"])}, {"$setOnInsert": {"org_id": o["id"], "user_id": uid(m["uid"]), "email": m["email"], "role": m["role"], "created_at": dbm.now_iso()}}, upsert=True)
            if not await dbm.Workspaces.meta("org-" + o["id"]):
                await dbm.db.workspaces.insert_one({"workspace_id": "org-" + o["id"], "scope_type": "org", "org_id": o["id"], "version": dbm.new_id(), "prefs": {}})
            meta = await dbm.Workspaces.meta("org-" + o["id"])
            await dbm.Workspaces.save("org-" + o["id"], meta["version"], o["data"], "org", org_id=o["id"])
    print(json.dumps({"applied": True}))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("source")
    p.add_argument("--db", default="argov_migration_check")
    p.add_argument("--apply", action="store_true")
    p.add_argument("--map", nargs="*", default=[])
    a = p.parse_args()
    asyncio.run(main(a.source, a.db, a.apply, dict(x.split("=", 1) for x in a.map)))
