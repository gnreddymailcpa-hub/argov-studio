"""Stage 59 integrated synthetic validation. Only the launcher selects a database."""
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
    agents=[dict(nameInput=x,goal="Check evidence",notes="PRIVATE-NOTES",steps=["Check"]) for x in roles]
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
    rules=dict(rules=[dict(op="starts",term="billing",label="Billing"),
                      dict(op="contains",term="urgent",label="Priority")],handoff=True)
    prompt="Flag tickets starting with billing as Billing and those containing urgent as Priority, then prepare a review handoff."
    reply=json.dumps(rules)
    answer="Synthetic review completed"
    trace=[]
    parallel=False
    send=base.FakeChat.send_message_with_tools
    async def fixture(self,msg):
        result=await send(self,msg)
        if self.system in (TEXT_PROMPT,DATA_PROMPT):
            assert not self.tools
            assert all(x not in self.ref+msg.text for x in [asset,aid,"PRIVATE-NOTES","SYNTHETIC-ROW"])
            result.content=reply
        else:
            role=next(r for r in roles if "team role is "+r+"." in self.system)
            if role=="Manager" and not trace:
                assert json.loads(msg.text)["objective"].startswith("Case: Standard · other")
            trace.append(role)
            payload=self.ref+msg.text
            if role=="Research":
                assert "Research task" in payload
            if role=="Analysis":
                assert "Analysis task" in payload and ("Evidence one" in payload)==(not parallel)
            if role=="Reviewer":
                assert "Evidence one" in payload and "Evidence two" in payload
            result.content={"Manager":'["Research task","Analysis task"]',"Research":"Evidence one",
                            "Analysis":"Evidence two","Reviewer":answer}[role]
        return result
    patch.setattr(studio,"LlmChat",base.FakeChat)
    patch.setattr(base.FakeChat,"send_message_with_tools",fixture)
    plan="workflows/plan-ai"
    args=dict(agentId=aid,version=version,request=prompt,confirmAI=True)
    api(plan,"V",args,403)
    api(plan,"B",dict(args,dataset=dict(pin,version=2)),409)
    assert not base.SEEN
    for reply in ["malformed",json.dumps(dict(rules,send=True)),json.dumps(rules).replace("Billing","Unknown")]:
        api(plan,"B",args,422)
    reply='{"metric":"incidence"}'
    data_args=dict(args,dataset=pin,request="How many subjects had adverse events by arm?")
    dataset_flow=api(plan,"B",data_args)["flow"]
    assert dataset_flow["nodes"][-1]["dataset"]==pin
    reply='{"metric":"other"}'
    api(plan,"B",data_args,422)
    reply=json.dumps(rules)
    def state(value):
        db.assets.update_one({"workspace_id":scope,"asset_id":aid},{"$set":{"operational_status":value}})
    base.FakeChat.hook=lambda:state("suspended")
    api(plan,"B",args,403)
    base.FakeChat.hook=None
    state("active")
    def pause():
        db.platform_settings.update_one({"key":"routing:"+scope},
            {"$set":{"value":dict(mode="paused",revision=1,retries=1)}},upsert=True)
    base.FakeChat.hook=pause
    api(plan,"B",args,403)
    base.FakeChat.hook=None
    api("workflows/control","A",dict(mode="scheduled",revision=1,retries=1))
    assert api("workspace")["version"]==version
    print("PASS invalid plans, dataset pin, input privacy mid-call suspension and routing pause",flush=True)

    with sync_playwright() as pw:
        browser=pw.chromium.launch(executable_path=os.getenv("CHROMIUM_PATH","/usr/bin/chromium"))
        errors=[]
        def page_for(actor,width):
            page=browser.new_page(viewport=dict(width=width,height=900),service_workers="block")
            page.set_default_timeout(5000)
            page.on("pageerror",lambda error:errors.append(str(error)))
            def bridge(route):
                req=route.request
                url=urlsplit(req.url)
                if url.netloc!="testserver" or not url.path.startswith("/api/"):
                    return route.abort()
                headers={"x-test-user":base.USERS[actor][0],"origin":base.BASE,
                         "content-type":req.headers.get("content-type","application/json")}
                response=client.request(req.method,req.url,content=req.post_data_buffer,headers=headers)
                route.fulfill(status=response.status_code,body=response.content,
                              content_type=response.headers.get("content-type","application/json"))
            page.route("**/*",bridge)
            return page
        def click(page,label):
            page.get_by_role("button",name=label,exact=True).click()
        def confirm(page,label,expected):
            def handle(dialog):
                if expected in dialog.message:
                    dialog.accept()
                else:
                    errors.append("Unexpected prompt")
                    dialog.dismiss()
            page.once("dialog",handle)
            click(page,label)
        def screen(page,name):
            assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
            if os.getenv("PILOT_SHOTS"):
                page.screenshot(path=str(Path(os.environ["PILOT_SHOTS"])/(name+".png")),full_page=True)
        start=base.BASE+"/api/studio"+q
        editor=page_for("B",390)
        owner=page_for("C",1440)
        editor.goto(start+"#p13")
        field=editor.get_by_label("Business request")
        field.fill(prompt)
        previous=len(base.SEEN)
        editor.once("dialog",lambda dialog:dialog.dismiss())
        click(editor,"Plan with AI")
        assert len(base.SEEN)==previous
        for attempt in range(3):
            confirm(editor,"Plan with AI","workspace model")
            editor.get_by_text("Save as workflow",exact=True).wait_for()
            assert api("workspace")["version"]==version and not db.routing_runs.count_documents({})
            if attempt==0:
                field.fill("Changed")
                field.fill(prompt)
            elif attempt==1:
                editor.get_by_label("Plan source").select_option("0")
                editor.get_by_label("Plan source").select_option("")
            else:
                screen(editor,"plan")
                break
            assert not editor.get_by_text("Save as workflow",exact=True).count()
        click(editor,"Save as workflow")
        editor.get_by_text("Cloud saved",exact=False).first.wait_for()
        ws=api("workspace")
        flows=ws["data"]["agents"][0]["flows"]
        assert len(flows)==1 and not db.routing_runs.count_documents({})
        print("PASS Chromium AI proposal, discard on input/source change, explicit save",flush=True)
        for text,label in [("Billing urgent","Billing"),("urgent issue","Priority"),("other","Standard")]:
            flows[0]["input"]=text
            ws["version"]=save(ws)
            body=dict(agentId=aid,version=ws["version"],index=0)
            pending=api("workflows/run","B",dict(body,requestId=label),403)
            assert "output" not in pending
            path="governance/approvals/"+pending["decision"]["approval_id"]
            api(path,"B",dict(decision="approve"),403)
            resume=dict(body,resume={key:pending[key] for key in ("runId","attemptId")})
            if label=="Standard":
                api("workflows/run","B",dict(resume,reviewTeam="demo",confirmAI=True),409)
                assert not trace
            api(path,"C",dict(decision="approve"))
            if label=="Standard":
                break
            out=api("workflows/run","B",resume)
            assert out["runId"]==pending["runId"] and out["output"].startswith("Case: "+label+" · "+text),out
            api("workflows/run","B",resume,409)
            assert db.execution_audit.count_documents({"execution_id":out["runId"],"outcome":"completed"})
            print("PASS",text,label,out["runId"],"independent approval, resume, replay refused",flush=True)
        team="teams/run"
        inbox="teams/reviews"
        handoff=dict(resume,reviewTeam="demo",confirmAI=True)
        api("workflows/run","B",dict(handoff,confirmAI=False),400)
        api("workflows/run","B",dict(handoff,objective="override"),400)
        api("workflows/run","B",dict(handoff,reviewTeam="missing"),400)
        api("workflows/run","FIRST",handoff,409)
        api("workflows/run","V",handoff,403)
        editor.reload()
        editor.locator("summary").filter(has_text="pending approval · approved").first.click()
        editor.get_by_text("Send to a team for review",exact=True).click()
        editor.get_by_label("Review team",exact=True).select_option("demo")
        screen(editor,"handoff")
        editor.once("dialog",lambda dialog:dialog.dismiss())
        click(editor,"Resume with team")
        assert not trace
        with editor.expect_response(lambda r:"/workflows/run" in r.url) as resp:
            confirm(editor,"Resume with team","potentially paid")
        ticket=resp.value.json()
        assert set(ticket)=={"reviewId","status"} and ticket["status"]=="pending",ticket
        assert trace==roles,trace
        key=ticket["reviewId"]
        api("workflows/run","B",handoff,409)
        assert trace==roles
        assert db.team_reviews.find_one({"id":key})["workflowRunId"]==pending["runId"]
        click(editor,"Open review inbox")
        print("PASS generated route to team, confirmed once, linked ticket, duplicate blocked",flush=True)
        pending_label="Support · pending · "+key[:8]
        editor.get_by_text(pending_label,exact=True).click()
        assert answer not in editor.content()
        assert "text" not in api(inbox,"B")["items"][0]
        assert not api(inbox,"FIRST")["items"]
        api(inbox,"V",status=403)
        assert not api(inbox,query=other)["items"]
        row=api(inbox,"C")["items"][0]
        vote=dict(id=key,digest=row["digest"],decision="approved")
        api(inbox,"C",dict(vote,digest="wrong"),409)
        api(inbox,"B",vote,403)
        owner.goto(start+"#p22")
        owner.get_by_text(pending_label,exact=True).click()
        owner.get_by_text(answer,exact=True).wait_for()
        screen(owner,"owner")
        confirm(owner,"Approve","Approve this exact")
        approved="Support · approved · "+key[:8]
        owner.get_by_text(approved,exact=True).wait_for()
        api(inbox,"C",vote,409)
        editor.goto(start+"#p22")
        editor.reload()
        editor.get_by_text(approved,exact=True).click()
        editor.get_by_text(answer,exact=True).wait_for()
        screen(editor,"released")
        assert not errors,errors
        browser.close()
    assert len(trace)==4
    assert db.routing_runs.count_documents({"scope":scope})==3
    audit=db.team_reviews.find_one({"id":key})
    assert audit["reviewerId"]==base.USERS["C"][0] and audit["requester"]==base.USERS["B"][0]
    print("PASS sequential team, ticket only, isolation, digest, approval and exact release",key,flush=True)
    ws=api("workspace")
    ws["data"]["teams"][0]["parallel"]=parallel=True
    run=dict(teamId="demo",objective="Assess",version=save(ws),humanReview=True)
    api(team,"V",run,403)
    state("suspended")
    api(team,"B",run,403)
    state("active")
    assert len(trace)==4
    base.FakeChat.hook=lambda:state("suspended") if len(trace)==7 else None
    api(team,"B",run,403)
    base.FakeChat.hook=None
    state("active")
    assert len(trace)==8 and db.team_reviews.count_documents({"scope":scope})==1
    print("PASS suspension during synthesis withheld the submission")
    second=api(team,"A",run)
    assert len(trace)==12 and sorted(trace[8:])==sorted(roles)
    item=api(inbox,"A")["items"][0]
    assert item["id"]==second["reviewId"] and "text" not in item
    deny=dict(id=item["id"],decision="rejected",digest=item["digest"])
    api(inbox,"A",deny,409)
    api(inbox,"C",deny)
    assert "text" not in api(inbox,"A")["items"][0]
    api(inbox,"C",dict(deny,decision="approved"),409)
    print("PASS parallel team, Owner self-approval refused, rejection withheld, repeat refused")
    before=len(base.SEEN)
    ws=api("workspace")
    ws["data"]["agents"][0]["flows"].append(dataset_flow)
    body=dict(agentId=aid,version=save(ws),index=1)
    pending=api("workflows/run","B",dict(body,requestId="local-calculation"),403)
    api("governance/approvals/"+pending["decision"]["approval_id"],"C",dict(decision="approve"))
    resume=dict(body,resume={k:pending[k] for k in ("runId","attemptId")})
    blocked=api("workflows/run","B",dict(resume,reviewTeam="demo",confirmAI=True),400)
    assert "stay local" in blocked["error"]
    local=api("workflows/run","B",resume)
    assert all(fragment in local["output"] for fragment in
               ("11 of 20", "Pilot · 6 of 10", "Reference · 5 of 10"))
    assert len(base.SEEN)==before
    print("PASS dataset handoff refused, original approval still usable for local calculation")
    assert db.usage_events.count_documents({"scope":scope})==len(base.SEEN)
    assert db.usage_events.count_documents({"scope":scope,"state":"Unconfirmed"})==0
    print("PASS simulated calls",len(base.SEEN),"external provider calls 0")

if __name__=="__main__":
    launch()
