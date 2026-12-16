// Disposable, synthetic loopback workspace only. Does not contact AI or external tools.
const {chromium}=require('playwright')
;(async()=>{
 const browser=await chromium.launch({executablePath:'/usr/bin/chromium',args:['--no-sandbox']})
 const p=await browser.newPage({viewport:{width:390,height:860}})
 p.setDefaultTimeout(6500)
 const click=name=>p.getByRole('button',{name,exact:true}).click()
 const see=text=>p.getByText(text,{exact:true}).first().waitFor()
 const open=n=>p.goto('http://127.0.0.1:28923/api/studio#p'+n)
 try{
  await open(4)
  await see('Connection library')
  await see('CRM · hubspot')
  await see('Configured · 0 agents')
  await see('Credentials needed · 0 agents')
  p.on('dialog',d=>d.accept())
  await click('Revoke all access')
  await p.reload()
  await see('CRM · hubspot')
  await p.setViewportSize({width:1366,height:900})
  await see('Check health')
  console.log('Connection library phone and desktop PASS')
 }finally{await browser.close()}
})()
