"""Governance API foundations: AI inventory, policies, approvals and execution audit. Owner-only management, backend-enforced."""
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, Field

from core.admin_mfa import mfa_elevated
from core.db import Audit, db, new_id, now_iso
from core.identity import Identity, same_origin
from routes.studio import j, limited, load_org

router = APIRouter(prefix="/api/governance")
EFFECTS = ["ALLOW", "DENY", "REQUIRE_APPROVAL", "MONITOR"]


async def tenant(request: Request, ident: Identity):
    """Returns (tenant_id, role, error). Personal workspaces act as their own tenant with the user as Owner."""
    oid = request.query_params.get("org")
    if oid is None:
        return "person-" + ident.user_id, "Owner", None
    org, member, err = await load_org(oid, ident)
    if err or not member:
        return None, None, err or j({"error": "Organization access denied."}, 403)
    return "org-" + oid, member["role"], None


def owner_only(role, request: Request, mutating=False):
    if role != "Owner":
        return j({"error": "Only an organization owner can manage governance."}, 403)
    if mutating and not same_origin(request):
        return j({"error": "Invalid request origin."}, 403)
    return None


@router.get("/agents")
async def agents(request: Request, ident: Identity = Depends(limited)):
    tid, role, err = await tenant(request, ident)
    if err:
        return err
    if role == "Viewer":
        return j({"error": "Viewers cannot see the AI inventory."}, 403)
    return j({"agents": await db.agent_registry.find({"tenant_id": tid}, {"_id": 0, "config_hash": 0}).sort("name", 1).to_list(2000)})


class AgentPatch(BaseModel):
    risk_class: str | None = Field(None, pattern="^(minimal|limited|high|prohibited)$")
    autonomy_level: str | None = Field(None, pattern="^L[0-3]$")
    lifecycle_status: str | None = Field(None, pattern="^(draft|in_review|approved|published)$")
    business_owner: str | None = Field(None, max_length=254)
    suspended: bool | None = None
    reason: str | None = Field(None, max_length=200)


@router.patch("/agents/{agent_id}")
async def patch_agent(agent_id: str, body: AgentPatch, request: Request, ident: Identity = Depends(limited)):
    tid, role, err = await tenant(request, ident)
    if err or (err := owner_only(role, request, True)):
        return err
    changes = body.model_dump(exclude_none=True)
    reason = changes.pop("reason", "")
    if "suspended" in changes:
        changes.update(suspended_reason=reason, suspended_by=ident.email, suspended_at=now_iso()) if changes["suspended"] else changes.update(suspended_reason="", reinstated_by=ident.email)
    res = await db.agent_registry.update_one({"agent_id": agent_id, "tenant_id": tid, "lifecycle_status": {"$ne": "retired"}}, {"$set": {**changes, "updated_at": now_iso(), "updated_by": ident.email}})
    if not res.matched_count:
        return j({"error": "Agent not found in this workspace."}, 404)
    await Audit.log(tid, ident.email, "agent_governance_update", f"{agent_id} {sorted(changes)}")
    return j({"ok": True})


class PolicyIn(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    effect: str = Field(pattern="^(ALLOW|DENY|REQUIRE_APPROVAL|MONITOR)$")
    conditions: dict = {}
    priority: int = Field(100, ge=0, le=10000)
    enabled: bool = True


@router.get("/policies")
async def policies(request: Request, ident: Identity = Depends(limited)):
    tid, role, err = await tenant(request, ident)
    if err or (err := owner_only(role, request)):
        return err
    return j({"policies": await db.governance_policies.find({"tenant_id": tid}, {"_id": 0}).sort("priority", 1).to_list(500)})


@router.post("/policies")
async def create_policy(body: PolicyIn, request: Request, ident: Identity = Depends(limited)):
    tid, role, err = await tenant(request, ident)
    if err or (err := owner_only(role, request, True)):
        return err
    allowed = {"risk_class", "autonomy_level", "kind", "tool", "lifecycle_status", "min_estimated_cost_usd"}
    if set(body.conditions) - allowed:
        return j({"error": "Unsupported condition. Use: " + ", ".join(sorted(allowed))}, 400)
    pid = new_id()
    await db.governance_policies.insert_one({"policy_id": pid, "tenant_id": tid, **body.model_dump(), "version": 1, "created_by": ident.email, "created_at": now_iso()})
    await Audit.log(tid, ident.email, "policy_created", f"{pid} {body.effect}")
    return j({"policy_id": pid})


@router.patch("/policies/{policy_id}")
async def toggle_policy(policy_id: str, body: dict, request: Request, ident: Identity = Depends(limited)):
    tid, role, err = await tenant(request, ident)
    if err or (err := owner_only(role, request, True)):
        return err
    if not isinstance(body.get("enabled"), bool):
        return j({"error": "Send enabled: true or false."}, 400)
    res = await db.governance_policies.update_one({"policy_id": policy_id, "tenant_id": tid}, {"$set": {"enabled": body["enabled"], "updated_at": now_iso()}, "$inc": {"version": 1}})
    if not res.matched_count:
        return j({"error": "Policy not found."}, 404)
    await Audit.log(tid, ident.email, "policy_toggled", f"{policy_id} enabled={body['enabled']}")
    return j({"ok": True})


@router.get("/approvals")
async def approvals(request: Request, ident: Identity = Depends(limited)):
    tid, role, err = await tenant(request, ident)
    if err:
        return err
    q = {"tenant_id": tid} if role == "Owner" else {"tenant_id": tid, "requested_by": ident.user_id}
    rows = await db.approval_requests.find(q, {"_id": 0, "input_hash": 0}).sort("created_at", -1).to_list(200)
    for r in rows:
        r["expires_at"] = r["expires_at"].isoformat() if hasattr(r["expires_at"], "isoformat") else r["expires_at"]
    return j({"approvals": rows})


@router.post("/approvals/{approval_id}")
async def decide(approval_id: str, body: dict, request: Request, ident: Identity = Depends(limited)):
    tid, role, err = await tenant(request, ident)
    if err:
        return err
    if not same_origin(request) or body.get("decision") not in ("approve", "deny"):
        return j({"error": "Send decision: approve or deny."}, 400)
    personal = tid.startswith("person-")
    if (personal and not (await mfa_elevated(request, ident))) or (not personal and role != "Owner"):
        return j({"error": "Only an organization owner (or a verified Super Admin for personal workspaces) can decide approvals."}, 403)
    req = await db.approval_requests.find_one({"approval_id": approval_id, "tenant_id": tid})
    if not req:
        return j({"error": "Approval request not found."}, 404)
    if req["requested_by"] == ident.user_id:
        return j({"error": "You cannot approve your own request. Ask another owner."}, 403)
    exp = req["expires_at"] if req["expires_at"].tzinfo else req["expires_at"].replace(tzinfo=timezone.utc)
    if exp <= datetime.now(timezone.utc):
        await db.approval_requests.update_one({"approval_id": approval_id, "status": "pending"}, {"$set": {"status": "expired"}})
        return j({"error": "This request expired. Run the agent again to create a new one."}, 409)
    status = "approved" if body["decision"] == "approve" else "denied"
    res = await db.approval_requests.update_one({"approval_id": approval_id, "status": "pending"}, {"$set": {"status": status, "decided_by": ident.email, "decided_at": now_iso()}})
    if not res.modified_count:
        return j({"error": "This request was already decided."}, 409)
    await Audit.log(tid, ident.email, "approval_" + status, approval_id)
    return j({"status": status})


@router.get("/audit")
async def execution_audit(request: Request, ident: Identity = Depends(limited)):
    tid, role, err = await tenant(request, ident)
    if err or (err := owner_only(role, request)):
        return err
    return j({"events": await db.execution_audit.find({"tenant_id": tid}, {"_id": 0}).sort("timestamp", -1).to_list(200)})
