// Run from the synthetic test environment. All browser requests are intercepted.
const assert=require('node:assert/strict')
const {chromium}=require('playwright')
const html=require('child_process').execFileSync('python',['-c','from routes.studio import HTML; print(HTML)'],{
 cwd:require('path').resolve(__dirname,'../../backend'),encoding:'utf8',maxBuffer:5000000
})
async function test(browser,role,width,saveMode){
 const page=await browser.newPage({viewport:{width,height:840}})
 page.setDefaultTimeout(4000)
 page.on('pageerror',e=>console.error(e.message))
 let denied=false
 const writes=[],calls=[],org='11111111-1111-4111-8111-111111111111'
 let data={agents:[{agentId:'old',permissions:{synthetic:true},datasetRefs:[{id:'fixture'}],nameInput:'Returns helper',goal:'Review returns',flows:[{name:'Refund routing',nodes:[]}],steps:['Review'],tone:'Warm and concise',notes:'',sample:''}]}
 await page.route('**/*',async r=>{
  const req=r.request(),url=new URL(req.url())
  if(url.pathname==='/studio')return r.fulfill({contentType:'text/html',body:html})
  if(['/api/library','/api/datasets'].includes(url.pathname)){
   assert.equal(req.method(),'GET')
   assert.equal(url.searchParams.get('org'),org)
   if(denied)return r.fulfill({status:403,json:{error:'Forbidden'}})
   const skill=url.pathname.endsWith('library')
   const item={kind:skill?'skill':'dataset',released:1,version:2,history:[
    {number:1,name:'Returns workbook',content:{name:'Refund policy'}},
    {number:2,name:'Returns private',content:{name:'Refund private'}}]}
   return r.fulfill({json:{role,personal:false,items:[item,
    {...item,released:null},{...item,deprecated:true,released:2},{...item,kind:'postgres',released:2}]}})
  }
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
  if(process.env.BUILDER_SCREENSHOTS)await page.screenshot({path:process.env.BUILDER_SCREENSHOTS+'/builder-'+width+'.png'})
  assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth))
  await click('Guide me')
  await d.getByText(/GUIDED SETUP/).waitFor()
  await click('Back')
  await click('Analyze a dataset')
  const prompt=d.getByLabel('What should this agent accomplish?')
  assert.match(await prompt.inputValue(),/approved dataset/)
  await prompt.press('Control+Enter')
  await click('Edit answers')
  assert.match(await prompt.inputValue(),/approved dataset/)
  await click('Browse templates')
  assert.equal(await d.locator('.cards section').count(),3)
  await d.getByText('Use template',{exact:true}).first().click()
  assert.equal(await d.getByLabel('Agent name').inputValue(),'Support assistant')
  assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth))
  await click('Cancel')
  await click('Start blank')
  await click('Create draft')
  await d.getByText(/Complete the name/).waitFor()
  await click('Add step')
  await d.getByLabel('Step 2',{exact:true}).fill('Verify')
  await click('Remove last step')
  assert.equal(await d.getByLabel('Step 2',{exact:true}).count(),0)
  if(saveMode==='manual'){
   await d.getByLabel('Agent name').fill('Manual draft')
   await d.getByLabel('Goal, audience').fill('Summarize')
   await d.getByLabel('Step 1').fill('Read')
   await page.evaluate(()=>{cloud.conflict=true})
   await click('Create draft')
   await d.getByText(/resolve any save conflict/).waitFor()
   assert.equal(writes.length,0)
   await page.evaluate(()=>{cloud.conflict=false})
   await click('Create draft')
   await page.waitForTimeout(1400)
   assert.equal(writes.length,1)
   assert.deepEqual(data.agents[1].steps,['Read'])
   assert.equal(calls.length,0)
   console.log('Manual save and conflict pass')
   await page.close()
   return
  }
  await click('Cancel')
  await click('Adapt an agent')
  await click('Returns helper')
  assert.equal(await d.getByLabel('Agent name').inputValue(),'Returns helper copy')
  assert.equal(await d.getByLabel('Step 1').inputValue(),'Review')
  await click('Cancel')
  assert.equal(writes.length+calls.length,0)
  if(saveMode){
   await page.evaluate(mode=>location.hash=mode==='template'?'p3':'p1',saveMode)
   if(saveMode==='template')await d.getByText('Use template',{exact:true}).first().click()
   else await page.getByRole('button',{name:'Adapt as new'}).click()
   await d.getByText('Review your agent').waitFor()
   assert.equal(writes.length,0)
   await d.getByRole('button',{name:'Create draft'}).evaluate(b=>{b.click();b.click()})
   await page.waitForTimeout(1400)
   assert.equal(writes.length,1)
   assert.equal(data.agents.length,2)
   const copy=data.agents[1]
   assert.deepEqual(copy.permissions,{})
   assert.ok(!copy.flows&&!copy.published&&!copy.datasetRefs?.length)
   if(saveMode==='template')assert.match(copy.notes,/30 days/)
   else assert.equal(copy.nameInput,'Returns helper copy')
   assert.equal(calls.length,0)
   console.log(saveMode,'confirmed once')
   await page.close()
   return
  }
  await click('Upload SOP')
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
  await click('Preview draft')
  await d.getByText('Skills and related work').click()
  await d.getByText('Open Returns helper').waitFor()
  await click('Create draft')
  await d.getByText(/already has this name/).waitFor()
  await click('Cancel')
  await page.waitForTimeout(750)
  assert.equal(writes.length+calls.length,0)
  for(const answer of ['Draft returns email and average','Support','<img src=x>','Manager']){
   await input.fill(answer)
   await click(answer==='Draft returns email and average'?'Guide me':answer==='Manager'?'Review draft':'Continue')
  }
  assert.equal(await d.locator('img').count(),0)
  assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth))
  await d.getByText('Skills and related work').click()
  await click('Find library matches')
  await d.getByText('Returns workbook',{exact:true}).waitFor()
  await d.getByText('Refund policy',{exact:true}).waitFor()
  await d.getByText('Number summary',{exact:true}).waitFor()
  await d.getByText('Open Refund routing',{exact:true}).waitFor()
  assert.equal(await d.locator('.discovery').getByText(/private/i).count(),0)
  assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth))
  await d.getByLabel('Include Email drafting').check()
  denied=true
  await click('Refresh matches')
  await d.getByText(/Could not check/).waitFor()
  assert.equal(await d.getByText('Returns workbook',{exact:true}).count(),0)
  assert.equal(await d.getByText('Refund policy',{exact:true}).count(),0)
  assert.ok(await d.getByLabel('Include Email drafting').isChecked())
  await d.getByText('Refine steps with AI').click()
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
  assert.deepEqual(agent.skills.map(s=>s.name),['Email drafting'])
  assert.doesNotMatch(calls[1].input,/Returns workbook|Refund policy|Refund routing/)
  assert.ok(!agent.published&&!agent.datasetRefs?.length)
 }
 console.log(role,width,'pass')
 await page.close()
}
;(async()=>{
 const browser=await chromium.launch({executablePath:process.env.CHROMIUM_PATH})
 try{await test(browser,'Editor',390,'manual');await test(browser,'Owner',390,'template');await test(browser,'Editor',1440,'adapt');for(const [role,width] of [['Editor',390],['Owner',1440],['Viewer',390]])await test(browser,role,width)}
 finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1})
