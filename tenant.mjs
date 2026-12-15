const uuidPattern=/^[a-f0-9]{8}-(?:[a-f0-9]{4}-){3}[a-f0-9]{12}$/
async function tenantRequest(req,env,json,identity,allowedOrigin,isJSON,charge=false){
 if(!identity)return json({error:'Sign in to continue.'},401)
 const bucket=env.BUCKET
 if(!bucket)return json({error:'Cloud storage unavailable.'},503)
 const url=new URL(req.url),id=url.searchParams.get('org'),email=(req.headers.get('oai-authenticated-user-email')||'').trim().toLowerCase()
 const prefix='memberships/'+encodeURIComponent(identity)+'/'
 const forbidden=()=>json({error:'Organization access denied.'},403)
 const bad=error=>json({error},400)
 const month=new Date().toISOString().slice(0,7)
 try{
 let body={}
 if(req.method!=='GET'&&!charge){
 if(!allowedOrigin||!isJSON)return forbidden()
 const raw=await req.text()
 if(raw.length>8000000)return json({error:'Workspace exceeds the size limit.'},413)
 try{body=JSON.parse(raw)}catch{return bad('Invalid request.')}
 if(!body||typeof body!=='object')return bad('Invalid request.')
 }
 if(!id){
 if(url.pathname!=='/api/organizations'||charge)return forbidden()
 if(req.method==='GET'){
 let result=[],cursor
 do{
 let list=await bucket.list({prefix,cursor,include:['customMetadata']})
 for(const item of list.objects)result.push({id:item.key.slice(prefix.length),name:item.customMetadata?.name||'Workspace'})
 cursor=list.truncated?list.cursor:null
 }while(cursor)
 return json({organizations:result})
 }
 if(req.method!=='POST'||body.action!=='create'||!email)return forbidden()
 const name=String(body.name||'').trim()
 if(!name||name.length>80)return bad('Use a name of 1–80 characters.')
 const org={id:crypto.randomUUID(),name,members:[{uid:identity,email,role:'Owner'}],invites:[],version:crypto.randomUUID(),data:{agents:[]},month,used:0,limit:500,seats:10}
 audit(org,email,"create",name)
 const saved=await bucket.put('organizations/'+org.id,JSON.stringify(org),{onlyIf:{etagDoesNotMatch:'*'}})
 if(!saved)return json({error:'Create failed. Retry.'},409)
 await bucket.put(prefix+org.id,'1',{customMetadata:{name}})
 return json({id:org.id})
 }
 if(!uuidPattern.test(id))return forbidden()
 const file='organizations/'+id
 for(let attempt=0;attempt<6;attempt++){
 const object=await bucket.get(file)
 if(!object)return forbidden()
 const org=await object.json(),member=org.members.find(m=>m.uid===identity)
 const joining=url.pathname==='/api/organizations'&&req.method==='POST'&&body.action==='join'
 if(!member&&!joining)return forbidden()
 if(org.suspended||member?.suspended)return json({error:'Organization access is suspended.'},403)
 const owner=member?.role==='Owner',viewer=member?.role==='Viewer'
 org.invites=org.invites.filter(inv=>inv.expiry>Date.now())
 if(org.month!==month){org.used=0;org.month=month}
 const info={brand:org.branding?org.brand||null:null,ownerPublish:!!org.governance?.ownerPublish,plan:org.plan||"Pilot",caps:org.caps,name:org.name,role:member?.role,used:org.used,limit:org.limit,seats:org.seats,count:org.members.length,month}
 if(owner)Object.assign(info,{members:org.members,invites:org.invites.map(({email,role,expiry})=>({email,role,expiry}))})
 let answer={ok:true}
 if(charge){
 if(viewer)return forbidden()
 if(org.used>=org.limit)return json({error:'Organization monthly AI request limit reached.'},429)
 org.used++
 }else if(url.pathname==='/api/workspace'){
 if(req.method==='GET'){
 const data=viewer?{agents:org.data.agents.map(a=>({nameInput:a.nameInput,published:!!a.published}))}:org.data
 return json({account:email,organization:info,version:org.version,data})
 }
 if(viewer||req.method!=='PUT')return forbidden()
 if(body.version!==org.version)return json({error:'Workspace changed. Back up your edits and reload.'},409)
 const d=body.data
 if(!Array.isArray(d?.agents)||!d.agents.every(a=>typeof a?.nameInput==='string'&&typeof a.goal==='string'&&Array.isArray(a.steps))||['teams','docs','logs','custom','events'].some(k=>d[k]!==undefined&&!Array.isArray(d[k])))return bad('Invalid workspace data.')
 if(!owner&&org.governance?.ownerPublish&&snapshots(d)!==snapshots(org.data))return json({error:'Only an owner can change published snapshots.'},403)
 org.data=d;org.version=crypto.randomUUID();answer={version:org.version}
 }else if(req.method==='GET')return json(info)
 else if(req.method==='POST'){
 if(joining){
 const inv=org.invites.find(i=>i.code===body.code&&i.email===email)
 if(!inv||member||!inviteAllowed(org,email))return forbidden()
 if(org.members.length>=org.seats)return bad('Seat limit reached.')
 org.members.push({uid:identity,email,role:inv.role})
 org.invites=org.invites.filter(i=>i!==inv)
 }else{
 if(!owner)return forbidden()
 const address=String(body.email||'').trim().toLowerCase()
 const role=body.role
 if(body.action==='limits'){
 if(org.caps&&(body.seats>org.caps.seats||body.limit>org.caps.limit))return bad('Requested limits exceed the assigned plan.')
 if(!Number.isInteger(body.limit)||body.limit<0||body.limit>1000000||!Number.isInteger(body.seats)||body.seats<org.members.length+org.invites.length||body.seats>100)return bad('Choose 0–1,000,000 calls and up to 100 seats, including pending invites.')
 org.limit=body.limit;org.seats=body.seats
 }else if(body.action==='invite'){
 if(!inviteAllowed(org,address))return bad('This email domain is outside the invitation policy.')
 if(!['Viewer','Editor'].includes(role)||!/^\S+@\S+\.\S+$/.test(address)||address.length>254||org.members.some(m=>m.email===address))return bad('Enter a valid new member and role.')
 org.invites=org.invites.filter(i=>i.email!==address)
 if(org.members.length+org.invites.length>=org.seats)return bad('No free seats. Adjust limits first.')
 const code=crypto.randomUUID()
 org.invites.push({email:address,role,code,expiry:Date.now()+604800000})
 answer={code:id+'.'+code}
 }else if(body.action==='revoke')org.invites=org.invites.filter(i=>i.email!==address)
 else{
 const m=org.members.find(m=>m.uid===body.uid)
 if(!m||m.role==='Owner')return forbidden()
 if(body.action==='remove')org.members=org.members.filter(item=>item!==m)
 else if(body.action==='role'&&['Viewer','Editor'].includes(role))m.role=role
 else return bad('Invalid membership change.')
 }
 }
 }else return forbidden()
 if(!charge&&url.pathname==='/api/organizations'&&req.method==='POST'){
 const target=org.members.find(m=>m.uid===body.uid)?.email
 const detail=body.action==='limits'?org.seats+' seats · '+org.limit+' requests':String(target||body.email||body.uid||email).slice(0,254)
 audit(org,email,body.action,detail)
 }
 if(await bucket.put(file,JSON.stringify(org),{onlyIf:{etagMatches:object.etag}})){
 if(joining)await bucket.put(prefix+id,'1',{customMetadata:{name:org.name}})
 if(body.action==='remove'&&url.pathname==='/api/organizations')await bucket.delete('memberships/'+encodeURIComponent(body.uid)+'/'+id)
 return charge?null:json(answer)
 }
 }
 return json({error:'Concurrent updates. Reload and try again.'},409)
 }catch{return json({error:'Organization storage unavailable. Check changes before retrying.'},503)}
}
