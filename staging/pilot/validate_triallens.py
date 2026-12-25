"""TrialLens integrated synthetic validation. Only the launcher selects a database."""
import base64
import json
import os
import socket
import subprocess
import sys
import tempfile
from io import BytesIO
from pathlib import Path
from urllib.parse import urlsplit

from pymongo import MongoClient

BACKEND = Path(__file__).resolve().parents[2] / "backend"


def launch():
    if not __debug__:
        raise RuntimeError("Assertions must be enabled")
    with tempfile.TemporaryDirectory(prefix="pilot58-",dir=os.environ.get("PILOT_TMP")) as tmp:
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            port = sock.getsockname()[1]
        uri = f"mongodb://127.0.0.1:{port}"
        proc = subprocess.Popen([os.getenv("MONGOD_BIN","mongod"), "--dbpath", tmp, "--bind_ip",
                                 "127.0.0.1", "--port", str(port), "--nounixsocket", "--logpath", tmp+"/log"])
        try:
            with MongoClient(uri, serverSelectionTimeoutMS=10000) as db:
                if db.admin.command("serverStatus")["pid"] != proc.pid:
                    raise RuntimeError("Unexpected database")
            os.environ.update(MONGO_URL=uri, PYTHON_DOTENV_DISABLED="1")
            os.chdir(BACKEND)
            sys.path[:0] = [str(BACKEND), str(BACKEND/"tests")]
            import pytest
            import test_stage22a as base
            with pytest.MonkeyPatch.context() as patch:
                # Reject non-loopback network connections from the application.
                original = socket.socket.connect
                def local(sock, address):
                    if not isinstance(address,tuple) or address[0] not in ("127.0.0.1","::1"):
                        raise RuntimeError("External connection disabled")
                    return original(sock,address)
                patch.setattr(socket.socket,"connect",local)
                session = base.client.__wrapped__()
                try:
                    validate(next(session),base,patch)
                finally:
                    session.close()
        finally:
            if proc.poll() is None: proc.terminate()
            proc.wait(20)


def validate(client, base, patch):
    from openpyxl import Workbook
    import logging
    logging.getLogger("httpx").setLevel(logging.WARNING)
    from playwright.sync_api import sync_playwright
    from core.planning import TEXT_PROMPT, DATA_PROMPT
    import routes.studio as studio
    call, db = base.call_as(client), base.DB()
    oid,q = base._setup_org(call,"Isolated 59",editor="B")
    scope = "org-"+oid
    for actor,role in [("C","Owner"),("V","Viewer"),("FIRST","Editor")]:
        base._join(call,q,actor,role)
    _,other = base._setup_org(call,"Outside 59")
    def api(path, actor="A", body=None, status=200, query=q):
        code,result=call("GET" if body is None else "POST","/api/"+path+query,actor,body)
        assert code==status,(path,actor,code,result)
        return result

    book=Workbook()
    book.active.title="ADSL"
    book.active.append(["USUBJID","ARM"])
    book.active.append(["SYNTHETIC-ROW","Pilot"])
    events=book.create_sheet("ADAE")
    events.append(["USUBJID","AEDECOD"])
    events.append(["SYNTHETIC-ROW","Synthetic"])
    for i in range(1,20):
        book.active.append([f"SYNTHETIC-ROW-{i}", "Pilot" if i<10 else "Reference"])
        if i<6 or 10<=i<15:
            events.append([f"SYNTHETIC-ROW-{i}","Synthetic"])
    stream=BytesIO()
    book.save(stream)
    asset=api("datasets","B",dict(action="create",name="trial.xlsx",sheets=["ADSL","ADAE"],
              file=base64.b64encode(stream.getvalue()).decode()))["id"]
    pin=dict(id=asset,version=1)
    api("datasets","B",dict(action="submit",revision=1,**pin))
    api("datasets","A",dict(action="approve",revision=2,**pin))
    roles=["Manager","Research","Analysis","Reviewer"]
    agents=[dict(nameInput=x,goal="Review clinical safety",notes="PRIVATE-NOTES",steps=["Check"]) for x in roles]
    agents[0]["datasetRefs"]=[pin]
    code,saved=base._save(call,q,agents)
    assert code==200,saved
    slots=[dict(agentId=i,role=r,task="Check cases") for i,r in zip(saved["ids"],roles)]
    aid=saved["ids"][0]
    def save(ws):
        code,result=call("PUT","/api/workspace"+q,"A",ws)
        assert code==200,result
        return result["version"]
    ws=api("workspace")
    ws["data"]["teams"]=[dict(id="demo",name="Support",objective="Assess",manager=slots[0],
                             members=slots[1:3],reviewer=slots[3],parallel=False,runs=[])]
    version=save(ws)
    args=dict(agentId=aid,version=version,operation="open")
    api("triallens","V",args,403)
    api("triallens","B",dict(args,version="stale"),409)
    api("triallens","B",dict(args,input="PRIVATE"),400)
    api("triallens","B",dict(args,operation="export"),403)
    api("triallens","B",args,403,other)
    with sync_playwright() as pw:
        browser=pw.chromium.launch(executable_path=os.getenv("CHROMIUM_PATH","/usr/bin/chromium"))
        for actor,width in [('A',1440),('B',390)]:
            page=browser.new_page(viewport=dict(width=width,height=900))
            page.set_default_timeout(4000)
            errors=[];calls=[]
            page.on("pageerror",lambda e:errors.append(str(e)))
            page.on("console",lambda m:print(m.text[:180],flush=True) if m.type=='error' else None)
            def bridge(route):
                req=route.request
                url=urlsplit(req.url)
                if url.netloc!="testserver" or not url.path.startswith("/api/"):
                    errors.append(url.path[:50])
                    return route.abort()
                if url.path=="/api/triallens":
                    payload=json.loads(req.post_data)
                    assert set(payload)==set(args) and payload["agentId"]==aid
                    calls.append(payload['operation'])
                elif req.method!='GET':
                    errors.append(url.path)
                    return route.abort()
                headers={"x-test-user":base.USERS[actor][0],"origin":base.BASE,
                         "content-type":req.headers.get("content-type","application/json")}
                response=client.request(req.method,req.url,content=req.post_data_buffer,headers=headers)
                route.fulfill(status=response.status_code,body=response.content,headers={k:v for k,v in response.headers.items() if k in ('content-type','content-security-policy')})
            page.route("**/*",bridge)
            page.goto(base.BASE+"/api/studio"+q+"#p1")
            page.get_by_role('button',name='TrialLens',exact=True).first.click()
            frame=page.frame_locator('iframe[title="TrialLens private investigator"]')
            try:
                frame.locator('#challenge').click()
                frame.get_by_text('Review required · counts held').wait_for()
                frame.locator('#newfile').click()
                frame.locator('#demo').click()
                frame.locator('#full').click()
                frame.locator('#release').wait_for()
                report=frame.locator('.casefile').inner_text()
                assert '21 of 36' in report and 'Local tools completed' in report
                frame.locator('#trustLink').click()
                frame.locator('#runChecks').click()
                frame.get_by_text('Passed',exact=True).nth(1).wait_for()
                frame.locator('#trustLink').click()
                assert 'Safety objective triggered' in report
                frame.locator('#newfile').click()
                # A newly generated workbook exercises both conditional follow-ups.
                fresh=Workbook()
                fresh.active.title="ADSL"
                fresh.active.append(["USUBJID","SAFFL","TRT01A"])
                for i in range(9):
                    fresh.active.append([f"LOCAL-PRIVATE-{i}","Y","Study"])
                fresh.create_sheet('ADAE').append(["USUBJID","TRTEMFL","ASTDY"])
                fresh['ADAE'].append(['LOCAL-PRIVATE-0','Y',0])
                fresh.create_sheet('ADTR').append(["USUBJID","CHG","BASE","AVAL"])
                fresh['ADTR'].append(['LOCAL-PRIVATE-0',-3,2,5])
                out=BytesIO()
                fresh.save(out)
                frame.locator('#file').set_input_files(dict(name="private.xlsx",mimeType="application/octet-stream",buffer=out.getvalue()))
                frame.locator('#full').click()
                frame.locator('#release').wait_for()
                text=frame.locator('.casefile').inner_text()
                assert '1 of 9' in text and 'reverse subtraction' in text and 'zero start day' in text
                assert 'LOCAL-PRIVATE-' not in text
                frame.locator('#release').click()
                frame.locator('#acceptCopy').click()
                if actor=='A':
                    with page.expect_download() as download:
                        frame.locator('#reviewExport a').click()
                    assert '1 of 9' in download.value.path().read_text()
                else:
                    frame.get_by_text('Studio declined this operation.',exact=False).wait_for()
                assert not errors,errors
                assert calls==['open','inspect','investigate','inspect','investigate','inspect','investigate','export'],calls
                print('PASS',actor,width,calls,flush=True)
            except Exception:
                print(errors,calls,page.locator('body').inner_text()[-300:])
                raise
            page.close()
        browser.close()
    assert not db.execution_audit.find_one({"input_hash":"LOCAL-PRIVATE-0"})
    for row in db.execution_audit.find({"step":{"$regex":"^triallens_"}}):
        assert "LOCAL-PRIVATE-" not in str(row) and "private.xlsx" not in str(row)
    db.assets.update_one({"workspace_id":scope,"asset_id":aid},{"$set":{"operational_status":"suspended"}})
    api("triallens","B",dict(args,operation="investigate"),403)
    assert not base.SEEN
    print('PASS suspended agent, viewer, invalid input, stale version, zero model calls')
if __name__=="__main__":
    launch()
