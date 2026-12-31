import os
import asyncio
import logging
import sys
from pathlib import Path

from dotenv import load_dotenv

ROOT_DIR = Path(__file__).parent
load_dotenv(ROOT_DIR / ".env")
sys.path.insert(0, str(ROOT_DIR))

from fastapi import FastAPI, HTTPException, Request  # noqa: E402
from fastapi.responses import JSONResponse  # noqa: E402
from starlette.middleware.cors import CORSMiddleware  # noqa: E402

from clerk_auth import clerk_router  # noqa: E402
from core.db import client, ensure_schema  # noqa: E402
from core.admin_mfa import router as mfa_router  # noqa: E402
from routes.governance_api import router as governance_router  # noqa: E402
from routes.studio import router as studio_router  # noqa: E402
from routes.tenants import router as tenant_router

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s")
app = FastAPI(title="Argov Studio API (staging)")


@app.exception_handler(HTTPException)
async def http_error(request: Request, exc: HTTPException):
    # Same error envelope as the original Worker: {"error": "..."}
    return JSONResponse({"error": exc.detail}, status_code=exc.status_code, headers={"Cache-Control": "no-store"})


@app.get("/api/healthz")
async def healthz():
    return {"ok": True}


async def service_ready():
    from core import gate
    from core.db import db
    jobs = getattr(app.state, "jobs", None)
    if not getattr(app.state, "reconciled", False) or jobs is None or jobs.done():
        return False
    return not await gate.active(db)


@app.get("/api/readyz")
async def readyz():
    from pymongo.errors import PyMongoError
    try:
        ready = await asyncio.wait_for(service_ready(), timeout=2)
    except (PyMongoError, asyncio.TimeoutError):
        ready = False
    headers = {"Cache-Control": "no-store"}
    if not ready:
        headers["Retry-After"] = "10"
    return JSONResponse({"ok": ready}, status_code=200 if ready else 503, headers=headers)


class ApiProtection:
    """Apply the same privacy headers to successes, redirects and denied requests."""
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or not scope["path"].startswith("/api/"):
            return await self.app(scope, receive, send)
        from starlette.datastructures import MutableHeaders

        async def protected(message):
            if message["type"] == "http.response.start":
                headers = MutableHeaders(scope=message)
                headers["Cache-Control"] = "no-store"
                headers["X-Content-Type-Options"] = "nosniff"
                headers["Referrer-Policy"] = "no-referrer"
            await send(message)

        if len(Request(scope).query_params.getlist("org")) > 1:
            response = JSONResponse({"error": "Choose one organization."}, 400)
            return await response(scope, receive, protected)
        await self.app(scope, receive, protected)


class MaintenanceMiddleware:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or scope["path"] in ("/api/healthz", "/api/readyz"):
            return await self.app(scope, receive, send)
        from core import gate
        from core.db import db
        try:
            async with gate.request_slot(db):
                return await self.app(scope, receive, send)
        except gate.Locked:
            response = JSONResponse({"error": "Database maintenance. Retry shortly."}, 503,
                                    headers={"Retry-After": "30", "Cache-Control": "no-store"})
            await response(scope, receive, send)


app.add_middleware(MaintenanceMiddleware)
if os.getenv("ARGOV_IDENTITY", "clerk") == "clerk":
    app.include_router(clerk_router)
app.include_router(mfa_router)
app.include_router(governance_router)
app.include_router(tenant_router)
from routes.stage82_service import router as stage82_router  # noqa: E402
app.include_router(stage82_router)
from routes.stage82_management import router as stage82_management_router  # noqa: E402
app.include_router(stage82_management_router)
app.include_router(studio_router)
app.add_middleware(CORSMiddleware, allow_credentials=True, allow_origins=[], allow_methods=["GET", "POST", "PUT"], allow_headers=["*"])


app.add_middleware(ApiProtection)


@app.on_event("startup")
async def startup():
    app.state.reconciled = False
    from core.governance import backfill_inventory
    from core import gate
    from core.db import db
    from core.meter import reconcile
    if await gate.journal_applying(db):
        logging.warning("Interrupted database restore detected: maintenance stays on until scripts/restore.py --rollback completes.")
        return
    await db.platform_settings.create_index("key", name="key", unique=True)
    from core import process_owner
    await process_owner.recover(db)
    try:  # usage reconciliation and the budget rebuild run inside the recovery gate (no request can change spend meanwhile)
        async with gate.exclusive(db, "startup usage reconciliation", timeout=30):
            await ensure_schema()
            await process_owner.release_orphans(db)
            await backfill_inventory()
            await reconcile(rebuild=True)
            from core import recovery
            await recovery.interrupt(db)
            await db.schedules.update_many({"status": "running"}, {"$set": {"status": "paused", "reason": "Interrupted. Restart this schedule."}})
        app.state.reconciled = True
    except gate.Locked as e:
        logging.warning("Startup reconciliation skipped: %s", e)
    from core.schedules import worker
    from routes.studio import execute_routing
    app.state.stop_jobs = asyncio.Event()
    app.state.jobs = asyncio.create_task(worker(app.state.stop_jobs, execute_routing))



@app.on_event("startup")
async def championship_startup():
    from triallens82.championship_recovery import startup as recover_championship
    await recover_championship(app.state)


@app.on_event("shutdown")
async def shutdown():
    if hasattr(app.state, "jobs"):
        app.state.stop_jobs.set()
        await app.state.jobs
    client.close()

