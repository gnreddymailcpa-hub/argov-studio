"""At most one attempt per tick. Only side-effect-free routing and formatting run unattended."""
import asyncio
import logging
import os
import time

from core import gate, workflow
from core.authz import load_org
from core.db import db, Users, new_id, Audit, now_iso
from core.identity import Identity


def now():
    return int(time.time())


async def enabled():
    value = await db.platform_settings.find_one({"key": "background_runs"})
    return value is None or value["value"].get("enabled") is True


async def tick(execute):
    async with gate.request_slot(db):
        if not await enabled():
            return False
        stamp = now()
        # Claim before execution. Interrupted jobs require explicit owner restart.
        claim = new_id()
        job = await db.schedules.find_one_and_update(
            {"status": "scheduled", "due": {"$lte": stamp}},
            {"$set": {"status": "running", "started": stamp, "claim":claim}}, sort=[("due", 1)])
        if not job:
            return False
        result = {"status": "paused", "reason": "Review workspace access, agent status and saved workflow."}
        try:
            user = await Users.get(job["uid"])
            allowed = {v.strip().lower() for v in (os.environ["STAGING_ALLOWED_EMAILS"] + "," + os.environ.get("SUPER_ADMIN_EMAIL", "")).split(",")}
            if not user or not user.get("email_verified") or user["email"].lower() not in allowed:
                return True
            ident = Identity(job["uid"], "", user["email"], True, "user")
            scope = job["scope"]
            if scope.startswith("org-"):
                organization, member, err = await load_org(scope[4:], ident)
                if err or not member or member["role"] != "Owner" or not organization.get("schedules_enabled",True):
                    return True
            elif scope != "person-" + ident.user_id:
                return True
            ws = await db.workspaces.find_one({"workspace_id": scope, "saved": True})
            if not ws:
                return True
            body = {"requestId":job["id"]+":"+str(job["due"]), "version": ws["version"], "agentId": job["aid"], "index": job["index"]}
            if not await db.schedules.find_one({"id": job["id"], "status": "running", "claim":claim}):
                return True
            if not await enabled():
                # Platform pause happened before dispatch. Keep the due time for resume.
                result = {"status":"scheduled","reason":""}
                return True
            response = await execute(ident, scope, "Owner", body, job["digest"])
            if response.status_code == 200:
                import json
                run = json.loads(response.body)
                result = {"status": "scheduled", "reason": "", "due": now()+job["minutes"]*60,
                          "runId": run["runId"], "trace": run["trace"], "finished": now_iso()}
        finally:
            await db.schedules.update_one({"id": job["id"], "status": "running", "claim":claim}, {"$set": result,"$unset":{"claim":""}})
        return True


async def worker(stop, execute):
    while not stop.is_set():
        try:
            if await tick(execute):
                continue
        except gate.Locked:
            pass
        except Exception:
            logging.exception("Background workflow paused")
        try:
            await asyncio.wait_for(stop.wait(), timeout=10)
        except asyncio.TimeoutError:
            pass
