// Isolated loopback harness only. No external integrations or AI calls.
const {chromium}=require('playwright'),assert=require('node:assert/strict')
;(async()=>{
 const browser=await chromium.launch({executablePath:'/usr/bin/chromium',args:['--no-sandbox']})
 const p=await browser.newPage({viewport:{width:390,height:844}})
 p.setDefaultTimeout(5000)
 const errors=[]
 p.on('pageerror',e=>errors.push(e.message))
 p.on('response',r=>{if(r.status()>=400&&r.url().includes('/api/'))errors.push(r.status()+' '+r.url())})
 const root='http://127.0.0.1:28923/api/studio'
 const open=async n=>{await p.goto(root+'#p'+n);await p.locator('aside .navToggle').waitFor()}
 try{
  await open(0)
  await p.locator('.navToggle').click()
  assert.deepEqual(await p.locator('aside h3').allTextContents(),['Build','Connect','Operate','Govern','Workspace'])
  await p.locator('aside a[href="#p2"]').click()
  await p.getByRole('button',{name:'Start blank'}).click()
  const draft=p.locator('.designer')
  await draft.getByLabel('Agent name').fill('Reusable assistant')
  await draft.getByLabel('Goal, audience').fill('Summarize project notes')
  await draft.getByLabel('Step 1').fill('Identify actions')
  await draft.getByRole('button',{name:'Create draft'}).click()
  await p.locator('#nameInput').waitFor()
  await p.getByText(/Cloud saved/).waitFor()
  await p.reload()
  await p.waitForFunction(()=>document.querySelector('#nameInput')?.value==='Reusable assistant')
  for(const width of [390,820,1366]){
   await p.setViewportSize({width,height:900})
   for(const n of [0,1,2,3,4,5,6,7,8,9,10,11,12,13,14,15,17,18,19,20,21]){
    await p.goto(root+'#p'+n)
    await p.waitForFunction(n=>document.querySelector('#page h1')?.textContent===pages[n],n)
    await p.waitForTimeout(100)
    const screen=await p.locator('#page').innerText()
    assert(!/not implemented|planned for Stage|not available in this staging build/i.test(screen),n+' '+screen.slice(0,120))
    const overflow=await p.evaluate(()=>document.documentElement.scrollWidth-window.innerWidth)
    if(overflow>2)errors.push(width+' p'+n+' overflow '+overflow)
   }
  }
  assert.deepEqual(errors,[])
  console.log('Navigation, create/save/reload and 63 screen checks passed')
 }finally{await browser.close()}
})()
