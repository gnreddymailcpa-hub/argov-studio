"""Synthetic private connectors. No sockets, external accounts or live credentials."""
import asyncio
import json
import ssl
from unittest.mock import AsyncMock

import certifi
from fastapi import HTTPException
import httpx
from mongomock_motor import AsyncMongoMockClient
import pytest

from test_stage35 import app35
from test_stage43 import profile, ROWS
from test_stage45 import pilot


def configure(monkeypatch, tmp_path, scope="org-one", pg=False):
    p = (dict(profile(scope), ca=certifi.where()) if pg else
         dict(id="lib_stock", label="Inventory", scope=scope, provider="postgrest",
              url="https://private.invalid/stock"))
    rule = dict(id=p["id"], scope=scope, provider=p["provider"], host="private.invalid",
                address="10.20.3.4", region="pilot-one", port=5432 if pg else 443,
                resource="demo" if pg else "/stock", ca=certifi.where())
    if not pg:
        rule["columns"] = ["sku","stock"]
    monkeypatch.setenv("ARGOV_PRIVATE_ROUTES", json.dumps([rule]))
    monkeypatch.setenv("ARGOV_CONNECTIONS", json.dumps([p]))
    monkeypatch.setenv("ARGOV_PRIVATE_SECRET_DIR", str(tmp_path))
    monkeypatch.setenv("ARGOV_PRIVATE_BINDING_KEY", "synthetic-binding-material"*2)
    monkeypatch.setenv("ARGOV_KEY_"+p["id"].upper(), "must-never-fall-back")

    def rotate(n, secret=None, owner=scope):
        path = tmp_path / (p["id"]+".json")
        path.write_text(json.dumps(dict(scope=owner, id=p["id"], generation=n,
                                        secret=secret or "fictional-private-secret-"+str(n))))
        path.chmod(0o600)
        return path

    rotate(1)
    return p, rule, rotate


@pytest.mark.parametrize("change", [
    {"address":"127.0.0.1"}, {"address":"169.254.169.254"}, {"address":"::1"},
    {"address":"192.0.2.1"}, {"address":"db.invalid"}, {"address":123},
    {"scope":"org-else"}, {"port":80}, {"provider":"mcp"}, {"host":"other.invalid"},
    {"resource":"/stock?select=*"}, {"columns":["*"]}, {"columns":["sku","sku"]},
    {"columns":[]}, {"ca":"relative"}, {"host":"private.invalid,other.invalid"},
    {"unknown":True},
])
def test_destination_policy(app35, tmp_path, monkeypatch, change):  # noqa: F811
    from core import connections, connectors
    p, rule, _ = configure(monkeypatch, tmp_path)
    monkeypatch.setenv("ARGOV_PRIVATE_ROUTES", json.dumps([{**rule, **change}]))
    assert not connections.profiles(p["scope"])
    legacy = dict(id="legacy", scope=p["scope"], agentId="saved", kind="POST",
                  label="Other", url="https://elsewhere.invalid/")
    monkeypatch.setenv("ARGOV_CONNECTORS", json.dumps([legacy]))
    assert not connectors.catalog(p["scope"], "saved")
    with pytest.raises(ValueError):
        asyncio.run(connectors.exchange(None, legacy, {}))


def test_missing_or_ambiguous_settings(app35, tmp_path, monkeypatch):  # noqa: F811
    from core import connections, private_routes
    p, rule, rotate = configure(monkeypatch, tmp_path)
    assert connections.profiles(p["scope"])
    assert not connections.profiles("org-else")
    for value in ("", "{}", "[]", "broken", json.dumps([rule, rule])):
        with monkeypatch.context() as m:
            m.setenv("ARGOV_PRIVATE_ROUTES", value)
            assert not connections.profiles(p["scope"])
    for name in private_routes.SETTINGS:
        with monkeypatch.context() as m:
            m.delenv(name)
            assert not connections.profiles(p["scope"])
    rotate(2, owner="org-else")
    assert not connections.profiles(p["scope"])
    rotate(2).chmod(0o644)
    assert not connections.profiles(p["scope"])
    path = rotate(2)
    target = path.rename(tmp_path / "other")
    path.symlink_to(target)
    assert not connections.profiles(p["scope"])
    with pytest.raises(ValueError):
        connections.oauth_config("google", p["scope"])


def rest_transport(monkeypatch, handle):
    real = httpx.AsyncClient

    def factory(**opts):
        assert opts["trust_env"] is False and opts["follow_redirects"] is False
        context = opts["verify"]
        assert context.verify_mode == ssl.CERT_REQUIRED and context.check_hostname
        assert context.minimum_version >= ssl.TLSVersion.TLSv1_2
        return real(transport=httpx.MockTransport(handle), **opts)
    monkeypatch.setattr(httpx, "AsyncClient", factory)


def test_fixed_projection_and_tls(app35, tmp_path, monkeypatch):  # noqa: F811
    from core import private_routes
    p, _, _ = configure(monkeypatch, tmp_path)
    route = private_routes.resolve(p)
    assert route.secret not in repr(route)
    calls = []

    def handle(req):
        calls.append(req.method)
        assert req.method == "GET" and req.url.host == "10.20.3.4" and req.url.path == "/stock"
        assert req.headers["host"] == req.extensions["sni_hostname"] == "private.invalid"
        assert req.headers["authorization"] == "Bearer fictional-private-secret-1"
        assert dict(req.url.params) == {"select":"sku,stock", "limit":"10"}
        return httpx.Response(200, json=[{"sku":"TEST","stock":3}])

    rest_transport(monkeypatch, handle)
    assert json.loads(asyncio.run(private_routes.preview(route)))[0]["stock"] == 3
    assert calls == ["GET"]


@pytest.mark.parametrize("reply", [
    dict(status_code=307, headers={"Location":"https://other.invalid/x"}),
    dict(status_code=200, json=[{"sku":"only"}]),
    dict(status_code=200, json=[{"sku":"a","stock":1,"extra":"deny"}]),
    dict(status_code=200, json=[{"sku":"a","stock":1}]*11),
    dict(status_code=200, json=[{"sku":"a","stock":{"nested":"deny"}}]),
    dict(status_code=200, json=[{"sku":"a","stock":"fictional-private-secret-1"}]),
    dict(status_code=200, content=b"[]"*60000, headers={"content-type":"application/json"}),
    dict(status_code=200, content=b'[{"sku":"a","sku":"b","stock":5}]', headers={"content-type":"application/json"}),
    dict(status_code=200, text="<html>not data</html>"),
])
def test_unapproved_response(app35, tmp_path, monkeypatch, reply):  # noqa: F811
    from core import private_routes
    p, _, _ = configure(monkeypatch, tmp_path)
    sent = []

    def handle(req):
        sent.append(req.url.host)
        return httpx.Response(**reply)
    rest_transport(monkeypatch, handle)
    with pytest.raises(ValueError, match="Private read unavailable"):
        asyncio.run(private_routes.preview(private_routes.resolve(p)))
    assert sent == ["10.20.3.4"]


def test_postgres_pin_and_rotation(app35, tmp_path, monkeypatch):  # noqa: F811
    import psycopg
    from core import assets, connections, postgres
    p, rule, rotate = configure(monkeypatch, tmp_path, pg=True)
    scope = p["scope"]
    store = AsyncMongoMockClient().db48
    monkeypatch.setattr(connections, "db", store)
    monkeypatch.setattr(assets, "db", store)
    driver = AsyncMock(side_effect=ValueError("simulated refusal"))
    monkeypatch.setattr(psycopg.AsyncConnection, "connect", driver)

    async def exercise():
        await store.assets.insert_one(dict(workspace_id=scope, asset_id="agent", asset_type="agent",
            operational_status="active", lifecycle_status="published"))
        _, _, digest = connections.profiles(scope)[p["id"]]
        vault = await connections.state(scope, p["id"], digest)
        with pytest.raises(HTTPException) as denied:
            await postgres.read(p, connections.key_for(vault))
        assert denied.value.status_code == 503 and "simulated" not in denied.value.detail
        opts = driver.await_args.kwargs
        assert opts["hostaddr"] == rule["address"] and opts["host"] == rule["host"]
        assert opts["sslmode"] == "verify-full" and opts["sslrootcert"] == rule["ca"]
        assert opts["password"] == "fictional-private-secret-1"
        fetch = AsyncMock(return_value=ROWS)
        monkeypatch.setattr(postgres, "fetch", fetch)
        await postgres.manage(vault, p, "grant", "agent")
        item, = await postgres.catalog(scope)
        pin = dict(id=item["id"], version=1)
        rows, _ = await postgres.calculate(scope, "agent", pin)
        assert sum(r[2] for r in rows) == 11
        assert not await connections.listing(scope, "agent")
        assert not await postgres.catalog("org-other")
        async def change(*args):
            rotate(2)
            return ROWS
        fetch.side_effect = change
        with pytest.raises(HTTPException):
            await postgres.calculate(scope, "agent", pin)
        assert not await postgres.catalog(scope)
        rotate(1)
        assert not await postgres.catalog(scope)
        assert (await connections.listing(scope))[p["id"]]["private"]["blocked"]
        assert fetch.await_count == 3
    asyncio.run(exercise())


def test_owner_grants_and_manual_preview(pilot, tmp_path, monkeypatch):  # noqa: F811
    from core import connections, private_routes

    async def exercise(store, post, run):
        org = (await store.organizations.find_one({}))["org_id"]
        scope, agent = "org-"+org, run["agentId"]
        p, _, rotate = configure(monkeypatch, tmp_path, scope)
        monkeypatch.setattr(connections, "db", store)
        preview = AsyncMock(return_value='[{"sku":"test","stock":6}]')
        monkeypatch.setattr(private_routes, "preview", preview)

        async def listing():
            row = (await connections.listing(scope))[p["id"]]
            assert all(v not in str(row) for v in ["private.invalid","10.20.3.4","fictional-private",str(tmp_path)])
            return row
        row = await listing()
        assert row["private"] == {"region":"pilot-one","generation":1}
        change = dict(id=p["id"], agentId=agent, action="grant", rev=row["rev"])
        assert (await post(change, "Editor", "connections")).status_code == 403
        assert (await post(change, "Owner", "connections")).status_code == 200
        tool = (await connections.listing(scope, agent))[p["id"]]
        await store.agents.update_one({}, {"$set":{"config.connections":[dict(tool,enabled=True)]}})
        request = dict(id=p["id"], args={}, confirmed=True, reviewed=tool)

        async def invoke(role="Editor", **kwargs):
            return await post({**request, **kwargs}, role, "connectors", org+"&agentId="+agent)
        assert (await invoke("Viewer")).status_code == 403
        assert (await invoke(confirmed=False)).status_code == 403
        assert (await invoke(args={"limit":1})).status_code == 400
        assert (await invoke(url="https://elsewhere.invalid")).status_code == 400
        preview.assert_not_called()
        assert (await invoke()).status_code == 200
        old = await listing()
        async def swap(*_):
            rotate(2)
            return "withhold"
        preview.side_effect = swap
        result = await invoke()
        assert result.status_code == 502 and "withhold" not in result.text
        assert not (await listing())["agents"]
        assert (await invoke()).status_code == 403
        assert (await post(dict(change, rev=old["rev"]), "Owner", "connections")).status_code == 409
        rotate(2, "different-password-same-generation")
        assert (await listing())["private"]["blocked"]
        rotate(3)
        fresh = await listing()
        assert fresh["connected"] and fresh["private"]["generation"] == 3
        assert (await post(dict(change, rev=fresh["rev"]), "Owner", "connections")).status_code == 200
        assert (await invoke()).status_code == 403  # Old saved tool cannot inherit a new grant.
        assert preview.await_count == 2
        for collection in (store.connection_vault, store.audit_log, store.execution_audit):
            data = str(await collection.find({}).to_list(None))
            assert "fictional-private" not in data and "private.invalid" not in data and "10.20.3.4" not in data
    pilot(exercise)


def test_studio_csp_and_legacy_compatibility(app35, tmp_path, monkeypatch):  # noqa: F811
    from core import connections, connectors, private_routes
    from routes import studio
    for key in private_routes.SETTINGS:
        monkeypatch.delenv(key, raising=False)
    monkeypatch.setenv("ARGOV_CONNECTIONS", json.dumps([
        dict(scope="org-one", id="lib_crm", provider="hubspot", label="Contacts")]))
    assert "lib_crm" in connections.profiles("org-one")
    legacy = dict(id="example", scope="org-one", agentId="a", kind="GET",
                  label="Example", url="https://other.invalid/")
    monkeypatch.setenv("ARGOV_CONNECTORS", json.dumps([legacy]))
    assert "example" in connectors.catalog("org-one", "a")
    assert "connect-src 'self' https:;" in asyncio.run(studio.studio(None)).headers["content-security-policy"]
    monkeypatch.setenv("ARGOV_PRIVATE_ROUTES", "[]")
    assert not connections.profiles("org-one") and not connectors.catalog("org-one", "a")
    assert "connect-src 'self';" in asyncio.run(studio.studio(None)).headers["content-security-policy"]


def test_tls_identity_in_memory(tmp_path):
    """Perform real certificate verification between memory BIOs, with no network."""
    from datetime import datetime, timedelta, timezone
    from cryptography import x509
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import ec
    from core import private_routes

    key = ec.generate_private_key(ec.SECP256R1())
    identity = x509.Name([x509.NameAttribute(x509.NameOID.COMMON_NAME, "private.invalid")])
    now = datetime.now(timezone.utc)
    cert = (x509.CertificateBuilder().subject_name(identity).issuer_name(identity)
            .public_key(key.public_key()).serial_number(x509.random_serial_number())
            .not_valid_before(now-timedelta(minutes=1)).not_valid_after(now+timedelta(minutes=5))
            .add_extension(x509.SubjectAlternativeName([x509.DNSName("private.invalid")]), critical=False)
            .sign(key, hashes.SHA256()))
    ca = tmp_path / "test.crt"
    ca.write_bytes(cert.public_bytes(serialization.Encoding.PEM))
    pem = tmp_path / "test.key"
    pem.write_bytes(key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8,
                                      serialization.NoEncryption()))
    server = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    server.load_cert_chain(ca, pem)

    def handshake(trust, hostname):
        a, b = ssl.MemoryBIO(), ssl.MemoryBIO()
        c = private_routes.tls_context(trust).wrap_bio(a, b, server_hostname=hostname)
        s = server.wrap_bio(b, a, server_side=True)
        for _ in range(12):
            for channel in (c, s):
                try:
                    channel.do_handshake()
                except ssl.SSLWantReadError:
                    pass
            if c.version() and s.version():
                return
        raise AssertionError("TLS handshake incomplete")

    handshake(ca, "private.invalid")
    with pytest.raises(ssl.SSLCertVerificationError):
        handshake(ca, "wrong.invalid")
    with pytest.raises(ssl.SSLCertVerificationError):
        handshake(certifi.where(), "private.invalid")


def test_offline_preflight_and_private_only(app35, tmp_path, monkeypatch):  # noqa: F811
    from scripts.check_private_routes import check
    from core import private_routes, connections
    for name in private_routes.SETTINGS:
        monkeypatch.delenv(name, raising=False)
    assert check() == {"status":"disabled"}
    p, rule, _ = configure(monkeypatch, tmp_path)
    assert check() == {"status":"valid","routes":1,"network":"untested","vault":"untested"}
    monkeypatch.setenv("ARGOV_CONNECTIONS", json.dumps([p, p]))
    assert check()["status"] == "blocked"
    monkeypatch.setenv("ARGOV_CONNECTIONS", json.dumps([p]))
    monkeypatch.setenv("ARGOV_PRIVATE_ROUTES", json.dumps([dict(rule, ca="/nonexistent/private-test.crt")]))
    outcome = check()
    assert outcome["status"] == "blocked" and "private-test" not in str(outcome)
    monkeypatch.setenv("ARGOV_CONNECTIONS", json.dumps([dict(p, provider="google")]))
    assert not connections.profiles(p["scope"])


def test_revoke_during_preview(pilot, tmp_path, monkeypatch):  # noqa: F811
    from core import connections, private_routes

    async def exercise(store, post, run):
        oid = (await store.organizations.find_one({}))["org_id"]
        scope, aid = "org-"+oid, run["agentId"]
        p, _, _ = configure(monkeypatch, tmp_path, scope)
        monkeypatch.setattr(connections, "db", store)
        async def change(action):
            row = (await connections.listing(scope))[p["id"]]
            r = await post(dict(action=action, id=p["id"], rev=row["rev"], agentId=aid), "Owner", "connections")
            assert r.status_code == 200
        await change("grant")
        tool = (await connections.listing(scope, aid))[p["id"]]
        await store.agents.update_one({}, {"$set":{"config.connections":[dict(tool,enabled=True)]}})
        body = dict(id=p["id"], args={}, confirmed=True, reviewed=tool)

        async def interrupt(route):
            await store.memberships.update_one({"user_id":"Editor"}, {"$set":{"suspended":True}})
            return "output withheld"
        monkeypatch.setattr(private_routes, "preview", interrupt)
        response = await post(body, "Editor", "connectors", oid+"&agentId="+aid)
        assert response.status_code == 502 and "output withheld" not in response.text

        async def revoke(route):
            await change("revoke")
            return "output withheld"
        monkeypatch.setattr(private_routes, "preview", revoke)
        response = await post(body, "Owner", "connectors", oid+"&agentId="+aid)
        assert response.status_code == 502 and "output withheld" not in response.text
        assert not await connections.listing(scope, aid)
    pilot(exercise)


def test_private_checkout_boundary(tmp_path):
    from scripts.portable import code_root
    # An empty ancestor marker is not a checkout. A real outer repository is.
    marker = tmp_path / ".git"
    marker.mkdir()
    app = tmp_path / "nested" / "app"
    app.mkdir(parents=True)
    script = app / "backend" / "scripts" / "backup.py"
    assert code_root(script) == app
    (marker / "HEAD").write_text("ref: refs/heads/fixture")
    assert code_root(script) == tmp_path
    (app / ".git").write_text("gitdir: /fixture")
    assert code_root(script) == app


def test_network_policy_has_exact_pairs_only(app35, tmp_path, monkeypatch):  # noqa: F811
    from scripts.check_private_routes import check
    rest, rest_rule, _ = configure(monkeypatch, tmp_path)
    pg, pg_rule, _ = configure(monkeypatch, tmp_path, pg=True)
    pg_rule["address"] = "172.20.1.4"
    monkeypatch.setenv("ARGOV_CONNECTIONS", json.dumps([rest, pg]))
    monkeypatch.setenv("ARGOV_PRIVATE_ROUTES", json.dumps([rest_rule, pg_rule]))
    policy = check(render=True)["policy"]
    assert policy["spec"]["policyTypes"] == ["Egress"]
    assert policy["spec"]["podSelector"]["matchLabels"] == {"argov.ai/workload":"private-connectors"}
    assert policy["spec"]["egress"] == [
        {"to":[{"ipBlock":{"cidr":"10.20.3.4/32"}}],"ports":[{"protocol":"TCP","port":443}]},
        {"to":[{"ipBlock":{"cidr":"172.20.1.4/32"}}],"ports":[{"protocol":"TCP","port":5432}]},
    ]
    assert not any(x in str(policy) for x in ("fictional", "lib_stock", "private.invalid", "org-one"))
    monkeypatch.setenv("ARGOV_PRIVATE_ROUTES", json.dumps([rest_rule]))
    assert "policy" not in check(render=True)
