"""Offline integration. Launches its own disposable loopback replica set. No remote URIs."""
import asyncio
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import tempfile
from types import SimpleNamespace as NS

from cryptography.fernet import Fernet
from fastapi import HTTPException
from motor.motor_asyncio import AsyncIOMotorClient

os.environ.update(MONGO_URL="mongodb://127.0.0.1:1", DB_NAME="unused",
                  MFA_ENCRYPTION_KEY=Fernet.generate_key().decode(), STUDIO82D_BUDGET_USD="1",
                  STUDIO82_MODEL_LIMIT="4")
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

async def exercise(database):
    from core import library as lib, skill_md as md, db as storage
    lib.db = storage.db = database
    scope = "org-skills"
    def who(name):
        return NS(user_id=name, email=name+"@example.invalid")
    def tenant(role="Owner", key=scope):
        return NS(tenant_id=key, role=role, personal=key.startswith("person-"))

    async def call(action, user="author", role="Owner", key=scope, **kw):
        return await lib.change(tenant(role, key), who(user), dict(action=action, **kw))

    async def blocked(task):
        try:
            await task
        except HTTPException:
            return
        raise AssertionError("Unexpected permission")

    raw = '---\nname: check-entry\ndescription: "Review: synthetic"\n---\n# Review\nRequire evidence.\n'
    v = (await call("preview_md", markdown=raw.replace("\n", "\r\n")))["content"]
    assert md.parse_md(md.export_md(v)) == v
    for bad in ("", "x"*96001, raw.replace("name:", "name: one\nname:"), raw+"Bearer "+"x"*23,
                raw.replace("description:", "tools: all\ndescription:"), raw+"<reference>",
                raw.replace("check-entry", "!!python/object:bad"), raw.replace("check-entry", "&anchor x")):
        await blocked(call("preview_md", markdown=bad))
    assert md.parse_md(md.export_md(dict(v, name="My Audit Skill")))["name"] == "My Audit Skill"
    await blocked(call("create", role="Viewer", kind="skill", content=v))
    aid = (await call("create", role="Editor", kind="skill", content=v))["id"]
    async def row():
        return await database.assets.find_one({"asset_id":aid})
    async def change(action, **kw):
        return await call(action, id=aid, revision=(await row())["revision"], **kw)

    await blocked(change("export_md", key="org-other"))
    await blocked(change("submit"))
    await change("test_skill", expected="absent")
    await blocked(change("submit"))
    await change("test_skill", expected="Review", forbidden="evidence")
    await blocked(change("submit"))
    await change("test_skill", expected="evidence", forbidden="automatic")
    await change("submit")
    await blocked(change("test_skill", expected="evidence"))
    await blocked(change("approve", reason="self"))
    await blocked(change("approve", user="review", role="Editor", reason="role"))
    await blocked(change("approve", user="review", reason=" "))
    await blocked(change("use"))
    agent = {"agentId":"agent", "skills":[dict(v, libraryId=aid, libraryVersion=1)]}
    await blocked(lib.check_pins(scope, [agent]))
    if os.getenv("SKILL_FIXTURE"):
        fixture = [await lib.listing(tenant(), who(u)) for u in ("author", "review")]
        Path(os.environ["SKILL_FIXTURE"]).write_text(json.dumps(fixture))
    ver = (await row())["revision"]
    async def vote():
        return await call("approve", user="review", id=aid, revision=ver, reason="Evidence checked")
    outcomes = await asyncio.gather(vote(), vote(), return_exceptions=True)
    assert sum(isinstance(i, HTTPException) and i.status_code == 409 for i in outcomes) == 1
    assert await database.audit_log.count_documents({"action":"library_approve"}) == 1
    await lib.check_pins(scope, [agent])
    await blocked(lib.check_pins("org-other", [agent]))
    await blocked(lib.check_pins(scope, [dict(agent, skills=[v])]))
    await blocked(lib.check_pins(scope, [dict(agent, skills=[dict(agent["skills"][0], body="changed")])]))
    await blocked(lib.check_pins(scope, [dict(agent, skills=[dict(agent["skills"][0], description="modified")])]))
    await lib.check_pins(scope, [dict(agent, skills=[dict(name="Data quality", body=md.STARTERS["Data quality"])])])
    personal = await call("create", key="person-author", kind="skill", content=v)
    assert (await call("use", key="person-author", id=personal["id"], revision=1))["content"] == v
    await blocked(call("submit", key="person-author", id=personal["id"], revision=1))
    assert (await change("use"))["content"] == v
    await change("edit", content=dict(v, body="new content"))
    await blocked(change("submit"))
    await change("test_skill", expected="new")
    await change("submit")
    await change("reject", user="review", reason="Insufficient detail")
    assert (await row())["released"] == 1
    await blocked(change("use", version=2))
    assert md.parse_md((await change("export_md", version=1))["markdown"]) == v
    await change("rollback", version=1)
    assert (await row())["version"] == 3
    await blocked(change("submit"))
    await change("test_skill", expected="evidence")
    await change("submit")
    await database.assets.update_one({"asset_id":aid},{"$set":{"revisions.2.content.body":"modified"}})
    await blocked(change("approve", user="review", reason="test drift"))
    await change("deprecate")
    await blocked(change("use", version=1))
    assert await database.audit_log.count_documents({"action":"library_reject"}) == 1
    if os.getenv("SKILLS_BROWSER"):
        await browser_test(lib, tenant, who, raw)
    print("PASS Markdown, isolation, role and content checks, test gates, review race, audit, rejection, rollback")


async def browser_test(lib, tenant, who, raw):
    import ast
    from playwright.async_api import async_playwright
    ui = Path("backend/studio_ui")
    scripts = next(ast.literal_eval(n.value) for n in ast.parse(Path("backend/routes/studio.py").read_text()).body
                   if isinstance(n, ast.Assign) and getattr(n.targets[0], "id", "") == "SCRIPTS")
    source = "\n".join((ui / path).read_text() for path in scripts)
    html = (ui / "index.html").read_text().replace("/*brand*/", (ui/"brand.css").read_text())
    html = html.replace("<!--APP-->", source + "\n;cloud.org={role:'Owner'};cloud.enabled=true;render()")
    errors = []
    async with async_playwright() as pw:
        browser = await pw.chromium.launch(executable_path=os.getenv("CHROMIUM"))
        async def open_as(name, width):
            page = await browser.new_page(viewport=dict(width=width,height=900))
            page.set_default_timeout(4500)
            page.on("pageerror", lambda e: errors.append(str(e)))
            async def intercept(route):
                req = route.request
                if req.resource_type == "document":
                    return await route.fulfill(content_type="text/html", body=html)
                if "/api/library" not in req.url:
                    return await route.abort()
                args = (tenant(key="org-browser"), who(name))
                try:
                    data = await lib.change(*args, req.post_data_json) if req.method == "POST" else await lib.listing(*args)
                    await route.fulfill(json=data)
                except HTTPException as e:
                    errors.append(e.detail)
                    await route.fulfill(status=e.status_code,json={"error":e.detail})
            await page.route("**/*", intercept)
            await page.goto("http://studio.invalid/?org=browser#p8")
            assert not errors, errors
            return page, lambda title: page.get_by_role("button",name=title,exact=True).click()

        page, click = await open_as("author", 1440)
        await click("Import SKILL.md")
        await page.get_by_label("Skill file").set_input_files(dict(name="SKILL.md",mimeType="text/markdown",buffer=raw.encode()))
        await click("Save to My Assets")
        await click("Test skill")
        await page.get_by_label("Must contain",exact=True).fill("Require evidence")
        await click("Run test")
        await click("Submit for review")
        await page.get_by_text("Another owner can now review this version.",exact=True).wait_for()
        page, click = await open_as("review",820)
        await click("Review queue")
        await click("Approve for organization")
        await page.get_by_label("Review reason").fill("Checked synthetic examples")
        await click("Confirm release")
        await page.get_by_text("Independent decision recorded.",exact=True).wait_for()
        await click("Organization Library")
        await page.set_viewport_size(dict(width=390,height=844))
        async with page.expect_download() as pending:
            await click("Export SKILL.md")
        file = await pending.value
        assert file.suggested_filename == "SKILL.md"
        assert lib.md.parse_md((await file.path()).read_text()) == lib.md.parse_md(raw)
        assert await page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        assert not errors, errors
        print("PASS Studio browser: author import/test/submit, independent decision, mobile export")
        await browser.close()


async def test():
    with tempfile.TemporaryDirectory() as folder:
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            port=sock.getsockname()[1]
        host=f"127.0.0.1:{port}"
        with subprocess.Popen([os.getenv("MONGOD","mongod"), "--bind_ip","127.0.0.1","--port",str(port),
                               "--dbpath",folder,"--replSet","test83","--nounixsocket",
                               "--wiredTigerCacheSizeGB","0.25","--logpath",folder+"/server.log"]) as proc:
            client=AsyncIOMotorClient("mongodb://"+host, directConnection=True,serverSelectionTimeoutMS=8000)
            try:
                await client.admin.command("replSetInitiate", {"_id":"test83","members":[{"_id":0,"host":host}]})
                for _ in range(100):
                    if (await client.admin.command("hello")).get("isWritablePrimary"):
                        break
                    await asyncio.sleep(.1)
                client.close()
                client = AsyncIOMotorClient("mongodb://"+host+"/?replicaSet=test83", serverSelectionTimeoutMS=8000)
                await exercise(client.fixture)
            finally:
                client.close()
                proc.terminate()


asyncio.run(test())
