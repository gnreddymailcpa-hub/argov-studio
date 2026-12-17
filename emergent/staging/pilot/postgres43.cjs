// Local Studio + API + disposable PostgreSQL. No external requests.
const {chromium}=require('playwright'),assert=require('assert'),path=require('path')
async function main(){
 const browser=await chromium.launch({executablePath:process.env.CHROMIUM_PATH})
 const child=require('child_process').spawn('python',[path.join(__dirname,'postgres43.py'),'--browser'],{stdio:['pipe','pipe','inherit']})
 const lines=require('readline').createInterface({input:child.stdout})[Symbol.asyncIterator]()
 async function read(){
  const {value,done}=await lines.next()
  if(done)throw Error('Pilot API closed')
  return JSON.parse(value)
 }
 let queue=Promise.resolve()
 function call(route,body){
  return queue=queue.then(()=>{child.stdin.write(JSON.stringify({route,body})+'\n');return read()})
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
   if(p==='/api/workflows/control')return route.fulfill({json:{owner:false,policy:{mode:'manual'},runs:[]}})
   if(['/api/run','/api/datasets','/api/workflows/run'].includes(p)){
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
  await page.goto(url+'p13')
  await page.getByLabel('Linked dataset').waitFor()
  await page.getByText('▶ Run now',{exact:true}).click()
  await page.locator('pre').filter({hasText:/11 of 20/}).waitFor()
  assert.equal((await call('connections',revoke)).status,200)
  await page.goto(url+'run-0')
  await page.reload()
  await send()
  await page.locator('#notice').getByText(/access unavailable/).waitFor()
  assert.equal(await page.locator('#chat .datasetResult').count(),0)
  console.log('PostgreSQL published chat, saved workflow and revocation after reload PASS')
 }finally{
  child.stdin.end()
  await browser.close()
 }
}
main().catch(e=>{console.error(e);process.exitCode=1})
