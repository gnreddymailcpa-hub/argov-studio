import app from './dist/server/index.js'
import assert from 'node:assert/strict'
const files=new Map()
let seq=0
const BUCKET={get:async k=>files.get(k),put:async(k,s,{onlyIf}={})=>{
 if(onlyIf&&(onlyIf.etagMatches?files.get(k)?.etag!==onlyIf.etagMatches:files.has(k)))return null
 const o={etag:String(++seq),json:async()=>JSON.parse(s)}
 files.set(k,o);return o}}
let run=(key)=>app.fetch(new Request('https://studio.test/api/run',{method:'POST',headers:{'Content-Type':'application/json',origin:'https://studio.test','oai-authenticated-user-id':'owner'},body:JSON.stringify({input:'Hello',key})}),{BUCKET})
assert.equal((await run()).status,401)
globalThis.fetch=async(url,opt)=>{assert.equal(opt.headers.Authorization,'Bearer test');return Response.json({output:[{content:[{text:'Hello'}]}]})}
assert.equal((await (await run('test')).json()).text,'Hello')
assert.match(await (await app.fetch(new Request('https://studio.test'),{})).text(),/Argov Studio/)
import vm from 'node:vm'
const html=await (await app.fetch(new Request('https://studio.test'),{})).text()
class Element{
 value='';children=[];style={};classList={toggle(){}}
 append(...items){this.children.push(...items)}
 prepend(x){this.children.unshift(x)}
 replaceChildren(...xs){this.children=xs}
 cloneNode(){return new Element()}
 querySelector(){return new Element()}
 addEventListener(){}
 add(x){this.append(x)}
 setAttribute(){}
 removeAttribute(){}
}
let nodes={},get=x=>nodes[x]??=new Element(),location={hash:''},db={}
const context=vm.createContext({AbortSignal,document:{getElementById:get,querySelector:get,createElement:()=>new Element()},Option:Element,location,localStorage:{getItem:k=>db[k],setItem:(k,v)=>db[k]=v},fetch:async()=>Response.json({ready:false}),structuredClone})
const evaluate=s=>vm.runInContext(s,context)
evaluate(html.split('<script>')[1].split('</script>')[0])
for(let i=0;i<13;i++){location.hash='#p'+i;evaluate('render()');assert.ok(get('page').children.length>1)}
evaluate('start(templates[1])')
location.hash='#edit-1';evaluate('render()')
get('publish').onclick()
assert.ok(JSON.parse(db.studio1)[1].published)
location.hash='#run-1';evaluate('render()')
assert.equal(get('panel').textContent,'Agent chat')
assert.equal(evaluate('builtins.length'),20)
evaluate('assign(a,builtins[0])')
assert.match(evaluate('instructions()'),/Email drafting/)
assert.throws(()=>evaluate("execute(a,'calculate','5 + 3')"),/disabled/)
context.confirm=()=>false
evaluate("a.permissions={calculate:'Ask first'}")
assert.throws(()=>evaluate("execute(a,'calculate','5 + 3')"),/declined/)
context.confirm=()=>true
assert.equal(evaluate("execute(a,'calculate','5 + 3')"),'8')
assert.equal(evaluate("logs.length"),3)
assert.equal(evaluate("kit.statistics[2]('2,4')"),'{"count":2,"total":6,"average":3,"min":2,"max":4}')
assert.equal(evaluate("kit.search_notes[2]('test',{notes:'Test line'})"),'Test line')
assert.equal(evaluate("JSON.parse(kit.count_words[2]('hello there')).words"),2)
assert.throws(()=>evaluate("kit.format_json[2]('oops')"))
let calls=0
context.fetch=async(url,opts)=>{
 const b=JSON.parse(opts.body)
 assert.deepEqual(b.tools.map(t=>t.name),['calculate'])
 if(!calls++)return Response.json({call:{call_id:'abc',name:'calculate',arguments:'{"value":"5 * 6"}'}})
 assert.equal(b.input.at(-1).output,'30')
 return Response.json({text:'Thirty'})
}
assert.equal((await evaluate("requestAI([],instructions(),false,revision)")).text,'Thirty')
function workspace(owner,version,origin='https://studio.test'){
 return app.fetch(new Request('https://studio.test/api/workspace',{method:version===undefined?'GET':'PUT',headers:{origin,'content-type':'application/json','oai-authenticated-user-id':owner},body:version===undefined?undefined:JSON.stringify({version,data:{agents:[{memory:'private'}]}})}),{BUCKET})
}
assert.equal((await workspace('')).status,401)
assert.equal((await workspace('a','','https://other.test')).status,403)
assert.equal((await workspace('a','')).status,200)
const initialVersion=(await (await workspace('a')).json()).version
assert.equal((await workspace('a','')).status,409)
assert.equal((await (await workspace('b')).json()).data,null)
assert.equal((await (await workspace('a')).json()).data.agents[0].memory,'private')
assert.equal((await workspace('a',initialVersion)).status,200)
assert.equal((await workspace('a',initialVersion)).status,409)
evaluate("agents[idx].recall=true;agents[idx].memory='Remember me';history=Array(18).fill({role:'user',content:'hello'});remember()")
assert.equal(evaluate('agents[idx].liveChat.length'),12)
assert.match(evaluate('instructions()'),/Remember me/)
location.hash='#p11';evaluate('render()')
get('page').children.at(-1).children.at(-1).children.at(-1).onclick()
assert.equal(evaluate('agents[idx].liveChat'),undefined)
assert.equal(evaluate('agents[idx].memory'),undefined)
context.URL=URL
context.AbortSignal=AbortSignal
evaluate('externalCheck=async()=>{}')
context.TextDecoder=TextDecoder
assert.throws(()=>evaluate("endpoint('http://example.org')"))
assert.throws(()=>evaluate("endpoint('https://example.org/?secret=1')"))
evaluate("a.connections=[{kind:'GET',url:'https://example.org/items',label:'Stock',enabled:false}]")
await assert.rejects(evaluate("invokeExternal(a,'external_0',{},false)"),/disabled/)
evaluate("a.connections[0].enabled=true;approveExternal=async()=>false")
await assert.rejects(evaluate("invokeExternal(a,'external_0',{},false)"),/cancelled/)
assert.equal(evaluate('logs[0].state'),'Declined')
evaluate("approveExternal=async()=>true;tokens.set(a.connections[0].url,'fake')")
context.fetch=async(url,opt)=>{
 assert.equal(url,'https://example.org/items?id=1')
 assert.equal(opt.headers.Authorization,'Bearer fake')
 assert.equal(opt.redirect,'error')
 assert.equal(opt.credentials,'omit')
 return Response.json({stock:5})
}
assert.equal(await evaluate("invokeExternal(a,'external_0',{id:1},true)"),'{"stock":5}')
assert.ok(!evaluate("JSON.stringify(snapshot()).includes('Bearer fake')"))
context.fetch=async(url,opt)=>{
 assert.equal(opt.method,'POST')
 assert.equal(opt.headers.Authorization,undefined)
 let {id,method,params}=JSON.parse(opt.body)
 if(method==='initialize')return Response.json({id,result:{protocolVersion:'2025-06-18'}},{headers:{'Mcp-Session-Id':'abc'}})
 assert.equal(opt.headers['Mcp-Session-Id'],'abc')
 if(method==='notifications/initialized')return new Response(null,{status:202})
 if(method==='tools/list')return Response.json({id,result:{tools:[{name:'lookup'}]}})
 assert.equal(method,'tools/call')
 assert.equal(params.name,'lookup')
 return new Response('data: '+JSON.stringify({id,result:{structuredContent:{ok:true}}})+'\n\n',{headers:{'content-type':'text/event-stream'}})
}
evaluate("a.connections[0]={kind:'MCP',label:'Lookup',url:'https://example.org/mcp',enabled:true,operation:'lookup'}")
assert.equal((await evaluate('mcp(a.connections[0])'))[0].name,'lookup')
assert.equal(await evaluate("invokeExternal(a,'external_0',{},true)"),'{"ok":true}')
context.clearTimeout=clearTimeout
context.setTimeout=(fn,delay)=>{if(delay>=60000){context.scheduled=fn;return 1}fn()}
location.hash='#p13'
evaluate('target=0;agents[0].flows=[sampleFlow()];render()')
const flowControls=get('page').children.at(-1).children[1].children[1].children
flowControls[1].value='1'
flowControls[2].onclick()
await context.scheduled()
assert.equal(evaluate('agents[0].flows[0].runs[0].trigger'),'Scheduled')
flowControls[3].onclick()
assert.equal(evaluate('flowSession'),null)
evaluate("const trial={agent:{nameInput:'Demo',permissions:{calculate:'Allow',count_words:'Allow'},steps:[],goal:'test'},input:'Urgent',note:()=>{}}")
assert.match(await evaluate("walkFlow(sampleFlow().nodes,'URGENT',trial)"),/Priority queue/)
assert.match(await evaluate("walkFlow(sampleFlow().nodes,'routine',trial)"),/Standard queue/)
assert.equal(JSON.parse(await evaluate("walkFlow([{type:'local',tool:'calculate'},{type:'local',tool:'count_words'}],'25 * 4',trial)")).characters,3)
context.confirm=()=>false
await assert.rejects(evaluate("walkFlow([{type:'approval'},{type:'ai'}],'x',trial)"),/Declined/)
assert.equal(await evaluate("walkFlow([{type:'local',tool:'calculate',skip:true}],'bad',trial)"),'bad')
let attempts=0
context.fetch=async()=>++attempts===1?new Response(null,{status:503}):Response.json({text:'ok'})
assert.equal(await evaluate("server=true;walkFlow([{type:'ai',retries:1}],'sample',trial)"),'ok')
assert.equal(attempts,2)
await assert.rejects(evaluate("trial.cancelled=true;walkFlow(sampleFlow().nodes,'x',trial)"),/Stopped/)
location.hash='#p14'
evaluate("teams.push(sampleTeam('brief'));render();const teamTest={note:()=>{},cancelled:false}")
assert.match(await evaluate("orchestrate(teams[0],'objective',teamTest,true)"),/Preview only/)
let requests=[]
context.fetch=async(url,opt)=>{
 let data=JSON.parse(JSON.parse(opt.body).input)
 requests.push(data)
 return Response.json({text:data.specialists?'["research","compare","write"]':data.results?'Final':data.assignment+' done'})
}
assert.equal(await evaluate("orchestrate(teams[0],'objective',teamTest,false)"),'Final')
assert.equal(requests.length,5)
assert.equal(requests[2].previous[0].output,'research done')
assert.equal(requests[4].results.length,3)
requests=[]
await assert.rejects(evaluate("walkFlow([{type:'team',team:'brief'}],'case',teamTest)"),/Declined/)
context.confirm=()=>true
assert.equal(await evaluate("teams[0].parallel=true;walkFlow([{type:'team',team:'brief'}],'case',teamTest)"),'Final')
assert.equal(requests[2].previous,undefined)
assert.equal(requests[4].objective,'case')
assert.equal(requests[4].results[2].output,'write done')
context.fetch=async()=>Response.json({text:'[]'})
await assert.rejects(evaluate("orchestrate(teams[0],'case',teamTest,false)"),/incomplete/)
await assert.rejects(evaluate("teams[0].manager.agentId='gone';orchestrate(teams[0],'test',teamTest,true)"),/missing agent/)
assert.equal(evaluate("snapshot().teams.length"),1)
await assert.rejects(evaluate("delete teams[0].manager.agentId;teamTest.cancelled=true;orchestrate(teams[0],'test',teamTest,true)"),/Stopped/)

// Release checks on the packaged Worker, including its exact inline script.
import {createHash} from 'node:crypto'
const home=await app.fetch(new Request('https://studio.test/'),{})
const markup=await home.text()
const script=markup.split('<script>')[1].split('</script>')[0]
const hash=createHash('sha256').update(script).digest('base64')
assert.ok(home.headers.get('content-security-policy').includes("'sha256-"+hash+"'"))
assert.equal(home.headers.get('cache-control'),'no-store')
assert.match(markup,/Argov Technologies/)
assert.match(markup,/data-theme=dark/)
assert.equal(evaluate('new Set(groups.flatMap(group=>group[1])).size'),21)
const requestCheck=(user,origin,body)=>app.fetch(new Request('https://studio.test/api/run',{method:'POST',headers:{'content-type':'application/json','oai-authenticated-user-id':user,origin},body}),{BUCKET,OPENAI_API_KEY:'test'})
const same='https://studio.test'
assert.equal((await requestCheck('',same,'{}')).status,401)
assert.equal((await requestCheck('a','https://wrong.test','{}')).status,403)
assert.equal((await requestCheck('a',same,'{')).status,400)
assert.equal((await requestCheck('a',same,'{"input":"ok","tools":[{"type":"web_search"}]}')).status,400)
assert.equal((await requestCheck('a',same,'a'.repeat(100001))).status,413)
globalThis.fetch=async()=>{throw new DOMException('Timeout','TimeoutError')}
assert.equal((await requestCheck('a',same,'{"input":"hello"}')).status,504)
assert.equal((await app.fetch(new Request(same+'/api/missing'),{})).status,401)
assert.throws(()=>evaluate('restore({agents:[],teams:"wrong"})'),/Invalid workspace/)
context.fetch=async()=>Response.json({error:'Version conflict'},{status:409})
await evaluate('cloud.enabled=true;cloud.pending=true;flush()')
assert.ok(evaluate('cloud.pending&&cloud.conflict&&!cloud.saving'))
context.fetch=async()=>Response.json({version:'saved'})
await evaluate('cloud.conflict=false;flush()')
assert.ok(evaluate('cloud.version==="saved"&&!cloud.pending&&!cloud.saving'))
console.log('Passed packaged Worker, workspace, navigation, agent, workflow, team and integration checks.')

// Tenant isolation and concurrent conditional writes.
BUCKET.delete=async k=>files.delete(k)
BUCKET.list=async({prefix})=>({objects:[...files.keys()].filter(k=>k.startsWith(prefix)).map(key=>({key}))})
async function tenant(user,id,body,path='organizations',email=user+'@example.com'){
 let url=same+'/api/'+path+(id?'?org='+id:'')
 return app.fetch(new Request(url,{method:body?(path==='workspace'?'PUT':'POST'):'GET',headers:{origin:same,'content-type':'application/json','oai-authenticated-user-id':user,'oai-authenticated-user-email':email},body:body?JSON.stringify(body):undefined}),{BUCKET})
}
const createOrg=async user=>(await (await tenant(user,null,{action:'create',name:'Test'})).json()).id
const one=await createOrg('owner'),two=await createOrg('other')
assert.ok(one&&two&&one!==two)
const orgAction=b=>tenant('owner',one,b)
const ws=(u,id)=>tenant(u,id,null,'workspace')
assert.equal((await ws('other',one)).status,403)
assert.equal((await ws('owner',two)).status,403)
assert.equal((await tenant('other',one,{action:'limits',limit:1,seats:1})).status,403)
const first=await (await ws('owner',one)).json()
let data={agents:[{nameInput:'Alpha',goal:'Confidential',steps:['Review'],memory:'Private'}]}
assert.equal((await tenant('owner',one,{version:first.version,data},'workspace')).status,200)
assert.equal((await tenant('owner',one,{version:first.version,data},'workspace')).status,409)
const issue=async email=>(await (await orgAction({action:'invite',role:'Viewer',email})).json()).code.split('.')[1]
const joinOrg=(u,code)=>tenant(u,one,{action:'join',code})
let token=await issue('viewer@example.com')
assert.equal((await joinOrg('other',token)).status,403)
await orgAction({action:'revoke',email:'viewer@example.com'})
assert.equal((await joinOrg('viewer',token)).status,403)
token=await issue('viewer@example.com')
assert.equal((await joinOrg('viewer',token)).status,200)
assert.equal((await joinOrg('viewer',token)).status,403)
const visible=await (await ws('viewer',one)).json()
assert.deepEqual(visible.data,{agents:[{nameInput:'Alpha',published:false}]})
assert.equal((await tenant('viewer',one,{version:visible.version,data},'workspace')).status,403)
const aiTenant=()=>tenant('viewer',one,{input:'ok',key:'test'},'run')
assert.equal((await aiTenant()).status,403)
assert.equal((await orgAction({action:'role',uid:'viewer',role:'Editor'})).status,200)
assert.equal((await tenant('viewer',one,{version:visible.version,data},'workspace')).status,200)
assert.equal((await orgAction({action:'limits',seats:1,limit:1})).status,400)
assert.equal((await orgAction({action:'limits',seats:2,limit:1})).status,200)
globalThis.fetch=async()=>Response.json({output:[{content:[{text:'ok'}]}]})
assert.deepEqual((await Promise.all([aiTenant(),aiTenant()])).map(r=>r.status).sort(),[200,429])
assert.equal((await orgAction({action:'remove',uid:'owner'})).status,403)
assert.equal((await orgAction({action:'remove',uid:'viewer'})).status,200)
assert.equal((await ws('viewer',one)).status,403)
assert.equal((await aiTenant()).status,403)
assert.equal((await (await ws('other',two)).json()).data.agents.length,0)
console.log('Passed membership, invite, access, seat and concurrent AI quota checks.')
const expired=await issue('late@example.com')
const clock=Date.now
try{
 Date.now=()=>clock()+8*86400000
 assert.equal((await joinOrg('late',expired)).status,403)
}finally{Date.now=clock}
assert.equal((await tenant('other',one,{action:'join',code:expired},'organizations','wrong@example.com')).status,403)
assert.equal((await (await tenant('viewer',null)).json()).organizations.length,0)
console.log('Passed expiration and membership index checks.')

const adminEnv={BUCKET,ARGOV_ADMIN_EMAIL:'admin@example.com'}
const admin=(body,user='admin',origin=same,env=adminEnv)=>app.fetch(new Request(same+'/api/admin',{method:body?'POST':'GET',headers:{origin,'content-type':'application/json','oai-authenticated-user-id':user,'oai-authenticated-user-email':user+'@example.com'},body:body?JSON.stringify(body):undefined}),env)
assert.equal((await admin(null,'owner')).status,403)
assert.equal((await admin(null,'admin',same,{BUCKET})).status,403)
assert.equal((await admin({},'admin','https://wrong.test')).status,403)
const summary=async()=> (await (await admin()).json()).items.find(o=>o.id===one)
let current=await summary()
assert.equal(current.agentCount,1)
assert.ok(!JSON.stringify(current).includes('Confidential'))
assert.ok(!JSON.stringify(current).includes(expired))
let plan={id:one,version:current.version,action:'plan',plan:'Business',seats:4,limit:25}
assert.equal((await admin(plan,'owner')).status,403)
assert.equal((await admin(plan)).status,200)
assert.equal((await admin(plan)).status,409)
assert.equal((await orgAction({action:'limits',seats:4,limit:26})).status,400)
const changeAdmin=async(action,other={})=>admin({id:one,version:(await summary()).version,action,...other})
assert.equal((await changeAdmin('suspend')).status,200)
assert.equal((await ws('owner',one)).status,403)
assert.equal((await tenant('owner',one,{input:'blocked',key:'test'},'run')).status,403)
assert.equal((await ws('other',two)).status,200)
assert.equal((await changeAdmin('reactivate')).status,200)
assert.equal((await ws('owner',one)).status,200)
assert.equal((await changeAdmin('pause member',{uid:'owner'})).status,400)
assert.equal((await joinOrg('viewer',await issue('viewer@example.com'))).status,200)
assert.equal((await changeAdmin('role',{uid:'viewer',role:'Editor'})).status,200)
assert.equal((await changeAdmin('pause member',{uid:'viewer'})).status,200)
assert.equal((await ws('viewer',one)).status,403)
assert.equal((await changeAdmin('restore member',{uid:'viewer'})).status,200)
assert.equal((await ws('viewer',one)).status,200)
current=await summary()
assert.equal(current.audit[0].action,'restore member')
assert.equal(current.plan,'Business')
context.fetch=async()=>admin()
location.hash='#p16'
await evaluate("cloud.admin=true;render()")
assert.ok(get('page').children.length>1)
console.log('Passed platform owner checks, data minimization, stale edits, plan caps, member and tenant suspension, recovery and audit tests.')

async function provider(body,user='admin',org=''){
 return app.fetch(new Request(same+'/api/providers'+(org?'?org='+org:''),{method:body?'POST':'GET',headers:{origin:same,'content-type':'application/json','oai-authenticated-user-id':user,'oai-authenticated-user-email':user+'@example.com'},body:body?JSON.stringify(body):undefined}),adminEnv)
}
const config=async()=> (await provider()).json()
async function enableProvider(id,mode,org=''){
 return provider({action:'configure',id,mode,org,etag:(await config()).etag,version:'v23.0',phone:'12345678'})
}
const sendProvider=(op,args,user='admin',org='')=>provider({approved:true,op,args,token:'mock-only-access',phone:'12345678'},user,org)
assert.equal((await provider({action:'configure',id:'gmail',mode:'read',etag:''},'owner')).status,403)
assert.equal((await sendProvider('mail',{query:'Hello'})).status,403)
assert.equal((await enableProvider('gmail','read')).status,200)
assert.equal((await provider({action:'configure',id:'gmail',mode:'write',etag:''})).status,409)
assert.equal((await sendProvider('draft',{})).status,403)
assert.equal((await provider({op:'mail',args:{},token:'mock'})).status,403)
const callsMade=[]
globalThis.fetch=async(url,o)=>{
 assert.equal(o.redirect,'error')
 assert.equal(o.headers.Authorization,'Bearer mock-only-access')
 callsMade.push({url,...o})
 return Response.json({ok:true})
}
for(const [id,spec] of Object.entries(evaluate('providers')))assert.equal((await enableProvider(id,spec[2]?'write':'read')).status,200)
for(const [op,[id,title,args,write]] of Object.entries(evaluate('operations'))){
 if(op==='send')args.to='12345678901'
 const res=await sendProvider(op,args)
 assert.equal(res.status,200,op)
 const call=callsMade.at(-1)
 assert.equal(call.method,write?'POST':'GET')
 assert.equal(new URL(call.url).hostname,({gmail:'gmail.googleapis.com',calendar:'www.googleapis.com',sheets:'sheets.googleapis.com',drive:'www.googleapis.com',slack:'slack.com',whatsapp:'graph.facebook.com'})[id])
}
assert.equal(callsMade.length,11)
assert.equal((await sendProvider('mail',{query:'x',url:'https://example.org'})).status,400)
assert.equal((await sendProvider('draft',{to:'a@example.com',subject:'x\r\nCc: a',text:'body'})).status,400)
assert.equal((await enableProvider('slack','read',one)).status,200)
assert.equal((await sendProvider('channels',{},'owner')).status,403)
assert.equal((await sendProvider('channels',{},'other',one)).status,403)
assert.equal((await sendProvider('channels',{},'owner',one)).status,200)
assert.equal((await enableProvider('slack','off')).status,200)
assert.equal((await sendProvider('channels',{},'owner',one)).status,403)
assert.ok(!JSON.stringify(await config()).includes('mock-only-access'))
assert.equal((await (await provider(null,'owner')).json()).log,undefined)
console.log('Passed 11 simulated provider operations, access policies, stale settings, input and credential checks.')
async function costs(path,user='admin',body){
 return app.fetch(new Request(same+path,{method:body?'POST':'GET',headers:{origin:same,'content-type':'application/json','oai-authenticated-user-id':user,'oai-authenticated-user-email':user+'@example.com'},body:body?JSON.stringify(body):undefined}),{...adminEnv,OPENAI_API_KEY:'test'})
}
const reportFor=async()=> (await costs('/api/cost-admin?scope=person-meter')).json()
const meterRun=(key='',agent='Accountant')=>costs('/api/run','meter',{input:'Test',agent,key,kind:'Workflow'})
globalThis.fetch=async()=>Response.json({output:[{content:[{text:'OK'}]}],usage:{input_tokens:1000,input_tokens_details:{cached_tokens:400},output_tokens:200}})
assert.equal((await costs('/api/cost-admin?list=1','owner')).status,403)
assert.equal((await costs('/api/costs?org='+one,'other')).status,403)
assert.equal((await meterRun('personal')).status,200)
const meterReport=await reportFor()
assert.equal(meterReport.usage.byok,600000)
assert.equal(meterReport.usage.charge,0)
assert.equal(meterReport.usage.held,0)
assert.equal(meterReport.history[0].agent,'Accountant')
assert.equal((await costs('/api/cost-admin','admin',{action:'prices',version:meterReport.priceVersion,input:0.4,cached:0.1,output:1.6,markup:25})).status,200)
const policyFor=async opts=>{
 const v=await reportFor()
 return costs('/api/cost-admin','admin',{action:'policy',scope:v.scope,version:v.etag,...v.policy,...opts})
}
assert.equal((await policyFor({credits:6000000,threshold:50,keys:'managed'})).status,200)
assert.equal((await meterRun('customer')).status,403)
let releaseCall
let entered
const started=new Promise(resolve=>entered=resolve)
const respond=globalThis.fetch
globalThis.fetch=async()=>{entered();await new Promise(resolve=>releaseCall=resolve);return respond()}
const firstMeter=meterRun()
await started
assert.equal((await meterRun()).status,402)
releaseCall()
assert.equal((await firstMeter).status,200)
globalThis.fetch=respond
const settled=await reportFor()
assert.equal(settled.usage.charge,750000)
assert.equal(settled.policy.credits,5250000)
assert.equal(settled.usage.heldCredits,0)
assert.equal(settled.usage.managed,600000)
assert.equal((await policyFor({budget:1400000})).status,200)
assert.ok((await reportFor()).usage.warnings.length)
assert.equal((await meterRun()).status,402)
assert.equal((await policyFor({tokens:10,budget:null})).status,200)
assert.equal((await meterRun()).status,402)
assert.equal((await policyFor({tokens:null,keys:'customer'})).status,200)
assert.equal((await meterRun()).status,403)
globalThis.fetch=async()=>Response.json({error:'test'},{status:401})
assert.equal((await meterRun('personal')).status,401)
assert.equal((await reportFor()).usage.errors,1)
assert.equal((await reportFor()).usage.held,0)
const clientReport=await (await costs('/api/costs','meter')).json()
assert.equal(clientReport.pending,undefined)
assert.equal(clientReport.usage.cached,800)
assert.ok(!JSON.stringify(clientReport).includes('"Test"'))
console.log('Passed token accounting, key policies, cached pricing, credit holds, concurrent caps, markup and error release checks.')

{
const payEnv={...adminEnv,STRIPE_TEST_SECRET:'sk_test_fixture',RAZORPAY_TEST_ID:'rzp_test_fixture',RAZORPAY_TEST_SECRET:'fixture'}
async function bill(body,user='admin',query='',env=payEnv){
 return app.fetch(new Request(same+'/api/billing'+query,{method:body?'POST':'GET',headers:{origin:same,'content-type':'application/json','oai-authenticated-user-id':user,'oai-authenticated-user-email':user+'@example.com'},body:body?JSON.stringify(body):undefined}),env)
}
const readBill=async()=> (await bill()).json()
const updateBill=async body=>{const {etag,revision}=await readBill();return bill({etag,revision,...body})}
let config=(await readBill()).config
assert.equal(config.gateway,'disabled')
assert.equal((await bill({action:'settings',config},'owner')).status,403)
assert.equal((await bill(null,'viewer','?org='+one)).status,403)
assert.equal((await bill(null,'owner','?org='+one)).status,200)
assert.equal((await bill({action:'settings',config:{...config,gateway:'stripe'},revision:''},'admin','',{...adminEnv,STRIPE_TEST_SECRET:'sk_live_fixture'})).status,400)
config={...config,tax:1000,coupon:'PILOT',discount:2500}
assert.equal((await updateBill({action:'settings',config})).status,200)
const trialOrder={action:'trial',plan:'Starter'}
assert.equal((await updateBill(trialOrder)).status,200)
assert.equal((await updateBill({action:'cancel'})).status,200)
assert.equal((await updateBill(trialOrder)).status,400)
let order={plan:'Starter',period:'annual',coupon:'pilot',test:true,action:'invoice'}
assert.equal((await updateBill({...order,coupon:'wrong'})).status,400)
assert.equal((await updateBill(order)).status,200)
let invoice=(await readBill()).ledger.invoices[0]
assert.equal(invoice.total,15675)
const old=await readBill()
const settle={action:'settle',id:invoice.id,etag:old.etag,revision:old.revision}
assert.deepEqual((await Promise.all([bill(settle),bill(settle)])).map(r=>r.status).sort(),[200,409])
assert.equal((await readBill()).ledger.revenue,14250)
const originalMeter=files.get('meter/person-admin')
assert.equal((await updateBill({...order,plan:'Credits'})).status,200)
invoice=(await readBill()).ledger.invoices[0]
assert.equal((await updateBill({action:'settle',id:invoice.id})).status,200)
assert.equal((await readBill()).ledger.credits,2500)
assert.equal(files.get('meter/person-admin'),originalMeter)
for(const gateway of ['stripe','razorpay']){
 assert.equal((await updateBill({action:'settings',config:{...config,gateway}})).status,200)
 assert.equal((await updateBill({...order,test:false})).status,200)
 invoice=(await readBill()).ledger.invoices[0]
 let stripe=gateway==='stripe',paid=1
 globalThis.fetch=async(url,opts)=>{
 assert.equal(new URL(url).hostname,stripe?'api.stripe.com':'api.razorpay.com')
 return Response.json(stripe?{id:'cs_test_123',livemode:false,url:'https://checkout.stripe.com/test',client_reference_id:invoice.id,payment_status:'paid',amount_total:paid,currency:'usd'}:{id:'plink_test',short_url:'https://rzp.io/test',reference_id:invoice.id,status:'paid',amount_paid:paid,currency:'USD'})
 }
 assert.equal((await updateBill({action:'checkout',id:invoice.id})).status,200)
 assert.equal((await updateBill({action:'settle',id:invoice.id})).status,400)
 paid=invoice.total
 assert.equal((await updateBill({action:'settle',id:invoice.id})).status,200)
}
assert.equal((await (await bill(null,'admin','?summary=1')).json()).active,1)
assert.equal((await bill(null,'viewer','?summary=1')).status,403)
assert.ok(!JSON.stringify(await readBill()).includes('fixture'))
console.log('Passed billing isolation, roles, trial limits, coupons, tax, concurrent settlement and simulated Stripe and Razorpay checks.')
}

{
async function market(user,body,org=''){
 return app.fetch(new Request(same+'/api/market'+(org?'?org='+org:''),{method:body?'POST':'GET',headers:{origin:same,'content-type':'application/json','oai-authenticated-user-id':user,'oai-authenticated-user-email':user+'@example.com'},body:body?JSON.stringify(body):undefined}),adminEnv)
}
const list=async(user,org)=> (await market(user,null,org)).json()
async function act(user,body,org){return market(user,{version:(await list(user,org)).version,...body},org)}
assert.equal((await list('buyer')).items.length,13)
assert.equal((await market('other',null,one)).status,403)
assert.equal((await act('creator',{action:'profile',name:'Creator',bio:'Workflow consultant'})).status,200)
const offer={action:'submit',name:'Private demo',summary:'Test package',price:999,type:'Agent',payload:{goal:'Draft',steps:['Reply'],tone:'Professional',memory:'secret',notes:'secret',permissions:{calculate:'Allow'},connections:[{url:'secret'}]}}
assert.equal((await act('creator',offer)).status,200)
assert.equal((await act('creator',{...offer,type:'Workflow',payload:{nodes:[{type:'remote',value:'test'}]}})).status,400)
const item=(await list('admin')).items.at(-1)
assert.equal(item.status,'Pending')
assert.ok(!JSON.stringify(item).includes('secret'))
assert.equal((await list('buyer')).items.length,13)
const approve={action:'moderate',id:item.id,status:'Published'}
assert.equal((await act('creator',approve)).status,403)
assert.equal((await act('admin',approve)).status,200)
assert.equal((await list('buyer')).items.at(-1).payload,undefined)
const purchase={action:'install',id:item.id,price:999,simulate:true}
assert.equal((await act('buyer',{...purchase,simulate:false})).status,403)
assert.equal((await act('buyer',{...purchase,price:1})).status,403)
const review={action:'review',id:item.id,stars:5,text:'Excellent'}
assert.equal((await act('buyer',review)).status,403)
assert.equal((await act('creator',purchase)).status,403)
const settings={action:'settings',premium:true,submissions:true,reviews:true,commission:20}
assert.equal((await act('buyer',settings)).status,403)
assert.equal((await act('admin',settings)).status,200)
const prev=(await list('buyer')).version
const sale=await act('buyer',purchase)
assert.equal(sale.status,200)
assert.equal((await sale.json()).item.payload.goal,'Draft')
assert.equal((await market('buyer',{...purchase,version:prev})).status,409)
assert.equal((await act('buyer',purchase)).status,200)
assert.equal((await list('buyer')).transactions.length,1)
assert.equal((await list('creator')).transactions[0].fee,200)
assert.equal((await act('buyer',review)).status,200)
assert.equal((await act('buyer',{...review,stars:4})).status,200)
assert.equal((await list('creator')).items.at(-1).reviews.length,1)
assert.equal((await act('admin',{...approve,status:'Hidden',reason:'Needs revision'})).status,200)
assert.equal((await act('buyer',purchase)).status,403)
assert.equal((await list('buyer')).items.length,13)
context.marketFixtures=(await list('buyer')).items
assert.match(evaluate("installPackage(marketFixtures[0],0)"),/^edit-/)
assert.equal(evaluate("installPackage(marketFixtures[3],0)"),'p8')
assert.equal(evaluate("installPackage(marketFixtures[6],0)"),'p13')
assert.equal(evaluate("installPackage(marketFixtures[8],agents.length-1)"),'p9')
assert.equal(evaluate('agents.at(-1).permissions.calculate'),'Ask first')
context.fetch=async()=>market('buyer')
evaluate("cloud.enabled=true;cloud.admin=false;marketView='Discover'")
await evaluate('marketplacePage()')
assert.ok(get('page').children.length)
console.log('Passed private catalog, approval, package filtering, installation, premium simulation, commissions, ratings and delisting.')
}

{
 const security=async (who='admin',body,email=who+'@example.com',path='/api/security')=>app.fetch(new Request(same+path,{method:body?'POST':'GET',headers:{origin:same,'Content-Type':'application/json','oai-authenticated-user-id':who,'oai-authenticated-user-email':email},body:body?JSON.stringify(body):undefined}),adminEnv)
 const state=async user=>(await security(user)).json()
 assert.equal((await state('admin')).admin,true)
 assert.equal((await (await security('second',null,'admin@example.com')).json()).admin,false)
 assert.equal((await security('second',null,'admin@example.com','/api/admin')).status,403)
 const settings={action:'policy',pauseAI:true,pauseExternal:true,perMinute:1,idle:10,contact:'privacy@example.com',version:(await state()).version}
 assert.equal((await security('reader',settings)).status,403)
 assert.equal((await security('admin',settings)).status,200)
 assert.equal((await security('admin',settings)).status,409)
 assert.equal((await security('reader',{input:'test',key:'test'},undefined,'/api/run')).status,403)
 assert.equal((await security('reader',null,undefined,'/api/external-check')).status,403)
 assert.equal((await security('reader',{op:'mail'},undefined,'/api/providers')).status,403)
 const entry={action:'request',version:(await state('reader')).version,kind:'Access',note:'Private request text'}
 assert.equal((await security('reader',entry)).status,200)
 assert.equal((await state('other')).requests.length,0)
 const request=(await state('admin')).requests[0]
 const resolution={action:'resolve',version:(await state()).version,status:'In review',response:'Review started',id:request.id}
 assert.equal((await security('reader',resolution)).status,403)
 assert.equal((await security('admin',resolution)).status,200)
 assert.equal((await state('reader')).requests[0].status,'In review')
 assert.equal((await state('reader')).events.length,0)
 assert.equal((await security('admin',{...settings,pauseAI:false,pauseExternal:false,version:(await state()).version})).status,200)
 globalThis.fetch=async()=>Response.json({output:[{content:[{text:'ok'}]}],usage:{input_tokens:1,output_tokens:1}})
 const execute=()=>security('reader',{input:'test',key:'test'},undefined,'/api/run')
 assert.equal((await execute()).status,200)
 assert.equal((await execute()).status,429)
 Object.assign(context,{crypto:globalThis.crypto,TextEncoder,Blob,Uint8Array})
 context.file=await evaluate("sealBackup('a long test passphrase',{agents:[{nameInput:'Demo',goal:'testing',steps:['a']}],docs:[{text:'example private reference'}]})")
 assert.ok(!(await context.file.text()).includes('example private reference'))
 assert.equal((await evaluate("unsealBackup('a long test passphrase',file)")).agents[0].nameInput,'Demo')
 await assert.rejects(evaluate("unsealBackup('wrong passphrase',file)"))
 const altered=new Uint8Array(await context.file.arrayBuffer());altered[altered.length-1]^=1
 context.file=new Blob([altered])
 await assert.rejects(evaluate("unsealBackup('a long test passphrase',file)"))
 context.fetch=async()=>security()
 await evaluate('privacyPage()')
 console.log('Passed identity pinning, emergency controls, privacy request isolation, rate enforcement and encrypted backup checks.')
}
{
 const count=100
 const reads=await Promise.all(Array.from({length:count},(_,i)=>ws(i%2?'owner':'other',one)))
 assert.equal(reads.filter(r=>r.status===403).length,50)
 assert.equal(reads.filter(r=>r.status===200).length,50)
 console.log('Passed 100 concurrent simulated tenant reads. No production load applied.')
}

{
 const {existsSync,readFileSync}=await import('node:fs')
 const zip='release/argov-studio.zip'
 for(const route of ['release','deployment-guide']){
  const download=user=>app.fetch(new Request(same+'/api/'+route,{headers:{'oai-authenticated-user-id':user,'oai-authenticated-user-email':user+'@example.com'}}),adminEnv)
  assert.equal((await download('other')).status,403)
  const response=await download('admin')
  assert.equal(response.status,existsSync(zip)?200:403)
  if(response.ok&&route==='release')assert.deepEqual(Buffer.from(await response.arrayBuffer()),readFileSync(zip))
 }
}

{
 let version=''
 const call=(change,user='admin',env=adminEnv)=>app.fetch(new Request(same+'/api/deployment',{method:change?'POST':'GET',headers:{origin:same,'content-type':'application/json','oai-authenticated-user-id':user,'oai-authenticated-user-email':user+'@example.com'},body:change?JSON.stringify({version,...change}):undefined}),env)
 const save=async(change)=>{const res=await call(change);assert.equal(res.status,200);const state=await res.json();version=state.version;return state}
 assert.equal((await call(null,'other')).status,403)
 assert.equal((await call({action:'approve'})).status,409)
 assert.equal((await call({action:'snapshot'})).status,409)
 const setup={action:'setup',host:'studio.company.com',team:'company'}
 assert.equal((await call({...setup,host:'bad/path'})).status,400)
 await save(setup)
 assert.equal((await call({...setup,version:''})).status,409)
 for(let id=0;id<8;id++)await save({action:'check',id,done:true})
 assert.ok((await save({action:'approve'})).approved)
 assert.equal((await save({action:'revoke'})).approved,null)
 await save({action:'approve'})
 const changed=await save({...setup,team:'new'})
 assert.equal(changed.approved,null)
 assert.deepEqual(changed.checks,[])
 let copied=false
 assert.equal((await call({action:'snapshot'},'admin',{...adminEnv,deployment:{status:()=>({ready:true}),snapshot:()=>{copied=true}}})).status,200)
 assert.ok(copied)
 context.fetch=()=>call()
 context.center=new Element()
 evaluate('deploymentCenter(center)')
 await new Promise(resolve=>setImmediate(resolve))
 const findDC=(x,t)=>x?.textContent===t?x:x?.children?.map(y=>findDC(y,t)).find(Boolean)
 assert.ok(findDC(context.center,'Choose your server address'))
 for(const [label,target] of [['2 · Install','Protect https://studio.company.com'],['3 · Health & recovery','Back up and recover SQLite'],['4 · Capacity','Capacity report'],['5 · Launch review','Owner confirmations']]){
 findDC(context.center,label).onclick()
 assert.ok(findDC(context.center,target))
 }
 console.log('Deployment Center navigation, owner controls, stale writes, approval and recovery checks passed.')
}
{
 let version=''
 const call=(body,user='admin',path='operations')=>app.fetch(new Request(same+'/api/'+path,{method:body?'POST':'GET',headers:{origin:same,'content-type':'application/json','oai-authenticated-user-id':user,'oai-authenticated-user-email':user+'@example.com'},body:body?JSON.stringify({version,...body}):undefined}),adminEnv)
 const change=async b=>{const r=await call(b);assert.equal(r.status,200);const s=await r.json();version=s.version;return s}
 assert.equal((await call(null,'other')).status,403)
 const cfg={action:'configure',minDisk:2,maxLatency:500,maxMemory:500,hours:6,email:false,webhook:false}
 assert.equal((await call({...cfg,email:true})).status,400)
 assert.equal((await call({...cfg,hours:0})).status,400)
 await change(cfg)
 assert.equal((await call({...cfg,version:''})).status,409)
 const id=(await change({action:'open',title:'Recovery exercise'})).incidents[0].id
 assert.equal((await change({action:'ack',id})).incidents[0].status,'Acknowledged')
 assert.equal((await change({action:'resolve',id})).incidents[0].status,'Resolved')
 await change({action:'maintenance',enabled:true})
 assert.equal((await call(null,'other','workspace')).status,503)
 assert.equal((await call(null,'admin','workspace')).status,200)
 await change({action:'maintenance',enabled:false})
 assert.equal((await call(null,'other','workspace')).status,200)
 context.fetch=()=>call()
 context.opsCard=new Element()
 evaluate('operationsPanel(opsCard,null)')
 await new Promise(resolve=>setImmediate(resolve))
 const has=(x,t)=>x?.textContent===t||x?.children?.some(y=>has(y,t))
 assert.ok(has(context.opsCard,'Save monitoring settings'))
 console.log('Passed owner operations, incident workflow, thresholds, notification gates and maintenance checks.')
}
{
 const api=(user='admin',b,query='')=>app.fetch(new Request(same+'/api/legal'+query,{method:b?'POST':'GET',headers:{origin:same,'content-type':'application/json','oai-authenticated-user-id':user,'oai-authenticated-user-email':user+'@example.com'},body:b?JSON.stringify(b):undefined}),adminEnv)
 const view=async user=>(await api(user)).json()
 const act=async(b,user='admin',status=200)=>{
  const s=await view(user)
  const r=await api(user,{version:s.version,revision:s.revision,...b})
  assert.equal(r.status,status)
 }
 const draft={action:'draft',id:'terms',text:'Draft [insert details]'}
 const publish={action:'publish',id:'terms',reviewed:true}
 assert.equal((await view()).entries.length,6)
 await act(draft,'client',403)
 await act(draft)
 await act(publish,'admin',400)
 assert.equal(JSON.stringify(await view('client')).includes('insert details'),false)
 await act({...draft,text:'First document'})
 await act({...publish,reviewed:false},'admin',400)
 await act(publish)
 const decision={action:'choice',id:'terms',number:1,decision:'Accept'}
 await act(decision,'client')
 await act({...decision,revision:'',decision:'Decline'},'client',409)
 await act({...draft,text:'Second document'})
 assert.equal((await view('client')).entries.find(x=>x.id==='terms').current.text,'First document')
 await act(publish)
 await act(decision,'client',409)
 await act({...decision,number:2,decision:'Decline'},'client')
 await act({...decision,id:'dpa',number:0},'client',400)
 assert.equal((await view('other')).history.length,0)
 assert.equal((await api('client',null,'?records')).status,403)
 const cookie={action:'choice',id:'cookies',decision:'Allow',number:0}
 await act(cookie,'client')
 assert.ok((await view('client')).remember)
 await act({...cookie,decision:'Decline'},'client')
 assert.equal((await view('client')).storage,null)
 const reports=await (await api('admin',null,'?records')).json()
 assert.equal(reports.records[0].history.length,4)
 context.fetch=()=>api()
 context.legalRoot=new Element()
 evaluate('legalCenter(legalRoot)')
 await new Promise(resolve=>setImmediate(resolve))
 const find=(x,t)=>x?.textContent===t?x:x?.children?.map(y=>find(y,t)).find(Boolean)
 find(context.legalRoot,'Manage drafts').onclick()
 assert.ok(find(context.legalRoot,'Save private draft'))
 find(context.legalRoot,'My choices').onclick()
 assert.ok(find(context.legalRoot,'Essential only'))
 console.log('Passed private drafts, publication, stale consent, withdrawal, account isolation and legal navigation checks.')
}

{
 const call=(user='visitor17',body,route='/api/website')=>app.fetch(new Request(same+route,{method:body?'POST':'GET',headers:{origin:same,'content-type':'application/json','oai-authenticated-user-id':user,'oai-authenticated-user-email':user+'@example.com'},body:body?JSON.stringify(body):undefined}),adminEnv)
 const get=async(user,route)=>(await call(user,null,route)).json()
 const preview=await call('admin',null,'/welcome')
 const script=(await preview.text()).split('<script>')[1].split('</script>')[0]
 assert.ok(preview.headers.get('content-security-policy').includes((await import('node:crypto')).createHash('sha256').update(script).digest('base64')))
 const base=await get()
 assert.equal(base.owner,false);assert.equal(base.plans.length,4)
 assert.equal((await call('visitor17',{action:'approve'})).status,403)
 assert.equal((await call('visitor17',null,'/api/website?inbox')).status,403)
 const create={action:'create',example:0,name:'My draft',goal:'Reply to customers',token:'test-17',rev:''}
 assert.equal((await call('visitor17',create)).status,409)
 const register={action:'register',name:'Test',team:'Example',confirmed:true,rev:''}
 assert.equal((await call('visitor17',register)).status,200)
 assert.equal((await call('visitor17',register)).status,409)
 create.rev=(await get()).rev
 for(const token of ['test-17','test-17','test-18'])assert.equal((await call('visitor17',{...create,token})).status,200)
 const data=(await get('visitor17','/api/workspace')).data
 assert.equal(data.agents.length,2);assert.equal(data.agents[0].published,undefined)
 assert.equal(data.agents[0].nameInput,'My draft')
 assert.equal((await call('visitor17',{action:'contact',topic:'Sales',message:'Test sales',rev:create.rev})).status,200)
 assert.equal((await get('second17')).profile,null)
 const entry=(await get('admin','/api/website?inbox')).rows.find(x=>x.account==='visitor17@example.com')
 const reply={action:'respond',status:'Closed',key:entry.key,id:entry.messages[0].id,rev:entry.rev,reply:'Received'}
 assert.equal((await call('second17',reply)).status,403)
 assert.equal((await call('admin',reply)).status,200)
 assert.equal((await get()).profile.messages[0].reply,'Received')
 const {etag,pricing}=await get('admin')
 const approve={action:'approve',confirmed:true,etag,pricing}
 assert.equal((await call('admin',approve)).status,200)
 assert.equal((await call('admin',approve)).status,409)
 const approved=await get('admin')
 assert.ok(approved.approval)
 assert.equal((await call('admin',{action:'save',copy:base.copy,etag:approved.etag,pricing})).status,200)
 assert.equal((await get('admin')).approval,null)
 console.log('Passed website, registration, private drafts, duplicate prevention, enquiry isolation and launch review checks.')
}
{
 const agency=await createOrg('agency18'),client=await createOrg('client18'),other=await createOrg('other18')
 const platform=async(id,body)=>{
  const version=(await BUCKET.get('organizations/'+id)).etag
  const r=await admin({...body,id,version})
  assert.equal(r.status,200)
 }
 const call=(u,id,b,query='')=>app.fetch(new Request(same+'/api/enterprise?org='+id+query,{method:b?'POST':'GET',headers:{origin:same,'content-type':'application/json','oai-authenticated-user-id':u,'oai-authenticated-user-email':u+'@example.com'},body:b?JSON.stringify(b):undefined}),{BUCKET})
 const view=async()=>await (await call('client18',client)).json()
 const list=async()=>await (await call('agency18',agency,null,'&clients=1')).json()
 const editor=b=>tenant('client18',client,b)
 const save=async b=>call('client18',client,{revision:(await view()).revision,...b})
 const brand={name:'Cedar Desk',company:'Cedar Labs',color:'#096958',mark:'CD',message:'Welcome',support:'team@example.com'}
 assert.equal((await save({action:'brand',brand})).status,403)
 await platform(agency,{action:'plan',plan:'Agency',seats:12,limit:100})
 const assign={action:'enterprise',branding:true,agency,delegateBrand:false}
 await platform(client,assign)
 assert.equal((await call('agency18',client)).status,403)
 assert.equal((await ws('agency18',client)).status,403)
 assert.equal((await list()).clients.length,1)
 const report=(await list()).clients[0]
 assert.equal(report.id,client)
 assert.equal(report.members,undefined)
 assert.equal(report.audit,undefined)
 assert.equal(report.data,undefined)
 const delegated=async(target,revision)=>call('agency18',agency,{action:'brand',brand,client:target,revision})
 assert.equal((await delegated(client,report.revision)).status,403)
 await platform(client,{...assign,delegateBrand:true})
 const rev=(await list()).clients[0].revision
 assert.equal((await delegated(other,rev)).status,403)
 assert.equal((await delegated(client,rev)).status,200)
 assert.equal((await delegated(client,rev)).status,409)
 assert.equal((await save({action:'brand',brand:{...brand,color:'invalid'}})).status,400)
 assert.equal((await save({action:'brand',brand:{...brand,logo:'https://example.com/image.png'}})).status,400)
 const png='data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAFgQIAK9d+nQAAAABJRU5ErkJggg=='
 assert.equal((await save({action:'brand',brand:{...brand,logo:png}})).status,200)
 assert.equal((await view()).branding.logo,png)
 assert.equal((await (await ws('client18',client)).json()).organization.brand.name,brand.name)
 assert.equal((await (await ws('other18',other)).json()).organization.brand,null)
 const pending=await (await editor({action:'invite',email:'outside@another.com',role:'Editor'})).json()
 assert.equal((await save({action:'governance',domains:['example.com'],ownerPublish:true})).status,200)
 assert.equal((await tenant('outside',client,{action:'join',code:pending.code.split('.')[1]},'organizations','outside@another.com')).status,403)
 assert.equal((await editor({action:'invite',email:'a@sub.example.com',role:'Editor'})).status,400)
 const code=(await (await editor({action:'invite',email:'edit18@example.com',role:'Editor'})).json()).code.split('.')[1]
 assert.equal((await tenant('edit18',client,{action:'join',code})).status,200)
 assert.equal((await call('edit18',client)).status,403)
 const write=async(user,published)=>tenant(user,client,{version:(await (await ws(user,client)).json()).version,data:{agents:[{nameInput:'Draft',goal:'Test',steps:[],published}]}},'workspace')
 assert.equal((await write('edit18')).status,200)
 assert.equal((await write('edit18',{nameInput:'Live'})).status,403)
 assert.equal((await write('client18',{nameInput:'Live'})).status,200)
 assert.equal((await write('edit18')).status,403)
 assert.equal((await save({action:'setup',host:'studio.example.com',sso:'Okta'})).status,200)
 await platform(client,{action:'review setup',status:'Reviewed'})
 assert.equal((await view()).request.status,'Reviewed')
 await platform(client,{action:'suspend'})
 assert.equal((await list()).clients.length,0)
 assert.equal((await delegated(client,rev)).status,403)
 await platform(client,{action:'reactivate'})
 await platform(agency,{action:'suspend'})
 assert.equal((await delegated(client,rev)).status,403)
 await platform(agency,{action:'reactivate'})
 await platform(client,{...assign,branding:false,agency:''})
 assert.equal((await list()).clients.length,0)
 assert.equal((await delegated(client,rev)).status,403)
 assert.equal((await view()).branding,null)
 console.log('Passed enterprise brand isolation, agency assignment, revocation, suspension, invitation policy, owner publishing and setup review.')
}

{
 const store=new Map()
 let counter=0
 const database={get:async k=>store.get(k),put:async(k,value,{onlyIf}={})=>{
  if(onlyIf&&(onlyIf.etagMatches?store.get(k)?.etag!==onlyIf.etagMatches:store.has(k)))return null
  const entry={etag:String(++counter),json:async()=>JSON.parse(value)}
  store.set(k,entry);return entry
 }}
 database.list=async({prefix})=>({objects:[...store.keys()].filter(key=>key.startsWith(prefix)).map(key=>({key}))})
 const put=(key,value)=>database.put(key,JSON.stringify(value))
 const env={BUCKET:database,ARGOV_ADMIN_EMAIL:'admin@example.com'}
 const request=(route,user='admin',body)=>app.fetch(new Request(same+'/api/'+route,{method:body?'POST':'GET',headers:{origin:same,'content-type':'application/json','oai-authenticated-user-id':user,'oai-authenticated-user-email':user+'@example.com'},body:body?JSON.stringify(body):undefined}),env)
 const status=async()=>await (await request('activation')).json()
 const activate=async mode=>{
  const {version,stamp}=await status()
  return request('activation','admin',{mode,confirm:mode.toUpperCase(),finance:true,version,stamp,emails:['customer@example.com']})
 }
 assert.equal((await request('activation','customer')).status,403)
 assert.equal((await activate('pilot')).status,409)
 const local={host:'studio.example.com',team:'test',status:()=>({ready:true,latest:'snapshot'})}
 Object.assign(env,{deployment:local,monitor:{status:()=>({last:{ok:true},stale:false,recovery:{ok:true}})}})
 await put('platform/deployment/1.9.1',{host:local.host,team:'test',approved:1})
 await put('platform/website-v1',{approval:{pricing:''}})
 await put('platform/security-v1',{policy:{contact:'privacy@example.com'}})
 const docs=Object.fromEntries(['privacy','terms','ai','dpa','cookies','retention'].map(key=>[key,{versions:[{number:1,text:'Example'}]}]))
 await put('platform/legal-v1',docs)
 assert.equal((await activate('paid')).status,403)
 assert.equal((await activate('pilot')).status,200)
 assert.equal((await request('workspace','stranger')).status,403)
 assert.equal((await request('workspace','customer')).status,403)
 const register={action:'register',rev:'',name:'Demo',team:'Test',confirmed:true}
 assert.equal((await request('website','customer',register)).status,403)
 for(const id of ['terms','ai']){
  const {revision}=await (await request('legal','customer')).json()
  assert.equal((await request('legal','customer',{action:'choice',id,number:1,revision,decision:'Accept'})).status,200)
 }
 assert.equal((await request('website','customer',register)).status,200)
 assert.equal((await request('workspace','customer')).status,200)
 env.STRIPE_LIVE_SECRET='sk_live_fake_for_isolated_tests'
 assert.equal((await activate('paid')).status,403)
 env.ARGOV_LIVE_APPROVAL='APPROVED'
 assert.equal((await request('launch','customer')).status,403)
 assert.equal((await request('manual?role=admin','customer')).status,403)
 assert.equal((await request('manual','customer')).status,200)
 assert.equal((await request('manual?role=audit','customer')).status,403)
 assert.equal((await request('manual?role=audit')).status,200)
 assert.equal((await activate('paid')).status,409)
 const decision=async(mode,confirmed=true)=>{
  const s=await status()
  return request('activation','admin',{mode,confirm:mode.toUpperCase(),version:s.version,stamp:s.stamp,reviews:Array(5).fill(confirmed)})
 }
 assert.equal((await decision('approve',false)).status,409)
 assert.equal((await decision('approve')).status,200)
 assert.equal((await status()).mode,'pilot')
 const profileSummary=await (await request('launch?part=profiles')).json()
 assert.equal(profileSummary.totals.registered,1)
 assert.equal(profileSummary.totals.accepted,1)
 assert.equal((await activate('paid')).status,200)
 assert.equal((await request('workspace','customer')).status,403)
 const buy={action:'buy',period:'monthly',plan:'Starter',amount:1900,stamp:(await status()).stamp}
 const before=globalThis.fetch
 let id,amount=1
 globalThis.fetch=async(url,params)=>{
  assert.ok(url.startsWith('https://api.stripe.com/v1/checkout/sessions'))
  if(params.body)id=params.body.get('client_reference_id')
  return Response.json({id:'cs_live_mock',livemode:true,mode:'payment',currency:'usd',amount_total:params.body?1900:amount,client_reference_id:id,status:params.body?'open':'complete',payment_status:params.body?'unpaid':'paid',url:'https://checkout.stripe.com/mock'})
 }
 try{
  assert.equal((await request('access','customer',{...buy,amount:1})).status,400)
  assert.equal((await request('access','customer',buy)).status,200)
  assert.equal((await request('access','customer',{action:'verify'})).status,502)
  assert.equal((await request('workspace','customer')).status,403)
  amount=1900
  assert.equal((await request('access','customer',{action:'verify'})).status,200)
  assert.equal((await request('access','customer',{action:'verify'})).status,409)
  assert.equal((await request('workspace','customer')).status,200)
  assert.equal((await request('access','customer',buy)).status,409)
  const report=await (await request('launch?part=orders')).json()
  assert.equal(report.totals.gross,1900)
  assert.equal(report.totals.active,1)
  assert.equal(report.totals.orders,1)
  assert.equal(report.totals.pending,0)
  assert.equal((await activate('paused')).status,200)
  assert.equal((await request('workspace','customer')).status,403)
  assert.equal((await decision('rollback')).status,200)
  assert.equal((await status()).mode,'pilot')
  assert.equal((await status()).approved,false)
  assert.equal((await request('workspace','customer')).status,200)
  assert.equal((await request('workspace','stranger')).status,403)
  assert.equal((await activate('paid')).status,409)
  await put('platform/website-v1',{approval:null})
  assert.equal((await decision('rollback')).status,409)
  assert.equal((await request('workspace','customer')).status,403)
  assert.equal((await activate('paused')).status,200)
  assert.equal((await request('workspace','admin')).status,200)
 }finally{globalThis.fetch=before}
 console.log('Passed activation gates, invitation list, agreements, registration, simulated payment verification, duplicate protection, review invalidation and pause.')
}
{
 const call=(user,b,q='',env=adminEnv)=>app.fetch(new Request(same+'/api/support'+q,{method:b?'POST':'GET',headers:{origin:same,'content-type':'application/json','oai-authenticated-user-id':user,'oai-authenticated-user-email':user+'@example.com'},body:b?JSON.stringify(b):undefined}),env)
 const read=async(user,q='')=>(await call(user,null,q)).json()
 const queue=async user=>(await read(user,'?queue')).tickets
 const customer='customer20f',staff='support20f'
 const old=(await read('visitor17')).tickets[0]
 assert.equal(old.thread[1].message,'Received')
 assert.equal((await call(customer,null,'?queue')).status,403)
 const cfg={action:'settings',version:'',agents:[staff+'@example.com'],hours:4,urgent:1,email:false,articles:[{title:'Help',body:'Contact us.'}]}
 assert.equal((await call(staff,cfg)).status,403)
 assert.equal((await call('admin',{...cfg,email:true})).status,400)
 assert.equal((await call('admin',cfg)).status,200)
 assert.equal((await call('admin',cfg)).status,409)
 assert.equal((await call(customer,{action:'open',rev:'',topic:'Support',title:'Testing',message:'Private message'})).status,200)
 const ticket=async()=> (await queue('admin')).find(t=>t.title==='Testing')
 const update=async(u,body,env=adminEnv)=>{
  const {id,key,rev}=await ticket()
  return call(u,{id,key,rev,...body},'',env)
 }
 assert.equal((await queue(staff)).length,0)
 assert.equal((await update(staff,{action:'escalate'})).status,403)
 assert.equal((await update('admin',{action:'assign',agent:staff+'@example.com',priority:'Urgent'})).status,200)
 assert.equal((await queue(staff)).length,1)
 assert.equal((await update(staff,{action:'assign',agent:'',priority:'Urgent'})).status,403)
 const start=(await ticket()).time,clock=Date.now
 try{
  Date.now=()=>start+3600001
  assert.equal((await ticket()).escalated,true)
  assert.equal((await ticket()).late,true)
 }finally{Date.now=clock}
 assert.equal((await update('another20f',{action:'follow',message:'Other'})).status,403)
 assert.equal((await update(customer,{action:'rate',rating:5})).status,400)
 assert.equal((await update(staff,{action:'escalate'})).status,200)
 assert.equal((await update(customer,{action:'follow',message:'Additional detail'})).status,200)
 const env={...adminEnv,deployment:{host:'studio.example.com'},ALERT_FROM:'support@example.com',RESEND_API_KEY:'simulated',SUPPORT_EMAIL:'owner@example.com'}
 assert.equal((await call('admin',{...cfg,version:(await read('admin')).version,email:true},'',env)).status,200)
 const original=globalThis.fetch
 let sent
 try{
  globalThis.fetch=async(url,opt)=>{sent=JSON.parse(opt.body);return new Response('',{status:503})}
  const response=await update(staff,{action:'respond',status:'Closed',message:'Resolved privately'},env)
  assert.equal((await response.json()).notification,'Failed')
  assert.deepEqual(sent.to,[customer+'@example.com'])
  assert.ok(!sent.text.includes('privately'))
 }finally{globalThis.fetch=original}
 const mine=(await read(customer)).tickets[0]
 assert.equal(mine.thread.length,3)
 assert.equal(mine.events,undefined)
 assert.equal(mine.agent,undefined)
 assert.equal((await update(customer,{action:'rate',rating:5})).status,200)
 assert.equal((await update(customer,{action:'rate',rating:1})).status,400)
 assert.equal((await update(customer,{action:'follow',message:'Reopen please'})).status,200)
 assert.equal((await ticket()).status,'In review')
 assert.equal((await call('admin',{...cfg,version:(await read('admin')).version,agents:[]})).status,200)
 assert.equal((await call(staff,null,'?queue')).status,403)
 assert.equal((await update(staff,{action:'escalate'})).status,403)
 console.log('Passed support migration, isolation, staff revocation, deadlines, email failure handling, follow-up, reopening and rating checks.')
}
