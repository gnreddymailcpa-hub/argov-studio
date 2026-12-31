"""Stage 82-D external database preflight; independent connection, never shared fallback."""
import asyncio
import os
import re
from dataclasses import dataclass
from urllib.parse import parse_qsl, quote, urlsplit


class IsolationError(RuntimeError):
    """Report only stable error codes; never MongoDB URI or driver exception details."""


def require(ok, code):
    if not ok:
        raise IsolationError(code)


@dataclass(frozen=True)
class AtlasConfig:
    uri: str
    database: str
    host: str
    shared_name: str

    def __repr__(self):
        return "AtlasConfig(uri=<redacted>)"


def configuration(env):
    uri = env.get("STUDIO82_MONGO_URL", "")
    name = env.get("STUDIO82_EXPECTED_DB_NAME", "")
    host = env.get("STUDIO82_MONGO_HOST", "").lower()
    shared = env.get("DB_NAME", "")
    require(env.get("APP_ENV") == "staging", "STAGING_REQUIRED")
    require(bool(re.fullmatch(r"argov_stage82_[a-z0-9_]+", name)) and bool(shared)
            and shared != name, "SEPARATE_DATABASE_REQUIRED")
    require(bool(host) and bool(re.fullmatch(r"[a-z0-9.-]+\.mongodb\.net", host)), "ATLAS_HOST_PIN_REQUIRED")
    mode = env.get("STUDIO82_MONGO_AUTH_MODE", "uri")
    require(mode in {"uri", "password"}, "ATLAS_AUTH_MODE_INVALID")
    if mode == "password":
        # Explicit mode: never fall back to the old URL, even if it is still in a secret store.
        password = env.get("STUDIO82_ATLAS_DB_PASSWORD", "")
        require(24 <= len(password) <= 256 and not any(ord(c) < 32 or ord(c) == 127 for c in password)
                and len(set(password)) >= 8 and password not in {"<db_password>", "<password>"},
                "ATLAS_STRONG_PASSWORD_REQUIRED")
        uri = ("mongodb+srv://argov_stage82_runtime:" + quote(password, safe="")
               + "@" + host + "/" + name + "?retryWrites=true&w=majority&tls=true&authSource=admin")
    try:
        parsed = urlsplit(uri)
        opts = parse_qsl(parsed.query, keep_blank_values=True, strict_parsing=True)
        keys = [k.lower() for k, _ in opts]
        require(parsed.scheme == "mongodb+srv" and parsed.hostname == host and parsed.port is None
                and bool(parsed.username) and bool(parsed.password) and parsed.path == "/" + name
                and not parsed.fragment, "ATLAS_URI_BINDING_INVALID")
        require(len(keys) == len(set(keys))
                and set(keys) <= {"retrywrites", "w", "appname", "authsource", "tls"}, "ATLAS_URI_OPTIONS_INVALID")
        options = {k.lower(): v.lower() for k, v in opts}
        require(options.get("tls", "true") == "true" and options.get("authsource", "admin") == "admin"
                and options.get("w", "majority") == "majority", "ATLAS_TLS_OR_AUTH_INVALID")
    except (ValueError, AttributeError):
        raise IsolationError("ATLAS_URI_BINDING_INVALID") from None
    return AtlasConfig(uri, name, host, shared)


def is_list_collections_denial(code, details, database):
    """Recognize only authorization denials for the command actually issued.
    Atlas 8000 is a generic managed-service error, not an authorization code.
    Match the server's exact command and database namespace, never str(exc).
    """
    if code == 13:
        return True
    if code != 8000 or not isinstance(details, dict) or not isinstance(database, str):
        return False
    message = details.get("errmsg")
    return message == f"user is not allowed to do action [listCollections] on [{database}.]"


async def verified_connection(env):
    """Return a real TLS connection only after strict read-only privilege checks.
    Caller owns the client and must close it. No writes, migrations, credentials or records printed.
    """
    from motor.motor_asyncio import AsyncIOMotorClient
    from pymongo.errors import OperationFailure

    cfg = configuration(env)
    client = None
    try:
        client = AsyncIOMotorClient(cfg.uri, tls=True, tlsAllowInvalidCertificates=False,
                                   tlsAllowInvalidHostnames=False, serverSelectionTimeoutMS=8000,
                                   connectTimeoutMS=8000, socketTimeoutMS=10000, retryReads=False)
        target = client[cfg.database]
        await target.command("ping")
        status = await target.command("connectionStatus", showPrivileges=True)
        auth = status.get("authInfo", {})
        roles = auth.get("authenticatedUserRoles", [])
        require(len(auth.get("authenticatedUsers", [])) == 1
                and roles == [{"role": "readWrite", "db": cfg.database}], "ATLAS_ROLE_NOT_EXACT_READWRITE")
        privileges = auth.get("authenticatedUserPrivileges", [])
        require(bool(privileges), "ATLAS_PRIVILEGES_UNAVAILABLE")
        # Reject all broad/cluster access except read-only metadata privilege, if not database-scoped.
        for privilege in privileges:
            resource = privilege.get("resource", {})
            actions = set(privilege.get("actions", []))
            require(resource.get("db") == cfg.database
                    or (resource == {"cluster": True} and actions <= {"listDatabases"}), "ATLAS_BROAD_PRIVILEGE")
        for other in {cfg.shared_name, "admin", "argov_stage82_unrelated"} - {cfg.database}:
            try:
                # No document retrieval. Unauthorized is the only accepted result.
                await client[other].command({"listCollections": 1, "nameOnly": True})
            except OperationFailure as exc:
                require(is_list_collections_denial(exc.code, exc.details, other), "ATLAS_DENIAL_NOT_VERIFIED")
            else:
                raise IsolationError("ATLAS_CROSS_DATABASE_ACCESS")
        await target.list_collection_names()
        return client, target
    except IsolationError:
        if client is not None:
            client.close()
        raise
    except asyncio.CancelledError:
        if client is not None:
            client.close()
        raise
    except Exception:
        if client is not None:
            client.close()
        raise IsolationError("ATLAS_CONNECTION_OR_ATTESTATION_FAILED") from None


async def preflight():
    client, target = await verified_connection(os.environ)
    try:
        print("PASS: real Atlas TLS, exact database-scoped readWrite role, cross-database listCollections denial, target access")
        print("Target database:", target.name)
        print("No writes performed. Application isolation, provisioning, and hosted certification still pending.")
    finally:
        client.close()


if __name__ == "__main__":
    try:
        asyncio.run(preflight())
    except IsolationError as exc:
        print("HOLD:", str(exc))
        raise SystemExit(2) from None
