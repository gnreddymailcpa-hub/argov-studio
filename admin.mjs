function isPlatformOwner(req,env){
 const email=req.headers.get('oai-authenticated-user-email')?.trim().toLowerCase()
 return Boolean(email&&req.headers.get('oai-authenticated-user-id')&&email===env.ARGOV_ADMIN_EMAIL?.trim().toLowerCase())
}
function audit(org,actor,action,detail){
 org.audit??=[]
 org.audit.unshift({time:Date.now(),actor,action,detail})
 org.audit.length=Math.min(org.audit.length,200)
}
function adminSummary(org,version){
 const month=new Date().toISOString().slice(0,7)
 return {branding:!!org.branding,agency:org.agency||'',delegateBrand:!!org.delegateBrand,setupRequest:org.setupRequest||null,id:org.id,name:org.name,version,plan:org.plan||'Pilot',suspended:!!org.suspended,
 used:org.month===month?org.used:0,limit:org.limit,seats:org.seats,month,
 pending:org.invites.filter(i=>i.expiry>Date.now()).length,
 members:org.members.map(({uid,email,role,suspended})=>({uid,email,role,suspended:!!suspended})),
 agentCount:org.data.agents.length,audit:org.audit||[],caps:org.caps}
}
async function adminRequest(req,env,json,allowedOrigin,isJSON){
 if(!isPlatformOwner(req,env))return json({error:'Platform owner access required.'},403)
 const db=env.BUCKET
 if(!db)return json({error:'Storage unavailable.'},503)
 const start=Date.now()
 try{
 if(req.method==='GET'){
 const cursor=new URL(req.url).searchParams.get('cursor')||undefined
 const list=await db.list({prefix:'organizations/',limit:20,cursor})
 const items=[]
 for(const item of list.objects){
 const obj=await db.get(item.key)
 if(obj)items.push(adminSummary(await obj.json(),obj.etag))
 }
 return json({items,next:list.truncated?list.cursor:null,elapsed:Date.now()-start,modelKey:!!env.OPENAI_API_KEY})
 }
 if(!allowedOrigin||!isJSON||req.method!=='POST')return json({error:'Invalid admin request.'},403)
 const raw=await req.text()
 if(raw.length>5000)return json({error:'Request too large.'},413)
 let b
 try{b=JSON.parse(raw)}catch{}
 if(!uuidPattern.test(b?.id))return json({error:'Invalid organization.'},400)
 const path='organizations/'+b.id,obj=await db.get(path)
 const conflict=()=>json({error:'Organization changed. Refresh and review before saving.'},409)
 if(!obj||obj.etag!==b.version)return conflict()
 const org=await obj.json(),actor=req.headers.get('oai-authenticated-user-email')
 let detail
 switch(b.action){
 case 'enterprise':{
 if(typeof b.branding!=='boolean'||typeof b.delegateBrand!=='boolean'||typeof b.agency!=='string'||(b.delegateBrand&&(!b.branding||!b.agency)))return json({error:'Choose an agency and enable branding before delegation.'},400)
 if(b.agency){
 if(!uuidPattern.test(b.agency)||b.agency===org.id)return json({error:'Invalid agency.'},400)
 const account=await db.get('organizations/'+b.agency)
 const agency=account&&await account.json()
 if(!agency||agency.suspended||agency.plan!=='Agency')return json({error:'Select an active Agency workspace.'},400)
 await db.put('agency-index/'+b.agency+'/'+org.id,'1')
 }
 org.branding=b.branding;org.agency=b.agency;org.delegateBrand=b.delegateBrand
 if(!org.branding)org.brand=null
 org.enterpriseRev=crypto.randomUUID()
 detail='Branding '+b.branding+' · Agency '+(b.agency||'none')+' · Delegated '+b.delegateBrand
 break
 }
 case 'review setup':{
 if(!org.setupRequest||!['In review','Needs information','Reviewed'].includes(b.status))return json({error:'Choose a valid setup request.'},400)
 org.setupRequest.status=b.status;org.enterpriseRev=crypto.randomUUID()
 detail=b.status;break
 }
 case 'plan':{
 if(!['Pilot','Free','Starter','Professional','Business','Agency','Enterprise'].includes(b.plan))return json({error:'Unknown plan.'},400)
 const min=org.members.length+org.invites.filter(i=>i.expiry>Date.now()).length
 if(!Number.isInteger(b.seats)||b.seats<min||b.seats>100||!Number.isInteger(b.limit)||b.limit<0||b.limit>1000000)return json({error:'Choose '+min+'–100 seats and 0–1,000,000 monthly requests.'},400)
 detail=(org.plan||'Pilot')+' → '+b.plan+' · Seats '+org.seats+' → '+b.seats+' · Requests '+org.limit+' → '+b.limit
 org.plan=b.plan;org.limit=b.limit;org.seats=b.seats;org.caps={seats:b.seats,limit:b.limit}
 break
 }
 case 'suspend':case 'reactivate':
 org.suspended=b.action==='suspend';detail=org.name;break
 case 'pause member':case 'restore member':case 'role':{
 const member=org.members.find(m=>m.uid===b.uid)
 if(!member||member.role==='Owner')return json({error:'Select a non-owner member.'},400)
 detail=member.email
 if(b.action==='role'){
 if(!['Editor','Viewer'].includes(b.role))return json({error:'Invalid member role.'},400)
 detail+=' · '+member.role+' → '+b.role;member.role=b.role
 }else member.suspended=b.action==='pause member'
 break
 }
 default:return json({error:'Unsupported action.'},400)
 }
 audit(org,actor,b.action,detail)
 const updated=await db.put(path,JSON.stringify(org),{onlyIf:{etagMatches:obj.etag}})
 return updated?json(adminSummary(org,updated.etag)):conflict()
 }catch{return json({error:'Storage request failed. Refresh to verify the current state.'},503)}
}
