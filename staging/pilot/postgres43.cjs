// Local Studio + API + disposable PostgreSQL. No external requests.
const {chromium}=require('playwright'),assert=require('assert'),path=require('path')
async function main(){
 const review=process.argv.includes('--review')
 const browser=await chromium.launch({executablePath:process.env.CHROMIUM_PATH})
 const child=require('child_process').spawn('python',[path.join(__dirname,'postgres43.py'),'--browser',...(review?['--review']:[])],{stdio:['pipe','pipe','inherit']})
 const lines=require('readline').createInterface({input:child.stdout})[Symbol.asyncIterator]()
 async function read(){
  const {value,done}=await lines.next()
  if(done)throw Error('Pilot API closed')
  return JSON.parse(value)
 }
 let queue=Promise.resolve()
 function call(route,body,role="Owner"){
  return queue=queue.then(()=>{child.stdin.write(JSON.stringify({route,body,role})+'\n');return read()})
 }
 try{
  const {html,config,revoke}=await read()
  const page=await browser.newPage({viewport:{width:390,height:844}})
  page.setDefaultTimeout(8000)
  page.on('pageerror',e=>console.error(e))
  await page.route('**/*',async route=>{
   const r=route.request(),p=new URL(r.url()).pathname
   if(p==='/studio')return route.fulfill({contentType:'text/html',body:html})
   if(p==='/api/workspace')return route.fulfill({json:{account:'Synthetic',version:1,data:{agents:[config]}}})
   if(['/api/workflows/control','/api/workflows/run','/api/workflows/cancel'].includes(p)){
    const {status,body}=await call(p.slice(5),r.postDataJSON(),'Editor')
    return route.fulfill({status,json:body})
   }
   if(['/api/run','/api/datasets','/api/shadow-memory'].includes(p)){
    const {status,body}=await call(p.slice(5),r.postDataJSON()||{action:'list'})
    return route.fulfill({status,json:body})
   }
   return route.fulfill({json:{ready:true,policy:{idle:15}}})
  })
  const url='https://testserver/studio#'
  const question='How many subjects had adverse events by arm?'
  await page.goto(url+'run-0')
  await page.getByLabel('Answer from').locator('option').filter({hasText:/Safety · v1/}).waitFor({state:'attached'})
  async function send(){
   await page.locator('#message').fill(question)
   await page.locator('#send').click()
  }
  await send()
  await page.locator('#chat .datasetResult').filter({hasText:/11 of 20/}).waitFor()
  assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth))
  await page.getByText('Shadow review',{exact:true}).click()
  assert.equal(await page.getByLabel('Review question').locator('option').count(),1)
  await page.getByRole('button',{name:'Compare in shadow'}).click()
  await page.getByText(/No independent row recount/).waitFor()
  assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth))
  console.log('Shadow PostgreSQL aggregates, restricted goals, 390px PASS')
  await page.goto(url+'p13')
  await page.getByLabel('Linked dataset').waitFor()
  await page.getByText('▶ Run now',{exact:true}).click()
  const history=async()=> (await call('workflows/control',null,'Editor')).body.runs
  if(review){
   await page.getByText(/Waiting for an independent owner/).waitFor()
   const [waiting]=await history()
   assert.equal(waiting.status,'pending_approval')
   assert.equal((await call('governance/approvals/'+waiting.approval,{decision:'approve'})).status,200)
   await page.reload()
   await page.locator('summary').filter({hasText:/pending approval · approved/}).click()
   assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth))
   await page.getByText('Resume run',{exact:true}).click()
   await page.locator('pre').filter({hasText:/11 of 20/}).waitFor()
   const [done]=await history()
   assert.equal(done.runId,waiting.runId)
   assert.equal(done.claimNo,2)
   assert.equal(done.status,'completed')
   await page.getByText('▶ Run now',{exact:true}).click()
   await page.locator('summary').filter({hasText:/pending approval · pending/}).click()
   page.once('dialog',d=>d.accept())
   await page.getByText('Cancel run',{exact:true}).click()
   await page.locator('summary').filter({hasText:/cancelled/}).waitFor()
   assert.equal((await history())[0].status,'cancelled')
   console.log('Delayed independent review, reload, same-run recovery, cancellation and mobile layout PASS')
  }else await page.locator('pre').filter({hasText:/11 of 20/}).waitFor()
  assert.equal((await call('connections',revoke)).status,200)
  await page.goto(url+'run-0')
  await page.reload()
  await send()
  await page.locator('#notice').getByText(/access unavailable/).waitFor()
  assert.equal(await page.locator('#chat .datasetResult').count(),0)
  await page.getByText('Shadow review',{exact:true}).click()
  await page.getByRole('button',{name:'Compare in shadow'}).click()
  await page.locator('#runner [role=status]').filter({hasText:/Review stopped.*access unavailable/}).waitFor()
  console.log('Shadow review refuses revoked connection PASS')
  console.log('PostgreSQL published chat, saved workflow and revocation after reload PASS')
 }finally{
  child.stdin.end()
  await browser.close()
 }
}
main().catch(e=>{console.error(e);process.exitCode=1})
