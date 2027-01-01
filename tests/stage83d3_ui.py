"""Use REVIEW_FIXTURE_OUT from stage83d3.py and a disposable browser. No server."""
import json
import os
from pathlib import Path
import subprocess
from playwright.sync_api import sync_playwright

src = Path("frontend/src/pages/Championship82.jsx").read_text()
src = src.replace('import { Navigate } from "react-router-dom";', 'const Navigate = () => null;')
src = src.replace('import { useAuth } from "@/components/auth/Identity";',
                  'const getToken=async()=>"fixture",useAuth=()=>({getToken,isLoaded:true,isSignedIn:true});')
src = src.replace('import { API } from "@/App";','const API="/fixture";')
src = src.replace('"./Championship82Setup"', '"./frontend/src/pages/Championship82Setup"')
state = json.loads(Path(os.environ["REVIEW_FIXTURE_OUT"]).read_text())
src += 'const state='+json.dumps(state)+';'
src += """
import {createRoot} from "react-dom/client";
window.commands=[];
window.fetch=async(url,opts)=>{
 if(url.endsWith("/state"))return Response.json(state);
 if(!url.endsWith("/command"))throw Error("unexpected request");
 const cmd=JSON.parse(opts.body);commands.push(cmd);
 if(window.fail)return Response.json({detail:"changed"},{status:409});
 const id=state.policy_package.digest;
 for(const p of state.policies) Object.assign(p,{stage83_package:id,stage82_reviewed_at:"Fixture time",
  stage82_reviewer:"reviewer",version:2,enabled:cmd.data.decision==="approve"});
 state.policy_package={};
 return Response.json({status:"saved",package_id:id,count:15,decision:cmd.data.decision});
};
createRoot(document.getElementById("app")).render(<Championship82/>);
"""
code=subprocess.check_output([os.getenv("ESBUILD","esbuild"),"--bundle","--loader=jsx","--jsx=automatic",
    '--define:process.env.NODE_ENV="production"'],input=src.encode())
with sync_playwright() as pw:
    browser=pw.chromium.launch(executable_path=os.getenv("CHROMIUM","/usr/bin/chromium"))
    for width, decision in [(1440,"approve"),(820,"reject"),(390,"approve")]:
        page=browser.new_page(viewport={"width":width,"height":1000})
        page.set_default_timeout(3500)
        page.route("**/*",lambda r:r.fulfill(content_type="text/html",body="""<meta charset="utf-8">
          <style>body{background:#f6f6fc;font:14px system-ui;margin:0}aside{text-align:center;padding:12px}</style>
          <aside>OFFLINE TEST · SYNTHETIC PROPOSALS AND SIMULATED REVIEWER</aside><div id="app"></div>"""))
        page.goto("https://fixture.invalid")
        page.add_script_tag(content=code.decode())
        el=page.get_by_test_id
        btn=el("package-confirm")
        btn.wait_for()
        assert btn.is_disabled() and not el("c82-owner-setup").count()
        assert page.locator('[data-testid^="c82-review-row-"]').count()==15
        el("package-choice").select_option(decision)
        assert btn.is_disabled()
        el("package-reason").fill("Verified synthetic scope and protected action denial")
        el("package-review").get_by_text("Cancel",exact=True).click()
        assert btn.is_disabled() and not page.evaluate("commands.length")
        el("package-choice").select_option(decision)
        el("package-reason").fill("Verified synthetic scope and protected action denial")
        assert page.evaluate("document.body.scrollWidth<=innerWidth")
        page.evaluate("window.scrollTo(0,0)")
        if os.getenv("SHOT_DIR"):
            bottom=el("package-review").bounding_box()
            page.screenshot(path=str(Path(os.environ["SHOT_DIR"])/f"review-{width}.png"),
                            clip=dict(x=0,y=0,width=width,height=int(bottom["y"]+bottom["height"]+26)),full_page=True)
        if width==390:
            page.evaluate("window.fail=true")
        btn.click()
        if width==390:
            page.get_by_text("Decision unconfirmed",exact=False).wait_for()
            assert not el("package-receipt").count()
        else:
            el("package-receipt").wait_for()
            assert not btn.count()
        commands=page.evaluate("commands")
        assert len(commands)==1 and commands[0]["action"]=="policy_package"
        assert commands[0]["data"]==dict(digest=state["policy_package"]["digest"],confirmed=True,decision=decision)
        print("PASS",width,decision,"single submission, cancellation, decision state")
        page.close()
    browser.close()
