"""Governance foundations: AI inventory sync, Policy Decision Point (ALLOW/DENY/REQUIRE_APPROVAL/MONITOR),
single-use approval grants and execution audit. Enforcement is backend-only and runs before model and tool execution."""
import hashlib
import json
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone

from pymongo import ReturnDocument

from core.db import db, new_id, now_iso

RANK = {"ALLOW": 0, "MONITOR": 1, "REQUIRE_APPROVAL": 2, "DENY": 3}
APPROVAL_TTL = timedelta(hours=72)
UNREGISTERED_KINDS = {"Builder", "Team"}  # drafting a new agent / ad-hoc team roles have no saved agent yet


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


# ---------- AI inventory ----------
async def _active(workspace_id):
    return await db.agent_registry.find({"workspace_id": workspace_id, "lifecycle_status": {"$ne": "retired"}}, {"_id": 0}).to_list(5000)


async def assign_ids(workspace_id, agents):
    """Read-only: gives each agent config a stable agentId (kept by id, else by name) before the save is attempted."""
    existing = await _active(workspace_id)
    ids = {a["agent_id"] for a in existing}
    by_name = {}
    for a in existing:
        by_name.setdefault(a["name"], []).append(a["agent_id"])
    seen = set()
    for a in agents:
        aid = a.get("agentId") if isinstance(a.get("agentId"), str) and a.get("agentId") in ids and a.get("agentId") not in seen else None
        if not aid:
            same = [x for x in by_name.get(str(a.get("nameInput", ""))[:120], []) if x not in seen]
            aid = same[0] if same else new_id()
        a["agentId"] = aid
        seen.add(aid)


async def sync_inventory(workspace_id, tenant_id, agents, actor):
    """After a committed save: upserts agent_registry. Removed agents become retired, never deleted."""
    by_id = {a["agent_id"]: a for a in await _active(workspace_id)}
    seen = set()
    for a in agents:
        aid = a["agentId"]
        seen.add(aid)
        cfg_hash = _hash({k: v for k, v in a.items() if k not in ("agentId", "published")})
        cur = by_id.get(aid)
        if cur is None:
            await db.agent_registry.insert_one({
                "agent_id": aid, "tenant_id": tenant_id, "workspace_id": workspace_id, "name": str(a.get("nameInput", ""))[:120], "agent_version": 1, "config_hash": cfg_hash,
                "business_owner": actor, "risk_class": "limited", "lifecycle_status": "published" if a.get("published") else "draft", "autonomy_level": "L0",
                "approved_model_ids": ["openai:gpt-4.1-mini"], "tool_permission_ids": [], "budget_ref": tenant_id, "policy_ids": [], "suspended": False,
                "created_at": now_iso(), "updated_at": now_iso(), "created_by": actor, "updated_by": actor})
            continue
        update = {"name": str(a.get("nameInput", ""))[:120], "updated_at": now_iso(), "updated_by": actor}
        if cur["lifecycle_status"] in ("draft", "published"):
            update["lifecycle_status"] = "published" if a.get("published") else "draft"
        inc = {}
        if cur.get("config_hash") != cfg_hash:
            update["config_hash"] = cfg_hash
            inc = {"agent_version": 1}
        await db.agent_registry.update_one({"agent_id": aid}, {"$set": update, **({"$inc": inc} if inc else {})})
    gone = [x for x in by_id if x not in seen]
    if gone:
        await db.agent_registry.update_many({"agent_id": {"$in": gone}}, {"$set": {"lifecycle_status": "retired", "updated_at": now_iso(), "updated_by": actor}})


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
    """ctx: tenant_id, workspace_id, user_id, role, kind, agent_name, model, tool (optional), input_hash. Returns (decision, agent)."""
    d = Decision()
    if ctx["role"] == "Viewer":
        d.add("DENY", "Viewers cannot run agents. Ask an owner for Editor access.")
        return d, None
    agent = None
    if ctx.get("agent_id"):
        agent = await db.agent_registry.find_one({"agent_id": ctx["agent_id"], "workspace_id": ctx["workspace_id"]}, {"_id": 0})
    else:
        found = await db.agent_registry.find({"workspace_id": ctx["workspace_id"], "name": ctx.get("agent_name", ""), "lifecycle_status": {"$ne": "retired"}}, {"_id": 0}).to_list(3)
        if len(found) > 1:
            d.add("DENY", "Two agents share this name. Rename one so governance can identify it.")
            return d, None
        agent = found[0] if found else None
    if agent is None:
        if ctx["kind"] in UNREGISTERED_KINDS:
            d.add("MONITOR", "Unregistered execution (drafting or ad-hoc team role).")
        else:
            d.add("DENY", "Agent is not in the AI inventory. Save the agent, then run it again.")
            return d, None
    else:
        ctx.update(risk_class=agent["risk_class"], autonomy_level=agent["autonomy_level"], lifecycle_status=agent["lifecycle_status"])
        if agent["suspended"] or agent["lifecycle_status"] in ("suspended", "retired"):
            d.add("DENY", "Agent is suspended or retired. An owner must reinstate it.")
            return d, agent
        if agent["risk_class"] == "prohibited":
            d.add("DENY", "Agent is classified as prohibited risk.")
            return d, agent
        if agent["lifecycle_status"] == "draft":
            d.add("MONITOR", "Draft agent run is monitored.")
        if ctx["model"] not in agent.get("approved_model_ids", []):
            d.add("DENY", f"Model {ctx['model']} is not approved for this agent.")
            return d, agent
    model = await db.model_registry.find_one({"model_id": ctx["model"]})
    if not model or model["status"] != "approved":
        d.add("DENY", f"Model {ctx['model']} is not approved on this platform.")
        return d, agent
    pols = await db.governance_policies.find({"tenant_id": {"$in": [ctx["tenant_id"], "platform"]}, "enabled": True}, {"_id": 0}).sort("priority", 1).to_list(500)
    for p in pols:
        if _matches(p["conditions"], ctx):
            d.add(p["effect"], f"Policy: {p['name']}", p["policy_id"])
    if d.effect == "REQUIRE_APPROVAL":
        await _approval_gate(d, ctx, agent)
    return d, agent


async def _approval_gate(d: Decision, ctx, agent):
    """Only an approved, unexpired, single-use grant for this agent version and input lets execution continue."""
    key = {"tenant_id": ctx["tenant_id"], "agent_id": (agent or {}).get("agent_id", "unregistered"), "agent_version": (agent or {}).get("agent_version", 0),
           "input_hash": ctx["input_hash"], "tool": ctx.get("tool")}
    now = datetime.now(timezone.utc)
    grant = await db.approval_requests.find_one_and_update({**key, "status": "approved", "expires_at": {"$gt": now}},
                                                           {"$set": {"status": "used", "used_at": now_iso()}}, return_document=ReturnDocument.AFTER)
    if grant:
        d.effect = "MONITOR"
        d.reasons.append("Approved by " + grant.get("decided_by", "approver"))
        d.approval_id = grant["approval_id"]
        return
    pending = await db.approval_requests.find_one({**key, "status": "pending", "expires_at": {"$gt": now}})
    if pending:
        d.approval_id = pending["approval_id"]
        return
    aid = new_id()
    await db.approval_requests.insert_one({**key, "approval_id": aid, "status": "pending", "requested_by": ctx["user_id"], "requested_email": ctx.get("email"),
                                           "agent_name": ctx.get("agent_name"), "kind": ctx["kind"], "reasons": d.reasons, "created_at": now_iso(), "expires_at": now + APPROVAL_TTL})
    d.approval_id = aid


# ---------- execution audit (no prompts, outputs, credentials) ----------
async def audit(execution_id, ctx, agent, step, decision: Decision, outcome, usage=None):
    u = usage or {}
    await db.execution_audit.insert_one({
        "event_id": new_id(), "execution_id": execution_id, "tenant_id": ctx["tenant_id"], "user_id": ctx["user_id"], "step": step,
        "agent_id": (agent or {}).get("agent_id"), "agent_version": (agent or {}).get("agent_version"), "agent_name": ctx.get("agent_name"), "kind": ctx["kind"],
        "model": ctx["model"], "tool_name": ctx.get("tool"), "decision": decision.as_dict(), "outcome": outcome, "input_hash": ctx["input_hash"],
        "input_tokens": int(u.get("input", 0)), "output_tokens": int(u.get("output", 0)), "cached_tokens": int(u.get("cached", 0)), "cost_nanousd": int(u.get("cost", 0)),
        "timestamp": now_iso()})


def input_hash(body) -> str:
    return _hash({"input": body.get("input"), "instructions": body.get("instructions")})


async def backfill_inventory():
    """Startup: registers agents saved before governance existed (idempotent)."""
    for ws in await db.workspaces.find({"saved": True}, {"_id": 0}).to_list(None):
        wid = ws["workspace_id"]
        rows = await db.agents.find({"workspace_id": wid, "version": ws["version"]}).sort("position", 1).to_list(None)
        if not rows or all(r["config"].get("agentId") for r in rows) and await db.agent_registry.count_documents({"workspace_id": wid}):
            continue
        cfgs = [r["config"] for r in rows]
        await assign_ids(wid, cfgs)
        for r, c in zip(rows, cfgs):
            await db.agents.update_one({"_id": r["_id"]}, {"$set": {"config.agentId": c["agentId"]}})
        await sync_inventory(wid, wid, cfgs, "system:backfill")
