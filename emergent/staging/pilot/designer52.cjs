// Run from the synthetic test environment. All browser requests are intercepted.
const assert=require('node:assert/strict')
const {chromium}=require('playwright')
const html=require('child_process').execFileSync('python',['-c','from routes.studio import HTML; print(HTML)'],{
 cwd:require('path').resolve(__dirname,'../../backend'),encoding:'utf8',maxBuffer:5000000
})
async function test(browser,role,width){
 const page=await browser.newPage({viewport:{width,height:840}})
 page.setDefaultTimeout(4000)
 page.on('pageerror',e=>console.error(e.message))
 const writes=[],calls=[],org='11111111-1111-4111-8111-111111111111'
 let data={agents:[{agentId:'old',nameInput:'Returns helper',goal:'Review returns',steps:['Review'],tone:'Warm and concise',notes:'',sample:''}]}
 await page.route('**/*',async r=>{
  const req=r.request(),url=new URL(req.url())
  if(url.pathname==='/studio')return r.fulfill({contentType:'text/html',body:html})
  if(url.pathname==='/api/workspace'){
   if(req.method()==='PUT'){
    assert.equal(url.searchParams.get('org'),org)
    data=req.postDataJSON().data
    writes.push(data)
    return r.fulfill({json:{version:'v2',ids:['old','new']}})
   }
   return r.fulfill({json:{account:'Synthetic',version:'v1',organization:{name:'Example',role},data}})
  }
  if(url.pathname==='/api/procedure-preview'){
   assert.equal(url.searchParams.get('org'),org)
   const {name,content}=req.postDataJSON()
   assert.equal(name,'Support.txt')
   assert.equal(Buffer.from(content,'base64').toString(),'Review returns')
   return r.fulfill({json:{context:{reviewer:'Sam'},candidates:[
    {text:'Review returns',listed:true,location:'Text · line 1'},
    {text:'<img src=x>',location:'Text · line 2'}]}})
  }
  if(url.pathname==='/api/run'){
   assert.equal(url.searchParams.get('org'),org)
   calls.push(req.postDataJSON())
   return r.fulfill({json:{text:calls.length===1?'invalid':JSON.stringify(['Check','Draft','Review'])}})
  }
  return r.fulfill({json:{ready:true,policy:{idle:15}}})
 })
 await page.goto('https://testserver/studio?org='+org+'#p2')
 await page.getByText('Example · '+role,{exact:true}).first().waitFor({state:'attached'})
 const d=page.locator('.designer'),click=name=>d.getByRole('button',{name,exact:true}).click()
 if(role==='Viewer')assert.equal(await d.count(),0)
 else{
  await d.waitFor()
  assert.ok(await page.locator('.cards section').count())
  await d.locator('summary').click()
  await d.locator('input[type=file]').setInputFiles({name:'Support.txt',mimeType:'text/plain',buffer:Buffer.from('Review returns')})
  await click('Preview procedure')
  await click('Review selected steps')
  await d.getByText(/Select 1–12/).waitFor()
  assert.equal(await d.locator('img').count(),0)
  assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth))
  await d.getByRole('checkbox').first().check()
  await click('Review selected steps')
  await click('Edit answers')
  await click('Review selected steps')
  assert.equal(await d.getByLabel('Step 1').inputValue(),'Review returns')
  assert.equal(writes.length+calls.length,0)
  if(role==='Owner'){
   await click('Create draft')
   await page.waitForTimeout(1400)
   assert.equal(writes.length,1)
   assert.deepEqual(data.agents[1].steps,['Review returns'])
   assert.match(data.agents[1].goal,/Sam/)
   assert.ok(!data.agents[1].published)
   assert.equal(calls.length,0)
   console.log('Owner SOP save pass')
   await page.close()
   return
  }
  await click('Cancel')
  const input=d.locator('textarea').first()
  await input.fill('Returns helper')
  await click('Quick draft')
  await d.getByText('Open Returns helper').waitFor()
  await click('Create draft')
  await d.getByText(/already has this name/).waitFor()
  await click('Cancel')
  await page.waitForTimeout(750)
  assert.equal(writes.length+calls.length,0)
  for(const answer of ['Draft returns email','Support','<img src=x>','Manager']){
   await input.fill(answer)
   await click(answer==='Manager'?'Review draft':'Continue')
  }
  assert.equal(await d.locator('img').count(),0)
  assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth))
  await d.getByLabel('Optional guidance').fill('Check policy')
  await click('Suggest steps with AI')
  await d.getByText(/unchanged/).waitFor()
  await click('Suggest steps with AI')
  await d.getByText(/Suggested steps ready/).waitFor()
  assert.deepEqual(Object.keys(calls[1]).sort(),['input','kind'])
  assert.equal(calls[1].kind,'Builder')
  assert.match(calls[1].input,/Check policy/)
  assert.equal(writes.length,0)
  await click('Create draft')
  await page.waitForTimeout(1400)
  assert.equal(writes.length,1)
  assert.equal(data.agents.length,2)
  const agent=data.agents[1]
  assert.deepEqual(agent.steps,['Check','Draft','Review'])
  assert.deepEqual(agent.permissions,{})
  assert.ok(!agent.published&&!agent.datasetRefs?.length)
 }
 console.log(role,width,'pass')
 await page.close()
}
;(async()=>{
 const browser=await chromium.launch({executablePath:process.env.CHROMIUM_PATH})
 try{for(const [role,width] of [['Editor',390],['Owner',1440],['Viewer',390]])await test(browser,role,width)}
 finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1})
