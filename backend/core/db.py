"""Database access layer: collection definitions, JSON-schema validation, indexes and repositories.
All MongoDB calls live here so a future PostgreSQL port only replaces this module."""
import os
import uuid
from datetime import datetime, timezone

from motor.motor_asyncio import AsyncIOMotorClient
from pymongo import ASCENDING, DESCENDING, IndexModel, ReturnDocument
from pymongo.errors import CollectionInvalid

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
               [IndexModel([("workspace_id", ASCENDING), ("position", ASCENDING)], unique=True, name="ws_pos"), IndexModel([("org_id", ASCENDING)], name="org")]),
    "knowledge_docs": (_schema(*ITEM), [IndexModel([("workspace_id", ASCENDING), ("position", ASCENDING)], unique=True, name="ws_pos")]),
    "teams": (_schema(*ITEM), [IndexModel([("workspace_id", ASCENDING), ("position", ASCENDING)], unique=True, name="ws_pos")]),
    "custom_skills": (_schema(*ITEM), [IndexModel([("workspace_id", ASCENDING), ("position", ASCENDING)], unique=True, name="ws_pos")]),
    "activity_events": (_schema(*ITEM), [IndexModel([("workspace_id", ASCENDING), ("position", ASCENDING)], unique=True, name="ws_pos")]),
    "tool_logs": (_schema(*ITEM), [IndexModel([("workspace_id", ASCENDING), ("position", ASCENDING)], unique=True, name="ws_pos")]),
    "usage_ledgers": (_schema(["scope", "name", "version", "policy", "periods", "pending"], {"scope": S, "version": S, "policy": O, "periods": O, "pending": O}),
                      [IndexModel([("scope", ASCENDING)], unique=True, name="scope")]),
    "usage_events": (_schema(["event_id", "scope", "time", "state", "cost"], {"event_id": S, "scope": S, "state": S, "cost": I, "input": I, "output": I, "cached": I}),
                     [IndexModel([("event_id", ASCENDING)], unique=True, name="event_id"), IndexModel([("scope", ASCENDING), ("time", DESCENDING)], name="scope_time")]),
    "platform_settings": (_schema(["key", "value"], {"key": S, "value": O}), [IndexModel([("key", ASCENDING)], unique=True, name="key")]),
    "audit_log": (_schema(["event_id", "time", "actor", "action", "scope"], {"event_id": S, "actor": S, "action": S, "scope": S}),
                  [IndexModel([("event_id", ASCENDING)], unique=True, name="event_id"), IndexModel([("scope", ASCENDING), ("time", DESCENDING)], name="scope_time")]),
    "admin_mfa": (_schema(["user_id", "secret_enc", "enrolled"], {"user_id": S, "secret_enc": S, "enrolled": B, "recovery_hashes": A}),
                  [IndexModel([("user_id", ASCENDING)], unique=True, name="user_id")]),
    "rate_limits": (_schema(["key", "count", "expires_at"], {"key": S, "count": I}),
                    [IndexModel([("key", ASCENDING)], unique=True, name="key"), IndexModel([("expires_at", ASCENDING)], expireAfterSeconds=0, name="ttl")]),
}
WORKSPACE_LISTS = {"docs": "knowledge_docs", "teams": "teams", "custom": "custom_skills", "events": "activity_events", "logs": "tool_logs"}


async def ensure_schema():
    existing = set(await db.list_collection_names())
    for name, (validator, indexes) in COLLECTIONS.items():
        if name in existing:
            await db.command({"collMod": name, "validator": validator, "validationLevel": "strict"})
        else:
            try:
                await db.create_collection(name, validator=validator)
            except CollectionInvalid:
                pass
        await db[name].create_indexes(indexes)


# ---------- repositories ----------
class Users:
    @staticmethod
    async def get(user_id):
        return await db.users.find_one({"user_id": user_id}, {"_id": 0})

    @staticmethod
    async def upsert(user_id, email, verified, env):
        return await db.users.find_one_and_update(
            {"user_id": user_id},
            {"$set": {"email": email, "email_verified": verified, "env": env, "updated_at": now_iso()},
             "$setOnInsert": {"user_id": user_id, "platform_role": "user", "created_at": now_iso()}},
            upsert=True, projection={"_id": 0}, return_document=ReturnDocument.AFTER)

    @staticmethod
    async def set_role(user_id, role):
        await db.users.update_one({"user_id": user_id}, {"$set": {"platform_role": role}})


class Orgs:
    @staticmethod
    async def create(org: dict, owner: dict):
        await db.organizations.insert_one({**org})
        await db.memberships.insert_one({"org_id": org["org_id"], "user_id": owner["user_id"], "email": owner["email"], "role": "Owner", "created_at": now_iso()})
        await db.workspaces.insert_one({"workspace_id": "org-" + org["org_id"], "scope_type": "org", "org_id": org["org_id"], "version": new_id(), "prefs": {}})

    @staticmethod
    async def get(org_id):
        return await db.organizations.find_one({"org_id": org_id}, {"_id": 0})

    @staticmethod
    async def update(org_id, fields):
        await db.organizations.update_one({"org_id": org_id}, {"$set": fields})

    @staticmethod
    async def membership(org_id, user_id):
        return await db.memberships.find_one({"org_id": org_id, "user_id": user_id}, {"_id": 0})

    @staticmethod
    async def members(org_id):
        return await db.memberships.find({"org_id": org_id}, {"_id": 0}).sort("created_at", 1).to_list(200)

    @staticmethod
    async def for_user(user_id):
        ms = await db.memberships.find({"user_id": user_id}, {"_id": 0, "org_id": 1}).to_list(500)
        ids = [m["org_id"] for m in ms]
        orgs = await db.organizations.find({"org_id": {"$in": ids}}, {"_id": 0, "org_id": 1, "name": 1}).sort("org_id", 1).to_list(500)
        return orgs


class Workspaces:
    """Splits the UI's workspace document into normalized collections and reassembles it."""

    @staticmethod
    async def meta(workspace_id):
        return await db.workspaces.find_one({"workspace_id": workspace_id}, {"_id": 0})

    @staticmethod
    async def load(workspace_id):
        ws = await Workspaces.meta(workspace_id)
        if not ws or not ws.get("saved"):
            return ws, None
        agents = await db.agents.find({"workspace_id": workspace_id}, {"_id": 0}).sort("position", 1).to_list(5000)
        data = {"agents": [a["config"] for a in agents]}
        for key, coll in WORKSPACE_LISTS.items():
            rows = await db[coll].find({"workspace_id": workspace_id}, {"_id": 0}).sort("position", 1).to_list(5000)
            if rows or key in ws.get("keys", []):
                data[key] = [r["payload"] for r in rows]
        if ws.get("prefs") is not None and "prefs" in ws.get("keys", []):
            data["prefs"] = ws["prefs"]
        return ws, data

    @staticmethod
    async def save(workspace_id, expected_version, data, scope_type, org_id=None, owner_id=None):
        """Compare-and-swap on version (mirrors the original etag semantics). Returns new version or None."""
        version = new_id()
        meta = {"version": version, "saved": True, "prefs": data.get("prefs") or {}, "keys": [k for k in data.keys()], "updated_at": now_iso()}
        if expected_version:
            res = await db.workspaces.find_one_and_update({"workspace_id": workspace_id, "version": expected_version}, {"$set": meta})
            if not res:
                return None
        else:
            res = await db.workspaces.find_one_and_update(
                {"workspace_id": workspace_id, "saved": {"$ne": True}},
                {"$set": meta, "$setOnInsert": {"workspace_id": workspace_id, "scope_type": scope_type, "org_id": org_id, "owner_id": owner_id}},
                upsert=False)
            if not res:
                if await Workspaces.meta(workspace_id):
                    return None
                try:
                    await db.workspaces.insert_one({"workspace_id": workspace_id, "scope_type": scope_type, "org_id": org_id, "owner_id": owner_id, **meta})
                except Exception:
                    return None
        await db.agents.delete_many({"workspace_id": workspace_id})
        if data["agents"]:
            await db.agents.insert_many([{"workspace_id": workspace_id, "org_id": org_id, "owner_id": owner_id, "position": i,
                                          "name": str(a.get("nameInput", "")), "goal": str(a.get("goal", "")), "published": bool(a.get("published")),
                                          "config": a, "updated_at": now_iso()} for i, a in enumerate(data["agents"])])
        for key, coll in WORKSPACE_LISTS.items():
            await db[coll].delete_many({"workspace_id": workspace_id})
            items = [x for x in (data.get(key) or []) if isinstance(x, dict)]
            if items:
                await db[coll].insert_many([{"workspace_id": workspace_id, "position": i, "payload": x} for i, x in enumerate(items)])
        return version


class Ledgers:
    @staticmethod
    async def get(scope):
        return await db.usage_ledgers.find_one({"scope": scope}, {"_id": 0})

    @staticmethod
    async def create(doc):
        try:
            await db.usage_ledgers.insert_one({**doc})
            return True
        except Exception:
            return False

    @staticmethod
    async def cas(scope, version, doc):
        res = await db.usage_ledgers.find_one_and_replace({"scope": scope, "version": version}, doc)
        return res is not None

    @staticmethod
    async def add_event(event):
        await db.usage_events.insert_one({**event})

    @staticmethod
    async def update_event(event_id, fields):
        await db.usage_events.update_one({"event_id": event_id}, {"$set": fields})

    @staticmethod
    async def history(scope, limit=200):
        return await db.usage_events.find({"scope": scope}, {"_id": 0, "scope": 0}).sort("time", -1).to_list(limit)

    @staticmethod
    async def platform_spend():
        rows = await db.usage_events.aggregate([{"$group": {"_id": None, "cost": {"$sum": "$cost"}}}]).to_list(1)
        return rows[0]["cost"] if rows else 0


class Settings:
    @staticmethod
    async def get(key, default):
        doc = await db.platform_settings.find_one({"key": key}, {"_id": 0})
        return doc["value"] if doc else default


class Audit:
    """Append-only: no update or delete helpers exist."""

    @staticmethod
    async def log(scope, actor, action, detail=""):
        await db.audit_log.insert_one({"event_id": new_id(), "time": now_iso(), "scope": scope, "actor": actor, "action": action, "detail": str(detail)[:254]})

    @staticmethod
    async def recent(scope, limit=200):
        return await db.audit_log.find({"scope": scope}, {"_id": 0}).sort("time", -1).to_list(limit)


class MfaStore:
    @staticmethod
    async def get(user_id):
        return await db.admin_mfa.find_one({"user_id": user_id}, {"_id": 0})

    @staticmethod
    async def put(user_id, fields):
        await db.admin_mfa.update_one({"user_id": user_id}, {"$set": {"user_id": user_id, **fields}}, upsert=True)

    @staticmethod
    async def delete(user_id):
        await db.admin_mfa.delete_one({"user_id": user_id})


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
