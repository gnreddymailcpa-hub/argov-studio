"""R1 shared asset registry. One collection (`assets`) for every reusable asset type; agents are the first enabled type.
Asset IDs are immutable. Display names are never used for authorization."""
import hashlib
import json

import re

from core.db import Audit, db, new_id, now_iso

UUID = re.compile(r"^[a-f0-9]{8}-(?:[a-f0-9]{4}-){3}[a-f0-9]{12}$")

ASSET_TYPES = {"agent", "team", "skill", "tool", "workflow", "prompt", "template", "knowledge", "dataset", "connector", "mcp",
               "model_config", "guardrail", "policy", "approval_workflow", "evaluation", "solution"}
ENABLED_TYPES = {"agent", "skill", "template", "knowledge", "dataset"}
LOCAL_TOOLS = {"calculate", "statistics", "count_words", "format_json", "search_notes"}  # in-browser, no external effect
DEFAULT_MODEL = "openai:gpt-4.1-mini"


def fingerprint(obj) -> str:
    return hashlib.sha256(json.dumps(obj, sort_keys=True, default=str).encode()).hexdigest()


def config_hash(cfg: dict) -> str:
    return fingerprint({k: v for k, v in cfg.items() if k not in ("agentId", "published")})


def tool_permissions(cfg: dict) -> dict:
    perms = cfg.get("permissions") if isinstance(cfg.get("permissions"), dict) else {}
    return {k: v for k, v in perms.items() if k in LOCAL_TOOLS and v in ("Allow", "Ask first")}


async def active(workspace_id, asset_type="agent", *, database=None):
    database = db if database is None else database
    return await database.assets.find({"workspace_id": workspace_id, "asset_type": asset_type, "lifecycle_status": {"$ne": "retired"}}, {"_id": 0}).to_list(5000)


async def get(asset_id, workspace_id=None, *, database=None):
    database = db if database is None else database
    q = {"asset_id": asset_id, **({"workspace_id": workspace_id} if workspace_id else {})}
    return await database.assets.find_one(q, {"_id": 0})


async def assign_ids(workspace_id, agents, *, database=None):
    """Read-only: keep each config's agentId when it is a live asset of this workspace; legacy configs without an id
    are matched once by name (migration aid only), otherwise a new immutable id is issued."""
    database = db if database is None else database
    existing = await active(workspace_id, database=database)
    ids = {a["asset_id"] for a in existing}
    by_name = {}
    for a in existing:
        by_name.setdefault(a["name"], []).append(a["asset_id"])
    seen = set()
    for a in agents:
        cid = a.get("agentId") if isinstance(a.get("agentId"), str) else None
        aid = cid if cid in ids and cid not in seen else None
        if not aid and not cid:
            same = [x for x in by_name.get(str(a.get("nameInput", ""))[:120], []) if x not in seen]
            aid = same[0] if same else None
        elif not aid and UUID.match(cid) and cid not in seen and not await database.assets.count_documents({"asset_id": cid}):
            aid = cid  # id proposed by Studio for a new agent (e.g. already used in a team role); accepted once, globally unique
        a["agentId"] = aid or new_id()
        seen.add(a["agentId"])


async def sync_agents(workspace_id, tenant_id, agents, actor, *, database=None):
    """After a committed save: upsert agent assets. Removed agents are retired (never deleted). Publishing state is not
    changed here; only the publishing gate sets it."""
    database = db if database is None else database
    by_id = {a["asset_id"]: a for a in await active(workspace_id, database=database)}
    seen = set()
    for a in agents:
        aid, h = a["agentId"], config_hash(a)
        seen.add(aid)
        cur = by_id.get(aid)
        common = {"name": str(a.get("nameInput", ""))[:120], "tool_permissions": tool_permissions(a), "updated_at": now_iso(), "updated_by": actor}
        if cur is None:
            await database.assets.update_one({"asset_id": aid}, {"$setOnInsert": {
                "asset_id": aid, "asset_type": "agent", "tenant_id": tenant_id, "workspace_id": workspace_id, "version": 1, "config_hash": h,
                "creator": actor, "business_owner": actor, "risk_class": "limited", "lifecycle_status": "draft", "operational_status": "active",
                "autonomy_level": "L0", "approved_model_ids": [DEFAULT_MODEL], "policy_ids": [], "budget_ref": tenant_id, "published_version": None,
                "published_hash": None, "created_at": now_iso(), **common}}, upsert=True)
            continue
        if cur.get("config_hash") == h and all(cur.get(k) == common[k] for k in ("name", "tool_permissions")):
            continue  # idempotent: nothing changed
        upd = {"$set": common}
        if cur.get("config_hash") != h:
            upd["$set"]["config_hash"] = h
            upd["$inc"] = {"version": 1}
        await database.assets.update_one({"asset_id": aid}, upd)
    gone = [x for x in by_id if x not in seen]
    if gone:
        await database.assets.update_many({"asset_id": {"$in": gone}}, {"$set": {"lifecycle_status": "retired", "updated_at": now_iso(), "updated_by": actor}})
    return [a["agentId"] for a in agents]


async def set_published(asset_id, published_hash, actor, *, database=None):
    database = db if database is None else database
    a = await get(asset_id, database=database)
    fields = {"lifecycle_status": "published", "published_version": a["version"], "published_hash": published_hash, "republish_required": None} if published_hash else \
        {"lifecycle_status": "draft", "published_version": None, "published_hash": None}
    await database.assets.update_one({"asset_id": asset_id}, {"$set": {**fields, "updated_at": now_iso(), "updated_by": actor}, **({} if published_hash else {"$unset": {"publish_intent": ""}})})
    await Audit.log(a["tenant_id"], actor, "agent_published" if published_hash else "agent_unpublished", f"v{a['version']}", subject=asset_id, database=database)


async def authorize_publish(asset_id, published_hash, grant_id, actor, *, database=None):
    """Records the snapshot hash the publishing gate authorized (approval consumed), after the workspace commit.
    Startup repair may only publish a committed snapshot whose hash was authorized here."""
    database = db if database is None else database
    await database.assets.update_one({"asset_id": asset_id}, {"$set": {"publish_intent": {"hash": published_hash, "grant_id": grant_id, "by": actor, "at": now_iso()}}})


async def set_suspended(asset_id, tenant_id, suspended: bool, reason, actor, *, database=None):
    database = db if database is None else database
    res = await database.assets.update_one({"asset_id": asset_id, "asset_type": "agent", "tenant_id": tenant_id, "lifecycle_status": {"$ne": "retired"}},
                                     {"$set": {"operational_status": "suspended" if suspended else "active",
                                               "suspension": {"reason": reason, "by": actor, "at": now_iso()} if suspended else None,
                                               "updated_at": now_iso(), "updated_by": actor}})
    if res.matched_count:
        await Audit.log(tenant_id, actor, "agent_suspended" if suspended else "agent_resumed", reason or "", subject=asset_id, database=database)
    return res.matched_count == 1


async def migrate_from_agent_registry(*, database=None):
    """Idempotent R1 migration: copies every agent_registry record into assets with the SAME id; source kept untouched."""
    database = db if database is None else database
    copied = 0
    async for r in database.agent_registry.find({}, {"_id": 0}):
        if await database.assets.count_documents({"asset_id": r["agent_id"]}):
            continue
        susp = r.get("suspended") or r.get("lifecycle_status") == "suspended"
        await database.assets.insert_one({
            "asset_id": r["agent_id"], "asset_type": "agent", "tenant_id": r["tenant_id"], "workspace_id": r["workspace_id"], "name": r["name"],
            "version": r["agent_version"], "config_hash": r.get("config_hash"), "creator": r.get("created_by", r.get("business_owner")),
            "business_owner": r.get("business_owner"), "risk_class": r["risk_class"], "autonomy_level": r["autonomy_level"],
            "lifecycle_status": "retired" if r["lifecycle_status"] == "retired" else ("published" if r["lifecycle_status"] == "published" else "draft"),
            "operational_status": "suspended" if susp else "active",
            "suspension": {"reason": r.get("suspended_reason", ""), "by": r.get("suspended_by", ""), "at": r.get("suspended_at", "")} if susp else None,
            "approved_model_ids": r.get("approved_model_ids", [DEFAULT_MODEL]), "tool_permissions": {}, "policy_ids": r.get("policy_ids", []),
            "budget_ref": r.get("budget_ref", r["tenant_id"]), "published_version": r["agent_version"] if r["lifecycle_status"] == "published" else None,
            "published_hash": None, "created_at": r["created_at"], "updated_at": now_iso(), "updated_by": "system:r1-migration", "migrated_from": "agent_registry"})
        copied += 1
    return copied
