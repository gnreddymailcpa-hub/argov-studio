// Disposable loopback server only, with a synthetic identity dependency for each test-role.
const {chromium}=require('playwright'),assert=require('node:assert/strict')
;(async()=>{
 const browser=await chromium.launch({executablePath:'/usr/bin/chromium',args:['--no-sandbox']})
 const root='http://127.0.0.1:28923/api/'
 const post=async (p,url,data)=>{
  const r=await p.request.post(root+url,{headers:{origin:new URL(root).origin},data})
  assert.equal(r.status(),200,await r.text())
  return r.json()
 }
 try{
  const owner=await browser.newPage()
  const {id}=await post(owner,'organizations',{action:'create',name:'Navigation check'})
  const query='?org='+id
  for(const role of ['Owner','Editor','Viewer']){
   const p=role==='Owner'?owner:await browser.newPage({extraHTTPHeaders:{'test-role':role.toLowerCase()}})
   p.setDefaultTimeout(5500)
   if(role!=='Owner'){
    const {code}=await post(owner,'organizations'+query,{action:'invite',role,email:role.toLowerCase()+'@example.invalid'})
    await post(p,'organizations'+query,{action:'join',code})
   }
   await p.goto(root+'studio'+query+'#p0')
   await p.locator('aside a[href="#p0"]').waitFor()
   const links=await p.locator('aside a').evaluateAll(nodes=>nodes.map(a=>a.getAttribute('href')))
   assert(links.includes('/governance'+query))
   assert.equal(links.includes('/operations'+query),role==='Owner')
   assert.equal(links.includes('#p18'),role==='Owner')
   assert.equal(links.includes('#p2'),role!=='Viewer')
   assert(!links.includes('#p16'))
   if(role==='Viewer'){
    await p.goto(root+'studio'+query+'#p2')
    await p.getByText('Read-only agent catalog').waitFor()
    assert.equal(await p.locator('#page button').count(),0)
   }
  }
  console.log('Owner, Editor and Viewer workspace navigation passed')
 }finally{await browser.close()}
})()
