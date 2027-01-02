"""Governance engine: Policy Decision Point (ALLOW/DENY/REQUIRE_APPROVAL/MONITOR),
single-use approval grants and execution audit. Enforcement is backend-only and runs before model and tool execution."""
import hashlib
import json
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone

from pymongo import ReturnDocument

from core import assets, actions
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
    grant_id: str | None = None  # approved grant found but not yet consumed (consume=False)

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
    for key in ("risk_class", "autonomy_level", "kind", "tool", "lifecycle_status", "capability", "role"):
        if key in cond:
            want = cond[key] if isinstance(cond[key], list) else [cond[key]]
            if ctx.get(key) not in want:
                return False
    if "min_estimated_cost_usd" in cond and ctx.get("estimated_cost_usd", 0) < cond["min_estimated_cost_usd"]:
        return False
    return True


async def apply_policies(ctx, d, *, database=None):
    database = db if database is None else database
    pols = await database.governance_policies.find({"tenant_id": {"$in": [ctx["tenant_id"], "platform"]}, "enabled": True}, {"_id": 0}).sort("priority", 1).to_list(501)
    if len(pols) > 500:
        d.add("DENY", "Too many active policies. Contact an owner.")
    matched = [p for p in pols if _matches(p["conditions"], ctx)]
    for p in matched:
        d.add(p["effect"], f"Policy: {p['name']}", p["policy_id"])
    ctx["policy_fingerprint"] = _hash(sorted((p["policy_id"], p["version"]) for p in matched))


async def evaluate(ctx: dict, consume: bool = True, *, check_only=False, database=None) -> tuple[Decision, dict | None]:
    """ctx: tenant_id, workspace_id, user_id, role, kind (Chat|Workflow|Team|Builder|Publish), asset_id, model, tool, tool_args,
    tools_offered, input_hash, estimated_cost_usd. Authorization uses the immutable asset id only."""
    database = db if database is None else database
    d = Decision()
    from core.models import active
    route = await active(ctx["tenant_id"], database=database)
    if not route or ctx.get("route_revision", route["revision"]) != route["revision"]:
        d.add("DENY", "Model policy changed or unavailable. Check AI Costs.")
        return d, None
    ctx["model"] = route["provider"] + ":" + route["model"]
    if ctx["role"] not in ("Owner", "Editor"):
        d.add("DENY", "Your role cannot run or publish agents. Ask an owner for Editor access.")
        return d, None
    agent = None
    if ctx.get("capability"):
        actions.apply(ctx, d)
    if ctx["kind"] == "Builder":
        if ctx.get("tools_offered") or ctx.get("tool"):
            d.add("DENY", "Drafting with AI cannot use tools.")
            return d, None
        d.add("MONITOR", "AI drafting (no saved agent, no tools).")
    else:
        if not ctx.get("asset_id"):
            d.add("DENY", "Save this agent (or assign a saved agent to this team role) before running it.")
            return d, None
        agent = await assets.get(ctx["asset_id"], ctx["workspace_id"], database=database)
        if not agent or agent["asset_type"] != "agent":
            d.add("DENY", "This agent is not registered in this workspace. Save it, then retry.")
            return d, None
        ctx.update(risk_class=agent["risk_class"], autonomy_level=agent["autonomy_level"], lifecycle_status=agent["lifecycle_status"], asset_version=agent["version"])
        if ctx.get("capability") == actions.EXPORT:
            if ctx["resource"]["source_version"] != ctx.get("published_version", agent["version"]):
                d.add("DENY", "Agent version changed. Calculate again.")
                return d, agent
        if agent["operational_status"] == "suspended" or agent["lifecycle_status"] == "retired":
            d.add("DENY", "This agent is suspended or retired. An owner can resume it from Governance.")
            return d, agent
        if agent["risk_class"] == "prohibited":
            d.add("DENY", "This agent is classified as prohibited risk.")
            return d, agent
        if "route_review" in ctx:
            d.add("MONITOR", "Saved workflow runs on the server under workspace routing policy.")
        elif not ctx.get("capability") and ctx.get("mode", "draft") == "draft" and ctx["kind"] != "Publish":
            d.add("MONITOR", "Draft test run (browser configuration) is monitored.")
        approved = agent.get("approved_model_ids", [])
        if route["id"] != "default" and (agent["asset_id"] not in route["agents"] or
                (approved != [assets.DEFAULT_MODEL] and ctx["model"] not in approved)):
            d.add("DENY", "An owner must approve this model for the agent in AI Costs.")
            return d, agent
        if route["id"] == "default" and ctx["model"] not in approved:
            d.add("DENY", f"Model {ctx['model']} is not approved for this agent.")
            return d, agent
        if ctx.get("tool"):
            if ctx["tool"] not in assets.LOCAL_TOOLS and ctx.get("managed_connector") != ctx["tool"]:
                d.add("DENY", "External tool actions are disabled in staging until secure server-side execution is available.")
                return d, agent
            perms = ctx.get("tool_permissions", agent.get("tool_permissions", {}))
            if ctx["tool"] not in perms:
                d.add("DENY", f"The {ctx['tool']} tool is not permitted for this agent. Enable it in the agent's saved tool settings.")
                return d, agent
            if perms[ctx["tool"]] == "Ask first" and ctx.get("stage") != "release" and not ctx.get("confirmed"):
                d.add("DENY", f"The {ctx['tool']} tool is set to Ask first. Confirm it when Studio asks, then continue.")
                return d, agent
        if ctx["kind"] == "Publish" and agent["risk_class"] == "high":
            d.add("REQUIRE_APPROVAL", "High-risk agents need approval before publishing.")
    if ctx.get("route_review"):
        d.add("REQUIRE_APPROVAL","Independent owner approval required for this saved route.")
    model = await database.model_registry.find_one({"model_id": ctx["model"]})
    if not model or model["status"] != "approved":
        d.add("DENY", f"Model {ctx['model']} is not approved on this platform.")
        return d, agent
    await apply_policies(ctx, d, database=database)
    if route.get("boundary"):
        ctx["policy_fingerprint"] = _hash([ctx["policy_fingerprint"], "boundary", route["boundary"]])
    if route["revision"]:
        ctx["policy_fingerprint"] = _hash([ctx["policy_fingerprint"], route["revision"], ctx["model"], route["region"]])
    from core.responsibility import enforce
    revisions = await enforce(ctx, agent, route, d, database=database)
    if ctx.get("inference"):
        from core import releases
        if not await releases.check(ctx, route, database=database):
            d.add("DENY", "Model release paused or changed. Use an approved published agent or request release review.")
        if ctx.get("release_evidence"):
            revisions.append(("release", ctx["release_evidence"]))
    if revisions:
        ctx["policy_fingerprint"] = _hash([ctx["policy_fingerprint"], revisions])
    if d.effect == "REQUIRE_APPROVAL" and not check_only:
        await _approval_gate(d, ctx, agent, consume, database=database)
    return d, agent


def binding(ctx, agent) -> dict:
    """Everything an approval is bound to; any change produces a different binding and invalidates the grant."""
    owner_review = {"owner_review":True} if ctx.get("route_review") else {}
    return {**actions.evidence(ctx), **owner_review, "tenant_id": ctx["tenant_id"], "workspace_id": ctx["workspace_id"], "requested_by": ctx["user_id"], "agent_id": (agent or {}).get("asset_id", "builder"),
            "agent_version": ctx.get("published_version") if ctx.get("mode") == "published" else (agent or {}).get("version", 0),
            "mode": ctx.get("mode", "draft"), "published_hash": ctx.get("published_hash"), "action": ctx.get("capability") or (ctx["kind"] if not ctx.get("tool") else "Tool"), "tool": ctx.get("tool"),
            "tool_args_hash": _hash(ctx.get("tool_args")) if ctx.get("tool") else None, "input_hash": ctx["input_hash"], "policy_fingerprint": ctx.get("policy_fingerprint")}


async def expire_approvals(tenant_id=None, *, database=None):
    """Pending and approved-but-unused requests past their expiry become Expired (never consumable)."""
    database = db if database is None else database
    q = {"status": {"$in": ["pending", "approved"]}, "expires_at": {"$lte": datetime.now(timezone.utc)}, **({"tenant_id": tenant_id} if tenant_id else {})}
    await database.approval_requests.update_many(q, {"$set": {"status": "expired"}})


async def consume_grant(grant_id, *, actor=None, database=None) -> bool:
    database = db if database is None else database
    query = {"approval_id": grant_id, "status": "approved", "expires_at": {"$gt": datetime.now(timezone.utc)}}
    changes = {"status": "used", "used_at": now_iso()}
    if actor is not None:
        query.update(requested_by=actor["user_id"], tenant_id=actor["tenant_id"])
        changes.update(used_by=actor["email"], used_by_id=actor["user_id"])
    res = await database.approval_requests.find_one_and_update(query, {"$set": changes})
    return res is not None


async def release_grant(grant_id, *, database=None):
    """Returns a grant consumed by a save that did not commit; an expired grant stays used."""
    database = db if database is None else database
    await database.approval_requests.update_one({"approval_id": grant_id, "status": "used", "expires_at": {"$gt": datetime.now(timezone.utc)}},
                                          {"$set": {"status": "approved"}, "$unset": {"used_at": "", "used_by": "", "used_by_id": ""}})


async def _approval_gate(d: Decision, ctx, agent, consume=True, *, database=None):
    """Only an approved, unexpired, single-use grant with an identical binding lets execution continue."""
    database = db if database is None else database
    b = binding(ctx, agent)
    bh = _hash(b)
    now = datetime.now(timezone.utc)
    await expire_approvals(ctx["tenant_id"], database=database)
    if consume:
        grant = await database.approval_requests.find_one_and_update({"binding_hash": bh, "status": "approved", "expires_at": {"$gt": now}},
                                                               {"$set": {"status": "used", "used_at": now_iso()}}, return_document=ReturnDocument.AFTER)
    else:
        grant = await database.approval_requests.find_one({"binding_hash": bh, "status": "approved", "expires_at": {"$gt": now}})
    if grant:
        if ctx.get("capability") or ctx.get("route_review"):
            approver = grant.get("decided_by_id")
            member = await database.memberships.find_one({"org_id": ctx["tenant_id"][4:], "user_id": approver,
                                                    "role": "Owner", "suspended": {"$ne": True}}) if approver else None
            if not member or approver == ctx["user_id"]:
                d.add("DENY", "Independent owner access changed. Request a new review.")
                await database.approval_requests.update_one({"approval_id": grant["approval_id"], "status":"approved"},
                                                      {"$set":{"status":"invalidated"}})
                return
        d.effect = "MONITOR"
        d.reasons.append("Approved by " + grant.get("decided_by", "approver"))
        d.approval_id = grant["approval_id"]
        d.grant_id = None if consume else grant["approval_id"]
        return
    pending = await database.approval_requests.find_one({"binding_hash": bh, "status": "pending"})
    if pending:
        d.approval_id = pending["approval_id"]
        return
    who = await eligible_approvers(ctx["tenant_id"], ctx["user_id"], allow_fallback=not (ctx.get("capability") or ctx.get("route_review")), database=database)
    if not who:
        d.add("DENY", "Approval is required but no independent approver exists here. Invite a second owner to this organization "
                      "(personal workspaces cannot approve their own agents) and run it again.")
        return
    aid = new_id()
    await database.approval_requests.insert_one({**b, "binding_hash": bh, "approval_id": aid, "status": "pending", "requested_email": ctx.get("email"),
                                           "agent_name": (agent or {}).get("name", "AI drafting"), "risk_class": (agent or {}).get("risk_class"),
                                           "reasons": list(d.reasons), "approver_hint": who, "created_at": now_iso(), "expires_at": now + APPROVAL_TTL})
    d.approval_id = aid
    d.reasons.append("Waiting for " + who)


# ---------- execution audit (no prompts, outputs, credentials) ----------
async def audit(execution_id, ctx, agent, step, decision: Decision, outcome, usage=None, *, database=None):
    database = db if database is None else database
    u = usage or {}
    planner = step == "stage82" and ctx.get("capability") == "triallens.plan"
    model = ctx["model"] if planner or not ctx.get("capability") else "local:dataset"
    metering = {}
    if planner and u.get("event_id"):
        metering = {"usage_event_id": u["event_id"], "meter_state": u.get("state"),
                    "charge_nanousd": u.get("charge")}
    await database.execution_audit.insert_one({
        **actions.evidence(ctx),
        **{key: ctx[key] for key in ("result_hash","artifact_hash","release_evidence","policy_fingerprint","stage82_correlation","stage82_policy_versions","provider_receipt","provider_model") if key in ctx},
        "event_id": new_id(), "execution_id": execution_id, "tenant_id": ctx["tenant_id"], "user_id": ctx["user_id"], "step": step,
        "agent_id": (agent or {}).get("asset_id"),
        "agent_version": ctx.get("published_version") if ctx.get("mode") == "published" else (agent or {}).get("version"), "agent_name": (agent or {}).get("name"), "kind": ctx["kind"], "mode": ctx.get("mode", "draft"),
        "published_version": ctx.get("published_version"),
        **metering, "model": model, "tool_name": ctx.get("capability") or ctx.get("tool"), "decision": decision.as_dict(), "outcome": outcome, "input_hash": ctx["input_hash"],
        "input_tokens": int(u.get("input", 0)), "output_tokens": int(u.get("output", 0)), "cached_tokens": int(u.get("cached", 0)), "cost_nanousd": int(u.get("cost", 0)),
        "timestamp": now_iso()})


def input_hash(body) -> str:
    return _hash({"input": body.get("input"), "instructions": body.get("instructions")})


async def backfill_inventory(*, database=None):
    """Startup, idempotent: R1 migration, then for every committed workspace re-syncs the registry (ids, permissions,
    versions) and publication state, so a crash between workspace commit and registry update is always repaired."""
    database = db if database is None else database
    await assets.migrate_from_agent_registry(database=database)
    for ws in await database.workspaces.find({"saved": True}, {"_id": 0}).to_list(None):
        wid = ws["workspace_id"]
        rows = await database.agents.find({"workspace_id": wid, "version": ws["version"]}).sort("position", 1).to_list(None)
        cfgs = [r["config"] for r in rows]
        before = [c.get("agentId") for c in cfgs]
        await assets.assign_ids(wid, cfgs, database=database)
        for r, c, old in zip(rows, cfgs, before):
            if c["agentId"] != old:
                await database.agents.update_one({"_id": r["_id"]}, {"$set": {"config.agentId": c["agentId"]}})
        owner = await database.users.find_one({"user_id": ws.get("owner_id")}) if ws.get("owner_id") else None
        if not owner and ws.get("org_id"):
            m = await database.memberships.find_one({"org_id": ws["org_id"], "role": "Owner"})
            owner = {"email": m["email"]} if m else None
        actor = (owner or {}).get("email", "system:backfill")
        await assets.sync_agents(wid, wid, cfgs, actor, database=database)
        live = {a["asset_id"]: a for a in await assets.active(wid, database=database)}
        for c in cfgs:  # committed snapshots already passed the publishing gate (it runs before the commit)
            a, snap = live.get(c["agentId"]), c.get("published")
            h = assets.fingerprint(snap) if isinstance(snap, dict) and snap else None
            # A consumed approval belongs to one live commit. Never replay it on restart.
            intent = (a or {}).get("publish_intent") or {}
            authorized = h is None or (intent.get("hash") == h and "grant_id" in intent and intent["grant_id"] is None) or (
                not intent and a and a.get("migrated_from") and a["lifecycle_status"] == "published" and not a.get("published_hash"))
            if a and h != a.get("published_hash") and authorized and not (h and a.get("republish_required")):
                await assets.set_published(a["asset_id"], h, "system:reconcile", database=database)


async def inspect_upload(tenant, ident, data, *, procedure=False, database=None):
    """An upload preview has no agent or model. Gate direct imports too."""
    scope = tenant.tenant_id
    ctx = dict(tenant_id=scope, workspace_id=scope, user_id=ident.user_id, role=tenant.role,
               email=getattr(ident, "email", None), kind="Preview", mode="upload",
               input_hash=_hash(data), **actions.describe(actions.PROCEDURE if procedure else actions.PREVIEW))
    execution = new_id()
    d = Decision()
    actions.apply(ctx, d)
    await apply_policies(ctx, d, database=database)
    if d.effect == "REQUIRE_APPROVAL":
        upload = {"asset_id": "procedure-import" if procedure else "dataset-import",
                  "name": "Procedure preview" if procedure else "Workbook upload", "version": 1}
        await _approval_gate(d, ctx, upload, consume=False, database=database)
    if d.grant_id and not await consume_grant(d.grant_id, actor=ctx, database=database):
        d.add("DENY", "Approval expired or already used.")
    allowed = d.effect in ("ALLOW", "MONITOR")
    await audit(execution, ctx, None, "authorization", d, "authorized" if allowed else d.effect.lower(), database=database)
    return None if allowed else d.reasons[-1]
