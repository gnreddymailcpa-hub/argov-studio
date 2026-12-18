// Run from a development checkout with Playwright and the backend test dependencies.
const {chromium}=require('playwright'),fs=require('fs'),assert=require('assert')
const path=require('path')
process.chdir(path.resolve(__dirname,'../../backend'))

async function main(){
  const browser=await chromium.launch({executablePath:process.env.CHROMIUM_PATH})
  const child=require('child_process').spawn('python',[path.join(__dirname,'dataset42.py')],{stdio:['pipe','pipe','inherit']})
  const lines=require('readline').createInterface({input:child.stdout})[Symbol.asyncIterator]()
  async function read(){
     const {value,done}=await lines.next()
     if(done)throw Error('The in-memory test API exited early.')
     return JSON.parse(value)
  }
  async function call(route,role,body){child.stdin.write(JSON.stringify({route,role,body})+'\n');return read()}
  try{
    const input=await read()
    const page=await browser.newPage({viewport:{width:390,height:844}})
    page.setDefaultTimeout(10000)
    let approval
    await page.route('https://testserver/api/run',async route=>{
       const {body,status}=await call('run','Editor',route.request().postDataJSON())
       if(status===403)approval=body.decision?.approval_id
       await route.fulfill({status,json:body})
    })
    await page.setContent('<style>button,select,input{padding:6px} body{font:15px system-ui;color:#141937}button{color:#4935a4;background:white;border:1px solid #dad9e1;border-radius:5px}</style><main></main>')
    await page.addScriptTag({content:['studio_ui/studio.js','studio_ui/index.html'].map(f=>fs.readFileSync(f,'utf8').split('\n').filter(l=>/^function (btn|action|el)\(/.test(l)).join('\n')).join('\n')+'\nfunction scopedPath(path){return "https://testserver"+path}\n'+fs.readFileSync('studio_ui/reports.js','utf8')})
    await page.route('https://testserver/api/datasets',async route=>{
       const {body,status}=await call('datasets','Editor',route.request().postDataJSON()||{action:'list'})
       await route.fulfill({status,json:body})
    })
    await page.addScriptTag({content:fs.readFileSync('studio_ui/datasets.js','utf8')})
    await page.evaluate(async run=>{
       window.idx=0
       window.agents=[{nameInput:"Other"},{nameInput:"Synthetic analyst",agentId:run.agentId}]
       window.save=()=>{}
       await datasetPage(document.querySelector('main'))
    },{agentId:input.agentId})
    const button=name=>page.getByRole('button',{name,exact:true})
    await page.getByLabel('Target agent').selectOption('1')
    const file={name:'test.xlsx',mimeType:'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',buffer:Buffer.from(input.file,'base64')}
    async function upload(exclude){
       await page.getByLabel('Choose spreadsheet').setInputFiles(file)
       await button('Preview sheets').click()
       if(exclude)await page.getByLabel(/Exclude/).uncheck()
       await button('Import selected sheets').click()
    }
    await upload(true)
    await page.locator('.card').getByText('Already imported. No copy was created.').waitFor()
    assert.equal(await page.locator('.card').count(),1)
    assert.equal(await page.getByLabel('Target agent').inputValue(),'1')
    await button('Link v1 to draft').click()
    await page.getByLabel('Dataset question').waitFor()
    assert.equal(await button('Link v1 to draft').count(),0)
    assert(await page.getByText(/Already linked to Synthetic analyst/).isVisible())
    await upload(false)
    await page.getByText(/You already have a dataset/).waitFor()
    await button('Cancel').click()
    assert.equal(await page.locator('.card').count(),1)
    await button('Import selected sheets').click()
    await page.getByRole('button',{name:/Save as v2/}).click()
    await page.locator('.card').getByText(/Saved test.xlsx privately/).waitFor()
    assert.equal(await page.locator('.card').count(),1)
    assert.equal(await page.getByText(/^Uploaded /).count(),2)
    assert(await page.getByText(/Already linked to Synthetic analyst/).isVisible())
    assert.equal(await button('Link v2 to draft').count(),0)
    assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth))
    await button('Ask dataset').press('Enter')
    await button('How many subjects had adverse events by arm?').click()
    await button('Calculate').press('Enter')
    await page.getByLabel('Compare with').waitFor()
    console.log('XLSX duplicate, agent choice, auto-open, cancel, v2, v1 pin and calculation PASS')
    await page.getByLabel('Compare with').selectOption({label:'Reference'})
    await page.getByLabel('Filter labels').fill('Pilot')
    assert((await page.locator('section:not(.card)').innerText()).includes('+10 percentage points'))
    for(const label of ['Download filtered CSV','Download report']){
       approval=null
       await page.getByText(label,{exact:true}).click()
       await page.getByText(/Download pending/).waitFor()
       assert(approval)
       const a=await call('governance/approvals/'+approval,'Owner',{decision:'approve'})
       assert.equal(a.status,200)
       const [download]=await Promise.all([page.waitForEvent('download'),page.getByText(label,{exact:true}).click()])
       const data=fs.readFileSync(await download.path(),'utf8')
       assert(data.includes('Pilot')&&data.includes('Reference'))
       if(label.endsWith('CSV'))assert.equal(data.trim().split('\n').length,2)
       else assert(data.includes('Full calculation')&&!data.includes('<script'))
       console.log(label,'PASS')
    }
    await page.getByLabel('Filter labels').fill('ZZZ')
    assert(await page.getByText('Download report',{exact:true}).isDisabled())
    await page.getByLabel('Filter labels').fill('Pilot')
    for(const width of [390,1280]){
       await page.setViewportSize({width,height:844})
       assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth))
    }
    console.log('No matches and widths PASS')

    // A different selection can also be saved separately without moving the old link.
    await page.getByLabel('Choose spreadsheet').setInputFiles(file)
    await button('Preview sheets').click()
    await page.getByRole('checkbox',{name:/ADAE/}).uncheck()
    await button('Import selected sheets').click()
    await button('Create separate dataset').click()
    await page.locator('.card').nth(1).waitFor()
    assert.equal(await page.getByText(/Already linked to Synthetic analyst/).count(),1)
    assert.equal(await page.locator('summary').filter({hasText:/Ask dataset · draft/}).count(),1)
    console.log('Separate dataset and original link PASS')
    await testChat(browser,input,call)
  }finally{child.stdin.end();await browser.close()}
}
main().catch(error=>{console.error(error);process.exitCode=1})

// Use the actual Studio screen, with a synthetic workspace and no external requests.
async function testChat(browser,input,call){
  const page=await browser.newPage({viewport:{width:390,height:844}})
  page.setDefaultTimeout(6000)
  page.on('pageerror',err=>console.error(err.message))
  const config=input.config
  const pin=config.published.datasetRefs[0]
  config.datasetRefs=[{...pin,version:2}]
  let holdReview
  let privacyRole='Editor'
  const erasures=[]
  const runs=[]
  await page.route('**/*',async route=>{
    const req=route.request()
    const path=new URL(req.url()).pathname
    if(path==='/studio')return route.fulfill({contentType:'text/html',body:input.html})
    if(path==='/api/workspace')return route.fulfill({json:{account:'Synthetic',version:1,data:{agents:[config]}}})
    if(path==='/api/datasets'){
      const data=await call('datasets','Editor',{action:'list'})
      return route.fulfill({status:data.status,json:data.body})
    }
    if(path==='/api/security')return route.fulfill({json:{limited:true,policy:{idle:15}}})
    if(path==='/api/shadow-memory'){
      if(req.postDataJSON().operation==='forget_all')erasures.push(privacyRole)
      const data=await call('shadow-memory',privacyRole,req.postDataJSON())
      return route.fulfill({status:data.status,json:data.body})
    }
    if(path==='/api/run'){
      const payload=req.postDataJSON()
      runs.push(payload)
      if(!payload.dataset)return route.fulfill({json:{text:'Mock model response'}})
      const data=await call('run','Editor',payload)
      if(payload.shadow&&holdReview)await holdReview()
      return route.fulfill({status:data.status,json:data.body})
    }
    return route.fulfill({json:{ready:true,policy:{idle:15}}})
  })
  const url='https://testserver/studio#run-0'
  const source=page.getByLabel('Answer from')
  async function send(question){
    await page.locator('#message').fill(question)
    await page.locator('#send').click()
  }
  await page.goto(url)
  await source.locator('option').filter({hasText:/test.xlsx · v1/}).waitFor({state:'attached'})
  assert.equal(await page.locator("#message").inputValue(),"")
  const age='Average AGE in ADSL'
  await send(age)
  await page.locator('#chat .datasetResult').filter({hasText:/mean 30.5/}).waitFor()
  assert.deepStrictEqual(runs[0],{agentId:config.agentId,kind:'Chat',mode:'published',input:age,dataset:pin})
  assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth))
  await send('How many subjects had adverse events by arm?')
  await page.locator('#chat .datasetResult').filter({hasText:/11 of 20/}).waitFor()
  await send('List all records')
  await page.locator('#notice').getByText(/Try How many rows/).waitFor()
  assert.equal(runs.length,3)
  await page.getByText('Shadow review',{exact:true}).click()
  const compare=page.getByRole('button',{name:'Compare in shadow'})
  await page.getByText('Enable for 7 days',{exact:true}).click()
  await page.getByText(/Waiting for the first review/).waitFor()
  await compare.click()
  const draft=page.locator('#runner [role=status]')
  await draft.getByText(/11 of 20 subjects/).first().waitFor()
  assert.equal(await page.locator("#message").inputValue(),'List all records')
  await draft.getByText(/Fixed result and checks .5 of 5/).click()
  await draft.getByText(/Repeated events found/).waitFor()
  await page.getByText(/Reference saved · 1 of 100/).waitFor()
  assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth))
  await page.getByLabel('Review question').selectOption(age)
  assert.equal(await draft.innerText(),'')
  await compare.click()
  await draft.getByText(/Mean AGE was 30.5/).waitFor()
  await page.getByText(/Off · Only this review/).waitFor()
  assert.deepStrictEqual(runs.at(-1),{...runs[0],shadow:true})
  assert.equal(await page.locator('#chat').getByText(/Mean AGE was/).count(),0)
  console.log('Shadow workbook, published pin, changed goal, isolated draft, 390px PASS')
  await source.selectOption('ai')
  assert(await compare.isHidden())
  await send('Hello')
  await page.locator('#chat').getByText('Mock model response').waitFor()
  assert.deepStrictEqual(runs.at(-1).input,[{role:'user',content:'Hello'}])
  await page.setViewportSize({width:1280,height:844})
  await page.reload()
  await send(age)
  await page.locator('#chat .datasetResult').filter({hasText:/mean 30.5/}).waitFor()
  await page.getByText('Report and downloads').click()
  const download=page.getByRole('button',{name:'Download report'})
  await download.click()
  await page.getByText(/Download pending/).waitFor()
  const request=runs.at(-1)
  assert.equal(request.mode,'published')
  assert.equal(request.action,'report.export')
  assert.deepStrictEqual(request.dataset,pin)
  assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth))
  await page.getByText('Shadow review',{exact:true}).click()
  await compare.click()
  await draft.getByText(/11 of 20 subjects/).first().waitFor()
  assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth))
  await page.getByText(/Matches the first review · 2 of 100/).waitFor()
  page.once('dialog',dialog=>dialog.accept())
  await page.getByText('Forget and turn off',{exact:true}).click()
  await page.getByText(/Off · Only this review/).waitFor()
  console.log('Private check opt-in, goal isolation, persistence across reload, comparison and erasure PASS')
  let release,started
  const waiting=new Promise(resolve=>{started=resolve})
  holdReview=()=>new Promise(resolve=>{release=resolve;started()})
  await compare.click()
  await waiting
  await page.getByLabel('Review question').selectOption(age)
  release()
  await page.waitForFunction(()=>document.querySelector('#runner [role=status]').textContent==='')
  await page.getByText(/Off · Only this review/).waitFor()
  assert(await compare.isEnabled())
  console.log('Shadow desktop, in-flight change clears draft PASS')
  const total=runs.length
  config.published.datasetRefs=[pin,{id:'different',version:1}]
  await page.reload()
  await send(age)
  await page.locator('#notice').getByText(/Choose a linked dataset/).waitFor()
  assert.equal(runs.length,total)
  config.published.datasetRefs=[]
  await page.reload()
  await send(age)
  await page.locator('#notice').getByText(/publish the updated draft/).waitFor()
  assert.equal(runs.length,total)
  console.log('Published chat, references, v1 over draft v2, AI isolation, reload, ambiguous and draft-only links PASS')
  for(const role of ['Owner','Editor']){
    privacyRole=role
    await page.goto('https://testserver/studio?role='+role+'#p20')
    const forget=page.getByRole('button',{name:'Forget all my review references'})
    const before=erasures.length
    page.once('dialog',d=>d.dismiss())
    await forget.click()
    assert.equal(erasures.length,before)
    page.once('dialog',d=>d.accept())
    const cleared=page.waitForEvent('dialog',d=>d.type()==='alert').then(async d=>{
      await d.accept()
      return d.message()
    })
    await forget.click()
    assert.equal(await cleared,'Private review references cleared.')
    assert.equal(erasures[before],role)
  }
  console.log('Empty published chat and confirmed Owner/Editor erasure PASS')
}
