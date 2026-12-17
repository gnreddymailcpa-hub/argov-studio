// Isolated Governance component, with deliberately inconsistent server permissions.
const {chromium}=require('playwright'), assert=require('node:assert/strict')
;(async()=>{
 const bundle=await require('esbuild').build({
  stdin:{contents:`
    import {createRoot} from 'react-dom/client';
    import Governance from './Governance.jsx';
    createRoot(document.getElementById('root')).render(<Governance reviewsOnly/>)
  `,resolveDir:require('path').resolve('../frontend/src/pages'),loader:'jsx'},
  plugins:[{name:'fixtures',setup(b){
    b.onResolve({filter:/^(@\/App|@\/components\/auth\/Identity|react-router-dom)$/},args=>({path:args.path,namespace:'mock'}))
    b.onLoad({filter:/.*/,namespace:'mock'},()=>({contents:`
      export const Navigate=()=>null, useAuth=()=>({isSignedIn:true,isLoaded:true})
      export async function api(path){
        if(path==='/organizations')return {organizations:[{id:'test',name:'Test'}]}
        if(path==='/governance/approvals?org=test')return {role:window.testRole, approvals:[
          {approval_id:'one',status:'pending',can_decide:true},
          {approval_id:'two',status:'pending',can_decide:false}]}
        return {owner:false}
      }`}))
  }}],jsx:'automatic',bundle:true,write:false,nodePaths:process.env.NODE_PATH.split(':')
 })
 const browser=await chromium.launch({executablePath:'/usr/bin/chromium',args:['--no-sandbox']})
 try{
  for(const role of ['Viewer','Editor','Owner']){
   const p=await browser.newPage({viewport:{width:390,height:840}})
   p.setDefaultTimeout(4000)
   await p.route('**/*',route=>route.fulfill({contentType:'text/html',body:'<div id="root"></div>'}))
   await p.goto('http://localhost/reviews?org=test')
   await p.evaluate(r=>window.testRole=r,role)
   await p.addScriptTag({content:bundle.outputFiles[0].text})
   await p.getByTestId('approval-row-one').waitFor()
   assert.equal(await p.locator('h1').innerText(),'Reviews')
   assert.equal(await p.getByText('Full governance inventory').getAttribute('href'),'/governance?org=test')
   for(const action of ['approve','reject']){
    assert.equal(await p.getByTestId(action+'-one').count(),Number(role==='Owner'))
    assert.equal(await p.getByTestId(action+'-two').count(),0)
   }
   await p.close()
   console.log(role,'PASS')
  }
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1})
