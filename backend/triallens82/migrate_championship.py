"""Operator-only first migration; no default model, identity, policy or approval seeded."""
import asyncio
import os
from urllib.parse import quote

from triallens82.atlas_scope import configuration, require, IsolationError, is_list_collections_denial


async def migrate():
    from motor.motor_asyncio import AsyncIOMotorClient
    from pymongo.errors import OperationFailure
    from core.db import COLLECTIONS, ensure_schema, now_iso
    cfg = configuration(os.environ)
    require(os.getenv("STUDIO82D_MIGRATION_APPROVED") == "yes"
            and not os.getenv("STUDIO82_ENABLED") and not os.getenv("STUDIO82D_RELEASE_APPROVED")
            and not os.getenv("STUDIO82D_MANAGEMENT_ENABLED"), "MIGRATION_NOT_AUTHORIZED")
    pwd = os.environ.get("STUDIO82D_MIGRATOR_PASSWORD", "")
    require(len(pwd) >= 24 and pwd != os.getenv("STUDIO82_ATLAS_DB_PASSWORD"), "MIGRATOR_SECRET_REQUIRED")
    uri = ("mongodb+srv://argov_stage82_migrator:" + quote(pwd, safe="") + "@" + cfg.host
           + "/" + cfg.database + "?tls=true&authSource=admin&w=majority")
    client = AsyncIOMotorClient(uri, tls=True, tlsAllowInvalidCertificates=False,
                              tlsAllowInvalidHostnames=False, serverSelectionTimeoutMS=8000)
    try:
        target = client[cfg.database]
        auth = (await target.command("connectionStatus", showPrivileges=True))["authInfo"]
        require(len(auth["authenticatedUsers"]) == 1
                and auth["authenticatedUsers"][0]["user"] == "argov_stage82_migrator"
                and {(x["role"], x["db"]) for x in auth["authenticatedUserRoles"]}
                    == {("readWrite", cfg.database), ("dbAdmin", cfg.database)}, "MIGRATOR_ROLE_INVALID")
        for other in {cfg.shared_name, "admin", "argov_stage82_unrelated"}:
            try:
                await client[other].command({"listCollections": 1, "nameOnly": True})
            except OperationFailure as exc:
                require(is_list_collections_denial(exc.code, exc.details, other), "MIGRATOR_DENIAL_NOT_VERIFIED")
            else:
                raise IsolationError("MIGRATOR_CROSS_DATABASE_ACCESS")
        require(not await target.list_collection_names(), "TARGET_NOT_EMPTY_MANUAL_REVIEW_REQUIRED")
        await ensure_schema(database=target, seed_default_model=False)
        infos = {x["name"]: x async for x in target.list_collections()}
        for name, (validator, indexes) in COLLECTIONS.items():
            require(infos.get(name, {}).get("options", {}).get("validator") == validator, "VALIDATOR_MISMATCH")
            actual = await target[name].index_information()
            for idx in indexes:
                expected = idx.document
                row = actual.get(expected["name"], {})
                require(row.get("key") == list(expected["key"].items())
                        and bool(row.get("unique", False)) == bool(expected.get("unique", False))
                        and row.get("expireAfterSeconds") == expected.get("expireAfterSeconds"), "INDEX_MISMATCH")
        require(not await target.model_registry.find_one({}), "UNEXPECTED_MODEL_RECORD")
        await target.platform_settings.insert_one({"key": "stage82d:schema",
            "value": {"status": "verified", "version": "stage82d3", "at": now_iso(), "collections": len(COLLECTIONS)}})
        print("PASS: isolated schema verified, no default model approval. Revoke migration user now.")
    finally:
        client.close()


if __name__ == "__main__":
    try:
        asyncio.run(migrate())
    except IsolationError as exc:
        print("HOLD:", str(exc))
        raise SystemExit(2) from None
    except Exception:
        print("HOLD: migration or schema verification failed; inspect sanitized operator evidence")
        raise SystemExit(2) from None
