// Disposable loopback test server with the "local" profile described in STAGE24_MODELS.md.
const {chromium}=require('playwright')
;(async()=>{
 const browser=await chromium.launch({executablePath:'/usr/bin/chromium',args:['--no-sandbox']})
 try{
  const p=await browser.newPage({viewport:{width:390,height:860}})
  p.setDefaultTimeout(6000)
  p.on('dialog',d=>d.accept())
  p.on('pageerror',e=>console.error(e.message))
  await p.goto('http://127.0.0.1:28923/api/studio#p17')
  await p.getByText('Manage workspace model').click()
  await p.getByLabel('Model and region').selectOption('local')
  await p.getByText('Apply model policy').click()
  const label=p.getByText('ollama · demo · local · local',{exact:true})
  await label.waitFor()
  await p.setViewportSize({width:1366,height:900})
  await p.reload()
  await label.waitFor()
  console.log('Model selected and persisted across reload')
 }finally{await browser.close()}
})()
