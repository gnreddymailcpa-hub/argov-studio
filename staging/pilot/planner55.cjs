// Actual Studio page with synthetic browser transport. Server approval is tested in test_stage55.py.
const assert=require('node:assert/strict')
const {chromium}=require('playwright')
const html=require('child_process').execFileSync('python',['-c','from routes.studio import HTML; print(HTML)'],{
 cwd:require('path').resolve(__dirname,'../../backend'),encoding:'utf8',maxBuffer:5000000
})
async function test(browser,role,width){
 const page=await browser.newPage({viewport:{width,height:840}})
 page.setDefaultTimeout(4500)
 const errors=[],writes=[],requests=[],org='11111111-1111-4111-8111-111111111111'
 page.on('pageerror',e=>errors.push(e.message))
 await page.route('**/*',async r=>{
  const req=r.request(),url=new URL(req.url())
  if(url.pathname==='/studio')return r.fulfill({contentType:'text/html',body:html})
  if(req.method()==='POST')requests.push(url.pathname)
  if(url.pathname==='/api/workspace'){
   if(req.method()==='PUT'){
    writes.push(req.postDataJSON().data)
    return r.fulfill({json:{version:2,ids:['old']}})
   }
   const agent={agentId:'old',nameInput:'Returns',goal:'Process returns',steps:['Review'],tone:'Warm and concise',notes:'',sample:''}
   return r.fulfill({json:{account:'Synthetic',version:1,organization:{name:'Example',role},data:{agents:[agent]}}})
  }
  if(url.pathname==='/api/workflows/plan-ai'){
   assert.equal(url.searchParams.get('org'),org)
   assert.deepEqual(req.postDataJSON(),{version:1,agentId:'old',request:'Flag urgent tickets',confirmAI:true})
   return r.fulfill({json:{flow:{name:'Case routing',nodes:[{type:'review',value:''}],runs:[],input:''},steps:['Check urgent cases','Require review']}})
  }
  if(url.pathname==='/api/workflows/plan'){
   assert.equal(url.searchParams.get('org'),org)
   assert.deepEqual(req.postDataJSON(),{version:1,agentId:'old',request:'Prepare a review handoff'})
   return r.fulfill({json:{flow:{name:'Review handoff',nodes:[{type:'text',value:'Case: {{input}}'},{type:'review',value:''}],runs:[],input:''},steps:['Format case','Require review']}})
  }
  return r.fulfill({json:{ready:true,policy:{mode:'manual'},runs:[]}})
 })
 await page.goto('https://testserver/studio?org='+org+'#p13')
 await page.getByText('Example · '+role,{exact:true}).first().waitFor({state:'attached'})
 const panel=page.locator('.planner')
 if(role==='Viewer')assert.equal(await panel.count(),0)
 else{
  const click=name=>panel.getByRole('button',{name,exact:true}).click()
  if(!await panel.locator('textarea').isVisible())await panel.locator('summary').click()
  if(process.env.STUDIO_SHOTS)await page.screenshot({path:process.env.STUDIO_SHOTS+'/workflows-'+width+'.png'})
  await click('Priority routing')
  assert.match(await panel.locator('textarea').inputValue(),/urgent/)
  assert.equal(requests.length+writes.length,0)
  await panel.locator('textarea').fill('Flag urgent tickets')
  page.once('dialog',d=>d.dismiss())
  await click('Plan with AI')
  assert.equal(requests.length,0)
  page.once('dialog',d=>d.accept())
  await click('Plan with AI')
  await panel.getByText('Check urgent cases').waitFor()
  assert.equal(writes.length,0)
  await panel.locator('textarea').fill('Changed request')
  assert.equal(await panel.getByText('Save as workflow').count(),0)
  await click('Cancel plan')
  for(const action of ['Cancel plan','Save as workflow']){
   if(!await panel.locator('textarea').isVisible())await panel.locator('summary').click()
   await click('Prepare a review handoff')
   await click('Preview plan')
   await panel.getByText('Require review',{exact:true}).waitFor()
   assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth))
   assert.equal(writes.length,0)
   await click(action)
  }
  await page.waitForTimeout(1400)
  assert.equal(writes.length,1)
  assert.equal(writes[0].agents[0].flows[0].nodes[1].type,'review')
  assert.deepEqual(requests,['/api/workflows/plan-ai','/api/workflows/plan','/api/workflows/plan'])
 }
 assert.deepEqual(errors,[])
 console.log(role,width,'pass')
 await page.close()
}
;(async()=>{
 const browser=await chromium.launch({executablePath:process.env.CHROMIUM_PATH})
 try{for(const [role,width] of [['Editor',390],['Owner',1440],['Viewer',390]])await test(browser,role,width)}
 finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1})
