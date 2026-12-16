// Run against the synthetic loopback harness with React, React DOM, Playwright and esbuild.
const {chromium}=require('playwright'),assert=require('node:assert/strict')
;(async()=>{
 const bundle=require('esbuild').buildSync({
  stdin:{contents:`
    import {createRoot} from 'react-dom/client';
    import Reviews from './Reviews.jsx';
    async function api(path, token, opts) {
      const r=await fetch('/api'+path,{...opts,headers:{'Content-Type':'application/json'}})
      if(!r.ok)throw Error(await r.text())
      return r.json()
    }
    createRoot(document.getElementById("root")).render(<Reviews scope="" api={api}/>)
  `,resolveDir:require('path').resolve('../frontend/src/pages'),loader:'jsx'},
  jsx:'automatic',bundle:true,write:false,nodePaths:process.env.NODE_PATH.split(':')
 })
 const browser=await chromium.launch({executablePath:'/usr/bin/chromium',args:['--no-sandbox']})
 try{
  const p=await browser.newPage({viewport:{width:390,height:840}})
  p.setDefaultTimeout(5000)
  await p.goto('http://127.0.0.1:28923/api/healthz')
  await p.setContent('<main id="root"></main>')
  await p.addScriptTag({content:bundle.outputFiles[0].text})
  const click=name=>p.getByText(name,{exact:true}).click()
  const reason=()=>p.getByLabel('Reason for this action').fill('Synthetic QA')
  await p.getByLabel('AI provider').selectOption('openai')
  await click('Save restrictions')
  await p.getByText('Model restrictions saved.').waitFor()
  await reason()
  await click('Assess risk and quality')
  for(const field of ['Accuracy','Safety','Relevance'])await p.getByLabel(field).fill('90')
  await click('Save assessment')
  await p.getByText(/Last score 90/).waitFor()
  await reason()
  await click('Open incident and block runs')
  await p.getByText('Blocked · Open incident').waitFor()
  await p.setViewportSize({width:1366,height:900})
  await reason()
  await click('Escalate incident')
  await p.getByText(/Escalated incident/).waitFor()
  await reason()
  await click('Resolve incident')
  await p.getByText('Reviewed · Quality threshold met').waitFor()
  const [download]=await Promise.all([p.waitForEvent('download'),click('Export evidence')])
  assert.deepEqual(JSON.parse(require('fs').readFileSync(await download.path())).latestReviews.map(e=>e.action),
    ['resolve','escalate','open','assess'])
  console.log('Review, incident, escalation, resolution and evidence passed')
 }finally{await browser.close()}
})()
