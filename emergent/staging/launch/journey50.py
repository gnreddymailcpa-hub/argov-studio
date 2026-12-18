"""Fresh-process acceptance using disposable MongoDB, synthetic identities and local Chromium."""
import asyncio
import base64
import io
import json
import logging
import math
import os
from pathlib import Path
import socket
import statistics
import subprocess
import sys
import tempfile
import time
from types import SimpleNamespace
from urllib.parse import urlsplit

import httpx
from cryptography.fernet import Fernet
from fastapi import Request
from openpyxl import Workbook
from playwright.async_api import async_playwright
from pymongo import MongoClient

ROOT = Path(__file__).resolve().parents[2]
ORIGIN = "https://acceptance.invalid"
QUESTION = "How many subjects had adverse events by arm?"


def workbook():
    book = Workbook()
    subjects = book.active
    subjects.title = "ADSL"
    subjects.append(["USUBJID", "ARM", "AGE"])
    events = book.create_sheet("ADAE")
    events.append(["USUBJID", "AEDECOD"])
    for i in range(60):
        subjects.append([f"FICT-{i}", "North" if i < 31 else "South", 20+i])
    affected = [*range(22), *range(31, 52)]
    for n in range(96):
        events.append([f"FICT-{affected[n % 43]}", "Example"])
    buf = io.BytesIO()
    book.save(buf)
    return base64.b64encode(buf.getvalue()).decode()


def build():
    # Use the actual route and application components. The host intercepts every request.
    result = subprocess.check_output(["node", "-e", """
    const esbuild=require('esbuild');
    const out=esbuild.buildSync({entryPoints:['src/index.js'],write:false,outdir:'test-only',
      alias:{'@':process.cwd()+'/src'},bundle:true,loader:{'.js':'jsx'},jsx:'automatic',minify:true,
      nodePaths:(process.env.NODE_PATH||'').split(require('path').delimiter).filter(Boolean),
      define:{'process.env.REACT_APP_ARGOV_IDENTITY':'"gateway"','process.env.REACT_APP_BACKEND_URL':'""'}});
    process.stdout.write(JSON.stringify(Object.fromEntries(out.outputFiles.map(f=>[require('path').basename(f.path),f.text]))));
    """], cwd=ROOT/"frontend")
    return json.loads(result)


async def browser_check(client, org, ask, bundle):
    errors = []
    url = ORIGIN+"/reviews?org="+org
    async with async_playwright() as playwright:
        browser = await playwright.chromium.launch(executable_path=os.getenv("CHROMIUM_PATH"))

        async def session(uid, width):
            page = await browser.new_page(viewport={"width":width, "height":850}, service_workers="block")
            page.set_default_timeout(6000)
            page.on("pageerror", lambda err: errors.append(str(err)[:120]))

            async def bridge(route):
                req = route.request
                path = urlsplit(req.url).path
                if req.url == url:
                    return await route.fulfill(content_type="text/html", body=(
                        '<!doctype html><meta charset="utf-8"><link rel="stylesheet" href="/index.css">'
                        '<div id="root"></div><script src="/index.js"></script>'))
                if req.url == ORIGIN+path and path[1:] in bundle:
                    return await route.fulfill(content_type="text/css" if path.endswith(".css") else "text/javascript",
                                               body=bundle[path[1:]])
                if not req.url.startswith(ORIGIN+"/api/"):
                    errors.append("Unexpected resource")
                    return await route.abort()
                reply = await client.request(req.method, req.url, headers={"x-synthetic":uid,
                    "origin":ORIGIN, "content-type":"application/json"}, content=req.post_data_buffer)
                if reply.status_code != 200:
                    errors.append((path, reply.status_code))
                await route.fulfill(status=reply.status_code, body=reply.content, content_type="application/json")

            await page.route("**/*", bridge)
            await page.goto(url)
            return page

        async def panel(page, status):
            section = page.get_by_role("region", name="Model releases")
            await section.get_by_text(status, exact=True).first.wait_for()
            assert await page.locator(".staging-banner").count() == 1
            assert await page.evaluate("document.documentElement.scrollWidth<=innerWidth")
            await section.get_by_label("Reason for this action").fill("Synthetic acceptance")
            return section

        async def decide(page, form, button, expected):
            async with page.expect_response(lambda r: r.request.method=="POST" and "/api/governance/releases" in r.url) as submitted:
                await form.get_by_role("button", name=button, exact=True).click()
            assert (await submitted.value).status == 200
            await form.get_by_text(expected, exact=True).first.wait_for()
            await form.get_by_role("button", name="Refresh").wait_for()
            await page.wait_for_function("!document.querySelector('.model-releases button').disabled")
            assert await page.evaluate("document.documentElement.scrollWidth<=innerWidth")

        first = await session("proposer", 1280)
        second = await session("reviewer", 390)
        await panel(second, "Standard model policy")

        async def approve():
            await second.reload()
            form = await panel(second, "Review pending")
            await decide(second, form, "Approve and activate", "Release approved")
            await form.get_by_text("Review pending", exact=True).wait_for(state="hidden")

        for index, name in enumerate(("A", "B")):
            await first.reload()
            form = await panel(first, "Release approved" if index else "Standard model policy")
            await form.get_by_text("Propose an evaluated release", exact=True).click()
            await form.get_by_label("Versioned model").select_option(index=index+1)
            await form.get_by_role("checkbox").check()
            await form.get_by_label("Intended use").fill("Validate synthetic aggregates")
            await form.get_by_label("Pause threshold").fill("5")
            await form.get_by_label("Evaluator version").fill("eval-1")
            await form.get_by_label("Cohort ID").fill("cohort-1")
            form_element = form.locator("form").first
            await form_element.locator('[name="score"]').fill("90")
            if index:
                await form.get_by_label("Evaluation type").select_option("predictive")
                await form_element.locator('[name="calibration"]').fill("4")
                for i, label in enumerate(("North", "South")):
                    await form_element.locator('[name="group"]').nth(i).fill(label)
                    await form_element.locator('[name="groupScore"]').nth(i).fill("89")
            await decide(first, form, "Submit for independent review", "Review pending")
            assert not await form.get_by_role("button", name="Approve and activate").count()
            current = await ask("governance/releases")
            await ask("governance/releases", dict(action="approve", revision=current["control"]["revision"],
                      routeRevision=current["routeRevision"], reason="Self attempt"), expected=403)
            await approve()
            assert (await ask("governance/releases"))["control"]["active"]["profile"]["id"] == name
            await ask.model(name)

        form = await panel(second, "Release approved")
        await form.get_by_text("Record a drift review", exact=True).click()
        observation = form.locator("form").last
        await observation.locator('[name="score"]').fill("89")
        await observation.locator('[name="calibration"]').fill("9")
        for i in range(2):
            await observation.locator('[name="groupScore"]').nth(i).fill("89")
        await decide(second, form, "Record observation", "Paused for drift")
        await ask.model(None)
        await ask.local()
        await first.reload()
        form = await panel(first, "Paused for drift")
        await form.get_by_text("Review rollback target", exact=True).click()
        await decide(first, form, "Request rollback", "Review pending")
        await approve()
        await second.reload()
        await panel(second, "Release approved")
        await ask.model("A")
        assert not errors, errors
        await browser.close()


async def exercise(bundle):
    sys.path.insert(0, str(ROOT/"backend"))
    from core.identity import Identity
    from core import models
    from core.db import db
    import server
    from routes import studio
    logging.getLogger("httpx").setLevel(logging.WARNING)
    calls = []

    async def synthetic(request: Request):
        uid = request.headers["x-synthetic"]
        return Identity(uid, "test", uid+"@example.invalid", True, "user")

    async def responder(scope, route, messages, tools):
        assert route["id"] in ("A","B") and not tools and "FICT-" not in str(messages)
        calls.append(route["id"])
        return SimpleNamespace(content="Fixture "+route["id"], tool_calls=[],
                               usage=SimpleNamespace(input_tokens=10, output_tokens=2))

    models.send = responder
    server.app.dependency_overrides[studio.current_identity] = synthetic
    async with server.app.router.lifespan_context(server.app), httpx.AsyncClient(
            transport=httpx.ASGITransport(app=server.app), base_url=ORIGIN) as client:
        org = None

        async def ask(path, body=None, uid="proposer", expected=200, method=None):
            route, _, rest = path.partition("?")
            url = "/api/"+route+("?org="+org if org else "")+("&"+rest if rest else "")
            res = await client.request(method or ("POST" if body is not None else "GET"), url,
                        headers={"x-synthetic":uid,"origin":ORIGIN,"content-type":"application/json"}, json=body)
            assert res.status_code == expected, (route, uid, res.status_code, res.json().get("error"))
            assert "no-store" in res.headers["cache-control"]
            if expected != 200:
                assert not {"file","shadow","chart","text","control"} & res.json().keys()
            return res.json()

        org = (await ask("organizations", dict(action="create",name="Acceptance lab")))["id"]
        scope = "org-"+org
        for uid, role in [("reviewer","Owner"), ("author","Editor"), ("reader","Viewer")]:
            inv = await ask("organizations",dict(action="invite",email=uid+"@example.invalid",role=role))
            await ask("organizations",dict(action="join",code=inv["code"]),uid)
        profiles = [dict(workspace=scope,id=k,provider="fixture",region="test",billing="local",
                    model="offline-"+k,releaseVersion="build-"+k,input=0,output=0,cached=0,
                    url="http://127.0.0.1:1/"+k) for k in ("A","B")]
        os.environ["ARGOV_MODELS"] = json.dumps(profiles)
        for p in profiles:
            await db.model_registry.insert_one(dict(model_id="fixture:"+p["model"], status="approved",
                                                     provider="fixture",name=p["model"]))
        for uid in ["reader","author","outsider"]:
            await ask("governance/releases",uid=uid,expected=403)
        uploaded = await ask("datasets",dict(action="create",file=workbook(),sheets=["ADSL","ADAE"],
                                              name="fictional.xlsx"),"author")
        pin = dict(id=uploaded["id"],version=1)
        await ask("datasets",dict(action="submit",**pin,revision=1),"author")
        await ask("datasets",dict(action="approve",**pin,revision=2),"proposer")
        agent = dict(nameInput="Synthetic analyst",goal="Calculate aggregates",steps=["Verify"],datasetRefs=[pin])
        for publish in (False,True):
            version = (await ask("workspace"))["version"]
            if publish:
                agent["published"] = dict(agent)
            save = await ask("workspace",dict(version=version,data=dict(agents=[agent])),method="PUT")
            agent["agentId"] = save["ids"][0]
            assert not save.get("notices")
        chat = dict(agentId=agent["agentId"],mode="published",kind="Chat")
        local = dict(**chat,input=QUESTION,dataset=pin)
        for role in ("reader","outsider"):
            await ask("run", local, role, 403)
        await ask("run",dict(local,dataset=dict(pin,version=2)),"author",409)
        durations = {"fixed":[],"shadow":[]}
        ids = set()

        async def calculate(shadow=False):
            start = time.perf_counter()
            data = await ask("run",dict(local,shadow=True) if shadow else local,"author")
            durations["shadow" if shadow else "fixed"].append((time.perf_counter()-start)*1000)
            text = data["shadow"]["draft"] if shadow else data["text"]
            for fragment in ("43 of 60", "71.67%", "22 of 31 (70.97%)", "21 of 29 (72.41%)",
                             "96 event records" if shadow else "96 matching rows"):
                assert fragment in text, fragment
            assert "FICT-" not in text and data["executionId"] not in ids
            ids.add(data["executionId"])
            if shadow:
                assert data["shadow"]["status"] == "matched"
            return data

        ask.local = calculate
        for attempt in range(20):
            await calculate(bool(attempt%2))
            await calculate(not attempt%2)
        assert not calls

        async def model(expected):
            before = len(calls)
            response = await ask("run",dict(chat,input="Confirm synthetic status"),"author",200 if expected else 403)
            if expected:
                assert calls[before:] == [expected] and response["text"] == "Fixture "+expected
            else:
                assert len(calls) == before

        ask.model = model
        await browser_check(client, org, ask, bundle)
        evidence = await ask("governance/reviews?evidence=true")
        assert "FICT-" not in json.dumps(evidence)
        control = evidence["releaseControl"]
        assert control["active"]["profile"]["id"] == "A" and control["activation"]["kind"] == "rollback"
        assert control["activation"]["actor"] == "reviewer" and control["activation"]["requester"] == "proposer"
        assert calls == ["A","B","A"]
        assert len([e for e in evidence["latestExecutions"] if e.get("release_evidence") and e["outcome"]=="completed"]) == 3
        await ask("organizations",dict(action="remove",uid="author"))
        await ask("run",local,"author",403)
        assert len(ids) == 41
        print(json.dumps(dict(outcomes=len(ids), modelSequence=calls, governance="paused and rolled back",
            latencyMs={k:dict(n=len(v), median=round(statistics.median(v),2),
                p95=round(sorted(v)[math.ceil(.95*len(v))-1],2)) for k,v in durations.items()})))


def main():
    if not __debug__:
        raise SystemExit("Assertions must be enabled.")
    bundle = build()
    for key in list(os.environ):
        if key.startswith(("ARGOV_", "CLERK_", "STAGING_")):
            del os.environ[key]
    with tempfile.TemporaryDirectory(prefix="argov50-") as folder:
        with socket.socket() as sock:
            sock.bind(("127.0.0.1",0))
            port = sock.getsockname()[1]
        uri = "mongodb://127.0.0.1:"+str(port)
        os.environ.update(MONGO_URL=uri,DB_NAME="stage50",APP_ENV="staging",PYTHON_DOTENV_DISABLED="1",
            STUDIO_FRAME_ANCESTORS="'self'",EMERGENT_LLM_KEY="",BACKUP_DIR=folder,STAGING_AI_BUDGET_USD="1",
            MFA_ENCRYPTION_KEY=Fernet.generate_key().decode(),MFA_SESSION_SECRET=Fernet.generate_key().hex())
        process = subprocess.Popen([os.environ["MONGOD_BIN"],"--dbpath",folder,"--bind_ip","127.0.0.1",
                                    "--port",str(port),"--nounixsocket","--logpath",folder+"/mongo.log"])
        try:
            with MongoClient(uri,serverSelectionTimeoutMS=12000) as client:
                assert client.admin.command("serverStatus")["pid"] == process.pid
            asyncio.run(exercise(bundle))
        finally:
            process.terminate()
            process.wait(30)


if __name__ == "__main__":
    main()
