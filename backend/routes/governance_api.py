"""Governance API: agent inventory (R1 assets), suspension, policies, approvals, execution audit.
All authorization goes through core.authz; all asset changes through core.assets."""
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, Field

import re
import os
from core import releases, models, sovereignty, operations

from core import assets, actions
from core import responsibility as rai
from core.governance import expire_approvals
from core.authz import deny, fallback_orgs, resolve
from core.db import Audit, db, new_id, now_iso
from core.identity import Identity, same_origin
from routes.studio import j, limited

router = APIRouter(prefix="/api/governance")


def _owner(t, request, mutating=False):
    if t.role != "Owner":
        return deny("Only an organization owner can manage governance.")
    if mutating and not same_origin(request):
        return deny("Invalid request origin.")
    return None


def status_label(a, pending_publish):
    if a["lifecycle_status"] == "retired":
        return "Retired"
    if a["operational_status"] == "suspended":
        return "Suspended"
    if a["asset_id"] in pending_publish:
        return "Pending approval"
    if a.get("republish_required"):
        return "Republish required"
    if a["lifecycle_status"] == "published":
        return "Unpublished changes" if a["version"] > (a.get("published_version") or 0) else "Published"
    return "Draft"


@router.get("/agents")
async def agents(request: Request, q: str = "", risk: str = "", lifecycle: str = "", ident: Identity = Depends(limited)):
    t, err = await resolve(request, ident)
    if err:
        return err
    query = {"tenant_id": t.tenant_id, "asset_type": "agent"}  # every member may read the inventory; changes stay Owner-only
    if q.strip():
        rx = re.escape(q.strip()[:120])
        query["$or"] = [{"name": {"$regex": rx, "$options": "i"}}, {"business_owner": {"$regex": rx, "$options": "i"}}, {"asset_id": {"$regex": "^" + rx.lower()}}]
    if risk in ("minimal", "limited", "high", "prohibited"):
        query["risk_class"] = risk
    if lifecycle in ("draft", "published", "retired"):
        query["lifecycle_status"] = lifecycle
    rows = await db.assets.find(query, {"_id": 0, "config_hash": 0, "published_hash": 0}).sort("name", 1).to_list(2000)
    await expire_approvals(t.tenant_id)
    pending = set(await db.approval_requests.distinct("agent_id", {"tenant_id": t.tenant_id, "action": "Publish", "status": "pending"}))
    org_name = t.org["name"] if t.org else "Personal workspace"
    return j({"agents": [{**r, "organization": org_name, "status": status_label(r, pending)} for r in rows], "role": t.role})


@router.get("/agents/{asset_id}/history")
async def agent_history(asset_id: str, request: Request, ident: Identity = Depends(limited)):
    t, err = await resolve(request, ident)
    if err or (err := _owner(t, request)):
        return err
    return j({"events": await Audit.for_subject(t.tenant_id, asset_id)})


class AgentPatch(BaseModel):
    risk_class: str | None = Field(None, pattern="^(minimal|limited|high|prohibited)$")
    autonomy_level: str | None = Field(None, pattern="^L[0-3]$")
    business_owner: str | None = Field(None, max_length=254)
    suspended: bool | None = None
    reason: str | None = Field(None, max_length=200)


@router.patch("/agents/{asset_id}")
async def patch_agent(asset_id: str, body: AgentPatch, request: Request, ident: Identity = Depends(limited)):
    t, err = await resolve(request, ident)
    if err or (err := _owner(t, request, True)):
        return err
    if body.suspended is not None:
        if body.suspended and not (body.reason or "").strip():
            return deny("Give a suspension reason.", 400)
        if not await assets.set_suspended(asset_id, t.tenant_id, body.suspended, (body.reason or "").strip(), ident.email):
            return deny("Agent not found in this workspace.", 404)
    fields = body.model_dump(exclude_none=True, exclude={"suspended", "reason"})
    if fields.get("risk_class") in ("high", "prohibited"):
        # raising risk on a published agent withdraws the published version until it is republished through the gate
        cur = await db.assets.find_one({"asset_id": asset_id, "asset_type": "agent", "tenant_id": t.tenant_id})
        if cur and cur["lifecycle_status"] == "published" and cur["risk_class"] != fields["risk_class"]:
            fields.update(lifecycle_status="draft", published_hash=None, published_version=None, republish_required=True)
    if fields:
        res = await db.assets.update_one({"asset_id": asset_id, "asset_type": "agent", "tenant_id": t.tenant_id, "lifecycle_status": {"$ne": "retired"}}, {"$set": {**fields, "updated_at": now_iso(), "updated_by": ident.email}})
        if not res.matched_count:
            return deny("Agent not found in this workspace.", 404)
        await Audit.log(t.tenant_id, ident.email, "agent_governance_update", ", ".join(f"{k}={v}" for k, v in fields.items() if k not in ("published_hash", "published_version")), subject=asset_id)
    return j({"ok": True})


class PolicyIn(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    effect: str = Field(pattern="^(ALLOW|DENY|REQUIRE_APPROVAL|MONITOR)$")
    conditions: dict = {}
    priority: int = Field(100, ge=0, le=10000)
    enabled: bool = True


@router.get("/policies")
async def policies(request: Request, ident: Identity = Depends(limited)):
    t, err = await resolve(request, ident)
    if err or (err := _owner(t, request)):
        return err
    return j({"capabilities": actions.catalog(), "policies": await db.governance_policies.find({"tenant_id": t.tenant_id}, {"_id": 0}).sort("priority", 1).to_list(500)})


@router.post("/policies")
async def create_policy(body: PolicyIn, request: Request, ident: Identity = Depends(limited)):
    t, err = await resolve(request, ident)
    if err or (err := _owner(t, request, True)):
        return err
    allowed = {"risk_class", "autonomy_level", "kind", "tool", "lifecycle_status", "min_estimated_cost_usd", "capability", "role"}
    for field, options in (("capability", list(actions.CONTRACTS)), ("role", ["Owner", "Editor", "Viewer"])):
        if field in body.conditions and body.conditions[field] not in options:
            return deny("Invalid "+field, 400)
    if set(body.conditions) - allowed:
        return deny("Unsupported condition. Use: " + ", ".join(sorted(allowed)), 400)
    pid = new_id()
    await db.governance_policies.insert_one({"policy_id": pid, "tenant_id": t.tenant_id, **body.model_dump(), "version": 1, "created_by": ident.email, "created_at": now_iso()})
    await Audit.log(t.tenant_id, ident.email, "policy_created", f"{body.name} {body.effect}", subject=pid)
    return j({"policy_id": pid})


@router.patch("/policies/{policy_id}")
async def toggle_policy(policy_id: str, body: dict, request: Request, ident: Identity = Depends(limited)):
    t, err = await resolve(request, ident)
    if err or (err := _owner(t, request, True)):
        return err
    if not isinstance(body.get("enabled"), bool):
        return deny("Send enabled: true or false.", 400)
    res = await db.governance_policies.update_one({"policy_id": policy_id, "tenant_id": t.tenant_id}, {"$set": {"enabled": body["enabled"], "updated_at": now_iso()}, "$inc": {"version": 1}})
    if not res.matched_count:
        return deny("Policy not found.", 404)
    await Audit.log(t.tenant_id, ident.email, "policy_toggled", f"enabled={body['enabled']}", subject=policy_id)
    return j({"ok": True})


def _public(r):
    exp = r["expires_at"]
    return {k: v for k, v in {**r, "expires_at": exp.isoformat() if hasattr(exp, "isoformat") else exp}.items()
            if k not in ("input_hash", "binding_hash", "tool_args_hash", "policy_fingerprint")}


@router.get("/approvals")
async def approvals(request: Request, ident: Identity = Depends(limited)):
    t, err = await resolve(request, ident, allow_fallback=True)
    if err:
        return err
    await expire_approvals(t.tenant_id)
    q = {"tenant_id": t.tenant_id} if t.role in ("Owner", "FallbackApprover") else {"tenant_id": t.tenant_id, "requested_by": ident.user_id}
    rows = await db.approval_requests.find(q, {"_id": 0}).sort("created_at", -1).to_list(300)
    return j({"approvals": [{**_public(r), "can_decide": r["status"] == "pending" and r["requested_by"] != ident.user_id and (t.role == "Owner" or (not r.get("capability") and not r.get("owner_review") and t.role == "FallbackApprover"))} for r in rows],
              "role": t.role})


@router.get("/fallback-approvals")
async def fallback_approvals(request: Request, ident: Identity = Depends(limited)):
    """Super Admin (MFA) view across the explicitly authorized synthetic staging organizations only."""
    from core.admin_mfa import mfa_elevated
    if not await mfa_elevated(request, ident):
        return deny("Super Admin MFA required.")
    orgs = ["org-" + o for o in fallback_orgs()]
    rows = await db.approval_requests.find({"tenant_id": {"$in": orgs}, "status": "pending"}, {"_id": 0}).sort("created_at", -1).to_list(300)
    return j({"approvals": [{**_public(r), "org": r["tenant_id"][4:], "can_decide": r["requested_by"] != ident.user_id and not r.get("capability") and not r.get("owner_review")} for r in rows]})


class DecisionIn(BaseModel):
    decision: str = Field(pattern="^(approve|reject)$")
    reason: str = Field("", max_length=300)


@router.post("/approvals/{approval_id}")
async def decide(approval_id: str, body: DecisionIn, request: Request, ident: Identity = Depends(limited)):
    t, err = await resolve(request, ident, allow_fallback=True)
    if err:
        return err
    if not same_origin(request):
        return deny("Invalid request origin.")
    if t.role not in ("Owner", "FallbackApprover"):
        return deny("Only an independent organization owner can decide approvals.")
    if body.decision == "reject" and not body.reason.strip():
        return deny("Give a reason for rejecting.", 400)
    req = await db.approval_requests.find_one({"approval_id": approval_id, "tenant_id": t.tenant_id})
    if not req:
        return deny("Approval request not found.", 404)
    if (req.get("capability") or req.get("owner_review")) and t.role != "Owner":
        return deny("This action requires an independent workspace owner.")
    if req["requested_by"] == ident.user_id:
        return deny("You cannot approve or reject your own request.")
    exp = req["expires_at"] if req["expires_at"].tzinfo else req["expires_at"].replace(tzinfo=timezone.utc)
    if exp <= datetime.now(timezone.utc):
        await db.approval_requests.update_one({"approval_id": approval_id, "status": "pending"}, {"$set": {"status": "expired"}})
        return deny("This request expired. The requester can run the agent again to create a new one.", 409)
    status = "approved" if body.decision == "approve" else "rejected"
    res = await db.approval_requests.update_one({"approval_id": approval_id, "tenant_id":t.tenant_id, "status": "pending",
                                                 "expires_at":{"$gt":datetime.now(timezone.utc)}},
                                                {"$set": {"status": status, "decided_by": ident.email, "decided_by_id": ident.user_id, "decision_reason": body.reason.strip(), "decided_at": now_iso(),
                                                          "decided_as": t.role}})
    if not res.modified_count:
        return deny("This request was already decided.", 409)
    await Audit.log(t.tenant_id, ident.email, "approval_" + status, body.reason.strip(), subject=req.get("agent_id"))
    return j({"status": status})


@router.get("/audit")
async def execution_audit(request: Request, ident: Identity = Depends(limited)):
    t, err = await resolve(request, ident)
    if err or (err := _owner(t, request)):
        return err
    return j({"events": await db.execution_audit.find({"tenant_id": t.tenant_id}, {"_id": 0}).sort("timestamp", -1).to_list(200)})




@router.get("/releases")
async def release_view(request: Request, ident: Identity = Depends(limited)):
    t, err = await resolve(request, ident)
    if err or (err := _owner(t, request)):
        return err
    if t.personal:
        return deny("Use an organization with independent Owners.")
    return j(await releases.view(t.tenant_id, ident.user_id))


@router.post("/releases")
async def release_update(body: releases.Command, request: Request, ident: Identity = Depends(limited)):
    t, err = await resolve(request, ident)
    if err or (err := _owner(t, request, True)):
        return err
    if t.personal:
        return deny("Use an organization with independent Owners.")
    return j(await releases.change(t.tenant_id, ident.user_id, body))


@router.get("/reviews")
async def reviews(request: Request, evidence: bool = False, ident: Identity = Depends(limited)):
    t, err = await resolve(request, ident)
    if err:
        return err
    if t.role != "Owner":
        return j({"owner":False}) if not evidence else deny("Owner access required.")
    query = {"tenant_id":t.tenant_id}
    if evidence:
        events = await db.ai_reviews.find(query, {"_id":0}).sort("time",-1).to_list(500)
        runs = await db.execution_audit.find(query, {"_id":0,"event_id":1,"timestamp":1,"agent_id":1,
            "agent_version":1,"model":1,"release_evidence":1,"decision.effect":1,"outcome":1}).sort("timestamp",-1).to_list(500)
        return j({"workspace":t.tenant_id,"generated":now_iso(),"releaseControl":(await releases.read(t.tenant_id)).get("release"),
                  "latestReviews":events,"latestExecutions":runs})
    pipeline = [{"$match":query},{"$sort":{"subject":1,"revision":-1}},
                {"$group":{"_id":"$subject","row":{"$first":"$$ROOT"}}}]
    records = {r["_id"]:r["row"] async for r in db.ai_reviews.aggregate(pipeline)}
    items = []
    for subject,(name,version) in (await rai.targets(t.tenant_id)).items():
        row = records.get(subject,{})
        status, reason = rai.outcome(row,version)
        items.append(dict(subject=subject,name=name,version=version,status=status,reason=reason,
                          revision=row.get("revision",0),incident=row.get("incident"),assessment=row.get("assessment"),
                          lastReason=row.get("reason"),actor=row.get("actor"),time=row.get("time")))
    return j({"owner":True,"items":items})


@router.post("/reviews")
async def review_update(body: rai.Review, request: Request, ident: Identity = Depends(limited)):
    t, err = await resolve(request, ident)
    if err or (err := _owner(t,request,True)):
        return err
    if not await rai.record(t.tenant_id, body, ident.email):
        return deny("Review changed or action unavailable. Refresh and retry.",409)
    await Audit.log(t.tenant_id, ident.email, "review_"+body.action, body.subject)
    return j({"saved":True})


@router.get("/sovereignty")
async def boundaries(request: Request, ident: Identity = Depends(limited)):
    t, err = await resolve(request, ident)
    if err or (err := _owner(t, request)):
        return err
    scope = t.tenant_id
    return j({"policy":await sovereignty.policy(scope), "profiles":list(models.catalog(scope).values()),
              "active":await models.active(scope), "customerVault":bool(sovereignty.key_refs(scope)),
              "identity":os.getenv("ARGOV_IDENTITY","clerk")})


@router.post("/sovereignty")
async def set_boundary(body: sovereignty.Boundary, request: Request, ident: Identity = Depends(limited)):
    t, err = await resolve(request, ident)
    if err or (err := _owner(t, request, True)):
        return err
    if not await sovereignty.update(t.tenant_id, ident.email, body, models.catalog(t.tenant_id).values()):
        return deny("Policy changed or no matching route. Refresh and check provisioned models.",409)
    return j({"saved":True})


@router.get("/operations")
async def operations_summary(request: Request, days: int = 7, export: bool = False, ident: Identity = Depends(limited)):
    t, err = await resolve(request,ident)
    if err or (err := _owner(t,request)):
        return err
    if days not in (1,7,30):
        return deny("Choose 1, 7 or 30 days.",400)
    data = await operations.dashboard(t.tenant_id,ident.user_id,days,export)
    if export:
        await Audit.log(t.tenant_id,ident.email,"operations_export",str(days))
    return j(data)


class Targets(BaseModel):
    revision: int = Field(strict=True,ge=0,le=2147483647)
    success: int = Field(strict=True,ge=1,le=100)
    latency: int = Field(strict=True,ge=1,le=600000)


@router.post("/operations/targets")
async def set_targets(body: Targets, request: Request, ident: Identity = Depends(limited)):
    t, err = await resolve(request,ident)
    if err or (err := _owner(t,request,True)):
        return err
    if not await operations.configure(t.tenant_id,ident.email,body.revision,body.success,body.latency):
        return deny("Targets changed. Refresh and retry.",409)
    return j({"saved":True})


class Resume(BaseModel):
    id: str = Field(max_length=64)
    started: int = Field(strict=True, ge=0)


@router.post("/operations/resume")
async def resume_job(body: Resume, request: Request, ident: Identity = Depends(limited)):
    t, err = await resolve(request,ident)
    if err or (err := _owner(t,request,True)):
        return err
    if t.org and not t.org.get("schedules_enabled",True):
        return deny("Background scheduling is disabled for this plan.")
    if not await operations.resume(t.tenant_id,ident,body.id,body.started):
        return deny("Cannot resume. Check the original owner, schedule, saved workflow and routing policy.",409)
    return j({"scheduled":True})
