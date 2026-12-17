"""Local SQL parity drill. Disposable cluster, synthetic data, private Unix socket only."""
import asyncio
import base64
from datetime import datetime, timezone
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from unittest.mock import patch

from fastapi import HTTPException
import psycopg
from synthetic41 import fixture


async def exercise(directory):
    sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "backend"))
    os.environ.update(MONGO_URL="mongodb://127.0.0.1:1", DB_NAME="offline43",
                      APP_ENV="staging", PYTHON_DOTENV_DISABLED="1")
    if "--browser" in sys.argv:
        from core import db
        from mongomock_motor import AsyncMongoMockClient
        db.db = AsyncMongoMockClient().pilot43
    from core import analytics, datasets, postgres
    book = fixture()
    out = io.BytesIO()
    book.save(out)
    parsed = datasets.extract("synthetic.xlsx", base64.b64encode(out.getvalue()).decode())[:2]
    workbook = dict(profile=[p for p, _ in parsed], tables=json.dumps([rows for _, rows in parsed]))
    config = dict(host="test.invalid", port=5432, database="postgres", user="analyst", ca="/test/ca.crt",
                  cutoff=datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), snapshot="A", study="demo",
                  subjects=20, events=13, min_cell=4, max_age_hours=1)
    async with await psycopg.AsyncConnection.connect(host=directory, dbname="postgres", user="fixture",
                                                   autocommit=True) as admin:
        await admin.execute("""
            CREATE ROLE analyst LOGIN;
            CREATE SCHEMA argov43;
            CREATE TABLE subjects(study_id text, snapshot_id text, cutoff timestamptz, usubjid text, arm text);
            CREATE TABLE events(study_id text, snapshot_id text, cutoff timestamptz, usubjid text);
            CREATE VIEW argov43.adsl AS SELECT * FROM subjects;
            CREATE VIEW argov43.adae AS SELECT * FROM events;
            GRANT USAGE ON SCHEMA argov43 TO analyst;
            GRANT SELECT ON argov43.adsl, argov43.adae TO analyst;
        """)
        prefix = ("demo", "A", datetime.fromisoformat(config["cutoff"]))

        async def seed():
            async with admin.cursor() as cur:
                await cur.executemany("INSERT INTO subjects VALUES (%s,%s,%s,%s,%s)",
                                      [prefix+r[:2] for r in list(book["ADSL"].values)[1:]])
                await cur.executemany("INSERT INTO events VALUES (%s,%s,%s,%s)",
                                      [prefix+r[:1] for r in list(book["ADAE"].values)[1:]])

        await seed()
        connect = psycopg.AsyncConnection.connect

        async def local(**kw):
            assert kw["sslmode"] == "verify-full" and kw["sslrootcert"] == config["ca"]
            assert kw["host"] == "test.invalid" and kw["user"] == "analyst"
            return await connect(host=directory, user=kw["user"], dbname=kw["dbname"], options=kw["options"])

        with patch.object(psycopg.AsyncConnection, "connect", local):
            rows = await postgres.read(config, "synthetic")
            a, b = {}, {}
            text = analytics.arm_report([r[:4] for r in rows], a)
            assert text == analytics.calculate(workbook, postgres.QUESTION, b) and a == b
            assert "11 of 20" in text and "13 matching rows" in text
            print(text, file=sys.stderr)
            for change in [
                "UPDATE subjects SET usubjid='TEST-01' WHERE usubjid='TEST-02'",
                "UPDATE subjects SET arm=NULL WHERE usubjid='TEST-01'",
                "UPDATE events SET usubjid='unknown' WHERE usubjid='TEST-00'",
                "UPDATE events SET usubjid=NULL WHERE usubjid='TEST-00'",
                "UPDATE events SET study_id='elsewhere'",
                "UPDATE events SET cutoff=cutoff - interval '1 hour'",
                "DELETE FROM events WHERE usubjid='TEST-10'",
                "GRANT SELECT ON subjects TO analyst",
                "GRANT UPDATE ON argov43.adae TO analyst",
                "ALTER ROLE analyst BYPASSRLS",
                "ALTER VIEW argov43.adsl RENAME COLUMN arm TO changed",
            ]:
                await admin.execute(change)
                try:
                    await postgres.read(config, "synthetic")
                except HTTPException as exc:
                    assert exc.status_code in (403, 409), exc.detail
                else:
                    raise AssertionError(change)
                if change.startswith("GRANT SELECT"):
                    await admin.execute("REVOKE SELECT ON subjects FROM analyst")
                elif change.startswith("GRANT"):
                    await admin.execute("REVOKE UPDATE ON argov43.adae FROM analyst")
                elif change.startswith("ALTER ROLE"):
                    await admin.execute("ALTER ROLE analyst NOBYPASSRLS")
                elif change.startswith("ALTER VIEW"):
                    await admin.execute("ALTER VIEW argov43.adsl RENAME COLUMN changed TO arm")
                else:
                    await admin.execute("TRUNCATE subjects, events")
                    await seed()
                assert rows == await postgres.read(config, "synthetic")
            print("PostgreSQL parity and rejection cases passed", file=sys.stderr)
            if "--browser" in sys.argv:
                await browser(config)


async def browser(profile):
    """Stream the local API to Chromium without exposing a port or identity override."""
    import uuid
    from cryptography.fernet import Fernet
    import httpx
    os.environ.update(STUDIO_FRAME_ANCESTORS="'self'", MFA_ENCRYPTION_KEY=Fernet.generate_key().decode(),
                      MFA_SESSION_SECRET=Fernet.generate_key().decode(), STAGING_AI_BUDGET_USD="5")
    import server
    from core import assets, connections, db, meter, postgres
    from core.identity import Identity
    from routes import studio

    from fastapi import Request

    async def actor(request: Request):
        role = request.headers["x-pilot"]
        return Identity(role, "test", role+"@example.invalid", True, "user")

    server.app.dependency_overrides[studio.current_identity] = actor
    org, agent = str(uuid.uuid4()), str(uuid.uuid4())
    scope = "org-"+org
    store = db.db
    profile.update(scope=scope, id="lib_demo", label="Safety", provider="postgres", version=1)
    os.environ.update(ARGOV_CONNECTIONS=json.dumps([profile]), ARGOV_KEY_LIB_DEMO="fixture")
    await store.organizations.insert_one(dict(org_id=org, name="Test", month=meter.month()))
    for role in ("Owner", "Editor"):
        await store.memberships.insert_one(dict(org_id=org, user_id=role, role=role))
    await store.model_registry.insert_one(dict(model_id=assets.DEFAULT_MODEL, status="approved"))
    await store.workspaces.insert_one(dict(workspace_id=scope, version=1, saved=True))
    await store.assets.insert_one(dict(workspace_id=scope, asset_id=agent, asset_type="agent",
        name="Analyst", risk_class="limited", autonomy_level=1, lifecycle_status="published", version=1,
        operational_status="active", approved_model_ids=[assets.DEFAULT_MODEL]))
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=server.app), base_url="https://testserver",
                                 headers={"origin":"https://testserver"}) as client:
        async def post(route, body=None, role="Owner"):
            return await client.request("GET" if body is None else "POST", "/api/"+route+"?org="+org,
                                        headers={"x-pilot":role}, json=body)

        grant = dict(id="lib_demo", action="grant", rev="", agentId=agent)
        (await post("connections", grant)).raise_for_status()
        source, = await postgres.catalog(scope)
        pin = dict(id=source["id"], version=1)
        snap = dict(nameInput="Analyst", goal="Report", steps=["Count"], datasetRefs=[pin])
        flow = dict(name="Count by arm", nodes=[dict(type="incidence", value="", dataset=pin)], input="", runs=[])
        if "--review" in sys.argv:
            flow["nodes"].insert(0, dict(type="review", value=""))
        config = dict(**snap, agentId=agent, published=snap, flows=[flow])
        await store.agents.insert_one(dict(workspace_id=scope, version=1, config=config))
        await store.assets.update_one({}, {"$set":dict(published_hash=assets.fingerprint(snap), published_version=1)})
        rev = (await connections.listing(scope))["lib_demo"]["rev"]
        print(json.dumps(dict(html=studio.HTML, config=config, revoke=dict(grant, action="revoke", rev=rev))), flush=True)
        for line in sys.stdin:
            response = await post(**json.loads(line))
            print(json.dumps(dict(status=response.status_code, body=response.json())), flush=True)


def main():
    binary = Path(os.environ["PG_BIN"]).resolve()
    with tempfile.TemporaryDirectory(prefix="argov43-") as tmp:
        data = tmp+"/data"
        subprocess.run([binary/"initdb", "-U", "fixture", "-A", "trust", "--no-locale", "-E", "UTF8",
                        "-D", data], check=True, stdout=subprocess.DEVNULL)
        control = [binary/"pg_ctl", "-D", data, "-w"]
        with (Path(data)/"postgresql.conf").open("a") as settings:
            settings.write(f"\nlisten_addresses=''\nunix_socket_directories='{tmp}'\nshared_buffers='8MB'\n")
        if subprocess.run(control+["-l", tmp+"/log", "start"], stdout=subprocess.DEVNULL).returncode:
            raise RuntimeError(Path(tmp+"/log").read_text()[-800:])
        try:
            asyncio.run(exercise(tmp))
        finally:
            subprocess.run(control+["-m", "immediate", "stop"], check=True, stdout=subprocess.DEVNULL)


if __name__ == "__main__":
    main()
