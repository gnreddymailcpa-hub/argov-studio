"""Offline browser test. Run at repo root with esbuild on PATH and React on NODE_PATH."""
from pathlib import Path
import os
import subprocess

from playwright.sync_api import sync_playwright

src = Path("frontend/src/pages/Championship82.jsx").read_text()
src = src.replace('import { Navigate } from "react-router-dom";', 'const Navigate = () => null;')
src = src.replace('import { useAuth } from "@/components/auth/Identity";',
                  'const getToken=async()=>"fixture",useAuth=()=>({getToken,isLoaded:true,isSignedIn:true});')
src = src.replace('import { API } from "@/App";','const API="/fixture";')
src = src.replace('"./Championship82Setup"', '"./frontend/src/pages/Championship82Setup"')
src += """
import { createRoot } from "react-dom/client";
import { POLICIES } from "./frontend/src/pages/championship82Plan.mjs";
const state = {role:"REVIEWER",joined:true, live:false, agent_record:{published_version:1},
 policies:POLICIES.map(p=>({...p,conditions:{capability:p.capability,role:"Editor"},enabled:true,
   stage82_reviewer:"r",version:2})),evaluation:{enabled:true, criteria:{}}};
window.sent=[];
window.fetch=async(url,opts)=>{
 if(url.endsWith("/state"))return Response.json(state);
 if(!url.endsWith("/command"))throw Error("unexpected request");
 const cmd=JSON.parse(opts.body);sent.push(cmd);
 if(cmd.data.threshold){
   state.role="OWNER";
   state.evaluation.criteria={threshold:cmd.data.threshold,binding:"bound",results:[]};
 }else{
   state.evaluation.criteria.results.push({case:cmd.data.case,passed:true,
     configured_model:"gpt-5.4-mini",provider_model:"gpt-5.4-mini-2026-03-17",
     plan:["quality","safety"],tokens:10,cost_nanousd:1});
   if(cmd.data.case===2) state.evaluation.evidence={cohort:"fixture",evaluator:"fixture",baseline:{score:100},threshold:6};
 }
 return Response.json({status:"saved"});
};
createRoot(document.getElementById("root")).render(<Championship82/>);
"""
bundle = subprocess.run(["esbuild","--bundle","--loader=jsx","--jsx=automatic"],
                        input=src, check=True, capture_output=True, text=True).stdout
with sync_playwright() as pw:
    browser = pw.chromium.launch(executable_path=os.getenv("CHROME_PATH"))
    for width in (390, 820, 1440):
        page = browser.new_page(viewport={"width":width,"height":900})
        page.set_default_timeout(3500)
        errors = []
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.set_content('<div id="root"></div>')
        page.add_script_tag(content=bundle)
        box = page.get_by_test_id("evaluation85")
        page.on("dialog", lambda d: d.accept())
        box.locator("input[type=number]").fill("6")
        for step in range(3):
            assert box.locator("button").is_disabled()
            box.get_by_label("Evaluation reason").fill("Synthetic fixture")
            box.locator("button").click()
            if step == 0:
                box.get_by_text("Run paid case 1 of 2").wait_for()
            elif step == 1:
                box.get_by_text("Run paid case 2 of 2").wait_for()
                assert page.get_by_test_id("c82-release-prepare").is_disabled()
        box.get_by_text("Plan conformance", exact=False).wait_for()
        assert box.inner_text().count("Configured model: gpt-5.4-mini · Reported model: gpt-5.4-mini-2026-03-17") == 2
        assert page.evaluate("sent.map(s=>s.data.case||0)") == [0,1,2]
        page.get_by_test_id("c82-release-prepare").click()
        page.wait_for_function("""() => [...document.querySelectorAll("textarea")].some(e=>e.value.includes('"score": 100'))""")
        assert not errors, errors
        page.close()
    browser.close()
print("PASS simulated reviewer, two Owner confirmations and proposal evidence at 390, 820, 1440")
