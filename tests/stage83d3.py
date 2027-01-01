"""Offline integration. Launches its own disposable loopback replica set. No remote URIs."""
import asyncio
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import tempfile
import uuid
from contextlib import asynccontextmanager
from types import SimpleNamespace as NS
from unittest.mock import AsyncMock, patch

from cryptography.fernet import Fernet
from fastapi import HTTPException
from motor.motor_asyncio import AsyncIOMotorClient
from pymongo.errors import PyMongoError

os.environ.update(MONGO_URL="mongodb://127.0.0.1:1", DB_NAME="unused",
                  MFA_ENCRYPTION_KEY=Fernet.generate_key().decode(), STUDIO82D_BUDGET_USD="1",
                  STUDIO82_MODEL_LIMIT="4")
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
from routes import stage82_management as mg
from triallens82 import policy_package83 as pkg

pins = {"OWNER": "owner", "REVIEWER": "reviewer", "SERVICE": "service"}
owner, reviewer, service = [NS(user_id=x, email=x+"@example.invalid") for x in pins.values()]
oid, aid = str(uuid.uuid4()), str(uuid.uuid4())
scope = "org-" + oid


async def exercise(db):
    @asynccontextmanager
    async def scoped(request, ident, *, write=False):
        role = next(name for name, uid in pins.items() if uid == ident.user_id)
        yield db, oid, aid, role, pins

    async def state():
        with patch.object(mg.instructions, "published_config", AsyncMock(return_value=(None, None))), \
             patch.object(mg.releases, "view", AsyncMock(return_value={})):
            return await mg.state(None, reviewer)

    async def command(who, data, reason="Independent synthetic review"):
        return await mg.command(mg.Command(action="policy_package", reason=reason, data=data), None, who)

    async def refused(who, data, reason="Independent synthetic review"):
        try:
            await command(who, data, reason)
        except HTTPException as exc:
            assert exc.status_code in (400, 403, 409)
            return
        raise AssertionError("Unexpected decision")

    await db.organizations.insert_one(dict(org_id=oid, created_by="owner"))
    for user in (owner, reviewer, service):
        await db.memberships.insert_one(dict(org_id=oid, user_id=user.user_id, email=user.email,
                                             role="Editor" if user is service else "Owner"))
    await db.assets.insert_one(dict(asset_id=aid, workspace_id=scope, version=1, published_version=1,
                                    lifecycle_status="published", published_hash=mg.assets.fingerprint(mg.PROMPT)))
    await db.platform_settings.insert_many([
        dict(key="models:"+scope, value=dict(id=pkg.PROFILE, agents=[aid], fingerprint=pkg.FINGERPRINT)),
        dict(key="stage82d:billing", value=dict(cap_usd=1, cap_nanousd=10**9, attempt_limit=4, approved_by="owner"))])
    pol = db.governance_policies
    with patch.object(mg, "scoped", scoped):
        for name, effect in pkg.EXPECTED.items():
            await mg.command(mg.Command(action="policy_propose", reason="Scope for "+name,
                                        data=dict(capability=name, effect=effect)), None, owner)
        before = await state()
        digest = before["policy_package"]["digest"]
        data = dict(digest=digest, confirmed=True, decision="approve")
        assert (await state())["policy_package"]["digest"] == digest
        await refused(owner, data)
        await refused(service, data)
        await refused(reviewer, data, "   ")
        for change in [dict(digest="bad"), dict(confirmed=1), dict(decision="allow"), dict(override=True)]:
            await refused(reviewer, {**data, **change})
        target = {"name":pkg.PROTECTED}
        original = await pol.find_one(target)
        for change in [dict(effect="MONITOR"), dict(stage82_reason="New reason"), dict(version=2),
                       dict(enabled=True), dict(stage82_requester="reviewer"), dict(priority=99),
                       dict(conditions={"role":"Owner","capability":pkg.PROTECTED}), dict(extra=True)]:
            await pol.update_one(target, {"$set":change})
            await refused(reviewer, data)
            await pol.replace_one(target, original)
        await pol.delete_one(target)
        await refused(reviewer, data)
        await pol.insert_one(original)
        duplicate = dict(original, _id="dup", policy_id=str(uuid.uuid4()))
        await pol.insert_one(duplicate)
        await refused(reviewer, data)
        await pol.delete_one({"_id":"dup"})
        await db.platform_settings.update_one({"key":"stage82d:billing"},{"$set":{"value.attempt_limit":10}})
        await refused(reviewer, data)
        await db.platform_settings.update_one({"key":"stage82d:billing"},{"$set":{"value.attempt_limit":4}})
        await db.memberships.update_one({"user_id":"owner"},{"$set":{"email":reviewer.email}})
        await refused(reviewer, data)
        await db.memberships.update_one({"user_id":"owner"},{"$set":{"email":owner.email}})
        audit = db.audit_log
        # Force the second audit insert to fail after policy writes and the first audit insert.
        await audit.create_index("package_id", unique=True, sparse=True)
        try:
            await command(reviewer, data)
            raise AssertionError("audit write should fail")
        except PyMongoError:
            pass
        assert await audit.count_documents({"package_id":digest}) == 0
        assert await pol.count_documents({"version":1,"enabled":False}) == 15
        await audit.drop_index("package_id_1")
        print("PASS role, scope, drift, package, explicit confirmation and real transaction rollback")
        other = dict(original, _id="other", tenant_id="org-elsewhere", policy_id=str(uuid.uuid4()))
        await pol.insert_one(other)
        if os.getenv("REVIEW_FIXTURE_OUT"):
            Path(os.environ["REVIEW_FIXTURE_OUT"]).write_text(json.dumps(before))
        decision = os.environ.get("FIXTURE_DECISION", "approve")
        data["decision"] = decision
        answers = await asyncio.gather(command(reviewer, data), command(reviewer, data), return_exceptions=True)
        assert sum(isinstance(x, dict) and x.get("count")==15 for x in answers) == 1, answers
        await refused(reviewer, data)
        assert await pol.count_documents({"tenant_id":scope, "version":2, "enabled":decision=="approve",
                                          "stage83_package":digest, "stage82_reviewer":"reviewer"}) == 15
        assert await pol.find_one({"_id":"other"}) == other
        records = await audit.find({"package_id":digest}).to_list(16)
        assert len(records) == len({x["policy_id"] for x in records}) == len({x["event_id"] for x in records}) == 15
        assert all(x["effect"] == pkg.EXPECTED[x["capability"]] and x["decision"] == decision
                   and x["reviewer_id"]=="reviewer" and x["requester_id"]=="owner"
                   and x["actor"]==reviewer.email and x["detail"]=="Independent synthetic review" for x in records)
        assert (await pol.find_one(target))["effect"] == "DENY"
        assert "digest" not in (await state())["policy_package"]
        print("PASS",decision,"15 policies, 15 linked audit events, concurrent submissions, replay and tenant isolation")


async def test():
    with tempfile.TemporaryDirectory() as folder:
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            port=sock.getsockname()[1]
        host=f"127.0.0.1:{port}"
        with subprocess.Popen([os.getenv("MONGOD","mongod"), "--bind_ip","127.0.0.1","--port",str(port),
                               "--dbpath",folder,"--replSet","test83","--nounixsocket",
                               "--wiredTigerCacheSizeGB","0.25","--logpath",folder+"/server.log"]) as proc:
            client=AsyncIOMotorClient("mongodb://"+host, directConnection=True,serverSelectionTimeoutMS=8000)
            try:
                await client.admin.command("replSetInitiate", {"_id":"test83","members":[{"_id":0,"host":host}]})
                for _ in range(100):
                    if (await client.admin.command("hello")).get("isWritablePrimary"):
                        break
                    await asyncio.sleep(.1)
                client.close()
                client = AsyncIOMotorClient("mongodb://"+host+"/?replicaSet=test83", serverSelectionTimeoutMS=8000)
                await exercise(client.fixture)
            finally:
                client.close()
                proc.terminate()


asyncio.run(test())
