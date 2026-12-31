"""Opt-in REAL Atlas fault-injection acceptance, strictly disposable DB only.

No clinical workbook, model requests, real provider receipts, approval grants or
championship operational records. Creates test-only pending/restore markers in
an empty migrated recovery-test DB, never the championship DB.
"""
import asyncio
import os
import re
import signal
import sys
import uuid
from datetime import timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
from triallens82.atlas_scope import configuration, require, verified_connection, IsolationError
from triallens82 import championship_recovery as d4


def guard():
    cfg = configuration(os.environ)
    require(bool(re.fullmatch(r"argov_stage82_recoverytest_[a-z0-9_]+", cfg.database)),
            "DISPOSABLE_TEST_DATABASE_REQUIRED")
    require(os.getenv("STUDIO82D_RECOVERY_TEST_APPROVED") == "yes"
            and os.getenv("STUDIO82D_RECOVERY_ENABLED") == "preview"
            and os.getenv("STUDIO82_MONGO_AUTH_MODE") == "password"
            and not any(os.getenv(k) for k in ("STUDIO82_ENABLED", "STUDIO82D_RELEASE_APPROVED",
                "STUDIO82D_MANAGEMENT_ENABLED", "STUDIO82D_RECOVERY_VERIFIED", "STUDIO82D_MIGRATION_APPROVED")),
            "TEST_NOT_AUTHORIZED")
    return cfg


async def child(tag, dispatched):
    from core import gate, meter, safe
    guard()
    client, database = await verified_connection(os.environ)
    try:
        async with gate.request_slot(database):
            async with safe.lease("recovery-test:" + tag, database=database):
                ticket = await meter.reserve("recovery-test:" + tag, "Recovery test only",
                    {"input": "recovery fault injection, no provider call", "agent": "TEST ONLY"},
                    1, 1_000_000_000, {"input": 1, "cached": 0, "output": 1, "markup": 0},
                    "TEST_ONLY_NO_PROVIDER", database=database)
                require("id" in ticket, "TEST_RESERVATION_FAILED")
                if dispatched:
                    # Deliberately set the real journal dispatch boundary then stop BEFORE
                    # provider contact. This checks conservative accounting, not real spend.
                    require(await meter.mark_dispatch(ticket, database=database), "TEST_MARK_DISPATCH_FAILED")
                print("RESERVED:" + ticket["id"], flush=True)
                await asyncio.sleep(120)
    finally:
        client.close()


async def crash_worker(tag, dispatched):
    p = await asyncio.create_subprocess_exec(sys.executable, __file__, "--child", tag, str(int(dispatched)),
        stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.DEVNULL)
    try:
        line = (await asyncio.wait_for(p.stdout.readline(), timeout=30)).decode().strip()
        require(line.startswith("RESERVED:"), "WORKER_DID_NOT_RESERVE")
        eid = line.split(":", 1)[1]
        require(str(uuid.UUID(eid)) == eid, "TEST_EVENT_ID_INVALID")
        p.send_signal(signal.SIGKILL)
        await p.wait()
        require(p.returncode == -signal.SIGKILL, "TEST_WORKER_NOT_INTERRUPTED")
        return eid
    finally:
        if p.returncode is None:
            p.kill()
            await p.wait()


async def main():
    guard()
    client, database = await verified_connection(os.environ)
    try:
        require(await database.platform_settings.find_one({"key": "stage82d:schema",
            "value.status": "verified", "value.version": "stage82d3"}), "TEST_MIGRATION_REQUIRED")
        for name in await database.list_collection_names():
            query = {"key": {"$ne": "stage82d:schema"}} if name == "platform_settings" else {}
            require(not await database[name].find_one(query), "TEST_DATABASE_NOT_EMPTY")
        # No business records are created; an expired pending fixture is never approved.
        stamp = d4.now()
        aid = str(uuid.uuid4())
        await database.approval_requests.insert_one({"approval_id": aid, "tenant_id": "recovery-test-only",
            "workspace_id": "recovery-test-only", "agent_id": "recovery-test-only", "agent_version": 1,
            "action": "TEST_ONLY", "input_hash": "test-only", "binding_hash": "test-only",
            "status": "pending", "requested_by": "test-only", "created_at": stamp.isoformat(),
            "expires_at": stamp - timedelta(seconds=1), "test_only": True})
        nonce = str(uuid.uuid4())
        await database.stage82_requests.insert_one({"_id": nonce, "state": "running", "received": stamp,
            "test_only": True})
        old_nonce = str(uuid.uuid4())
        await database.stage82_requests.insert_one({"_id": old_nonce, "received": stamp - timedelta(days=2),
            "test_only": True})
        runid = str(uuid.uuid4())
        await database.routing_runs.insert_one({"scope": "recovery-test-only", "runId": runid,
            "started": stamp.isoformat(), "status": "running", "kind": "saved_route",
            "scheduled": False, "test_only": True})
        tag = str(uuid.uuid4())
        eid = await crash_worker(tag, False)
        require(await database.inflight.find_one({"expires_at": None}), "INFLIGHT_NOT_RECORDED")
        require(await database.leases.find_one({"key": "recovery-test:" + tag, "token": {"$ne": None}}),
                "LEASE_NOT_RECORDED")
        generation = str(uuid.uuid4())
        await d4.reconcile_database(database, generation)
        require(await database.usage_events.find_one({"event_id": eid, "state": "Cancelled", "cost": 0}),
                "UNSENT_RESERVATION_NOT_CANCELLED")
        require(not await database.leases.find_one({"token": {"$ne": None}}), "STALE_LEASE_REMAINS")
        require(await database.approval_requests.find_one({"approval_id": aid, "status": "expired"}),
                "EXPIRED_PENDING_NOT_EXPIRED")
        require(await database.routing_runs.find_one({"runId": runid, "status": "interrupted"}),
                "RUN_NOT_INTERRUPTED")
        require(await database.stage82_requests.find_one({"_id": nonce, "state": "interrupted",
            "expires_at": {"$gt": d4.now()}}), "NONCE_NOT_INTERRUPTED")
        require(not await database.stage82_requests.find_one({"_id": old_nonce}), "OLD_NONCE_REMAINS")
        require(await database.platform_settings.find_one({"key": "ai_budget", "value.reserved": 0}),
                "BUDGET_NOT_REBUILT")
        print("PASS: real Atlas interrupted reservation, stale process lease, run, expired pending fixture, nonce and budget.")
        # Explicit test-only applying journal checks the actual restore safety predicate;
        # not a real snapshot restore and never a claim that a restore ran.
        marker = await database.restore_journal.insert_one({"state": "applying", "test_only": True})
        try:
            await d4.reconcile_database(database, str(uuid.uuid4()))
        except IsolationError as exc:
            require(str(exc) == "RESTORE_INTERRUPTED_HOLD", "RESTORE_WRONG_DENIAL")
        else:
            raise IsolationError("RESTORE_NOT_BLOCKED")
        require(await database.restore_journal.find_one({"_id": marker.inserted_id, "state": "applying"}),
                "RESTORE_JOURNAL_CHANGED")
        await database.restore_journal.delete_one({"_id": marker.inserted_id, "test_only": True})
        print("PASS: live Mongo applying-journal guard; test marker only, no restore executed.")
        # Final test intentionally leaves an Unconfirmed entry and HOLD in the disposable DB.
        uncertain = await crash_worker(str(uuid.uuid4()), True)
        try:
            await d4.reconcile_database(database, str(uuid.uuid4()))
        except IsolationError as exc:
            require(str(exc) == "UNCONFIRMED_PROVIDER_SPEND_REVIEW_REQUIRED", "UNCERTAIN_WRONG_DENIAL")
        else:
            raise IsolationError("UNCERTAIN_SPEND_NOT_BLOCKED")
        row = await database.usage_events.find_one({"event_id": uncertain, "state": "Unconfirmed"})
        require(row and row["cost"] == row["hold_cost"] and row["cost"] > 0, "UNCERTAIN_COST_NOT_RETAINED")
        require(await database.platform_settings.find_one({"key": "ai_budget", "value.reserved": row["cost"]}),
                "UNCERTAIN_BUDGET_NOT_RETAINED")
        require(await database.platform_settings.find_one({"key": d4.KEY, "value.status": "hold"}),
                "READINESS_NOT_HELD")
        print("PASS: real durable dispatch-marker interruption retains estimate and HOLD. No provider contacted.")
        print("Test database intentionally retains evidence. No real billing, approval or clinical certification.")
    finally:
        client.close()


if __name__ == "__main__":
    try:
        if len(sys.argv) == 4 and sys.argv[1] == "--child":
            asyncio.run(child(sys.argv[2], sys.argv[3] == "1"))
        else:
            require(len(sys.argv) == 1, "INVALID_TEST_ARGUMENTS")
            asyncio.run(main())
    except IsolationError as exc:
        print("HOLD:", str(exc))
        raise SystemExit(2) from None
    except Exception:
        print("HOLD: Atlas recovery test failed; inspect redacted evidence")
        raise SystemExit(2) from None
