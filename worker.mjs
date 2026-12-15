async function studioRequest(req,env){
if(new URL(req.url).pathname==='/api/deployment')return deploymentAPI(req,env)
const path=new URL(req.url).pathname
const allowedOrigin=req.headers.get('origin')===new URL(req.url).origin
const identity=req.headers.get('oai-authenticated-user-id')
const isJSON=req.headers.get('content-type')?.split(';')[0].trim()==='application/json'
const json=(o,status=200)=>Response.json(o,{status,headers:{'Cache-Control':'no-store','X-Content-Type-Options':'nosniff'}})
if(path==='/api/release'||path==='/api/deployment-guide'){
 if(!isPlatformOwner(req,env)||!RELEASE||req.method!=='GET')return json({error:'Unavailable'},403)
 const guide=path.endsWith('guide')
 return new Response(guide?RELEASE.guide:Uint8Array.from(atob(RELEASE.base64),c=>c.charCodeAt(0)),{headers:{
 'Content-Type':guide?'text/plain; charset=utf-8':'application/zip',
 'Content-Disposition':guide?'inline':'attachment; filename="argov-studio-1.9.1.zip"',
 'Cache-Control':'private, no-store','X-Content-Type-Options':'nosniff'}})
}
if(path==='/api/market')return marketAPI(req,env,json,identity,allowedOrigin,isJSON)
if(path==='/api/billing')return billingAPI(req,env,json,identity,allowedOrigin,isJSON)
if(path==='/api/costs'||path==='/api/cost-admin')return meterAPI(req,env,json,identity,allowedOrigin,isJSON)
if(path==='/api/providers')return providerAPI(req,env,json,identity,allowedOrigin,isJSON)
if(path==='/api/admin')return adminRequest(req,env,json,allowedOrigin,isJSON)
const scoped=new URL(req.url).searchParams.has('org')
if(path==='/api/organizations'||(scoped&&path==='/api/workspace'))return tenantRequest(req,env,json,identity,allowedOrigin,isJSON)
if(path==='/api/workspace'){
 const owner=identity
 if(!owner)return json({error:'Sign in to access your workspace.'},401)
 const bucket=env.BUCKET, file='accounts/'+encodeURIComponent(owner)+'/studio.json'
 if(!bucket)return json({error:'Cloud storage unavailable.'},503)
 try{
 if(req.method==='GET'){
 const obj=await bucket.get(file)
 return json({admin:isPlatformOwner(req,env),release:isPlatformOwner(req,env)?RELEASE?.digest:null,account:req.headers.get('oai-authenticated-user-email')||'ChatGPT account',version:obj?.etag||'',data:obj?await obj.json():null})
 }
 if(req.method!=='PUT'||!allowedOrigin||!isJSON)return json({error:'Invalid workspace request.'},403)
 const raw=await req.text()
 if(raw.length>8000000)return json({error:'Workspace too large. Reduce stored content.'},413)
 let payload
 try{payload=JSON.parse(raw)}catch{return json({error:'Malformed workspace request.'},400)}
 const {version,data}=payload||{}
 if(['logs','teams','events','docs','custom'].some(k=>data?.[k]!==undefined&&!Array.isArray(data[k])))return json({error:'Invalid workspace collections.'},400)
 if(typeof version!=='string'||!Array.isArray(data?.agents))return json({error:'Invalid workspace.'},400)
 const obj=await bucket.put(file,JSON.stringify(data),{onlyIf:version?{etagMatches:version}:{etagDoesNotMatch:'*'}})
 return obj?json({version:obj.etag}):json({error:'Another tab saved changes. Download your edits before reloading.'},409)
 }catch{return json({error:'Cloud storage unavailable. Retry shortly.'},503)}
}
if(path==='/api/status')return json({ready:!!env.OPENAI_API_KEY})
if(path!=='/api/run'){
 if(path.startsWith('/api/'))return json({error:'Unknown API route.'},404)
 const welcome=path==='/support'||path==='/support/'||path==='/welcome'||path==='/welcome/'
 return new Response(welcome?WELCOME:HTML,{headers:{
 'Content-Type':'text/html;charset=utf-8','Referrer-Policy':'no-referrer','Cache-Control':'no-store',
 'X-Content-Type-Options':'nosniff','Permissions-Policy':'camera=(), microphone=(), geolocation=()',
 'Content-Security-Policy':"default-src 'self'; img-src 'self' data:; script-src 'sha256-"+(welcome?WELCOME_HASH:SCRIPT_HASH)+"'; style-src 'self' 'unsafe-inline'; connect-src 'self' https:; object-src 'none'; base-uri 'none'; frame-ancestors 'self' https://chatgpt.com https://*.chatgpt.com; worker-src 'none'; form-action 'self'"
 }})
}
if(!identity)return json({error:'Sign in again to run an agent.'},401)
if(req.method!=='POST'||!isJSON||!allowedOrigin)return json({error:'Invalid request'},403)
try{
const raw=await req.text()
if(raw.length>100000)return json({error:'Shorten your notes or clear the chat.'},413)
let body
try{body=JSON.parse(raw)}catch{return json({error:'Invalid JSON.'},400)}
let {input,instructions,key,tools=[]}=body||{}
const validInput=typeof input==='string'?input.trim().length>0:Array.isArray(input)&&input.length>0&&input.every(m=>m&&typeof m==='object'&&((['user','assistant'].includes(m.role)&&typeof m.content==='string'&&!m.type)||(m.type==='function_call'&&typeof m.arguments==='string')||(m.type==='function_call_output'&&typeof m.output==='string')))
if(!validInput||!Array.isArray(tools)||tools.length>32||tools.some(t=>t?.type!=='function'||typeof t.name!=='string')||(key!=null&&typeof key!=='string')||(instructions!=null&&typeof instructions!=='string'))return json({error:'Invalid agent request.'},400)
const byok=!!key
key=key||env.OPENAI_API_KEY
if(!key)return json({error:'Connect your API key.'},401)
let ticket
try{ticket=await reserveUsage(req,env,identity,body,byok)}catch{return json({error:'Usage controls unavailable. No AI request sent.'},503)}
if(ticket.error)return json({error:ticket.error},ticket.status)
if(scoped){
 const denied=await tenantRequest(req,env,json,identity,allowedOrigin,isJSON,true)
 if(denied){await settleUsage(env.BUCKET,ticket,null,'cancelled');return denied}
}
try{
let r=await fetch('https://api.openai.com/v1/responses',{signal:AbortSignal.timeout(50000),method:'POST',headers:{Authorization:'Bearer '+key,'Content-Type':'application/json'},body:JSON.stringify({model:'gpt-4.1-mini',instructions,input,tools:tools.filter(t=>t.type==="function"),parallel_tool_calls:false,store:false,max_output_tokens:1800})})
if(!r.ok){await settleUsage(env.BUCKET,ticket,null,'Failed');return json({error:r.status===401?'Check your OpenAI API key.':r.status===429?'Check your API billing or rate limit.':'OpenAI request failed ('+r.status+').'},r.status)}
const {output,usage}=await r.json()
await settleUsage(env.BUCKET,ticket,usage,'Completed')
let call=output.find(x=>x.type==='function_call')
if(call)return json({call})
let text=output.flatMap(x=>x.content||[]).map(x=>x.text).filter(Boolean).join('\n')
return text?json({text}):json({error:'No text returned.'},502)
}catch(e){
 try{await settleUsage(env.BUCKET,ticket,null,'Unconfirmed')}catch{}
 return e.name==='TimeoutError'?json({error:'Model timed out. Check progress before retrying.'},504):json({error:'Request not confirmed. Check AI costs before retrying.'},502)}
}catch{return json({error:'Request processing failed.'},500)}
}
async function deploymentAPI(req,env){
 const reply=(data,status=200)=>Response.json(data,{status,headers:{'Cache-Control':'private, no-store'}})
 const fail=(error,status=400)=>reply({error},status)
 if(!isPlatformOwner(req,env))return fail('Owner access required.',403)
 const db=env.BUCKET,local=env.deployment
 const key='platform/deployment/1.9.1'
 const obj=await db.get(key)
 let version=obj?.etag||''
 const state=obj?await obj.json():{host:local?.host||'',team:'',checks:[],approved:null,history:[]}
 const status=()=>reply({...state,version,benchmark:local?null:RELEASE?.baseline,release:'1.9.1',local:local?.status()||null,checked:Date.now()})
 if(req.method==='GET')return status()
 if(req.method!=='POST')return fail('Use POST.',405)
 const body=await req.text()
 if(body.length>2048)return fail('Request too large.',413)
 let b
 try{b=JSON.parse(body)}catch{return fail('Invalid request.')}
 if(b?.version!==version)return fail('Plan changed. Refresh before editing.',409)
 const now=Date.now()
 let event
 if(b.action==='snapshot'){
  if(!local)return fail('Run backups on the installed server.',409)
  try{await local.snapshot()}catch{return fail('Backup failed. Check available disk space and volume permissions.',503)}
  return status()
 }else if(b.action==='setup'){
  const label=/^[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?$/
  if(typeof b.host!=='string'||b.host.length>253||!b.host.includes('.')||!b.host.split('.').every(v=>label.test(v))||!/[a-z]$/.test(b.host))return fail('Enter a hostname like studio.company.com without https or a path.')
  if(local&&b.host!==local.host)return fail('Change ARGOV_HOST on the server and redeploy first.')
  if(typeof b.team!=='string'||!label.test(b.team)||local&&b.team!==local.team)return fail('Use the Cloudflare team slug configured for this server.')
  if(state.team===b.team&&state.host===b.host)return status()
  Object.assign(state,{host:b.host,team:b.team,checks:[]})
  event='Configuration saved · checks reset'
 }else if(b.action==='check'){
  if(!state.team||!Number.isInteger(b.id)||b.id<0||b.id>=8||typeof b.done!=='boolean')return fail('Save setup before reviewing checks.')
  state.checks=state.checks.filter(i=>i!==b.id)
  if(b.done)state.checks.push(b.id)
  event='Check '+(b.id+1)+(b.done?' confirmed':' reopened')
 }else if(b.action==='approve'){
  if(!state.team||state.checks.length!==8||local&&(!local.status().ready||local.host!==state.host||local.team!==state.team))return fail('Complete every check and verify the configuration first.',409)
  state.approved=now
  event='Owner approved release review'
 }else if(b.action==='revoke')event='Approval withdrawn'
 else return fail('Unknown action.')
 if(b.action!=='approve')state.approved=null
 state.history=[{time:now,event},...state.history].slice(0,30)
 const written=await db.put(key,JSON.stringify(state),{onlyIf:version?{etagMatches:version}:{etagDoesNotMatch:'*'}})
 if(!written)return fail('Plan changed. Refresh before editing.',409)
 version=written.etag
 return status()
}

async function operationsAPI(req,env,json){
 if(!isPlatformOwner(req,env))return json({error:'Owner access required.'},403)
 const {etag,value:s}=await readMeter(env.BUCKET,opsKey,{...opsDefaults})
 const monitor=env.monitor
 const ready=monitor?.channels||{email:false,webhook:false}
 const view=version=>json({...s,version,ready,live:monitor?.status()||null})
 if(req.method==='GET')return view(etag)
 if(req.method!=='POST')return json({error:'Use POST.'},405)
 const text=await req.text()
 const bad=error=>json({error},400)
 if(text.length>2048)return bad('Input too long.')
 let b
 try{b=JSON.parse(text)}catch{return bad('Invalid input.')}
 const stale=()=>json({error:'Operations changed. Refresh before editing.'},409)
 if(b?.version!==etag)return stale()
 if(b.action==='configure'){
  for(const [name,min,max] of [['hours',1,168],['minDisk',1,10000],['maxMemory',64,65536],['maxLatency',1,60000]]){
   if(!Number.isInteger(b[name])||b[name]<min||b[name]>max)return bad(name+' must be a whole number from '+min+' to '+max+'.')
   s[name]=b[name]
  }
  for(const name of ['email','webhook']){
   if(typeof b[name]!=='boolean'||b[name]&&!ready[name])return bad('Configure notification credentials on the server first.')
   s[name]=b[name]
  }
  opsEvent(s,'Monitoring settings saved')
 }else if(b.action==='maintenance'&&typeof b.enabled==='boolean'){
  s.maintenance=b.enabled
  opsEvent(s,b.enabled?'Maintenance started':'Maintenance ended')
 }else if(b.action==='open'){
  const title=typeof b.title==='string'?b.title.trim():''
  if(!title||title.length>100)return bad('Enter an incident title up to 100 characters.')
  if(s.incidents.filter(i=>i.status!=='Resolved').length>=30)return bad('Resolve older incidents first.')
  opsOpen(s,title)
 }else if(['ack','resolve'].includes(b.action)){
  const item=s.incidents.find(i=>i.id===b.id)
  if(!item||item.status==='Resolved'||b.action==='ack'&&item.status!=='Open')return bad('Check incident status.')
  if(item.automatic&&b.action==='resolve')return bad('Monitor resolves this incident when the condition clears.')
  item.status=b.action==='ack'?'Acknowledged':'Resolved'
  item.updated=Date.now()
  opsEvent(s,item.status+' · '+item.title)
 }else if(b.action==='drill'&&monitor){
  try{await monitor.drill()}catch{return json({error:'Recovery check failed. Check the latest snapshot and free disk space.'},503)}
  return view(etag)
 }else return bad('Action unavailable.')
 const stored=await writeMeter(env.BUCKET,opsKey,s,etag)
 return stored?view(stored.etag):stale()
}
