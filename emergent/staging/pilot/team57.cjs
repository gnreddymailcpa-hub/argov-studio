// Studio page with intercepted team, workspace and review requests. No model provider.
const assert=require('node:assert/strict')
const {chromium}=require('playwright')
const html=require('child_process').execFileSync('python',['-c','from routes.studio import HTML; print(HTML)'],{
 cwd:require('path').resolve(__dirname,'../../backend'),encoding:'utf8',maxBuffer:5000000
})
async function test(browser,role,width,empty=false){
 const page=await browser.newPage({viewport:{width,height:840}})
 page.setDefaultTimeout(4000)
 const org='11111111-1111-4111-8111-111111111111',errors=[]
 const slot={agentId:'a',role:'Reviewer',task:'Summarize'}
 const team={id:'t',name:'Support',objective:'Assess',context:'',manager:slot,members:[slot],reviewer:slot,runs:[]}
 let runs=0,votes=0
 page.on('pageerror',e=>errors.push(e.message))
 await page.route('**/*',async r=>{
  const req=r.request(),url=new URL(req.url())
  if(url.pathname==='/studio')return r.fulfill({contentType:'text/html',body:html})
  if(url.pathname==='/api/workspace'){
   if(req.method()==='PUT'){
    if(empty)assert.equal(req.postDataJSON().data.teams[0].objective,'Check returns')
    return r.fulfill({json:{version:2,ids:['a']}})
   }
   const agent={agentId:'a',nameInput:'Help',goal:'Assist',steps:['Review'],tone:'Warm',notes:'',sample:''}
   return r.fulfill({json:{account:'Synthetic',version:1,organization:{name:'Example',role},data:{agents:[agent],teams:empty?[]:[team]}}})
  }
  if(url.pathname.startsWith('/api/teams/'))assert.equal(url.searchParams.get('org'),org)
  if(url.pathname==='/api/teams/run'){
   runs++
   if(!req.postDataJSON().humanReview)return r.fulfill({json:{plan:['Check'],contributions:[],text:'Direct fixture'}})
   assert.equal(req.postDataJSON().humanReview,true)
   return r.fulfill({json:{reviewId:'ticket57',status:'pending'}})
  }
  if(url.pathname==='/api/teams/reviews'){
   assert.notEqual(role,'Viewer')
   if(req.method()==='POST'){
    assert.deepEqual(req.postDataJSON(),{id:'ticket57',digest:'abc',decision:'approved'})
    votes++
    return r.fulfill({json:{status:'approved'}})
   }
   const item={id:'ticket57',digest:'abc',team:'Support',status:votes?'approved':'pending',author:'Editor',created:new Date().toISOString()}
   if(role==='Owner')Object.assign(item,{canDecide:!votes,text:'Synthetic result'})
   return r.fulfill({json:{items:[item]}})
  }
  return r.fulfill({json:{ready:true}})
 })
 await page.goto('https://testserver/studio?org='+org+'#p14')
 await page.getByText('Example · '+role,{exact:true}).first().waitFor({state:'attached'})
 const click=name=>page.getByRole('button',{name,exact:true}).click()
 if(empty){
  if(process.env.STUDIO_SHOTS)await page.screenshot({path:process.env.STUDIO_SHOTS+'/teams-'+width+'.png'})
  await page.getByLabel('Shared objective').fill('Check returns')
  const saved=page.waitForResponse(r=>r.request().method()==='PUT')
  await click('Create team')
  await saved
  await click('Preview handoffs')
  await page.getByText('Done · Reviewer',{exact:true}).waitFor()
  assert.equal(runs,0)
 }else if(role==='Viewer'){
  assert.equal(await page.locator('aside a[href="#p22"]').count(),0)
  await page.evaluate(()=>location.hash='p22')
  await page.waitForTimeout(150)
  assert.equal(await page.getByText('Team reviews').count(),0)
 }
 else{
  let prompt=''
  page.once('dialog',d=>{prompt=d.message();return d.dismiss()})
  await click('Run team')
  assert.match(prompt,/3 potentially paid AI calls.*without Owner review/)
  assert.equal(runs,0)
  if(role==='Owner'){
   page.once('dialog',d=>d.accept())
   await click('Run team')
   await page.getByText('Direct fixture',{exact:true}).waitFor()
   assert.equal(runs,1)
  }
  if(role==='Editor'){
   page.once('dialog',d=>d.dismiss())
   await click('Run for Owner review')
   assert.equal(runs,0)
   page.once('dialog',d=>d.accept())
   await click('Run for Owner review')
   await page.getByText(/Submitted for independent/).waitFor()
   assert.equal(runs,1)
  }
  await page.evaluate(()=>location.hash='p22')
  await page.getByRole('heading',{name:'Review inbox'}).waitFor()
  assert.equal(await page.getByText('Open approvals →').getAttribute('href'),'/reviews?org='+org)
  if(process.env.STUDIO_SHOTS)await page.screenshot({path:process.env.STUDIO_SHOTS+'/inbox-'+width+'.png'})
  await page.getByText('Support · pending · ticket57').click()
  if(role==='Owner'){
   await page.getByText('Synthetic result').waitFor()
   page.once('dialog',d=>d.accept())
   await click('Approve')
   await page.getByText('Support · approved · ticket57').waitFor()
   assert.equal(votes,1)
  }else assert.equal(await page.getByText(/Synthetic result|^Approve$|Download result/).count(),0)
  assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth))
 }
 assert.deepEqual(errors,[])
 console.log(role,width,'pass')
 await page.close()
}
;(async()=>{
 const browser=await chromium.launch({executablePath:process.env.CHROMIUM_PATH})
 try{await test(browser,'Editor',390,true);for(const [role,width] of [['Editor',390],['Owner',1440],['Viewer',390]])await test(browser,role,width)}
 finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1})
