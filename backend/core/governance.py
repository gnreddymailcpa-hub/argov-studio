"""Governance engine: Policy Decision Point (ALLOW/DENY/REQUIRE_APPROVAL/MONITOR),
single-use approval grants and execution audit. Enforcement is backend-only and runs before model and tool execution."""
import hashlib
import json
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone

from pymongo import ReturnDocument

from core import assets
from core.authz import eligible_approvers
from core.db import db, new_id, now_iso

RANK = {"ALLOW": 0, "MONITOR": 1, "REQUIRE_APPROVAL": 2, "DENY": 3}
APPROVAL_TTL = timedelta(hours=72)


@dataclass
class Decision:
    effect: str = "ALLOW"
    reasons: list = field(default_factory=list)
    policy_ids: list = field(default_factory=list)
    approval_id: str | None = None

    def add(self, effect, reason, policy_id=None):
        if RANK[effect] > RANK[self.effect]:
            self.effect = effect
        self.reasons.append(reason)
        if policy_id:
            self.policy_ids.append(policy_id)

    def as_dict(self):
        return {"effect": self.effect, "reasons": self.reasons, "policy_ids": self.policy_ids, **({"approval_id": self.approval_id} if self.approval_id else {})}


def _hash(obj) -> str:
    return hashlib.sha256(json.dumps(obj, sort_keys=True, default=str).encode()).hexdigest()


# ---------- Policy Decision Point ----------
def _matches(cond: dict, ctx: dict) -> bool:
    for key in ("risk_class", "autonomy_level", "kind", "tool", "lifecycle_status"):
        if key in cond:
            want = cond[key] if isinstance(cond[key], list) else [cond[key]]
            if ctx.get(key) not in want:
                return False
    if "min_estimated_cost_usd" in cond and ctx.get("estimated_cost_usd", 0) < cond["min_estimated_cost_usd"]:
        return False
    return True


async def evaluate(ctx: dict) -> tuple[Decision, dict | None]:
    """ctx: tenant_id, workspace_id, user_id, role, kind (Chat|Workflow|Team|Builder|Publish), asset_id, model, tool, tool_args,
    tools_offered, input_hash, estimated_cost_usd. Authorization uses the immutable asset id only."""
    d = Decision()
    if ctx["role"] not in ("Owner", "Editor"):
        d.add("DENY", "Your role cannot run or publish agents. Ask an owner for Editor access.")
        return d, None
    agent = None
    if ctx["kind"] == "Builder":
        if ctx.get("tools_offered") or ctx.get("tool"):
            d.add("DENY", "Drafting with AI cannot use tools.")
            return d, None
        d.add("MONITOR", "AI drafting (no saved agent, no tools).")
    else:
        if not ctx.get("asset_id"):
            d.add("DENY", "Save this agent (or assign a saved agent to this team role) before running it.")
            return d, None
        agent = await assets.get(ctx["asset_id"], ctx["workspace_id"])
        if not agent or agent["asset_type"] != "agent":
            d.add("DENY", "This agent is not registered in this workspace. Save it, then retry.")
            return d, None
        ctx.update(risk_class=agent["risk_class"], autonomy_level=agent["autonomy_level"], lifecycle_status=agent["lifecycle_status"], asset_version=agent["version"])
        if agent["operational_status"] == "suspended" or agent["lifecycle_status"] == "retired":
            d.add("DENY", "This agent is suspended or retired. An owner can resume it from Governance.")
            return d, agent
        if agent["risk_class"] == "prohibited":
            d.add("DENY", "This agent is classified as prohibited risk.")
            return d, agent
        if ctx.get("mode", "draft") == "draft" and ctx["kind"] != "Publish":
            d.add("MONITOR", "Draft test run (browser configuration) is monitored.")
        if ctx["model"] not in agent.get("approved_model_ids", []):
            d.add("DENY", f"Model {ctx['model']} is not approved for this agent.")
            return d, agent
        if ctx.get("tool"):
            if ctx["tool"] not in assets.LOCAL_TOOLS:
                d.add("DENY", "External tool actions are disabled in staging until secure server-side execution is available.")
                return d, agent
            if ctx["tool"] not in ctx.get("tool_permissions", agent.get("tool_permissions", {})):
                d.add("DENY", f"The {ctx['tool']} tool is not permitted for this agent. Enable it in the agent's saved tool settings.")
                return d, agent
        if ctx["kind"] == "Publish" and agent["risk_class"] == "high":
            d.add("REQUIRE_APPROVAL", "High-risk agents need approval before publishing.")
    model = await db.model_registry.find_one({"model_id": ctx["model"]})
    if not model or model["status"] != "approved":
        d.add("DENY", f"Model {ctx['model']} is not approved on this platform.")
        return d, agent
    pols = await db.governance_policies.find({"tenant_id": {"$in": [ctx["tenant_id"], "platform"]}, "enabled": True}, {"_id": 0}).sort("priority", 1).to_list(500)
    matched = [p for p in pols if _matches(p["conditions"], ctx)]
    for p in matched:
        d.add(p["effect"], f"Policy: {p['name']}", p["policy_id"])
    ctx["policy_fingerprint"] = _hash(sorted((p["policy_id"], p["version"]) for p in matched))
    if d.effect == "REQUIRE_APPROVAL":
        await _approval_gate(d, ctx, agent)
    return d, agent


def binding(ctx, agent) -> dict:
    """Everything an approval is bound to; any change produces a different binding and invalidates the grant."""
    return {"tenant_id": ctx["tenant_id"], "workspace_id": ctx["workspace_id"], "requested_by": ctx["user_id"], "agent_id": (agent or {}).get("asset_id", "builder"),
            "agent_version": ctx["published_version"] if ctx.get("mode") == "published" else (agent or {}).get("version", 0),
            "mode": ctx.get("mode", "draft"), "published_hash": ctx.get("published_hash"), "action": ctx["kind"] if not ctx.get("tool") else "Tool", "tool": ctx.get("tool"),
            "tool_args_hash": _hash(ctx.get("tool_args")) if ctx.get("tool") else None, "input_hash": ctx["input_hash"], "policy_fingerprint": ctx.get("policy_fingerprint")}


async def _approval_gate(d: Decision, ctx, agent):
    """Only an approved, unexpired, single-use grant with an identical binding lets execution continue."""
    b = binding(ctx, agent)
    bh = _hash(b)
    now = datetime.now(timezone.utc)
    await db.approval_requests.update_many({"status": "pending", "expires_at": {"$lte": now}}, {"$set": {"status": "expired"}})
    grant = await db.approval_requests.find_one_and_update({"binding_hash": bh, "status": "approved", "expires_at": {"$gt": now}},
                                                           {"$set": {"status": "used", "used_at": now_iso()}}, return_document=ReturnDocument.AFTER)
    if grant:
        d.effect = "MONITOR"
        d.reasons.append("Approved by " + grant.get("decided_by", "approver"))
        d.approval_id = grant["approval_id"]
        return
    pending = await db.approval_requests.find_one({"binding_hash": bh, "status": "pending"})
    if pending:
        d.approval_id = pending["approval_id"]
        return
    who = await eligible_approvers(ctx["tenant_id"], ctx["user_id"])
    if not who:
        d.add("DENY", "Approval is required but no independent approver exists here. Invite a second owner to this organization "
                      "(personal workspaces cannot approve their own agents) and run it again.")
        return
    aid = new_id()
    await db.approval_requests.insert_one({**b, "binding_hash": bh, "approval_id": aid, "status": "pending", "requested_email": ctx.get("email"),
                                           "agent_name": (agent or {}).get("name", "AI drafting"), "risk_class": (agent or {}).get("risk_class"),
                                           "reasons": list(d.reasons), "approver_hint": who, "created_at": now_iso(), "expires_at": now + APPROVAL_TTL})
    d.approval_id = aid
    d.reasons.append("Waiting for " + who)


# ---------- execution audit (no prompts, outputs, credentials) ----------
async def audit(execution_id, ctx, agent, step, decision: Decision, outcome, usage=None):
    u = usage or {}
    await db.execution_audit.insert_one({
        "event_id": new_id(), "execution_id": execution_id, "tenant_id": ctx["tenant_id"], "user_id": ctx["user_id"], "step": step,
        "agent_id": (agent or {}).get("asset_id"), "agent_version": (agent or {}).get("version"), "agent_name": (agent or {}).get("name"), "kind": ctx["kind"], "mode": ctx.get("mode", "draft"),
        "published_version": ctx.get("published_version"),
        "model": ctx["model"], "tool_name": ctx.get("tool"), "decision": decision.as_dict(), "outcome": outcome, "input_hash": ctx["input_hash"],
        "input_tokens": int(u.get("input", 0)), "output_tokens": int(u.get("output", 0)), "cached_tokens": int(u.get("cached", 0)), "cost_nanousd": int(u.get("cost", 0)),
        "timestamp": now_iso()})


def input_hash(body) -> str:
    return _hash({"input": body.get("input"), "instructions": body.get("instructions")})


async def backfill_inventory():
    """Startup, idempotent: R1 migration from agent_registry, then registers any saved agent still lacking an asset."""
    await assets.migrate_from_agent_registry()
    for ws in await db.workspaces.find({"saved": True}, {"_id": 0}).to_list(None):
        wid = ws["workspace_id"]
        rows = await db.agents.find({"workspace_id": wid, "version": ws["version"]}).sort("position", 1).to_list(None)
        if not rows:
            continue
        live = {a["asset_id"]: a for a in await assets.active(wid)}
        known = set(live)
        for r in rows:  # repair migrated assets: committed tool permissions and the approved published snapshot hash
            a, cfg = live.get(r["config"].get("agentId")), r["config"]
            if not a:
                continue
            fix = {}
            if a.get("migrated_from") and a.get("tool_permissions") != assets.tool_permissions(cfg):
                fix["tool_permissions"] = assets.tool_permissions(cfg)
            if a["lifecycle_status"] == "published" and not a.get("published_hash") and isinstance(cfg.get("published"), dict):
                fix.update(published_hash=assets.fingerprint(cfg["published"]), published_version=a.get("published_version") or a["version"])
            if fix:
                await db.assets.update_one({"asset_id": a["asset_id"]}, {"$set": fix})
        if all(r["config"].get("agentId") in known for r in rows):
            continue
        cfgs = [r["config"] for r in rows]
        await assets.assign_ids(wid, cfgs)
        for r, c in zip(rows, cfgs):
            await db.agents.update_one({"_id": r["_id"]}, {"$set": {"config.agentId": c["agentId"]}})
        owner = await db.users.find_one({"user_id": ws.get("owner_id")}) if ws.get("owner_id") else None
        if not owner and ws.get("org_id"):
            m = await db.memberships.find_one({"org_id": ws["org_id"], "role": "Owner"})
            owner = {"email": m["email"]} if m else None
        await assets.sync_agents(wid, wid, cfgs, (owner or {}).get("email", "system:backfill"))
