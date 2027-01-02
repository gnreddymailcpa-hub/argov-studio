"""Database access layer: collection definitions, JSON-schema validation, indexes and repositories.
All MongoDB calls live here so a future PostgreSQL port only replaces this module."""
import os
import uuid
from datetime import datetime, timezone

from motor.motor_asyncio import AsyncIOMotorClient
from pymongo import ASCENDING, DESCENDING, IndexModel, ReturnDocument
from pymongo.errors import CollectionInvalid, DuplicateKeyError

client = AsyncIOMotorClient(os.environ["MONGO_URL"])
db = client[os.environ["DB_NAME"]]


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def new_id() -> str:
    return str(uuid.uuid4())


def _schema(required: list[str], props: dict) -> dict:
    return {"$jsonSchema": {"bsonType": "object", "required": required, "properties": props}}


S, I, B, O, A = {"bsonType": "string"}, {"bsonType": ["int", "long"]}, {"bsonType": "bool"}, {"bsonType": "object"}, {"bsonType": "array"}
ROLE = {"enum": ["Owner", "Editor", "Viewer"]}
ITEM = (["workspace_id", "position", "payload"], {"workspace_id": S, "position": I, "payload": O})

# name -> (validator, indexes)
COLLECTIONS: dict[str, tuple[dict, list[IndexModel]]] = {
    "team_reviews": (_schema(["id","scope","requester","status","text","digest","created","expires_at"],
                      {"id":S,"scope":S,"requester":S,"status":S,"text":S,"digest":S,"created":S,"expires_at":{"bsonType":"date"}}),
                     [IndexModel([("id",1)], unique=True, name="team_review_id"),
                      IndexModel([("scope",1),("created",-1)], name="team_review_scope"),
                      IndexModel([("expires_at",1)], expireAfterSeconds=0, name="team_review_expiry")]),
    "review_memory": (_schema(["user_id","generation","expires_at","count","status","seen"],
                       {"user_id":S, "generation":S, "expires_at":{"bsonType":"date"}, "count":I, "status":S, "seen":A}),
                      [IndexModel([("expires_at", 1)], expireAfterSeconds=0, name="review_expiry"),
                       IndexModel([("user_id", 1)], name="private_reviews")]),
    "ai_reviews": (_schema(["tenant_id","subject","revision"], {"tenant_id":S,"subject":S,"revision":I}),
                   [IndexModel([("tenant_id",1),("subject",1),("revision",-1)], unique=True, name="review_revision")]),
    "connection_vault": (_schema(["scope", "rev"], {"scope": S, "rev": S}), [IndexModel([("scope",1)],name="connection_scope")]),
    "routing_runs": (_schema(["scope","runId","started","status"],{"scope":S,"runId":S,"started":S,"status":S}),
                     [IndexModel([("scope",ASCENDING),("started",DESCENDING)],name="routing_history")]),
    "schedules": (_schema(["scope", "aid", "index", "uid", "id", "status", "due", "minutes", "digest"], {"scope": S, "aid": S, "id": S, "uid": S}),
                  [IndexModel([("scope", 1), ("aid", 1), ("index", 1)], unique=True, name="one_schedule"),
                   IndexModel([("status", 1), ("due", 1)], name="next_job"), IndexModel([("id", 1)], unique=True, name="job_id")]),
    "support_requests": (_schema(["id", "owner", "text", "created"], {"id": S, "owner": S, "text": S, "created": S}),
                         [IndexModel([("id", ASCENDING)], unique=True, name="ticket_id"),
                          IndexModel([("owner", ASCENDING), ("created", DESCENDING)], name="user_recent")]),
    "users": (_schema(["user_id", "email", "env", "created_at"], {"user_id": S, "email": S, "email_verified": B, "env": {"enum": ["preview", "live"]}, "platform_role": {"enum": ["user", "super_admin"]}}),
              [IndexModel([("user_id", ASCENDING)], unique=True, name="user_id"), IndexModel([("email", ASCENDING)], name="email")]),
    "organizations": (_schema(["org_id", "name", "plan", "limit", "seats", "month", "used"], {"org_id": S, "name": {"bsonType": "string", "minLength": 1, "maxLength": 80}, "limit": I, "seats": I, "used": I, "suspended": B}),
                      [IndexModel([("org_id", ASCENDING)], unique=True, name="org_id")]),
    "memberships": (_schema(["org_id", "user_id", "email", "role"], {"org_id": S, "user_id": S, "email": S, "role": ROLE, "suspended": B}),
                    [IndexModel([("org_id", ASCENDING), ("user_id", ASCENDING)], unique=True, name="org_user"), IndexModel([("user_id", ASCENDING)], name="user")]),
    "invites": (_schema(["org_id", "email", "role", "code_hash", "expires_at"], {"org_id": S, "email": S, "role": ROLE}),
                [IndexModel([("org_id", ASCENDING), ("email", ASCENDING)], unique=True, name="org_email"), IndexModel([("expires_at", ASCENDING)], expireAfterSeconds=0, name="ttl")]),
    "workspaces": (_schema(["workspace_id", "scope_type", "version"], {"workspace_id": S, "scope_type": {"enum": ["person", "org"]}, "version": S, "prefs": O}),
                   [IndexModel([("workspace_id", ASCENDING)], unique=True, name="workspace_id")]),
    "agents": (_schema(["workspace_id", "position", "name", "goal", "config"], {"workspace_id": S, "position": I, "name": S, "goal": S, "published": B, "config": O}),
               [IndexModel([("workspace_id", ASCENDING), ("version", ASCENDING), ("position", ASCENDING)], unique=True, name="ws_ver_pos"), IndexModel([("org_id", ASCENDING)], name="org")]),
    "knowledge_docs": (_schema(*ITEM), [IndexModel([("workspace_id", ASCENDING), ("version", ASCENDING), ("position", ASCENDING)], unique=True, name="ws_ver_pos")]),
    "teams": (_schema(*ITEM), [IndexModel([("workspace_id", ASCENDING), ("version", ASCENDING), ("position", ASCENDING)], unique=True, name="ws_ver_pos")]),
    "custom_skills": (_schema(*ITEM), [IndexModel([("workspace_id", ASCENDING), ("version", ASCENDING), ("position", ASCENDING)], unique=True, name="ws_ver_pos")]),
    "workspace_activity": (_schema(["workspace_id","user_id","events","logs"],{"workspace_id":S,"user_id":S,"events":A,"logs":A}),
                           [IndexModel([("workspace_id",ASCENDING),("user_id",ASCENDING)],unique=True,name="workspace_actor")]),
    "activity_events": (_schema(*ITEM), [IndexModel([("workspace_id", ASCENDING), ("version", ASCENDING), ("position", ASCENDING)], unique=True, name="ws_ver_pos")]),
    "tool_logs": (_schema(*ITEM), [IndexModel([("workspace_id", ASCENDING), ("version", ASCENDING), ("position", ASCENDING)], unique=True, name="ws_ver_pos")]),
    "usage_ledgers": (_schema(["scope", "name", "version", "policy", "periods", "pending"], {"scope": S, "version": S, "policy": O, "periods": O, "pending": O}),
                      [IndexModel([("scope", ASCENDING)], unique=True, name="scope")]),
    "usage_events": (_schema(["event_id", "scope", "time", "state", "cost"], {"event_id": S, "scope": S, "state": S, "cost": I, "input": I, "output": I, "cached": I}),
                     [IndexModel([("event_id", ASCENDING)], unique=True, name="event_id"), IndexModel([("scope", ASCENDING), ("time", DESCENDING)], name="scope_time"),
                      IndexModel([("month", ASCENDING), ("scope", ASCENDING)], name="month_scope"),
                      IndexModel([("state", ASCENDING)], name="state"), IndexModel([("budget_applied", ASCENDING)], name="budget_applied")]),
    "conversations": (_schema(["workspace_id", "agent_id", "user_id"], {"workspace_id": S, "agent_id": S, "user_id": S, "fields": O}),
                      [IndexModel([("workspace_id", ASCENDING), ("agent_id", ASCENDING), ("user_id", ASCENDING)], unique=True, name="owner_key"),
                       IndexModel([("workspace_id", ASCENDING), ("user_id", ASCENDING)], name="ws_user")]),
    "leases": (_schema(["key"], {"key": S}), [IndexModel([("key", ASCENDING)], unique=True, name="key")]),
    "inflight": (_schema(["rid", "expires_at"], {"rid": S}), [IndexModel([("rid", ASCENDING)], unique=True, name="rid"),
                                                             IndexModel([("expires_at", ASCENDING)], expireAfterSeconds=0, name="ttl")]),
    "platform_settings": (_schema(["key", "value"], {"key": S, "value": O}), [IndexModel([("key", ASCENDING)], unique=True, name="key")]),
    "audit_log": (_schema(["event_id", "time", "actor", "action", "scope"], {"event_id": S, "actor": S, "action": S, "scope": S}),
                  [IndexModel([("event_id", ASCENDING)], unique=True, name="event_id"), IndexModel([("scope", ASCENDING), ("time", DESCENDING)], name="scope_time"),
                   IndexModel([("scope", ASCENDING), ("subject", ASCENDING), ("time", DESCENDING)], name="scope_subject_time")]),
    "admin_mfa": (_schema(["user_id", "secret_enc", "enrolled"], {"user_id": S, "secret_enc": S, "enrolled": B, "recovery_hashes": A}),
                  [IndexModel([("user_id", ASCENDING)], unique=True, name="user_id")]),
    "admin_sessions": (_schema(["jti", "user_id", "clerk_sid", "revoked", "expires_at"], {"jti": S, "user_id": S, "clerk_sid": S, "revoked": B}),
                       [IndexModel([("jti", ASCENDING)], unique=True, name="jti"), IndexModel([("user_id", ASCENDING)], name="user"), IndexModel([("expires_at", ASCENDING)], expireAfterSeconds=0, name="ttl")]),
    "rate_limits": (_schema(["key", "count", "expires_at"], {"key": S, "count": I}),
                    [IndexModel([("key", ASCENDING)], unique=True, name="key"), IndexModel([("expires_at", ASCENDING)], expireAfterSeconds=0, name="ttl")]),
    # ---- governance foundations (Stage 22A) ----
    "agent_registry": (_schema(["agent_id", "tenant_id", "workspace_id", "name", "agent_version", "risk_class", "lifecycle_status", "autonomy_level", "suspended", "created_at", "updated_at"],
                               {"agent_id": S, "tenant_id": S, "workspace_id": S, "agent_version": I, "risk_class": {"enum": ["minimal", "limited", "high", "prohibited"]},
                                "lifecycle_status": {"enum": ["draft", "in_review", "approved", "published", "suspended", "retired"]},
                                "autonomy_level": {"enum": ["L0", "L1", "L2", "L3"]}, "suspended": B, "approved_model_ids": A, "tool_permission_ids": A, "policy_ids": A}),
                       [IndexModel([("agent_id", ASCENDING)], unique=True, name="agent_id"), IndexModel([("workspace_id", ASCENDING), ("name", ASCENDING)], name="ws_name"), IndexModel([("tenant_id", ASCENDING)], name="tenant")]),
    "assets": (_schema(["asset_id", "asset_type", "tenant_id", "workspace_id", "name", "version", "business_owner", "risk_class", "lifecycle_status", "operational_status", "created_at", "updated_at"],
                       {"asset_id": S, "asset_type": {"enum": ["agent", "team", "skill", "tool", "workflow", "prompt", "template", "knowledge", "dataset", "connector", "mcp", "model_config", "guardrail", "policy", "approval_workflow", "evaluation", "solution"]},
                        "tenant_id": S, "workspace_id": S, "version": I, "risk_class": {"enum": ["minimal", "limited", "high", "prohibited"]},
                        "lifecycle_status": {"enum": ["draft", "in_review", "approved", "published", "deprecated", "retired"]}, "operational_status": {"enum": ["active", "suspended"]},
                        "autonomy_level": {"enum": ["L0", "L1", "L2", "L3"]}, "approved_model_ids": A, "tool_permissions": O, "policy_ids": A}),
               [IndexModel([("asset_id", ASCENDING)], unique=True, name="asset_id"), IndexModel([("tenant_id", ASCENDING), ("asset_type", ASCENDING), ("name", ASCENDING)], name="tenant_type_name"),
                IndexModel([("workspace_id", ASCENDING), ("asset_type", ASCENDING)], name="ws_type")]),
    "model_registry": (_schema(["model_id", "provider", "name", "status"], {"model_id": S, "status": {"enum": ["approved", "restricted", "blocked"]}}),
                       [IndexModel([("model_id", ASCENDING)], unique=True, name="model_id")]),
    "governance_policies": (_schema(["policy_id", "tenant_id", "name", "enabled", "conditions", "effect", "priority", "version"],
                                    {"policy_id": S, "tenant_id": S, "enabled": B, "conditions": O, "effect": {"enum": ["ALLOW", "DENY", "REQUIRE_APPROVAL", "MONITOR"]}, "priority": I, "version": I}),
                            [IndexModel([("policy_id", ASCENDING)], unique=True, name="policy_id"), IndexModel([("tenant_id", ASCENDING), ("priority", ASCENDING)], name="tenant_prio")]),
    "approval_requests": (_schema(["approval_id", "tenant_id", "workspace_id", "agent_id", "agent_version", "action", "input_hash", "binding_hash", "status", "requested_by", "created_at", "expires_at"],
                                  {"approval_id": S, "tenant_id": S, "status": {"enum": ["pending", "approved", "rejected", "expired", "used", "invalidated"]}, "agent_version": I}),
                          [IndexModel([("approval_id", ASCENDING)], unique=True, name="approval_id"), IndexModel([("tenant_id", ASCENDING), ("status", ASCENDING)], name="tenant_status"),
                           IndexModel([("binding_hash", ASCENDING), ("status", ASCENDING)], name="binding_lookup"),
                           IndexModel([("status", ASCENDING), ("expires_at", ASCENDING)], name="expiry_sweep"),
                           IndexModel([("tenant_id", ASCENDING), ("created_at", DESCENDING)], name="tenant_recent")]),
    "tool_calls": (_schema(["call_id", "tenant_id", "user_id", "tool", "status", "created_at"],
                           {"call_id": S, "tenant_id": S, "user_id": S, "tool": S, "status": {"enum": ["released", "awaiting_confirmation", "confirmed", "returned", "authorized"]}}),
                   [IndexModel([("call_id", ASCENDING)], unique=True, name="call_id"), IndexModel([("tenant_id", ASCENDING), ("created_at", DESCENDING)], name="tenant_recent")]),
    "execution_audit": (_schema(["event_id", "execution_id", "tenant_id", "user_id", "step", "decision", "outcome", "timestamp"],
                                {"event_id": S, "execution_id": S, "tenant_id": S, "user_id": S, "decision": O, "outcome": S, "input_tokens": I, "output_tokens": I, "cost_nanousd": I}),
                        [IndexModel([("event_id", ASCENDING)], unique=True, name="event_id"), IndexModel([("tenant_id", ASCENDING), ("timestamp", DESCENDING)], name="tenant_time"),
                         IndexModel([("execution_id", ASCENDING)], name="execution")]),
}
WORKSPACE_CHILDREN = {"agents", "knowledge_docs", "teams", "custom_skills", "activity_events", "tool_logs"}
WORKSPACE_LISTS = {"docs": "knowledge_docs", "teams": "teams", "custom": "custom_skills", "events": "activity_events", "logs": "tool_logs"}


async def _backfill_child_versions(*, database=None):
    # One-time: rows written before versioned saves get their workspace's current version.
    database = db if database is None else database
    for coll in WORKSPACE_CHILDREN:
        for wid in await database[coll].distinct("workspace_id", {"version": {"$exists": False}}):
            ws = await database.workspaces.find_one({"workspace_id": wid})
            if ws:
                await database[coll].update_many({"workspace_id": wid, "version": {"$exists": False}}, {"$set": {"version": ws["version"]}})


async def ensure_schema(*, database=None, seed_default_model=True):
    database = db if database is None else database
    existing = set(await database.list_collection_names())
    if "agents" in existing:
        await _backfill_child_versions(database=database)
    for name, (validator, indexes) in COLLECTIONS.items():
        if name in existing:
            await database.command({"collMod": name, "validator": validator, "validationLevel": "strict"})
        else:
            try:
                await database.create_collection(name, validator=validator)
            except CollectionInvalid:
                pass
        if name in WORKSPACE_CHILDREN and "ws_pos" in await database[name].index_information():
            await database[name].drop_index("ws_pos")  # replaced by the versioned index
        await database[name].create_indexes(indexes)
    await database.restore_journal.create_index("state", name="state")
    # Championship schemas never implicitly approve the legacy default.
    if seed_default_model and not database.name.startswith("argov_stage82_"):
        await database.model_registry.update_one({"model_id": "openai:gpt-4.1-mini"}, {"$setOnInsert": {"model_id": "openai:gpt-4.1-mini", "provider": "openai", "name": "gpt-4.1-mini",
                                                                                                    "status": "approved", "created_at": now_iso()}}, upsert=True)


# ---------- repositories ----------
class Users:
    @staticmethod
    async def get(user_id, *, database=None):
        database = db if database is None else database
        return await database.users.find_one({"user_id": user_id}, {"_id": 0})

    @staticmethod
    async def upsert(user_id, email, verified, env, *, database=None):
        database = db if database is None else database
        return await database.users.find_one_and_update(
            {"user_id": user_id},
            {"$set": {"email": email, "email_verified": verified, "env": env, "updated_at": now_iso()},
             "$setOnInsert": {"user_id": user_id, "platform_role": "user", "created_at": now_iso()}},
            upsert=True, projection={"_id": 0}, return_document=ReturnDocument.AFTER)

    @staticmethod
    async def set_role(user_id, role, *, database=None):
        database = db if database is None else database
        await database.users.update_one({"user_id": user_id}, {"$set": {"platform_role": role}})


class Orgs:
    @staticmethod
    async def create(org: dict, owner: dict, *, database=None):
        database = db if database is None else database
        await database.organizations.insert_one({**org})
        await database.memberships.insert_one({"org_id": org["org_id"], "user_id": owner["user_id"], "email": owner["email"], "role": "Owner", "created_at": now_iso()})
        await database.workspaces.insert_one({"workspace_id": "org-" + org["org_id"], "scope_type": "org", "org_id": org["org_id"], "version": new_id(), "prefs": {}})

    @staticmethod
    async def get(org_id, *, database=None):
        database = db if database is None else database
        return await database.organizations.find_one({"org_id": org_id}, {"_id": 0})

    @staticmethod
    async def update(org_id, fields, *, database=None):
        database = db if database is None else database
        await database.organizations.update_one({"org_id": org_id}, {"$set": fields})

    @staticmethod
    async def membership(org_id, user_id, *, database=None):
        database = db if database is None else database
        return await database.memberships.find_one({"org_id": org_id, "user_id": user_id}, {"_id": 0})

    @staticmethod
    async def members(org_id, *, database=None):
        database = db if database is None else database
        return await database.memberships.find({"org_id": org_id}, {"_id": 0}).sort("created_at", 1).to_list(200)

    @staticmethod
    async def for_user(user_id, *, database=None):
        database = db if database is None else database
        ms = await database.memberships.find({"user_id": user_id}, {"_id": 0, "org_id": 1}).to_list(500)
        ids = [m["org_id"] for m in ms]
        orgs = await database.organizations.find({"org_id": {"$in": ids}}, {"_id": 0, "org_id": 1, "name": 1}).sort("org_id", 1).to_list(500)
        return orgs


class Workspaces:
    """Splits the UI's workspace document into normalized collections and reassembles it."""

    @staticmethod
    async def meta(workspace_id, *, database=None):
        database = db if database is None else database
        return await database.workspaces.find_one({"workspace_id": workspace_id}, {"_id": 0})

    @staticmethod
    async def load(workspace_id, *, database=None):
        database = db if database is None else database
        ws = await Workspaces.meta(workspace_id, database=database)
        if not ws or not ws.get("saved"):
            return ws, None
        live = {"workspace_id": workspace_id, "version": ws["version"]}
        agents = await database.agents.find(live, {"_id": 0}).sort("position", 1).to_list(5000)
        data = {"agents": [a["config"] for a in agents]}
        for key, coll in WORKSPACE_LISTS.items():
            rows = await database[coll].find(live, {"_id": 0}).sort("position", 1).to_list(5000)
            if rows or key in ws.get("keys", []):
                data[key] = [r["payload"] for r in rows]
        if ws.get("prefs") is not None and "prefs" in ws.get("keys", []):
            data["prefs"] = ws["prefs"]
        return ws, data

    @staticmethod
    async def save(workspace_id, expected_version, data, scope_type, org_id=None, owner_id=None, *, database=None):
        """Stage rows under a new version, then compare-and-swap the workspace version.
        Readers only see rows of the committed version, so a failed or losing save never mixes data."""
        database = db if database is None else database
        version = new_id()
        await database.agents.insert_many([{"workspace_id": workspace_id, "version": version, "org_id": org_id, "owner_id": owner_id, "position": i,
                                      "name": str(a.get("nameInput", "")), "goal": str(a.get("goal", "")), "published": bool(a.get("published")),
                                      "config": a, "updated_at": now_iso()} for i, a in enumerate(data["agents"])]) if data["agents"] else None
        for key, coll in WORKSPACE_LISTS.items():
            items = [x for x in (data.get(key) or []) if isinstance(x, dict)]
            if items:
                await database[coll].insert_many([{"workspace_id": workspace_id, "version": version, "position": i, "payload": x} for i, x in enumerate(items)])
        meta = {"version": version, "saved": True, "prefs": data.get("prefs") or {}, "keys": list(data.keys()), "updated_at": now_iso()}
        committed = False
        if expected_version:
            committed = bool(await database.workspaces.find_one_and_update({"workspace_id": workspace_id, "version": expected_version}, {"$set": meta}))
        else:
            committed = bool(await database.workspaces.find_one_and_update({"workspace_id": workspace_id, "saved": {"$ne": True}}, {"$set": meta}))
            if not committed and not await Workspaces.meta(workspace_id, database=database):
                try:
                    await database.workspaces.insert_one({"workspace_id": workspace_id, "scope_type": scope_type, "org_id": org_id, "owner_id": owner_id, **meta})
                    committed = True
                except Exception:
                    committed = False
        # Clean up superseded rows (committed) or this save's staged rows (rejected); narrowly filtered by workspace.
        stale = {"workspace_id": workspace_id, "version": expected_version or "__none__"} if committed else {"workspace_id": workspace_id, "version": version}
        for coll in WORKSPACE_CHILDREN:
            await database[coll].delete_many(stale)
        return version if committed else None


class Ledgers:
    @staticmethod
    async def get(scope, *, database=None):
        database = db if database is None else database
        return await database.usage_ledgers.find_one({"scope": scope}, {"_id": 0})

    @staticmethod
    async def create(doc, *, database=None):
        database = db if database is None else database
        try:
            await database.usage_ledgers.insert_one({**doc})
            return True
        except Exception:
            return False

    @staticmethod
    async def cas(scope, version, doc, *, database=None):
        database = db if database is None else database
        res = await database.usage_ledgers.find_one_and_replace({"scope": scope, "version": version}, doc)
        return res is not None

    @staticmethod
    async def add_event(event, *, database=None):
        """Idempotent per reservation id, so a retried settlement can never record (or charge) twice."""
        database = db if database is None else database
        await database.usage_events.update_one({"event_id": event["event_id"]}, {"$setOnInsert": {**event}}, upsert=True)

    @staticmethod
    async def update_event(event_id, fields, *, database=None):
        database = db if database is None else database
        await database.usage_events.update_one({"event_id": event_id}, {"$set": fields})

    @staticmethod
    async def history(scope, limit=200, *, database=None):
        database = db if database is None else database
        return await database.usage_events.find({"scope": scope, "state": {"$nin": ["InFlight", "Cancelled"]}}, {"_id": 0, "adjustment": 0, "adjust_budget_applied": 0, "scope": 0, "name": 0, "delta": 0, "budget_applied": 0, "pending_usage": 0, "pending_state": 0, "rates": 0, "hold_cost": 0, "month": 0}).sort("time", -1).to_list(limit)

    @staticmethod
    async def budget_reserve(amount, cap, *, database=None):
        """Atomically adds to the platform-wide committed+outstanding AI spend if it stays within cap."""
        database = db if database is None else database
        await database.platform_settings.update_one({"key": "ai_budget"}, {"$setOnInsert": {"key": "ai_budget", "value": {"reserved": await Ledgers.platform_spend(database=database)}}}, upsert=True)
        res = await database.platform_settings.find_one_and_update({"key": "ai_budget", "value.reserved": {"$lte": cap - amount}}, {"$inc": {"value.reserved": amount}})
        return res is not None

    @staticmethod
    async def budget_adjust(delta, *, database=None):
        database = db if database is None else database
        await database.platform_settings.update_one({"key": "ai_budget"}, {"$inc": {"value.reserved": delta}})

    @staticmethod
    async def platform_spend(*, database=None):
        database = db if database is None else database
        rows = await database.usage_events.aggregate([{"$group": {"_id": None, "cost": {"$sum": "$cost"}}}]).to_list(1)
        return rows[0]["cost"] if rows else 0


class ReleaseStore:
    @staticmethod
    async def read(scope, *, database=None):
        database = db if database is None else database
        return await database.platform_settings.find_one({"key": "models:"+scope}) or {}

    @staticmethod
    async def eligible(scope, *, database=None):
        database = db if database is None else database
        query = dict(workspace_id=scope, asset_type="agent", lifecycle_status="published",
                     operational_status="active", risk_class={"$ne": "prohibited"})
        ws = await database.workspaces.find_one({"workspace_id":scope, "saved":True}, {"version":1})
        if not ws:
            return
        agents = await database.assets.find(query).limit(1000).to_list(1000)
        configs = database.agents.find({"workspace_id":scope, "version":ws["version"],
                                  "config.agentId":{"$in":[a["asset_id"] for a in agents]}},
                                 {"config.agentId":1, "config.published":1})
        snapshots = {r["config"]["agentId"]:r["config"].get("published") async for r in configs}
        for agent in agents:
            yield agent, snapshots.get(agent["asset_id"])

    @staticmethod
    async def registered(mid, *, database=None):
        database = db if database is None else database
        return await database.model_registry.find_one({"model_id":mid})

    @staticmethod
    async def replace(scope, doc, route, state, route_revision, revision, *, database=None):
        # Unique key serializes first enrollment against AI Costs.
        database = db if database is None else database
        guard = {"key": "models:"+scope, "value.revision": route_revision}
        original = doc.get("release", {})
        if not isinstance(original, dict):
            return False
        if "revision" in original:
            guard["release.revision"] = revision
        elif revision == 0:
            # Match the exact initial placeholder so a concurrent edit cannot be lost.
            guard["release"] = original if "release" in doc else {"$exists": False}
        else:
            return False
        try:
            result = await database.platform_settings.update_one(
                guard, {"$set":{"release":state, "value":route}}, upsert=not doc)
            return bool(result.modified_count or result.upserted_id)
        except DuplicateKeyError:
            return False


class Settings:
    @staticmethod
    async def get(key, default, *, database=None):
        database = db if database is None else database
        doc = await database.platform_settings.find_one({"key": key}, {"_id": 0})
        return doc["value"] if doc else default


class Audit:
    """Append-only: no update or delete helpers exist."""

    @staticmethod
    async def log(scope, actor, action, detail="", subject=None, *, database=None):
        database = db if database is None else database
        await database.audit_log.insert_one({"event_id": new_id(), "time": now_iso(), "scope": scope, "actor": actor, "action": action, "detail": str(detail)[:254], "subject": subject})

    @staticmethod
    async def for_subject(scope, subject, limit=100, *, database=None):
        database = db if database is None else database
        return await database.audit_log.find({"scope": scope, "subject": subject}, {"_id": 0}).sort("time", -1).to_list(limit)

    @staticmethod
    async def recent(scope, limit=200, *, database=None):
        database = db if database is None else database
        return await database.audit_log.find({"scope": scope}, {"_id": 0}).sort("time", -1).to_list(limit)


class MfaStore:
    @staticmethod
    async def get(user_id):
        return await db.admin_mfa.find_one({"user_id": user_id}, {"_id": 0})

    @staticmethod
    async def put(user_id, fields):
        await db.admin_mfa.update_one({"user_id": user_id}, {"$set": {"user_id": user_id, **fields}}, upsert=True)

    @staticmethod
    async def advance_step(user_id, step) -> bool:
        """Atomic TOTP single use: only one request can move last_step forward to this step."""
        res = await db.admin_mfa.update_one({"user_id": user_id, "$or": [{"last_step": {"$lt": step}}, {"last_step": {"$exists": False}}]}, {"$set": {"last_step": step}})
        return res.modified_count == 1

    @staticmethod
    async def consume_recovery(user_id, code_hash) -> bool:
        """Atomic recovery-code single use: the pull succeeds for exactly one request."""
        res = await db.admin_mfa.update_one({"user_id": user_id, "recovery_hashes": code_hash}, {"$pull": {"recovery_hashes": code_hash}})
        return res.modified_count == 1

    @staticmethod
    async def delete(user_id):
        await db.admin_mfa.delete_one({"user_id": user_id})


class AdminSessions:
    @staticmethod
    async def open(user_id, clerk_sid, ttl):
        from datetime import timedelta
        jti = new_id()
        await db.admin_sessions.insert_one({"jti": jti, "user_id": user_id, "clerk_sid": clerk_sid or "", "revoked": False, "created_at": now_iso(),
                                            "expires_at": datetime.now(timezone.utc) + timedelta(seconds=ttl)})
        return jti

    @staticmethod
    async def active(jti, user_id, clerk_sid):
        doc = await db.admin_sessions.find_one({"jti": jti, "user_id": user_id, "clerk_sid": clerk_sid or "", "revoked": False})
        if not doc:
            return False
        exp = doc["expires_at"] if doc["expires_at"].tzinfo else doc["expires_at"].replace(tzinfo=timezone.utc)
        return exp > datetime.now(timezone.utc)

    @staticmethod
    async def revoke_user(user_id, reason):
        await db.admin_sessions.update_many({"user_id": user_id, "revoked": False}, {"$set": {"revoked": True, "revoked_reason": reason, "revoked_at": now_iso()}})


class RateLimits:
    @staticmethod
    async def hit(key, window_seconds):
        from datetime import timedelta
        doc = await db.rate_limits.find_one_and_update(
            {"key": key}, {"$inc": {"count": 1}, "$setOnInsert": {"expires_at": datetime.now(timezone.utc) + timedelta(seconds=window_seconds)}},
            upsert=True, return_document=ReturnDocument.AFTER)
        return doc["count"]

    @staticmethod
    async def count(key):
        doc = await db.rate_limits.find_one({"key": key})
        return doc["count"] if doc else 0

    @staticmethod
    async def clear(key):
        await db.rate_limits.delete_one({"key": key})
