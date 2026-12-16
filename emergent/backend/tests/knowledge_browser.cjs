// Run with the disposable loopback harness described in STAGE23_LIBRARY.md.
const {chromium}=require('playwright')
;(async()=>{
 const browser=await chromium.launch({executablePath:'/usr/bin/chromium',args:['--no-sandbox']})
 try{
  const p=await browser.newPage({viewport:{width:390,height:860}})
  p.setDefaultTimeout(7000)
  p.on('pageerror',e=>console.error(e.message))
  await p.goto('http://127.0.0.1:28923/api/studio#p5')
  await p.getByLabel('New document').setInputFiles({name:'Terms.csv',mimeType:'text/csv',buffer:Buffer.from('Topic,Days\nReturns,30')})
  await p.getByText('Import document',{exact:true}).click()
  await p.getByPlaceholder('Search this version').fill('refund')
  await p.getByRole('button',{name:'Search',exact:true}).click()
  await p.getByText('CSV row 2').waitFor()
  await p.getByText('Link to draft').click()
  await p.getByText(/Cloud saved/).waitFor()
  await p.setViewportSize({width:1366,height:900})
  await p.reload()
  await p.getByText('Remove Terms.csv v1 from draft').waitFor()
  console.log('Document upload, search, draft link and reload passed')
 }finally{await browser.close()}
})()
