const safetyDefaults={pauseAI:false,pauseExternal:false,perMinute:30,idle:15,contact:'',retention:0}
async function secureOwner(req,env){
 if(!isPlatformOwner(req,env))return env
 const uid=req.headers.get('oai-authenticated-user-id'),db=env.BUCKET
 if(!db)return {...env,ARGOV_ADMIN_EMAIL:null}
 const path='platform/owner-identity'
 let record=await db.get(path)
 if(!record){
 const first=await db.put(path,JSON.stringify({uid}),{onlyIf:{etagDoesNotMatch:'*'}})
 if(first)return env
 record=await db.get(path)
 }
 return record&&(await record.json()).uid===uid?env:{...env,ARGOV_ADMIN_EMAIL:null}
}
async function securityApi(req,env,json,uid){
 const admin=isPlatformOwner(req,env),db=env.BUCKET
 const path='platform/security-v1'
 const {etag,value:v}=await readMeter(db,path,{policy:safetyDefaults,requests:[],events:[]})
 if(v.policy.retention>0)v.requests=v.requests.filter(t=>t.status!=='Closed'||t.updated>Date.now()-v.policy.retention*86400000)
 if(req.method==='GET'){
 const requests=v.requests.filter(t=>admin||t.uid===uid).map(({uid,...rest})=>rest)
 return json({admin,version:etag,policy:v.policy,requests,events:admin?v.events:[]})
 }
 const raw=await req.text()
 if(req.method!=='POST'||raw.length>5000)return json({error:'Invalid request.'},400)
 let b
 try{b=JSON.parse(raw)}catch{return json({error:'Invalid JSON.'},400)}
 const actor=req.headers.get('oai-authenticated-user-email')||uid
 let event
 if(b?.action==='request'){
 if(!['Access','Correction','Deletion','Restriction','Portability','Objection','Withdraw consent','Grievance'].includes(b.kind)||typeof b.note!=='string'||b.note.length>500)return json({error:'Choose a request type and use up to 500 characters.'},400)
 if(v.requests.filter(t=>t.uid===uid&&t.status!=='Closed').length>=5)return json({error:'Five open requests already exist.'},429)
 v.requests.unshift({uid,email:actor,time:Date.now(),id:crypto.randomUUID(),kind:b.kind,note:b.note,status:'Received'})
 }else{
 if(!admin)return json({error:'Owner access required.'},403)
 if(b.action==='policy'){
 let {pauseAI,pauseExternal,perMinute,idle,contact,retention=0}=b
 if(!Number.isInteger(retention)||retention<0||retention>3650)return json({error:'Check closed request retention days.'},400)
 if(typeof pauseAI!=='boolean'||typeof pauseExternal!=='boolean'||!Number.isInteger(perMinute)||perMinute<1||perMinute>300||!Number.isInteger(idle)||idle<1||idle>120||typeof contact!=='string'||contact.length>150||contact&&!/^\S+@\S+\.\S+$/.test(contact))return json({error:'Check policy values.'},400)
 v.policy={pauseAI,pauseExternal,perMinute,idle,contact,retention}
 event={action:'Policy updated',policy:v.policy}
 }else if(b.action==='resolve'){
 const t=v.requests.find(x=>x.id===b.id)
 if(!t||!['In review','Closed'].includes(b.status)||typeof b.response!=='string'||!b.response.trim()||b.response.length>500)return json({error:'Provide a response of 1–500 characters.'},400)
 Object.assign(t,{response:b.response,status:b.status,updated:Date.now()})
 event={action:'Privacy request '+t.status,id:t.id}
 }else return json({error:'Unknown action.'},400)
 }
 if(event){v.events.unshift({...event,time:Date.now(),actor});v.events=v.events.slice(0,200)}
 if(b.version!==etag||!await writeMeter(db,path,v,etag))return json({error:'Record changed. Refresh before continuing.'},409)
 return json({ok:true})
}
async function guardRequest(req,env){
 const url=new URL(req.url),path=url.pathname,uid=req.headers.get('oai-authenticated-user-id')
 const json=(o,status=200)=>Response.json(o,{status,headers:{'Cache-Control':'no-store','X-Content-Type-Options':'nosniff'}})
 if(!path.startsWith('/api/'))return studioRequest(req,env)
 if(!uid)return json({error:'Sign in again.'},401)
 if(!['GET','POST','PUT'].includes(req.method))return json({error:'Method unavailable.'},405)
 if(req.method!=='GET'){
 if(req.headers.get('origin')!==url.origin||req.headers.get('content-type')?.split(';')[0].trim()!=='application/json')return json({error:'Invalid request origin or format.'},403)
 const max=path==='/api/workspace'?32000000:500000
 if(Number(req.headers.get('content-length'))>max)return json({error:'Request too large.'},413)
 }
 if(!env.BUCKET)return json({error:'Private storage unavailable.'},503)
 env=await secureOwner(req,env)
 if(path==='/api/operations')return operationsAPI(req,env,json)
 if(!isPlatformOwner(req,env)){
  const policy=await (await env.BUCKET.get(opsKey))?.json()
  if(policy?.maintenance)return json({error:'Studio is under maintenance. Please try again later.'},503)
 }
 if(path==='/api/launch')return launchReport(req,env,json)
 if(path==='/api/manual'){
  const admin=url.searchParams.get('role')==='admin'
  const audit=url.searchParams.get('role')==='audit'
  if((admin||audit)&&!isPlatformOwner(req,env))return json({error:'Owner access required.'},403)
  if(req.method!=='GET')return json({error:'Use GET.'},405)
  return new Response(audit?manuals.audit:admin?manuals.admin:manuals.customer,{headers:{'Content-Type':'text/plain; charset=utf-8','Cache-Control':'private, no-store','X-Content-Type-Options':'nosniff'}})
 }
 if(path==='/api/activation')return activationAPI(req,env,json)
 if(path==='/api/access'&&isPlatformOwner(req,env))return json({mode:'preview'})
 if(!isPlatformOwner(req,env)&&!['/api/legal','/api/security'].includes(path)){
  const denied=await customerGate(req,env,json,uid,path)
  if(denied)return denied
 }
 if(path==='/api/support')return supportAPI(req,env,json,uid)
 if(path==='/api/enterprise')return enterpriseAPI(req,env,json,uid)
 if(path==='/api/website')return websiteAPI(req,env,json,uid)
 if(path==='/api/legal')return legalAPI(req,env,json,uid)
 if(path==='/api/security')return securityApi(req,env,json,uid)
 if(['/api/run','/api/providers','/api/external-check'].includes(path)){
 const {value}=await readMeter(env.BUCKET,'platform/security-v1',{policy:safetyDefaults})
 const policy=value.policy
 if(path==='/api/run'){
 if(policy.pauseAI)return json({error:'AI runs are paused by the administrator.'},403)
 env={...env,BUCKET:env.BUCKET,REQUEST_LIMIT:policy.perMinute}
 }else if(path==='/api/external-check'){
 if(policy.pauseExternal||!await meterScope(req,env,uid))return json({error:'External requests unavailable.'},403)
 return json({ok:true})
 }else if(policy.pauseExternal&&req.method==='POST'){
 const b=await req.clone().json().catch(()=>null)
 if(b?.action!=='configure'||!isPlatformOwner(req,env))return json({error:'Provider calls are paused.'},403)
 }
 }
 return studioRequest(req,env)
}
export default {async fetch(req,env){
 try{return await guardRequest(req,env)}catch{return Response.json({error:'Request not confirmed. Refresh to check state.'},{status:503,headers:{'Cache-Control':'no-store'}})}
}}
