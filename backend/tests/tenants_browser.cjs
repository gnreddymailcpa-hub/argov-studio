// Run against the synthetic loopback harness with React, React DOM, Playwright and esbuild.
const {chromium}=require('playwright'),assert=require('node:assert/strict')
;(async()=>{
 const bundle=await require('esbuild').build({
  stdin:{contents:`
    import {createRoot} from 'react-dom/client';
    import {TenantPanel as Reviews} from './Tenants.jsx';
    async function api(path, token, opts) {
      const r=await fetch('/api'+path,{...opts,headers:{'Content-Type':'application/json'}})
      if(!r.ok)throw Error(await r.text())
      return r.json()
    }
    createRoot(document.getElementById("root")).render(<Reviews scope="" api={api}/>)
  `,resolveDir:require('path').resolve('../frontend/src/pages'),loader:'jsx'},
  outfile:'ops.js',plugins:[{name:'synthetic',setup(b){b.onResolve({filter:/auth\/Identity$/},()=>({path:'auth',namespace:'mock'}));b.onLoad({filter:/.*/,namespace:'mock'},()=>({contents:'export function useAuth(){}'}))}}],jsx:'automatic',bundle:true,write:false,nodePaths:process.env.NODE_PATH.split(':')
 })
 const browser=await chromium.launch({executablePath:'/usr/bin/chromium',args:['--no-sandbox']})
 try{
  const p=await browser.newPage({viewport:{width:390,height:840}})
  p.setDefaultTimeout(5000)
  await p.goto('http://127.0.0.1:28923/api/healthz')
  const oid=await p.evaluate(async()=> (await fetch('/api/organizations',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({action:'create',name:'Pilot test'})})).json().then(r=>r.id))
  assert(oid)
  await p.setContent('<main id="root"></main>')
  await p.addScriptTag({content:bundle.outputFiles[0].text})
  const click=name=>p.getByText(name,{exact:true}).click()
  await p.addStyleTag({content:bundle.outputFiles[1].text})
  await click("Check deployment")
  await p.getByText("Expected collections present · Pass").waitFor()
  await p.getByLabel("Organization",{exact:true}).selectOption(oid)
  await p.getByRole("combobox",{name:"Plan",exact:true}).selectOption("Team")
  await p.getByLabel("Monthly request ceiling").fill("800")
  await p.getByLabel("Reason for change").fill("Synthetic upgrade")
  p.on("dialog",d=>d.accept())
  await click("Apply subscription")
  await p.getByText(/Revision 1/).waitFor()
  await p.goto("http://127.0.0.1:28923/api/studio?org="+oid+"#p18")
  await p.getByText("Pilot test · Team · active").waitFor()
  await p.getByText("Monthly AI requests · 0 of 800").waitFor()
  await p.setViewportSize({width:1366,height:900})
  await p.reload()
  await p.getByText("Get started",{exact:true}).waitFor()
  console.log("Tenant provisioning, checks, contract update and Billing reload passed")
 }finally{await browser.close()}
})()
