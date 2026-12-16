// Run against the synthetic loopback harness with React, React DOM, Playwright and esbuild.
const {chromium}=require('playwright'),assert=require('node:assert/strict')
;(async()=>{
 const bundle=await require('esbuild').build({
  stdin:{contents:`
    import {createRoot} from 'react-dom/client';
    import {Dashboard as Reviews} from './Operations.jsx';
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
  await p.setContent('<main id="root"></main>')
  await p.addScriptTag({content:bundle.outputFiles[0].text})
  const click=name=>p.getByText(name,{exact:true}).click()
  await p.addStyleTag({content:bundle.outputFiles[1].text})
  await p.getByText('No active alerts.').waitFor()
  await p.getByLabel('AI success (%)').fill('96')
  await click('Save targets')
  await p.getByText(/Target ≥ 96%/).waitFor()
  await p.getByLabel('Reporting period').selectOption('30')
  await p.getByText(/Target ≥ 96%/).waitFor()
  assert(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth))
  await p.setViewportSize({width:1366,height:900})
  const [file]=await Promise.all([p.waitForEvent('download'),click('Export audit report')])
  const report=JSON.parse(require('fs').readFileSync(await file.path()))
  assert.equal(report.days,30)
  assert.equal(report.targets.success,96)
  console.log('Operations phone layout, targets, period and desktop download passed')
 }finally{await browser.close()}
})()
