// Amounts are integer nanodollars; rates are USD per million tokens.
const priceDefaults={input:0.4,cached:0.1,output:1.6,markup:0}
const policyDefaults={budget:null,credits:null,threshold:80,keys:'either',tokens:null}
const meterMonth=()=>new Date().toISOString().slice(0,7)
function newPeriod(){
 return {input:0,cached:0,output:0,byok:0,managed:0,charge:0,calls:0,errors:0,missing:0}
}
function ledgerFor(scope,name){
 return {scope,name,policy:{...policyDefaults},periods:{},pending:{},history:[],changes:[]}
}
function totals(ledger,month=meterMonth()){
 let p=ledger.periods[month]||newPeriod(),policy=ledger.policy
 const holds=Object.values(ledger.pending),active=holds.filter(h=>h.month===month)
 const held=active.reduce((n,h)=>n+h.cost,0),heldTokens=active.reduce((n,h)=>n+h.tokens,0),heldCredits=holds.reduce((n,h)=>n+h.charge,0)
 const warnings=[]
 for(const [label,value,limit] of [['Monthly spend',p.byok+p.managed+held,policy.budget],['Monthly tokens',p.input+p.output+heldTokens,policy.tokens]]){
 if(limit!==null&&value>=limit*policy.threshold/100)warnings.push(label+(value>=limit?' limit reached':' approaching limit'))
 }
 if(policy.credits!==null&&policy.credits<=heldCredits)warnings.push('Managed credits exhausted')
 if(holds.some(h=>Date.now()-h.time>180000))warnings.push('Unresolved usage · contact the platform owner')
 return {...p,held,heldTokens,heldCredits,warnings}
}
async function readMeter(db,path,empty){
 const o=await db.get(path)
 return {etag:o?.etag||'',value:o?await o.json():empty}
}
async function writeMeter(db,path,value,etag){
 return db.put(path,JSON.stringify(value),{onlyIf:etag?{etagMatches:etag}:{etagDoesNotMatch:'*'}})
}
async function mutateMeter(db,scope,name,update){
 for(let i=0;i<8;i++){
 const path='meter/'+scope
 const {value,etag}=await readMeter(db,path,ledgerFor(scope,name))
 const stop=update(value)
 if(stop)return stop
 if(await writeMeter(db,path,value,etag))return null
 }
 throw Error('Concurrent usage updates')
}
async function meterScope(req,env,identity){
 const org=new URL(req.url).searchParams.get('org')
 if(org===null)return {scope:'person-'+encodeURIComponent(identity),name:req.headers.get('oai-authenticated-user-email')||'Personal workspace'}
 if(!uuidPattern.test(org))return null
 const tenant=await (await env.BUCKET.get('organizations/'+org))?.json()
 const m=tenant?.members.find(item=>item.uid===identity)
 if(!m||m.role==='Viewer'||m.suspended||tenant.suspended)return null
 return {scope:'org-'+org,name:tenant.name}
}
function priceOf(r,input,cached,output){
 return Math.round(((input-cached)*r.input+cached*r.cached+output*r.output)*1000)
}
async function reserveUsage(req,env,identity,body,byok){
 const db=env.BUCKET
 if(!db)throw Error('Storage unavailable')
 const dest=await meterScope(req,env,identity)
 if(!dest)return {error:'Workspace access denied.',status:403}
 const rates=(await readMeter(db,'platform/pricing',priceDefaults)).value
 const {input,instructions,tools}=body
 const ceiling=Math.min(1047576,new TextEncoder().encode(JSON.stringify({input,instructions,tools})).length+2048+(Array.isArray(input)?input.length*128:0)+(tools?.length||0)*512)
 const cost=priceOf(rates,ceiling,0,1800)
 const id=crypto.randomUUID()
 const hold={time:Date.now(),month:meterMonth(),tokens:ceiling+1800,cost,charge:byok?0:Math.round(cost*(1+rates.markup/100)),byok,rates,agent:typeof body.agent==='string'?body.agent.slice(0,100):'Agent',kind:['Workflow','Team','Chat','Builder'].includes(body.kind)?body.kind:'Chat'}
 const blocked=await mutateMeter(db,dest.scope,dest.name,l=>{
 const p=l.policy,t=totals(l,hold.month)
 if(p.keys==='paused'||p.keys==='customer'&&!byok||p.keys==='managed'&&byok)return {error:'This API key type is disabled by the workspace policy.',status:403}
 if(p.budget!==null&&t.managed+t.byok+t.held+cost>p.budget)return {error:'Insufficient monthly budget for the maximum estimated request. Check AI costs.',status:402}
 if(p.tokens!==null&&t.input+t.output+t.heldTokens+hold.tokens>p.tokens)return {error:'Monthly token allowance cannot cover this request. Check AI costs.',status:402}
 if(!byok&&p.credits!==null&&p.credits<t.heldCredits+hold.charge)return {error:'Insufficient managed credits. Check AI costs.',status:402}
 if(Object.keys(l.pending).length>=100)return {error:'Too many outstanding requests.',status:503}
 const minute=Math.floor(Date.now()/60000)
 if(l.window?.minute!==minute)l.window={minute,count:0}
 if(l.window.count>=env.REQUEST_LIMIT)return {error:'Request limit reached. Wait for the next minute.',status:429}
 l.window.count++
 l.pending[id]=hold
 })
 return blocked||{...dest,id}
}
async function settleUsage(db,ticket,usage,state){
 await mutateMeter(db,ticket.scope,ticket.name,l=>{
 const h=l.pending[ticket.id]
 if(!h)return true
 const p=l.periods[h.month]??=newPeriod()
 let input=usage?.input_tokens,output=usage?.output_tokens,cached=usage?.input_tokens_details?.cached_tokens??0
 const valid=[input,output,cached].every(n=>Number.isSafeInteger(n)&&n>=0)&&cached<=input
 if(state==='cancelled'){delete l.pending[ticket.id];return}
 if(!valid){input=output=cached=0;if(state!=='Failed'){state='Unconfirmed';p.missing++}}
 const cost=priceOf(h.rates,input,cached,output),charge=h.byok?0:Math.round(cost*(1+h.rates.markup/100))
 p.calls++;p.input+=input;p.cached+=cached;p.output+=output;p.charge+=charge
 p[h.byok?'byok':'managed']+=cost
 if(state==='Failed')p.errors++
 if(l.policy.credits!==null)l.policy.credits-=charge
 if(state!=='Unconfirmed')delete l.pending[ticket.id]
 l.history.unshift({id:ticket.id,time:h.time,agent:h.agent,kind:h.kind,byok:h.byok,input,cached,output,cost,charge,state})
 l.history=l.history.slice(0,200)
 })
}
function validMeterScope(scope){return typeof scope==='string'&&/^(org|person)-[a-zA-Z0-9%_.~@-]{1,300}$/.test(scope)}
async function meterAPI(req,env,json,identity,origin,isJSON){
 const db=env.BUCKET,url=new URL(req.url),admin=url.pathname==='/api/cost-admin'
 if(!identity||admin&&!isPlatformOwner(req,env))return json({error:'Access denied.'},403)
 if(!db)return json({error:'Meter storage unavailable.'},503)
 try{
 const pricing=await readMeter(db,'platform/pricing',priceDefaults)
 if(req.method==='GET'){
 if(admin&&url.searchParams.has('list')){
 const list=await db.list({prefix:'meter/',limit:25,cursor:url.searchParams.get('cursor')||undefined})
 const items=[]
 for(const {key} of list.objects){
 const l=await (await db.get(key)).json()
 items.push({name:l.name,scope:l.scope,...totals(l)})
 }
 return json({items,next:list.truncated?list.cursor:null})
 }
 let dest
 if(admin){
 const scope=url.searchParams.get('scope')
 if(!validMeterScope(scope))return json({error:'Choose a workspace.'},400)
 dest={scope,name:'Workspace'}
 if(scope.startsWith('org-')){
 const o=await db.get('organizations/'+scope.slice(4))
 if(!o)return json({error:'Unknown organization.'},404)
 dest.name=(await o.json()).name
 }
 }else dest=await meterScope(req,env,identity)
 if(!dest)return json({error:'Access denied.'},403)
 const {etag,value:l}=await readMeter(db,'meter/'+dest.scope,ledgerFor(dest.scope,dest.name))
 const report={name:l.name,month:meterMonth(),policy:l.policy,pricing:pricing.value,usage:totals(l),history:l.history,periods:l.periods}
 if(isPlatformOwner(req,env))Object.assign(report,{etag,priceVersion:pricing.etag,changes:l.changes,pending:l.pending,scope:l.scope})
 return json(report)
 }
 if(!admin||req.method!=='POST'||!origin||!isJSON)return json({error:'Access denied.'},403)
 const b=await req.json(),conflict=()=>json({error:'Usage or settings changed. Refresh before retrying.'},409)
 if(b.action==='prices'){
 let {input,cached,output,markup}=b
 if(![input,cached,output,markup].every(v=>Number.isFinite(v)&&v>=0&&v<=1000)||cached>input||!input||!output)return json({error:'Check rates and markup. Cached rate must not exceed input.'},400)
 if(b.version!==pricing.etag)return conflict()
 return await writeMeter(db,'platform/pricing',{input,cached,output,markup},pricing.etag)?json({ok:true}):conflict()
 }
 if(!validMeterScope(b.scope))return json({error:'Invalid scope.'},400)
 const path='meter/'+b.scope
 let {etag,value:l}=await readMeter(db,path,null)
 if(etag!==b.version)return conflict()
 if(!l){
 if(b.scope==='person-'+encodeURIComponent(identity))l=ledgerFor(b.scope,req.headers.get('oai-authenticated-user-email'))
 else {
 if(!b.scope.startsWith('org-'))return json({error:'Unknown account.'},400)
 const o=await db.get('organizations/'+b.scope.slice(4))
 if(!o)return json({error:'Unknown organization.'},404)
 l=ledgerFor(b.scope,(await o.json()).name)
 }
 }
 if(b.action==='policy'){
 let {budget,credits,tokens,threshold,keys}=b
 if(![budget,credits,tokens].every(v=>v===null||Number.isSafeInteger(v)&&v>=0&&v<=1e15)||!Number.isInteger(threshold)||threshold<1||threshold>100||!['either','managed','customer','paused'].includes(keys))return json({error:'Invalid policy. Check caps, balance and alert percentage.'},400)
 if(Object.keys(l.pending).length&&credits!==l.policy.credits)return json({error:'Wait for pending calls before changing credits.'},409)
 l.policy={budget,credits,tokens,threshold,keys}
 }else if(b.action==='release'&&Object.hasOwn(l.pending,b.id)&&Date.now()-l.pending[b.id].time>180000){
 delete l.pending[b.id]
 }else return json({error:'Invalid update or reservation still active.'},400)
 l.changes.unshift({time:Date.now(),action:b.action,policy:l.policy,id:b.id});l.changes=l.changes.slice(0,50)
 return await writeMeter(db,path,l,etag)?json({ok:true}):conflict()
 }catch{return json({error:'Meter unavailable. Refresh before making changes.'},503)}
}
