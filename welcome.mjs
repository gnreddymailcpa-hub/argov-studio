const websiteDefaults={
 headline:'Build an AI agent for your team.',
 intro:'Describe the job, add your knowledge and review the results. Start from a working example without writing code.',
 help:'Start with a template, edit its instructions and try a sample request. Check the output before publishing a version in Studio.',
 contact:'Tell us about your team and the workflow you want to improve.'
}
const websiteExamples=[
 {name:'Support assistant',goal:'Draft a reply using the returns policy.',steps:['Identify the purchased item','Check the return window','Draft a reply for approval'],notes:'Unused items can be returned within 30 days.',sample:'Can I return an unused item after 12 days?',answer:'Yes, your unused item is within the 30-day return window. Please share your order number so we can check the next step.'},
 {name:'Sales assistant',goal:'Qualify a new lead and suggest a next step.',steps:['Identify team size','Find the main requirement','Draft a follow-up'],notes:'Ask about the approval process before recommending a plan.',sample:'Our team of 12 wants to automate onboarding.',answer:'Thanks for sharing your team size. Which onboarding task takes the most time, and who needs to review it before it runs?'},
 {name:'Research assistant',goal:'Summarize evidence and identify missing information.',steps:['Extract the observations','Compare the numbers','Flag missing evidence'],notes:'Use only the facts supplied.',sample:'Trial signups rose from 40 to 60 after a redesign. Did the redesign work?',answer:'Signups rose 50%. We need traffic and conversion data for both periods before attributing the change to the redesign.'}
]
async function websiteAPI(req,env,json,uid){
 const db=env.BUCKET,owner=isPlatformOwner(req,env),account=req.headers.get('oai-authenticated-user-email')||uid
 const configKey='platform/website-v1',profileKey='website/users/'+encodeURIComponent(uid)
 const {value:site,etag}=await readMeter(db,configKey,{copy:websiteDefaults,approval:null})
 const {value:bill,etag:pricing}=await readMeter(db,'platform/billing-test',billingDefaults)
 const {value:profile,etag:rev}=await readMeter(db,profileKey,null)
 const fail=(error,status=400)=>json({error},status)
 const stale=()=>fail('This record changed. Reload before trying again.',409)
 const url=new URL(req.url)
 if(req.method==='GET'){
  if(url.searchParams.has('inbox')){
   if(!owner)return fail('Owner access required.',403)
   const prefix='website/users/'
   const batch=await db.list({prefix,limit:25,cursor:url.searchParams.get('after')||undefined})
   const rows=[]
   for(const item of batch.objects){
    if(!item.key.startsWith(prefix))continue
    const r=await db.get(item.key)
    if(r)rows.push({...await r.json(),key:item.key,rev:r.etag})
   }
   return json({rows,after:batch.truncated?batch.cursor:null})
  }
  return json({owner,account,profile:customerProfile(profile),rev,copy:site.copy,examples:websiteExamples,plans:bill.plans.map(({name,monthly,annual})=>({name,monthly,annual})),
   ...(owner?{etag,pricing,approval:site.approval?.pricing===pricing?site.approval.time:null}:{})})
 }
 if(req.method!=='POST')return fail('Use POST.',405)
 const text=await req.text()
 if(text.length>8000)return fail('Please shorten the entry.')
 let b
 try{b=JSON.parse(text)}catch{return fail('Invalid data.')}
 const valid=(x,n)=>typeof x==='string'&&x.trim().length>0&&x.length<=n
 if(b?.action==='register'||b?.action==='contact'){
  if(b.rev!==rev)return stale()
  const next=profile||{account}
  if(b.action==='register'){
   if(!valid(b.name,80)||!valid(b.team,100)||b.confirmed!==true)return fail('Enter your name and team, then confirm profile storage.')
   next.name=b.name.trim();next.team=b.team.trim();next.registered??=Date.now()
  }else{
   if(!valid(b.message,800)||!['Sales','Support'].includes(b.topic))return fail('Choose a topic and enter a message.')
   if(next.messages?.filter(m=>m.status!=='Closed').length>=5)return fail('You already have five active enquiries.')
   const {value:config}=await readMeter(db,supportKey,supportDefaults)
   next.messages=[{due:Date.now()+config.hours*3600000,id:crypto.randomUUID(),topic:b.topic,message:b.message.trim(),time:Date.now(),status:'New'},...next.messages||[]]
  }
  const written=await writeMeter(db,profileKey,next,rev)
  if(!written)return stale()
  if(b.action==='contact'){
   const {value:config}=await readMeter(db,supportKey,supportDefaults)
   await supportNotify(env,config,env.SUPPORT_EMAIL,next.messages[0].id)
  }
  return json({profile:customerProfile(next),rev:written.etag})
 }
 if(b?.action==='create'){
  if(!profile?.registered||b.rev!==rev)return fail('Confirm your profile first.',409)
  if(!Number.isInteger(b.example)||!websiteExamples[b.example]||!valid(b.name,90)||!valid(b.goal,600)||!valid(b.token,64))return fail('Choose a template, name and goal.')
  const key='accounts/'+encodeURIComponent(uid)+'/studio.json'
  const {value:data,etag:version}=await readMeter(db,key,{agents:[]})
  const existing=data.agents.findIndex(a=>a?.welcomeId===b.token)
  if(existing>=0)return json({index:existing})
  const {steps,notes,sample}=websiteExamples[b.example]
  const index=data.agents.push({welcomeId:b.token,nameInput:b.name.trim(),goal:b.goal.trim(),steps,notes,sample,tone:'Warm and concise',review:true})-1
  if(JSON.stringify(data).length>7900000)return fail('Free up workspace storage first.')
  return await writeMeter(db,key,data,version)?json({index}):stale()
 }
 if(!owner)return fail('Owner access required.',403)
 if(b?.action==='respond'){
  if(typeof b.key!=='string'||!b.key.startsWith('website/users/')||!['In review','Closed'].includes(b.status)||!valid(b.reply,600))return fail('Enter a reply and status.')
  const {value:p,etag:r}=await readMeter(db,b.key,null)
  const m=p?.messages?.find(x=>x.id===b.id)
  if(!m||b.rev!==r)return stale()
  ticketReply(m,b.reply.trim(),b.status,Date.now())
  if(!await writeMeter(db,b.key,p,r))return stale()
  const {value:config}=await readMeter(db,supportKey,supportDefaults)
  return json({ok:true,notification:await supportNotify(env,config,p.account,m.id)})
 }
 if(b?.etag!==etag||b.pricing!==pricing)return stale()
 if(b.action==='save'){
  for(const k of Object.keys(websiteDefaults)){
   if(!valid(b.copy?.[k],k==='headline'?80:350))return fail('Complete every field and check the length.')
   site.copy[k]=b.copy[k].trim()
  }
  site.approval=null
 }else if(b.action==='approve'&&b.confirmed===true)site.approval={pricing,time:Date.now()}
 else if(b.action==='withdraw')site.approval=null
 else return fail('Unknown action.')
 return await writeMeter(db,configKey,site,etag)?json({ok:true}):stale()
}
