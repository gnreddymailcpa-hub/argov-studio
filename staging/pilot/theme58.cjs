// Synthetic Editor, delayed theme consent response and full reload.
const assert=require('node:assert/strict')
const {chromium}=require('playwright')
const html=require('child_process').execFileSync('python',['-c','from routes.studio import HTML; print(HTML)'],{
 cwd:require('path').resolve(__dirname,'../../backend'),encoding:'utf8',maxBuffer:5000000
})
;(async()=>{
 const browser=await chromium.launch({executablePath:process.env.CHROMIUM_PATH})
 try{
  for(const remember of [true,false]){
   const page=await browser.newPage({viewport:{width:390,height:840}})
   page.setDefaultTimeout(3500)
   let release
   const gate=new Promise(ok=>{release=ok})
   await page.route('**/*',async r=>{
    const url=new URL(r.request().url())
    if(url.pathname==='/studio')return r.fulfill({contentType:'text/html',body:html})
    if(url.pathname==='/api/workspace')return r.fulfill({json:{version:1,account:'Synthetic',organization:{role:'Editor',name:'Test'},data:{agents:[]}}})
    if(url.pathname==='/api/legal'){
     await gate
     return r.fulfill({json:{remember,storage:'sample'}})
    }
    return r.fulfill({json:{ready:true}})
   })
   await page.goto('https://testserver/studio?org=sample#p2',{waitUntil:'domcontentloaded'})
   await page.locator('.build-start').waitFor()
   if(remember)await page.evaluate(()=>localStorage.setItem('argovTheme.sample',JSON.stringify('light')))
   await page.locator('#theme').click()
   release()
   if(remember)await page.waitForFunction(()=>localStorage.getItem('argovTheme.sample')===JSON.stringify('dark'))
   else{
    await page.getByText(/Theme resets on reload/).waitFor()
    assert.equal(await page.evaluate(()=>localStorage.getItem('argovTheme.sample')),null)
    assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth))
   }
   await page.reload()
   await page.locator('.build-start').waitFor()
   await page.waitForFunction(mode=>document.documentElement.dataset.theme===mode,remember?'dark':'light')
   await page.close()
   console.log('Editor reload, remember =',remember,'passed')
  }
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1})
