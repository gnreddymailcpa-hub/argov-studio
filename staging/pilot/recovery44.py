"""Synthetic crash and restore rehearsal. Starts its own disposable localhost MongoDB."""
import asyncio
import json
import os
import re
from pathlib import Path
import socket
import subprocess
import sys
import tempfile
import time

from motor.motor_asyncio import AsyncIOMotorClient
from pymongo import MongoClient
from pymongo.errors import ServerSelectionTimeoutError

ROOT = Path(__file__).resolve().parents[2] / "backend"
sys.path.insert(0, str(ROOT))
from core import recovery as runs  # noqa: E402

SCOPE = "org-synthetic"
REQUESTER = "synthetic-requester"
DEFINITION = "fixed-synthetic-report-v1"


async def start(db, key, kind):
    return await runs.begin(db.routing_runs, key, SCOPE, REQUESTER, "test-agent", DEFINITION,
                            0, False, 0, kind=kind)


async def expect_refusal(job):
    try:
        await job
    except runs.Conflict:
        return
    raise AssertionError("Stale or duplicate operation accepted")


def ticket(row):
    return dict(runId=row["runId"], attemptId=row["attemptId"])


async def worker(uri):
    client = AsyncIOMotorClient(uri)
    db = client.stage44
    # The simulated recipient has a separate durable message store. The operation
    # ID is its idempotency key. No webhooks, files, model calls or live recipients.
    provider = client.simulator.messages
    for key in ("before", "accepted", "unknown", "done"):
        row = await start(db, key, runs.ROUTE if key == "before" else runs.SIMULATION)
        if key == "before":
            continue
        await runs.transition(db.routing_runs, row, "dispatching")
        if key != "unknown":
            await provider.update_one({"_id":key}, {"$setOnInsert":{
                "operation":key, "receipt":"ack-"+key, "definition":DEFINITION}}, upsert=True)
        if key == "done":
            await runs.transition(db.routing_runs, row, "verified", "completed", receipt="ack-"+key)
    await db.schedules.insert_one(dict(id="synthetic", scope=SCOPE, aid="test-agent", uid=REQUESTER,
        index=0, minutes=5, status="running", due=1, digest=DEFINITION, claim="old", started=1))
    print("checkpoint", flush=True)
    await asyncio.Event().wait()


def script(name, *args):
    result = subprocess.run([sys.executable, ROOT/"scripts"/name, *args], capture_output=True,
                            text=True, check=False, timeout=90)
    if result.returncode:
        raise RuntimeError(name+" failed: "+result.stderr[-700:])
    return json.loads(result.stdout.strip().splitlines()[-1])


async def exercise(uri, directory):
    client = AsyncIOMotorClient(uri)
    try:
        db = client.stage44
        provider = client.simulator.messages
        # One server event delivered concurrently must produce one reference.
        from core import db as database, review_memory as memory
        await database.ensure_schema()
        assert (await db.review_memory.index_information())["review_expiry"]["expireAfterSeconds"] == 0
        await memory.manage(db, "synthetic-slot", REQUESTER, "enable")
        subscription = await memory.active(db, "synthetic-slot")
        attempts = await asyncio.gather(*(memory.verified(db, subscription, "same", "fixture") for _ in range(12)))
        assert all(r["count"] == 1 for r in attempts)
        assert (await memory.verified(db, subscription, "next", "fixture"))["status"] == "stable"
        proc = await asyncio.create_subprocess_exec(sys.executable, __file__, "--fixture-worker", uri,
                                                     stdout=asyncio.subprocess.PIPE)
        try:
            assert await asyncio.wait_for(proc.stdout.readline(), 20) == b"checkpoint\n"
            old = await db.routing_runs.find_one({"_id":"before"})
            backup = script("backup.py", "--out", directory)
            assert "review_memory" not in backup["counts"]
            folder = backup["backup"]
        finally:
            if proc.returncode is None:
                proc.kill()
            await proc.wait()
        assert proc.returncode < 0
        await runs.interrupt(db)
        await runs.interrupt(db)
        assert (await db.routing_runs.find_one({"_id":"done"}))["status"] == "completed"
        for key in ("before", "accepted", "unknown", "done"):
            await expect_refusal(start(db, key, runs.ROUTE if key == "before" else runs.SIMULATION))

        async def claim():
            return await runs.reclaim(db, ticket(old), SCOPE, REQUESTER, DEFINITION)
        attempts = await asyncio.gather(claim(), claim(), return_exceptions=True)
        assert sum(isinstance(t,runs.Conflict) for t in attempts) == 1
        winner, = [t for t in attempts if isinstance(t,dict)]
        assert winner["claimNo"] == 2 and winner["attemptId"] != old["attemptId"]
        assert winner["runId"] == old["runId"]
        await expect_refusal(runs.transition(db.routing_runs, old, "completed", "completed"))
        await runs.transition(db.routing_runs, winner, "completed", "completed")
        await expect_refusal(claim())

        restored = script("restore.py", folder, "--target", "stage44_restored")
        assert restored["verified"] and not restored["live"]
        copy = client.stage44_restored
        assert await copy.review_memory.count_documents({}) == 0
        assert (await memory.active(db, "synthetic-slot"))["count"] == 2
        print("12 concurrent events counted once, private reference excluded from backup and restore PASS")
        schedule = await copy.schedules.find_one({"id":"synthetic"})
        assert schedule["status"] == "paused" and schedule["restored"] and "claim" not in schedule
        assert (await copy.routing_runs.find_one({"_id":"before"}))["status"] == "restored"
        await expect_refusal(runs.reclaim(copy, ticket(old), SCOPE, REQUESTER, DEFINITION))
        for target in (db, copy):
            for key in ("accepted","unknown"):
                row = await target.routing_runs.find_one({"_id":key})
                assert row["status"] == "reconciliation" and row["operator"] == runs.RECONCILER
                await expect_refusal(runs.reclaim(target, ticket(row), SCOPE, REQUESTER, DEFINITION))
                evidence = await provider.find_one({"_id":key})
                if evidence:
                    await runs.receipt(target.routing_runs, row, evidence, "fixture-reconciler")
                    assert (await target.routing_runs.find_one({"_id":key}))["status"] == "completed"
                else:
                    await expect_refusal(runs.receipt(target.routing_runs, row, {}, "fixture-reconciler"))
                    assert (await target.routing_runs.find_one({"_id":key}))["status"] == "reconciliation"
                await expect_refusal(start(target, key, runs.SIMULATION))
            assert (await target.routing_runs.find_one({"_id":"done"}))["status"] == "completed"
        assert await provider.count_documents({}) == 2
        print(json.dumps(dict(terminatedWorker=True, duplicateReplay=False, staleClaimRejected=True,
                              competingClaimsWon=1, backupIntegrity=True, restoredSchedulePaused=True, restoredActiveRunsResumed=0,
                              simulatedReceipts=2, accepted="verified", unknown="reconciliation",
                              unknownOperator=runs.RECONCILER, externalCalls=0)))
    finally:
        client.close()


def main():
    if not __debug__:
        raise SystemExit("Run without Python optimization to keep the acceptance assertions enabled.")
    binary = Path(os.environ["MONGOD_BIN"]).resolve()
    with tempfile.TemporaryDirectory(prefix="argov44-") as folder:
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            port = str(sock.getsockname()[1])
        uri = "mongodb://127.0.0.1:"+port
        os.environ.update(MONGO_URL=uri, DB_NAME="stage44", PYTHON_DOTENV_DISABLED="1", APP_ENV="staging",
                          BACKUP_DIR=folder, ARGOV_CONNECTIONS="[]")
        server = subprocess.Popen([binary,"--port",port,"--dbpath",folder,"--bind_ip","127.0.0.1",
                                   "--nounixsocket","--logpath",folder+"/mongo.log"])
        try:
            deadline = time.monotonic()+20
            while time.monotonic() < deadline and server.poll() is None:
                try:
                    with MongoClient(uri, serverSelectionTimeoutMS=500) as client:
                        assert client.admin.command("serverStatus")["pid"] == server.pid
                    break
                except ServerSelectionTimeoutError:
                    continue
            else:
                raise RuntimeError("Temporary database unavailable")
            asyncio.run(exercise(uri,folder))
        finally:
            server.terminate()
            server.wait(30)


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "--fixture-worker":
        # Parent passes only its temporary loopback address.
        if not re.fullmatch(r"mongodb://127\.0\.0\.1:[0-9]{1,5}", sys.argv[2]):
            raise SystemExit("Expected the local test instance")
        asyncio.run(worker(sys.argv[2]))
    else:
        main()
