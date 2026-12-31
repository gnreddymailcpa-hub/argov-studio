"""Dedicated Atlas recovery. No model, clinical, approval-creation or shared-database operations."""
import asyncio
import logging
import os
import re
import uuid
from datetime import datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation

from triallens82.atlas_scope import configuration, require, verified_connection, IsolationError

KEY = "stage82d:recovery"
VERSION = "stage82d4"
NONCE_RETENTION = timedelta(hours=24)


def now():
    return datetime.now(timezone.utc)


def budget_nanousd(env):
    """Exact independently approved championship limit; never read shared Studio cap."""
    try:
        value = env["STUDIO82D_BUDGET_USD"]
        if not isinstance(value, str) or len(value) > 12 or not re.fullmatch(r"(?:0|[1-9][0-9]*)(?:\.[0-9]{1,9})?", value):
            raise ValueError
        cap = Decimal(value)
        scaled = cap * 1_000_000_000
        if not cap.is_finite() or not 0 < cap <= 10 or scaled != scaled.to_integral_value():
            raise ValueError
        return int(scaled)
    except (KeyError, InvalidOperation, ValueError, OverflowError):
        raise IsolationError("CHAMPIONSHIP_BUDGET_INVALID") from None


def binding(database, env):
    cfg = configuration(env)
    require(env.get("STUDIO82_MONGO_AUTH_MODE") == "password", "PASSWORD_MODE_REQUIRED")
    require(database is not None and database.name == cfg.database and database.name != cfg.shared_name,
            "CHAMPIONSHIP_DATABASE_REQUIRED")


async def ready(state, database):
    from core import gate
    binding(database, os.environ)
    generation = getattr(state, "stage82d_generation", None)
    if not generation or not getattr(state, "stage82d_ready", False):
        return False
    if os.getenv("STUDIO82D_RECOVERY_ENABLED") != "preview" or await gate.active(database):
        return False
    if await database.usage_events.find_one({"state": "Unconfirmed"}):
        return False
    return bool(await database.platform_settings.find_one(
        {"key": KEY, "value.status": "ready", "value.generation": generation, "value.version": VERSION}))


async def reconcile_database(database, generation):
    """Run only after verified_connection and a successful migration. Holds on uncertain ownership."""
    from core import gate, governance, meter, process_owner, recovery
    binding(database, os.environ)
    require(os.getenv("STUDIO82D_RECOVERY_ENABLED") == "preview", "RECOVERY_NOT_ENABLED")
    require(process_owner.owner() is not None, "PROCESS_IDENTITY_UNAVAILABLE")
    require(await database.platform_settings.find_one(
        {"key": "stage82d:schema", "value.status": "verified", "value.version": "stage82d3"}),
        "CHAMPIONSHIP_SCHEMA_NOT_VERIFIED")
    # Existing canonical recovery only clears a proven dead local reconciliation owner.
    # Never clear an interrupted restore or force-release an unknown remote worker.
    require(not await gate.journal_applying(database), "RESTORE_INTERRUPTED_HOLD")
    await process_owner.recover(database)
    async with gate.exclusive(database, "startup usage reconciliation", timeout=30):
        require(not await gate.journal_applying(database), "RESTORE_INTERRUPTED_HOLD")
        await database.platform_settings.update_one({"key": KEY}, {"$set": {"value": {
            "status": "recovering", "version": VERSION, "generation": generation, "started": now()}}}, upsert=True)
        try:
            await process_owner.release_orphans(database)
            # Timeouts alone do not prove dead ownership. A leftover token or inflight
            # row requires operator attestation and manual review; do not clear it.
            require(not await database.leases.find_one({"token": {"$ne": None}}), "UNPROVEN_LEASE_OWNER")
            require(not await database.inflight.count_documents(gate.pending()), "INFLIGHT_REQUESTS_REMAIN")
            # Exclusive/drained means every open reservation is abandoned, even if recent.
            # Canonical meter distinguishes unsent cancellation from uncertain dispatch.
            await meter.reconcile(stale_ms=-1, rebuild=True, database=database)
            require(not await database.usage_ledgers.find_one({"pending": {"$ne": {}}}),
                    "UNRESOLVED_METER_HOLD")
            require(not await database.usage_events.find_one({"$or": [
                {"state": {"$in": ["InFlight", "Settling", "Adjusting"]}},
                {"budget_applied": False}]}), "UNRESOLVED_USAGE_JOURNAL")
            # Do not reset the lifetime attempt counter, organization quota or uncertain spend.
            await recovery.interrupt(database)
            await governance.expire_approvals(database=database)
            await database.schedules.update_many({"status": "running"},
                {"$set": {"status": "paused", "reason": "Interrupted. Owner review required."}})
            stamp = now()
            await database.stage82_requests.update_many({"state": "running"}, {"$set": {
                "state": "interrupted", "finished": stamp, "expires_at": stamp + NONCE_RETENTION}})
            # Legacy nonces lacked lifecycle timestamps. Retain one day beyond receipt.
            # Signed timestamps permit only 120 seconds, so retained nonces cannot replay.
            await database.stage82_requests.delete_many({"state": {"$exists": False},
                "received": {"$lt": stamp - NONCE_RETENTION}})
            # TTL applies only to terminal nonces: running records never get expires_at.
            await database.stage82_requests.create_index("expires_at", name="stage82_nonce_expiry", expireAfterSeconds=0)
            await database.inflight.delete_many({"expires_at": {"$type": "date", "$lte": stamp}})
            await database.leases.delete_many({"token": None, "expires_at": {"$type": "date", "$lte": stamp}})
            # Canonical orphan release clears worker and token, but may not set expires_at.
            await database.leases.delete_many({"token": None, "worker": {"$exists": False},
                "review_after": {"$type": "date", "$lte": stamp}})
            # Conservative spend remains reserved. Do not resume model traffic until
            # a genuine provider reconciliation is reviewed through the canonical meter.
            require(not await database.usage_events.find_one({"state": "Unconfirmed"}),
                    "UNCONFIRMED_PROVIDER_SPEND_REVIEW_REQUIRED")
            result = await database.platform_settings.update_one({"key": KEY, "value.generation": generation,
                "value.status": "recovering"}, {"$set": {"value.status": "ready", "value.finished": now()}})
            require(result.modified_count == 1, "RECOVERY_GENERATION_CHANGED")
        except BaseException:
            # A failed write can leave 'recovering'; either state is denied.
            try:
                await database.platform_settings.update_one({"key": KEY, "value.generation": generation},
                    {"$set": {"value.status": "hold", "value.finished": now()}})
            except Exception:
                pass
            raise


async def startup(state):
    """Independent readiness; optional setup and live workloads both require this gate."""
    state.stage82d_ready = False
    state.stage82d_generation = None
    if os.getenv("STUDIO82D_RECOVERY_ENABLED") != "preview":
        return
    client = None
    try:
        require(os.getenv("STUDIO82_MONGO_AUTH_MODE") == "password", "PASSWORD_MODE_REQUIRED")
        require(not os.getenv("STUDIO82D_MIGRATION_APPROVED"), "MIGRATION_AUTHORIZATION_STILL_SET")
        client, database = await verified_connection(os.environ)
        generation = str(uuid.uuid4())
        await reconcile_database(database, generation)
        state.stage82d_generation = generation
        state.stage82d_ready = True
        if not await ready(state, database):
            raise IsolationError("RECOVERY_READINESS_NOT_CONFIRMED")
        logging.info("Championship recovery ready; no model called")
    except asyncio.CancelledError:
        state.stage82d_ready = False
        raise
    except Exception as exc:
        state.stage82d_ready = False
        # Only stable internal codes, never driver details/URI.
        reason = str(exc) if isinstance(exc, IsolationError) else "RECOVERY_OR_CONNECTION_FAILED"
        logging.warning("Championship recovery HOLD: %s", reason)
    finally:
        if client is not None:
            client.close()


async def finish_nonce(database, nonce, state):
    binding(database, os.environ)
    require(state in {"finished", "interrupted"}, "INVALID_NONCE_STATE")
    stamp = now()
    result = await database.stage82_requests.update_one({"_id": nonce, "state": "running"},
        {"$set": {"state": state, "finished": stamp, "expires_at": stamp + NONCE_RETENTION}})
    require(result.modified_count == 1, "REQUEST_JOURNAL_NOT_FINALIZED")
