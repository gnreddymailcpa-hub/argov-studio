"""Safe, validated restore of a backup folder into a target database.

How it works:
1. Checksums are verified first. On a mismatch nothing is written.
2. Everything is built in a temporary database (`<target>__restore_tmp`):
   - Older approval rows are migrated: marked invalidated, with placeholder binding fields.
   - Admin sessions are revoked.
   - Unconsumed approvals are invalidated.
   - The schema, indexes and R1 migration are applied, then the integrity check runs.
   - If anything fails, the target is untouched.
3. Into the live database (`--target <DB_NAME>`), a maintenance lock blocks every change for the duration, and only workspace
   content is restored. Content can only reduce live state: deleted agents stay deleted, unpublished or changed publications are
   not reinstated, tool permissions never widen. Restored content covers workspaces, agents, knowledge,
   teams and asset content). These are always kept from the live database, never rolled back: access (users,
   organizations, memberships, invites), security state (MFA, sessions, rate limits), financial records (ledgers,
   usage events, AI budget), governance (policies, approvals, audit, tool calls, models) and each agent's protected
   controls (suspension, risk, owner, autonomy, approved models). Overriding this needs --include-access-and-history,
   which is audited.
4. Live restores first take an automatic pre-restore backup and write a journal. The validated collections are then
   copied in. If a restore is interrupted, run again with --rollback to return to the pre-restore backup.

Usage: python scripts/restore.py FOLDER [--target NAME] [--force] [--include-access-and-history] [--drain-timeout S] | --rollback --target NAME"""
import argparse, asyncio, gzip, hashlib, json, os, subprocess, sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from dotenv import load_dotenv
load_dotenv(ROOT / ".env")
from bson import json_util  # noqa: E402
from motor.motor_asyncio import AsyncIOMotorClient  # noqa: E402

from core.gate import RESTORE_CONTENT as CONTENT  # noqa: E402  every versioned workspace collection, restored together
from core import gate  # noqa: E402


def fp(o):
    return hashlib.sha256(json.dumps(o, sort_keys=True, default=str).encode()).hexdigest()


def load(folder):
    folder = Path(folder)
    manifest = json.loads((folder / "manifest.json").read_text())
    payloads = {}
    for name, meta in manifest["collections"].items():
        raw = gzip.decompress((folder / f"{name}.json.gz").read_bytes())
        if hashlib.sha256(raw).hexdigest() != meta["sha256"]:
            raise SystemExit(f"Checksum mismatch in {name}. Restore aborted; nothing written.")
        payloads[name] = json_util.loads(raw)
        if len(payloads[name]) != meta["count"]:
            raise SystemExit(f"Count mismatch in {name}. Restore aborted; nothing written.")
    return payloads


def run_script(script, *args, db_name):
    r = subprocess.run([sys.executable, str(ROOT / "scripts" / script), *args], env={**os.environ, "DB_NAME": db_name}, capture_output=True, text=True)
    out = r.stdout.strip()
    return r.returncode, (out.splitlines()[-1] if script == "backup.py" else out[-1500:]) if out else r.stderr[-500:]


async def restore_revisions(staged, saved, now):
    """Restore content while retaining live authority and immutable version numbers."""
    for before in saved:
        kind = before["asset_type"]
        if kind not in ("skill", "template", "knowledge", "dataset"):
            continue
        aid = before["asset_id"]
        current = await staged.assets.find_one({"asset_id":aid})
        old = before["revisions"]
        if not old or [v["number"] for v in old] != list(range(1,before["version"]+1)):
            raise SystemExit(f"Invalid revision history for {aid}")
        if current is None:
            # Lost content can be recovered privately, never with restored grants or shares.
            item = {k:v for k,v in before.items() if k not in ("_id","review","approver","released","shares","approved_versions")}
            item.update(lifecycle_status="draft" if before["lifecycle_status"]=="approved" else before["lifecycle_status"],
                        revision=before["revision"]+1)
            await staged.assets.insert_one(item)
            continue
        if any(current.get(k)!=before.get(k) for k in ("workspace_id","tenant_id","asset_type","author_id")):
            raise SystemExit(f"Asset identity mismatch for {aid}")
        if current["lifecycle_status"] in ("retired","deprecated") or current["operational_status"]!="active":
            continue
        merged = {v["number"]:v for v in current["revisions"]}
        for v in old:
            n = v["number"]
            if n in merged and merged[n]["content"] != v["content"]:
                raise SystemExit(f"Conflicting immutable revision for {aid} v{n}")
            merged[n] = v
        history = [merged[n] for n in sorted(merged)]
        if [v["number"] for v in history] != list(range(1,len(history)+1)):
            raise SystemExit(f"Incomplete history for {aid}")
        desired = old[-1]["content"]
        if history[-1]["content"] != desired:
            if len(history) >= (10 if kind in ("knowledge", "dataset") else 50):
                raise SystemExit(f"Cannot safely append restored revision for {aid}. Restore to a separate database.")
            history.append({"number":len(history)+1,"content":desired,"at":now.isoformat()})
        if history != current["revisions"]:
            await staged.assets.update_one({"asset_id":aid},{"$set":{"revisions":history,"version":len(history),
                "name":desired["name"],"review":None,"updated_at":now.isoformat()},"$inc":{"revision":1}})


async def build_tmp(client, payloads, tmp, target, live, include_all):
    await client.drop_database(tmp)  # throwaway staging copy, never the target
    t, cur = client[tmp], client[target]
    for name, docs in payloads.items():
        if name == "review_memory":
            continue  # Restoring a backup cannot reinstate expired or revoked consent.
        if docs:
            await t[name].insert_many(docs)
    now = datetime.now(timezone.utc)
    async for r in t.approval_requests.find({"binding_hash": {"$exists": False}}):  # older approval rows
        await t.approval_requests.update_one({"_id": r["_id"]}, {"$set": {
            "workspace_id": r.get("workspace_id") or r.get("tenant_id", ""), "agent_id": r.get("agent_id") or "legacy", "agent_version": int(r.get("agent_version") or 0),
            "action": r.get("action") or "Legacy", "input_hash": r.get("input_hash") or "legacy", "binding_hash": "legacy-" + str(r["_id"]),
            "requested_by": r.get("requested_by") or "legacy", "created_at": r.get("created_at") or now.isoformat(),
            "expires_at": r.get("expires_at") or now, "status": "invalidated", "invalidated_reason": "legacy approval migrated on restore"}})
    if live and not include_all:
        # everything except workspace content stays exactly as it is live (access, security, money, governance, registry)
        for name in [n for n in await cur.list_collection_names() if n not in CONTENT and not n.startswith("system.") and n != "restore_journal"]:
            await t[name].delete_many({})
            docs = await cur[name].find({}).to_list(None)
            if docs:
                await t[name].insert_many(docs)
        await restore_revisions(t,payloads.get("assets",[]),now)
        # restored content may only reduce what is live: deleted agents stay deleted, an unpublished or changed publication
        # is not reinstated, and tool permissions can never widen beyond the live registry
        reg = {a["asset_id"]: a for a in await cur.assets.find({}).to_list(None)}
        async for r in t.agents.find({}):
            c, la = r["config"], reg.get(r["config"].get("agentId"))
            if la and la["lifecycle_status"] == "retired":
                await t.agents.delete_one({"_id": r["_id"]})
                continue
            if c.get("published") and not (la and la["lifecycle_status"] == "published" and fp(c["published"]) == la.get("published_hash")):
                c.pop("published")
            live_perms = (la or {}).get("tool_permissions", {})
            perms = c.get("permissions") if isinstance(c.get("permissions"), dict) else {}
            c["permissions"] = {k: ("Ask first" if live_perms.get(k) == "Ask first" else v) for k, v in perms.items() if k in live_perms or v not in ("Allow", "Ask first")}
            await t.agents.update_one({"_id": r["_id"]}, {"$set": {"config": c}})
    # Content-only live restore leaves the current run ledger and schedules in place.
    # A copied ledger cannot prove which operations completed after the backup.
    if not live or include_all:
        from core import recovery
        await recovery.interrupt(t, restored=True)
    await t.schedules.update_many({}, {"$set": {"status": "paused", "restored": True, "reason": "Restored schedule. Review and recreate."},
                                       "$unset":{"claim":""}})
    if live:  # a full restore copies platform settings too: the copied maintenance flag must keep the lock on
        await t.platform_settings.update_one({"key": "maintenance"}, {"$set": {"value": {"active": True, "reason": "database restore", "since": now.isoformat()}}}, upsert=True)
    if live and not include_all:
        return 0, 0  # live access, sessions and approvals are kept as they are; nothing old is reinstated
    revoked = (await t.admin_sessions.update_many({"revoked": False}, {"$set": {"revoked": True, "revoked_reason": "database restore"}})).modified_count
    invalid = (await t.approval_requests.update_many({"status": {"$in": ["pending", "approved"]}},
                                                     {"$set": {"status": "invalidated", "invalidated_reason": "database restore", "invalidated_at": now.isoformat()}})).modified_count
    await t.tool_calls.update_many({"status": {"$in": ["released", "awaiting_confirmation"]}}, {"$set": {"status": "returned"}})
    return revoked, invalid


async def swap(client, tmp, target, only=None):
    """Copies the validated collections into the target (same collections, so no new storage files), then empties
    target collections absent from the restored set. An interruption here is recoverable with --rollback."""
    t, dst = client[tmp], client[target]
    names = [n for n in await t.list_collection_names() if n != "restore_journal" and not n.startswith("system.") and (only is None or n in only)]
    existing = set(await dst.list_collection_names())
    for n in names:
        if n not in existing:  # a fresh target gets the same validators and indexes as the validated copy
            info = (await t.command("listCollections", filter={"name": n}))["cursor"]["firstBatch"][0]
            await dst.create_collection(n, **{k: v for k, v in info.get("options", {}).items() if k in ("validator", "validationLevel", "validationAction")})
            for iname, ix in (await t[n].index_information()).items():
                if iname != "_id_":
                    await dst[n].create_index(ix["key"], name=iname, **{k: ix[k] for k in ("unique", "expireAfterSeconds", "partialFilterExpression", "sparse") if k in ix})
        docs = await t[n].find({}).to_list(None)
        await dst[n].delete_many({})
        if docs:
            await dst[n].insert_many(docs)
        if await dst[n].count_documents({}) != len(docs):
            raise SystemExit(f"Copy of {n} incomplete. Run with --rollback --target {target}.")
    for n in ([] if only is not None else await dst.list_collection_names()):
        if n not in names and n != "restore_journal" and not n.startswith("system."):
            await dst[n].delete_many({})  # collections absent from the restored set are emptied, never left stale
    await client.drop_database(tmp)


async def main(folder, target, force, include_all, rollback=False, drain_timeout=120):
    live = target == os.environ["DB_NAME"]
    client = AsyncIOMotorClient(os.environ["MONGO_URL"])
    tdb, tmp = client[target], target + "__restore_tmp"
    journal = await tdb.restore_journal.find_one({"state": "applying"})
    if rollback:
        if not journal:
            raise SystemExit("No interrupted restore to roll back.")
        if not journal.get("pre_backup"):  # the target was empty before the interrupted restore
            for n in await tdb.list_collection_names():
                if n != "restore_journal" and not n.startswith("system."):
                    await tdb[n].delete_many({})
            await tdb.restore_journal.update_one({"_id": journal["_id"]}, {"$set": {"state": "rolled_back"}})
            print(json.dumps({"rolled_back": target, "to": "empty"}))
            return
        folder, include_all = journal["pre_backup"], True
    elif journal:
        raise SystemExit(f"An interrupted restore was detected (started {journal['started_at']}). Run with --rollback --target {target} first.")
    payloads = load(folder)
    present = [n for n in await tdb.list_collection_names() if not n.startswith("system.") and n != "restore_journal"]
    if [n for n in present if await tdb[n].estimated_document_count()] and not force and not rollback:
        raise SystemExit(f"Target {target} is not empty. Use --force to replace it.")
    if live:  # recovery gate: lock changes, then wait for requests already in progress to finish before any snapshot
        if rollback:  # the interrupted restore still holds the lock; the rollback continues under it
            await tdb.platform_settings.update_one({"key": "maintenance"}, {"$set": {"value": {"active": True, "reason": "database rollback", "since": datetime.now(timezone.utc).isoformat()}}}, upsert=True)
        else:
            await gate.lock(tdb, "database restore")
        try:
            await gate.drain(tdb, drain_timeout)
        except gate.Locked:
            await gate.unlock(tdb)
            raise SystemExit("Requests are still running; restore not started and nothing changed. Try again shortly.")
    try:
        await run_restore(client, tdb, tmp, target, folder, payloads, present, live, include_all, rollback, journal)
    finally:
        if live and not await gate.unlock(tdb):  # stays locked while a restore journal is still applying
            print(json.dumps({"maintenance": "still active", "action": f"python scripts/restore.py --rollback --target {target}"}))


async def run_restore(client, tdb, tmp, target, folder, payloads, present, live, include_all, rollback, journal):
    revoked, invalid = await build_tmp(client, payloads, tmp, target, live, include_all)
    os.environ["DB_NAME"] = tmp
    from core import db as dbm
    from core.governance import backfill_inventory
    await dbm.ensure_schema()
    await backfill_inventory()
    code, report = run_script("integrity_check.py", "--db", tmp, db_name=tmp)
    if code != 0:
        await client.drop_database(tmp)
        raise SystemExit(f"Restored copy failed integrity checks; target untouched. {report}")
    pre = None
    nonempty = [n for n in present if await tdb[n].estimated_document_count()]
    if nonempty and not rollback:
        code, out = run_script("backup.py", "--out", os.environ.get("BACKUP_DIR", "/root/argov-secure-backups"), db_name=target)
        if code != 0:
            await client.drop_database(tmp)
            raise SystemExit(f"Pre-restore backup failed; target untouched. {out}")
        pre = json.loads(out)["backup"]
    jid = None
    if not rollback:
        jid = (await tdb.restore_journal.insert_one({"state": "applying", "from": str(folder), "pre_backup": pre, "started_at": datetime.now(timezone.utc).isoformat()})).inserted_id
    await swap(client, tmp, target, CONTENT + ["assets"] if live and not include_all else None)
    detail = f"from {Path(folder).name}; sessions revoked {revoked}; approvals invalidated {invalid}" + ("; ACCESS AND HISTORY INCLUDED" if include_all and not rollback else "")
    await tdb.audit_log.insert_one({"event_id": dbm.new_id(), "time": dbm.now_iso(), "scope": "platform", "actor": "system:restore",
                                    "action": "database_rolled_back" if rollback else "database_restored", "detail": detail[:254], "subject": None})
    if rollback:
        await tdb.restore_journal.update_one({"_id": journal["_id"]}, {"$set": {"state": "rolled_back", "finished_at": dbm.now_iso()}})
    else:
        await tdb.restore_journal.update_one({"_id": jid}, {"$set": {"state": "done", "finished_at": dbm.now_iso()}})
    print(json.dumps({"restored_into": target, "live": live, "rollback": rollback, "pre_restore_backup": pre, "verified": True,
                      "admin_sessions_revoked": revoked, "approvals_invalidated": invalid, "protected_kept_live": live and not include_all,
                      "counts": {n: await tdb[n].count_documents({}) for n in sorted(payloads)}}))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("folder", nargs="?")
    p.add_argument("--target", default="argov_restore_check")
    p.add_argument("--force", action="store_true")
    p.add_argument("--include-access-and-history", action="store_true")
    p.add_argument("--rollback", action="store_true")
    p.add_argument("--drain-timeout", type=int, default=120, help="seconds to wait for running requests")
    a = p.parse_args()
    if not a.rollback and not a.folder:
        p.error("folder is required unless --rollback")
    asyncio.run(main(a.folder, a.target, a.force, a.include_access_and_history, a.rollback, a.drain_timeout))
