"""Operator-only creation or explicitly approved verification of an empty schema."""
import asyncio
import os
from urllib.parse import quote

from triallens82.atlas_scope import configuration, require, IsolationError, is_list_collections_denial


def migration_mode(env):
    require(env.get("STUDIO82D_MIGRATION_APPROVED") == "yes"
            and not any(env.get(k) for k in (
                "STUDIO82_ENABLED", "STUDIO82D_RELEASE_APPROVED",
                "STUDIO82D_MANAGEMENT_ENABLED", "STUDIO82D_RECOVERY_ENABLED",
                "STUDIO82D_RECOVERY_VERIFIED")), "MIGRATION_NOT_AUTHORIZED")
    mode = env.get("STUDIO82D_MIGRATION_MODE", "create")
    require(mode in {"create", "verify-existing"}, "MIGRATION_MODE_INVALID")
    if mode == "verify-existing":
        require(env.get("STUDIO82_EXPECTED_DB_NAME") == "argov_stage82_champ"
                and env.get("STUDIO82_MONGO_AUTH_MODE") == "password",
                "RESUME_CHAMPIONSHIP_PASSWORD_MODE_REQUIRED")
    return mode


def verify_indexes(actual, indexes):
    expected = {idx["name"]: idx for idx in indexes}
    require(set(actual) == set(expected) | {"_id_"}, "INDEX_SET_MISMATCH")
    default = actual["_id_"]
    require(default.get("key") == [("_id", 1)]
            and default.get("unique", True) is True
            and set(default) <= {"v", "ns", "key", "unique", "background"},
            "ID_INDEX_MISMATCH")
    for name, spec in expected.items():
        row = actual[name]
        require(row.get("key") == list(spec["key"].items())
                and bool(row.get("unique", False)) == bool(spec.get("unique", False))
                and row.get("expireAfterSeconds") == spec.get("expireAfterSeconds")
                and set(row) <= {"v", "ns", "key", "unique", "expireAfterSeconds", "background"}
                and set(spec) <= {"name", "key", "unique", "expireAfterSeconds"},
                "INDEX_MISMATCH")


async def verify_empty_schema(target, collections):
    """Read-only, exact schema verification, including the canonical restore journal."""
    expected = dict(collections)
    require("restore_journal" not in expected, "SCHEMA_DEFINITION_CHANGED")
    expected["restore_journal"] = ({}, [])
    # Motor list_collections is a coroutine returning an async command cursor.
    rows = [x async for x in await target.list_collections()]
    infos = {x["name"]: x for x in rows}
    require(len(rows) == len(infos) and set(infos) == set(expected), "COLLECTION_SET_MISMATCH")
    for name, (validator, indexes) in expected.items():
        info = infos[name]
        opts = info.get("options", {})
        require(info.get("type") == "collection"
                and set(opts) <= {"validator", "validationLevel", "validationAction"}
                and opts.get("validator", {}) == validator
                and opts.get("validationLevel", "strict") == "strict"
                and opts.get("validationAction", "error") == "error", "VALIDATOR_MISMATCH")
        specs = [idx.document for idx in indexes]
        if name == "restore_journal":
            specs = [{"name": "state", "key": {"state": 1}}]
        verify_indexes(await target[name].index_information(), specs)
    require(not await target.model_registry.find_one({}), "UNEXPECTED_MODEL_RECORD")
    require(await target.platform_settings.find_one({"key": "stage82d:schema"}) is None,
            "SCHEMA_MARKER_ALREADY_EXISTS")
    for name in expected:
        require(await target[name].find_one({}) is None, "TARGET_CONTAINS_DATA")
    require(set(await target.list_collection_names()) == set(expected), "COLLECTION_SET_CHANGED")


async def migrate():
    client = None
    phase = "configuration"
    try:
        mode = migration_mode(os.environ)
        cfg = configuration(os.environ)
        pwd = os.environ.get("STUDIO82D_MIGRATOR_PASSWORD", "")
        require(24 <= len(pwd) <= 256 and len(set(pwd)) >= 8
                and not any(ord(c) < 32 or ord(c) == 127 for c in pwd)
                and pwd != os.getenv("STUDIO82_ATLAS_DB_PASSWORD"), "MIGRATOR_SECRET_REQUIRED")
        from motor.motor_asyncio import AsyncIOMotorClient
        from pymongo.errors import OperationFailure
        from core.db import COLLECTIONS, ensure_schema, now_iso
        uri = ("mongodb+srv://argov_stage82_migrator:" + quote(pwd, safe="") + "@" + cfg.host
               + "/" + cfg.database + "?tls=true&authSource=admin&w=majority")
        phase = "authentication"
        client = AsyncIOMotorClient(uri, tls=True, tlsAllowInvalidCertificates=False,
                                  tlsAllowInvalidHostnames=False, serverSelectionTimeoutMS=8000)
        target = client[cfg.database]
        auth = (await target.command("connectionStatus", showPrivileges=True))["authInfo"]
        require(len(auth["authenticatedUsers"]) == 1
                and auth["authenticatedUsers"][0]["user"] == "argov_stage82_migrator"
                and auth["authenticatedUsers"][0]["db"] == "admin"
                and len(auth["authenticatedUserRoles"]) == 2
                and {(x["role"], x["db"]) for x in auth["authenticatedUserRoles"]}
                    == {("readWrite", cfg.database), ("dbAdmin", cfg.database)}, "MIGRATOR_ROLE_INVALID")
        phase = "scope"
        for other in {cfg.shared_name, "admin", "argov_stage82_unrelated"}:
            try:
                await client[other].command({"listCollections": 1, "nameOnly": True})
            except OperationFailure as exc:
                require(is_list_collections_denial(exc.code, exc.details, other), "MIGRATOR_DENIAL_NOT_VERIFIED")
            else:
                raise IsolationError("MIGRATOR_CROSS_DATABASE_ACCESS")
        if mode == "create":
            phase = "create"
            require(not await target.list_collection_names(), "TARGET_NOT_EMPTY_MANUAL_REVIEW_REQUIRED")
            await ensure_schema(database=target, seed_default_model=False)
        # Resume never invokes ensure_schema, collMod, create/drop collection or create/drop index.
        # The operator must keep the dedicated workload quiescent throughout this check.
        phase = "verify"
        await verify_empty_schema(target, COLLECTIONS)
        phase = "marker"
        await target.platform_settings.insert_one({"key": "stage82d:schema",
            "value": {"status": "verified", "version": "stage82d3", "at": now_iso(), "collections": len(COLLECTIONS)}})
        print("PASS: isolated schema verified, no default model approval. Revoke migration user now.")
    except IsolationError:
        raise
    except Exception as exc:
        # Never report driver text, URI, metadata values or traceback containing secrets.
        raise IsolationError(f"MIGRATION_ERROR phase={phase} type={type(exc).__name__}") from None
    finally:
        if client is not None:
            client.close()


if __name__ == "__main__":
    try:
        asyncio.run(migrate())
    except IsolationError as exc:
        print("HOLD:", str(exc))
        raise SystemExit(2) from None
    except Exception as exc:
        print("HOLD: migration failed; type=" + type(exc).__name__)
        raise SystemExit(2) from None
