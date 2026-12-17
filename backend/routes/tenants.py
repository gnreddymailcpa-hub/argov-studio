import os
import re
"""Customer onboarding and platform subscription administration."""
from fastapi import APIRouter, Depends, Request
from core import safe, commercial, subscriptions as plans
from core.admin_mfa import mfa_elevated
from core.authz import UUID, deny, resolve
from core.db import db, Orgs
from core.identity import Identity, same_origin
from routes.studio import j, limited

router = APIRouter(prefix="/api")


@router.get("/subscription")
async def subscription(request: Request, ident: Identity = Depends(limited)):
    t, err = await resolve(request,ident)
    if err or not t.org or t.role != "Owner":
        return err or deny("Choose an organization you own.")
    scope = t.tenant_id
    agent = {"tenant_id":scope,"asset_type":"agent","lifecycle_status":{"$ne":"retired"}}
    info = await plans.summary(t.org)
    info["estimate"] = await commercial.customer(t.org, info["members"])
    info["onboarding"] = {
        "Invite your team":info["members"]>1 or info["invites"]>0,
        "Save an agent":bool(await db.assets.find_one(agent,{"_id":1})),
        "Assess an agent":bool(await db.ai_reviews.find_one({"tenant_id":scope,"subject":{"$regex":"^agent:"},"action":"assess"},{"_id":1})),
        "Publish an agent":bool(await db.assets.find_one({**agent,"lifecycle_status":"published"},{"_id":1}))}
    return j(info)


@router.get("/tenants")
async def list_tenants(request: Request, after: str = "", ident: Identity = Depends(limited)):
    if not await mfa_elevated(request,ident):
        return deny("Verify Super Admin access.")
    rows = await db.organizations.find({"org_id":{"$gt":after}},{"org_id":1,"name":1,"plan":1}).sort("org_id",1).to_list(51)
    return j({"tenants":[dict(id=o["org_id"],name=o["name"],plan=o["plan"]) for o in rows[:50]],
              "next":rows[49]["org_id"] if len(rows)>50 else None, "payments":False})


@router.get("/tenants/{oid}")
async def tenant(oid: str, request: Request, ident: Identity = Depends(limited)):
    if not await mfa_elevated(request,ident):
        return deny("Verify Super Admin access.")
    org = await Orgs.get(oid) if UUID.fullmatch(oid) else None
    if not org:
        return deny("Organization unavailable.",404)
    return j({**await plans.summary(org),"history":org.get("contract_history",[])})


@router.post("/tenants/{oid}")
async def manage(oid: str, body: plans.Contract, request: Request, ident: Identity = Depends(limited)):
    if not same_origin(request) or not await mfa_elevated(request,ident) or not UUID.fullmatch(oid):
        return deny("Verify Super Admin access.")
    try:
        error = await plans.assign(oid,ident.email,body)
    except safe.Busy:
        return deny("Organization busy. Retry shortly.",409)
    return deny(error,409) if error else j({"saved":True})


@router.get("/release-check")
async def release_check(request: Request, ident: Identity = Depends(limited)):
    if not await mfa_elevated(request,ident):
        return deny("Verify Super Admin access.")
    from core.db import COLLECTIONS
    from core import gate
    revision = os.getenv("ARGOV_RELEASE_SHA","")
    try:
        await db.command("ping")
        missing = set(COLLECTIONS)-set(await db.list_collection_names())
        clean = not await gate.active(db)
    except Exception:
        return deny("Unable to verify database readiness.",503)
    checks = {"Staging environment":os.getenv("APP_ENV")=="staging",
              "Release identifier configured":bool(re.fullmatch("[a-f0-9]{40}",revision)),
              "Expected collections present":not missing,
              "No active restore":clean,
              "Verified administrator session":True}
    from core.assurance import security_checks
    checks.update(security_checks(request.app.state))
    return j({"checks":checks,"revision":revision if checks["Release identifier configured"] else None,
              "ready":all(checks.values())})


@router.get("/commercial")
async def commercial_settings(request: Request, ident: Identity = Depends(limited)):
    if not await mfa_elevated(request, ident):
        return deny("Verify Super Admin access.")
    return j(await commercial.overview())


@router.post("/commercial")
async def commercial_update(body: commercial.Update, request: Request, ident: Identity = Depends(limited)):
    if not same_origin(request) or not await mfa_elevated(request, ident):
        return deny("Verify Super Admin access.")
    if not await commercial.save(body, ident.email):
        return deny("Pricing changed. Reload before editing.", 409)
    return j({"saved": True, "payments": False})
