"""One governed PostgreSQL metric. No row retrieval, browser SQL or model tools."""
import asyncio
from datetime import datetime, timezone
import hashlib
import json
import re

from fastapi import HTTPException
from core.content_validation import require
from core import private_routes
from core.db import new_id, now_iso

QUESTION = "How many subjects had adverse events by arm?"
LIMIT = asyncio.Semaphore(4)
TIMEOUT = 12
STALE = "Snapshot stale or incomplete. Ask the Owner to verify the approved source."
DENIED = "PostgreSQL access unavailable. Check the agent grant and relink this version."


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True).encode()).hexdigest()


def valid(p):
    patterns = dict(host=r"[a-zA-Z0-9][a-zA-Z0-9.-]{0,252}", database=r"[a-zA-Z0-9_-]{1,63}",
                    user=r"[a-zA-Z0-9_-]{1,63}", ca=r"/[a-zA-Z0-9_/.-]{1,250}",
                    study=r"[a-zA-Z0-9_.-]{1,60}", snapshot=r"[a-zA-Z0-9_.-]{1,60}",
                    cutoff=r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ")
    limits = dict(version=(1, 1000000), port=(1, 65535), subjects=(5, 100000), events=(0, 1000000),
                  max_age_hours=(1, 8760), min_cell=(3, 1000))
    if set(p) != {"scope", "id", "provider", "label", *patterns, *limits}:
        return False
    if not all(isinstance(p[k], str) and re.fullmatch(pattern, p[k]) for k, pattern in patterns.items()):
        return False
    try:
        datetime.fromisoformat(p["cutoff"])
    except ValueError:
        return False
    return (0 < len(p["label"]) <= 80 and p["label"].isprintable() and
            all(type(p[k]) is int and lo <= p[k] <= hi for k, (lo, hi) in limits.items()))


def fresh(p):
    diff = datetime.now(timezone.utc) - datetime.fromisoformat(p["cutoff"])
    require(0 <= diff.total_seconds() <= 3600*p["max_age_hours"], STALE, 409)


# The role must have no role memberships, administration, ownership or write privileges.
ROLE = """
SELECT current_user = %s AND session_user = current_user AND current_setting('transaction_read_only') = 'on'
 AND NOT (rolsuper OR rolbypassrls OR rolcreaterole OR rolcreatedb OR rolreplication)
 AND NOT EXISTS (SELECT FROM pg_auth_members WHERE member = r.oid)
 AND NOT EXISTS (
    SELECT FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace
    WHERE n.nspname NOT IN ('pg_catalog', 'information_schema')
    AND c.relkind IN ('r','p','v','m','f')
    AND NOT (n.nspname='argov43' AND c.relname IN ('adsl','adae'))
    AND (c.relowner=r.oid OR has_any_column_privilege(c.oid,'SELECT,INSERT,UPDATE,REFERENCES')
         OR has_table_privilege(c.oid,'DELETE,TRUNCATE,TRIGGER'))
 )
 AND NOT has_schema_privilege('argov43', 'CREATE')
 AND NOT has_database_privilege(current_database(), 'CREATE')
FROM pg_roles r WHERE rolname = current_user
"""
SCHEMA = """
SELECT c.relname, array_agg(a.attname::text || ':' || a.atttypid::regtype::text ORDER BY a.attnum)
FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace JOIN pg_attribute a ON a.attrelid=c.oid
WHERE n.nspname='argov43' AND c.relname IN ('adsl','adae') AND c.relkind='v'
 AND a.attnum>0 AND NOT a.attisdropped AND c.relowner<>current_user::regrole
 AND has_table_privilege(c.oid,'SELECT')
 AND NOT has_table_privilege(c.oid,'INSERT,UPDATE,DELETE,TRUNCATE,TRIGGER,REFERENCES')
 AND NOT has_any_column_privilege(c.oid,'INSERT,UPDATE,REFERENCES')
GROUP BY c.relname
"""
BASE = ["study_id:text", "snapshot_id:text", "cutoff:timestamp with time zone", "usubjid:text"]
# Validate all rows, including records outside the declared cutoff. Collapse events
# before joining. Hash the metric inputs on the server to detect same-count changes.
QUERY = """
WITH subjects AS MATERIALIZED (
 SELECT usubjid COLLATE "C" AS id, arm COLLATE "C" AS arm,
   (study_id=%s AND snapshot_id=%s AND cutoff=%s AND length(usubjid) BETWEEN 1 AND 128
    AND btrim(usubjid)=usubjid AND usubjid !~ '[[:cntrl:]]' AND length(arm) BETWEEN 1 AND 80 AND btrim(arm)=arm) IS TRUE AS ok
 FROM argov43.adsl LIMIT 100001
), events AS MATERIALIZED (
 SELECT usubjid COLLATE "C" AS id,
   (study_id=%s AND snapshot_id=%s AND cutoff=%s AND length(usubjid) BETWEEN 1 AND 128
    AND btrim(usubjid)=usubjid AND usubjid !~ '[[:cntrl:]]') IS TRUE AS ok
 FROM argov43.adae LIMIT 1000001
), hits AS (
 SELECT id, count(*) AS records FROM events GROUP BY id
), checks AS (
 SELECT (SELECT count(*)=count(DISTINCT id) AND bool_and(ok) AND count(*)=%s FROM subjects)
 AND (SELECT count(*)=%s AND count(*) FILTER (WHERE NOT ok)=0 FROM events) AS valid
)
SELECT left(arm,81), count(*), count(records), coalesce(sum(records),0)::bigint,
 encode(sha256(convert_to(string_agg(json_build_array(s.id,records)::text,',' ORDER BY s.id),'UTF8')),'hex')
FROM subjects s LEFT JOIN hits USING(id) WHERE (SELECT valid FROM checks)
GROUP BY arm ORDER BY arm LIMIT 21
"""


async def fetch(p, password):
    import psycopg
    params = {}
    if private_routes.enabled():
        route = private_routes.resolve(p)
        require(route.secret == password, DENIED, 409)
        # libpq connects to hostaddr and authenticates host with verify-full.
        params["hostaddr"] = route.policy["address"]
    async with await psycopg.AsyncConnection.connect(
        **params,
        host=p["host"], port=p["port"], dbname=p["database"], user=p["user"], password=password,
        sslmode="verify-full", sslrootcert=p["ca"], gssencmode="disable", connect_timeout=4,
        options="-c search_path=pg_catalog -c default_transaction_read_only=on -c statement_timeout=4000 "
                "-c lock_timeout=1000 -c idle_in_transaction_session_timeout=6000"
    ) as conn:
        await conn.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY")
        role = await (await conn.execute(ROLE, (p["user"],))).fetchone()
        require(role == (True,), "A dedicated read-only PostgreSQL role is required.", 403)
        schema = dict(await (await conn.execute(SCHEMA)).fetchall())
        require(schema == {"adsl": BASE + ["arm:text"], "adae": BASE}, "Check approved views and privileges.", 409)
        args = (p["study"], p["snapshot"], datetime.fromisoformat(p["cutoff"]))
        return await (await conn.execute(QUERY, args*2 + (p["subjects"], p["events"]))).fetchall()


async def read(p, password):
    require(password, DENIED, 403)
    fresh(p)
    try:
        async with asyncio.timeout(TIMEOUT), LIMIT:
            rows = await fetch(p, password)
    except HTTPException:
        raise
    except TimeoutError:
        raise HTTPException(504, "PostgreSQL calculation timed out.") from None
    except Exception:
        # Driver exceptions can include credentials, SQL, host or data values.
        raise HTTPException(503, "PostgreSQL unavailable. Check the approved connection.") from None
    fresh(p)
    require(0 < len(rows) <= 20 and sum(r[1] for r in rows) == p["subjects"]
            and sum(r[3] for r in rows) == p["events"], STALE, 409)
    for label, total, affected, records, _ in rows:
        require(label and label.isprintable() and label.strip() == label and 0 <= affected <= total
                and affected <= records, STALE, 409)
        # Withhold the entire report, including totals, exports and comparisons.
        require(total >= 5 and min(affected, total-affected) >= p["min_cell"],
                "Report withheld by the minimum cell policy.", 403)
    return rows


async def manage(d, p, action, aid):
    from core import assets, connections as lib
    grants = d.get("grants", [])
    signature = d.get("signature")
    if action == "check":
        rows = await read(p, lib.key_for(d))
        require(not signature or signature == digest(rows), STALE, 409)
        await lib.save(d, agents=d["agents"], check=dict(status="Healthy", time=now_iso()))
        return {"status": "Healthy"}
    if action == "disconnect":
        grants = []
    else:
        require(action in ("grant", "revoke") and isinstance(aid, str) and aid, "Choose an agent.")
        grants = [g for g in grants if g["agent"] != aid]
        if action == "grant":
            asset = await assets.get(aid, d["scope"])
            require(asset and asset["asset_type"] == "agent" and asset["operational_status"] == "active"
                    and asset["lifecycle_status"] != "retired"
                    and aid not in d["agents"], "Choose a saved active agent without an existing grant.", 409)
            rows = await read(p, lib.key_for(d))
            # Bind the source on first grant. Revoking every agent must not let
            # another grant silently redefine the approved snapshot.
            signature = signature or digest(rows)
            require(signature == digest(rows), STALE, 409)
            grants.append(dict(agent=aid, id="pg_"+digest([d["_id"], aid, new_id()])))
    await lib.save(d, grants=grants, signature=signature, agents=[g["agent"] for g in grants], check=None)
    return {}


async def bindings(scope):
    from core import connections as lib
    for key, (provider, profile, fingerprint) in lib.profiles(scope, private_pg=True).items():
        if provider == "postgres":
            d = await lib.state(scope, key, fingerprint)
            if lib.key_for(d):
                for grant in d.get("grants", []):
                    yield grant, profile, d


async def catalog(scope):
    items = []
    async for g, p, _ in bindings(scope):
        version = p["version"]
        item = dict(number=version, name=p["label"], profile=[], cutoff=p["cutoff"])
        items.append(dict(kind="postgres", id=g["id"], agentId=g["agent"], owner="PostgreSQL",
                          released=version, version=version, history=[item]))
    return items


async def resolve(scope, aid, pin):
    async for g, p, d in bindings(scope):
        if aid == g["agent"] and pin == {"id": g["id"], "version": p["version"]}:
            fresh(p)
            return g, p, d
    raise HTTPException(409, DENIED)


async def calculate(scope, aid, pin):
    from core import connections as lib
    _, p, d = await resolve(scope, aid, pin)
    rows = await read(p, lib.key_for(d))
    await resolve(scope, aid, pin)
    require(digest(rows) == d.get("signature"), STALE, 409)
    source = f'PostgreSQL · {p["label"]} v{p["version"]} · {p["study"]} · {p["snapshot"]} · cutoff {p["cutoff"]}'
    return [r[:4] for r in rows], source
