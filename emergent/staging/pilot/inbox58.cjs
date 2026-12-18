// Exercise the actual Governance page in Chromium with synthetic auth and API responses.
const assert=require('node:assert/strict')
const {chromium}=require('playwright')
const {build}=require('esbuild')
const path=require('node:path')
;(async()=>{
 const bundle=await build({
  stdin:{contents:`
   import {createRoot} from 'react-dom/client'
   import Governance from './Governance.jsx'
   createRoot(document.getElementById('root')).render(<Governance reviewsOnly/>)
  `,loader:'jsx',resolveDir:path.resolve(__dirname,'../../frontend/src/pages')},
  jsx:'automatic',bundle:true,write:false,nodePaths:[path.dirname(path.dirname(require.resolve('react')))],
  plugins:[{name:'synthetic',setup(b){
   b.onResolve({filter:/^(@\/|react-router-dom)/},a=>({path:a.path,namespace:'fixture'}))
   b.onLoad({filter:/.*/,namespace:'fixture'},()=>({contents:`
    export const Navigate=()=>null
    const token=async()=>'synthetic'
    export const useAuth=()=>({isLoaded:true,isSignedIn:true,getToken:token})
    export async function api(url){
     const roles=['Owner','Editor','Viewer']
     if(url==='/organizations')return {organizations:roles.map(id=>({id,name:id}))}
     if(url.startsWith('/governance/approvals'))return {approvals:[],role:url.split('=')[1]}
     return {owner:false}
    }
   `}))
  }}]
 })
 const browser=await chromium.launch({executablePath:process.env.CHROMIUM_PATH})
 try{
  const page=await browser.newPage({viewport:{width:390,height:840}})
  page.setDefaultTimeout(3500)
  await page.route('**/*',r=>r.fulfill({contentType:'text/html',body:'<div id="root"></div>'}))
  await page.goto('https://testserver/reviews?org=Owner')
  await page.addScriptTag({content:bundle.outputFiles[0].text})
  for(const role of ['Owner','Editor','Viewer','']){
   await page.locator('#gov-scope').selectOption(role)
   await page.getByTestId('governance-approvals').waitFor()
   await page.getByTestId('approvals-loading').waitFor({state:'detached'})
   const link=page.getByText('Review inbox',{exact:true})
   if(['Owner','Editor'].includes(role))assert.equal(await link.getAttribute('href'),'/?org='+role+'#p22')
   else assert.equal(await link.count(),0)
  }
  console.log('Review inbox links respect workspace changes and role')
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1})
