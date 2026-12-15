const supportKey='platform/support-v1'
const supportDefaults={hours:24,urgent:4,agents:[],email:false,articles:[
 {title:'Create your first agent',body:'Open My Agents and choose Create Agent. Pick a template, edit its goal and test a sample. Review the response before publishing.'},
 {title:'Recover a workspace',body:'Open Security & Privacy in your personal workspace. Choose Restore backup and select your encrypted export. Back up current work before replacing it.'},
 {title:'Check payment status',body:'Return to the customer access page and select Verify payment. If the payment is still pending, contact support with the order reference. Never include card details.'}
]}
const supportEmail=v=>typeof v==='string'&&v.length<=254&&/^[a-z0-9+._-]+@[a-z0-9.-]+\.[a-z]+$/i.test(v)
function supportReady(env){return !!(env.deployment&&env.RESEND_API_KEY&&env.ALERT_FROM&&supportEmail(env.SUPPORT_EMAIL))}
async function supportNotify(env,cfg,to,id){
 if(!cfg.email||!supportReady(env)||!supportEmail(to))return 'Off'
 try{
  const r=await fetch('https://api.resend.com/emails',{method:'POST',redirect:'error',signal:AbortSignal.timeout(5000),headers:{Authorization:'Bearer '+env.RESEND_API_KEY,'Content-Type':'application/json'},body:JSON.stringify({from:env.ALERT_FROM,to:[to],subject:'Argov Studio ticket '+id.slice(0,8),text:'A support ticket was updated. Sign in at https://'+env.deployment.host+'/support to review it.'})})
  return r.ok?'Accepted':'Failed'
 }catch{return 'Failed'}
}
function ticketHistory(m){
 return m.thread||[{from:'Customer',message:m.message,time:m.time},...(m.reply?[{from:'Support',message:m.reply,time:m.updated||m.time}]:[])]
}
function ticketReply(m,text,status,now){
 m.thread=ticketHistory(m)
 m.thread.push({from:'Support',message:text,time:now})
 m.first??=m.reply?m.updated||m.time:now
 Object.assign(m,{status,reply:text,updated:now,closed:status==='Closed'?now:null})
}
function ticketView(m,cfg,staff){
 const thread=ticketHistory(m)
 const first=m.first||thread.find(x=>x.from==='Support')?.time
 const due=m.due||m.time+cfg.hours*3600000
 const late=(first||Date.now())>due
 return {id:m.id,title:m.title||m.message.slice(0,72),topic:m.topic,status:m.status,time:m.time,updated:m.updated||m.time,
  thread,first,due,late,priority:m.priority||'Normal',rating:m.rating,closed:m.closed,
  escalated:!!m.escalated||(!first&&late&&m.status!=='Closed'),
  ...(staff?{agent:m.agent||'',events:m.events||[]}:{} )}
}
function customerProfile(p){
 return p&&{...p,messages:p.messages?.map(({id,time,topic,message,reply,status,updated})=>({id,time,topic,message,reply,status,updated}))}
}
async function supportAPI(req,env,json,uid){
 const db=env.BUCKET,owner=isPlatformOwner(req,env),email=(req.headers.get('oai-authenticated-user-email')||'').toLowerCase()
 const {value:cfg,etag}=await readMeter(db,supportKey,supportDefaults)
 const staff=owner||cfg.agents.includes(email)
 const prefix='website/users/',self=prefix+encodeURIComponent(uid)
 const fail=(error,status=400)=>json({error},status)
 const denied=()=>fail('Support access denied.',403)
 const stale=()=>fail('The record changed. Refresh before editing.',409)
 const url=new URL(req.url)
 if(req.method==='GET'){
  const queue=url.searchParams.has('queue')
  if(queue&&!staff)return denied()
  const batch=queue?await db.list({prefix,limit:20,cursor:url.searchParams.get('after')||undefined}):{objects:[{key:self}]}
  const tickets=[]
  let revision=''
  for(const {key} of batch.objects){
   if(!key.startsWith(prefix))continue
   const {value:p,etag:rev}=await readMeter(db,key,null)
   if(!queue)revision=rev
   for(const m of p?.messages||[]){
    if(queue&&!owner&&m.agent!==email)continue
    tickets.push({...ticketView(m,cfg,queue),rev,...(queue?{key,account:p.account}:{})})
   }
  }
  return json({owner,staff,revision,tickets,articles:cfg.articles,next:batch.truncated?batch.cursor:null,
   ...(owner?{settings:cfg,version:etag,ready:supportReady(env)}:{})})
 }
 if(req.method!=='POST')return denied()
 const raw=await req.text()
 if(raw.length>100000)return fail('Request too large.')
 let b
 try{b=JSON.parse(raw)}catch{return fail('Invalid request.')}
 const valid=(v,n)=>typeof v==='string'&&v.trim()&&v.length<=n
 if(!b?.action)return fail('Choose an action.')
 if(b.action==='settings'){
  if(!owner)return denied()
  if(b.version!==etag)return stale()
  if(![b.hours,b.urgent].every(n=>Number.isInteger(n)&&n>=1&&n<=720)||b.urgent>b.hours)return fail('Use 1–720 hours. Urgent cases need an equal or shorter target.')
  if(!Array.isArray(b.agents)||b.agents.length>30||!b.agents.every(supportEmail))return fail('Use up to 30 valid staff emails.')
  if(typeof b.email!=='boolean'||b.email&&!supportReady(env))return fail('Configure email on the server first.')
  if(!Array.isArray(b.articles)||b.articles.length>25||!b.articles.every(x=>valid(x?.title,100)&&valid(x?.body,2500)))return fail('Provide a title and body for each of up to 25 articles.')
  const settings={hours:b.hours,urgent:b.urgent,email:b.email,agents:[...new Set(b.agents.map(x=>x.toLowerCase()))],articles:b.articles.map(({title,body})=>({title,body}))}
  return await writeMeter(db,supportKey,settings,etag)?json({ok:true}):stale()
 }
 const handling=['assign','respond','escalate'].includes(b.action)
 if(handling&&(!staff||typeof b.key!=='string'||!b.key.startsWith(prefix)))return denied()
 const key=handling?b.key:self
 const {value:p,etag:rev}=await readMeter(db,key,{account:email||uid})
 p.messages??=[]
 const now=Date.now()
 let m=p.messages.find(x=>x.id===b.id)
 if(handling&&(!m||!owner&&m.agent!==email))return denied()
 if(b.action!=='open'&&!m)return denied()
 if(b.rev!==rev)return stale()
 let to
 if(b.action==='open'){
  if(!valid(b.title,100)||!valid(b.message,1800)||!['Support','Sales','Billing','Account'].includes(b.topic))return fail('Enter a topic, title and message.')
  if(p.messages.filter(x=>x.status!=='Closed').length>=5)return fail('Five active tickets already exist.')
  m={id:crypto.randomUUID(),title:b.title.trim(),message:b.message.trim(),topic:b.topic,time:now,status:'New',due:now+cfg.hours*3600000}
  p.messages.unshift(m);to=env.SUPPORT_EMAIL
 }else{
  if(!m)return denied()
  if(b.action==='rate'){
   if(m.status!=='Closed'||m.rating||!Number.isInteger(b.rating)||b.rating<1||b.rating>5)return fail('Rate a closed ticket once from 1 to 5.')
   m.rating=b.rating
  }else if(b.action==='follow'){
   if(!valid(b.message,1800))return fail('Enter a follow-up.')
   if(m.status==='Closed'&&p.messages.filter(x=>x.status!=='Closed').length>=5)return fail('Five active tickets already exist.')
   m.thread=ticketHistory(m)
   m.thread.push({from:'Customer',message:b.message.trim(),time:now})
   m.status='In review';m.closed=null;m.updated=now;to=cfg.agents.includes(m.agent)?m.agent:env.SUPPORT_EMAIL
  }else if(handling){
   if(b.action==='assign'){
    if(!owner||b.agent!==''&&!cfg.agents.includes(b.agent)||!['Normal','Urgent'].includes(b.priority))return denied()
    m.agent=b.agent;m.priority=b.priority
    if(!m.first&&!m.reply)m.due=m.time+(m.priority==='Urgent'?cfg.urgent:cfg.hours)*3600000
    to=m.agent||env.SUPPORT_EMAIL
   }else if(b.action==='escalate'){
    if(m.status==='Closed'||m.escalated)return fail('Ticket already closed or escalated.')
    m.escalated=true;to=env.SUPPORT_EMAIL
   }else{
    if(!valid(b.message,1800)||!['In review','Waiting for customer','Closed'].includes(b.status))return fail('Enter a reply and status.')
    ticketReply(m,b.message.trim(),b.status,now);to=p.account
   }
   m.events=[{time:now,actor:email,action:b.action,agent:m.agent||'',status:m.status},...m.events||[]].slice(0,50)
   m.updated=now
  }else return fail('Unknown action.')
 }
 if(!await writeMeter(db,key,p,rev))return stale()
 const notification=to?await supportNotify(env,cfg,to,m.id):'Off'
 return json({ok:true,id:m.id,notification})
}
