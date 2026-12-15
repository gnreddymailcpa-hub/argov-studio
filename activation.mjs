const launchKey='platform/commercial-v1',launchRelease='1.9.1'
async function launchEvidence(env){
 const db=env.BUCKET,local=env.deployment
 const [dep,web,bill,legal,security,ops]=await Promise.all(['platform/deployment/'+launchRelease,'platform/website-v1','platform/billing-test','platform/legal-v1','platform/security-v1',opsKey].map(key=>readMeter(db,key,{})))
 const live=local?.status(),probe=env.monitor?.status()
 const docs=Object.keys(legalLibrary).filter(k=>!legal.value[k]?.versions?.length)
 const checks=[
 ['Installed server matches reviewed hostname and Access team',!!local&&dep.value.host===local.host&&dep.value.team===local.team],
 ['Release review approved in Deployment Center',!!dep.value.approved],
 ['Website and current pricing approved',!!web.value.approval&&web.value.approval.pricing===bill.etag],
 ['Legal library published'+(docs.length?' · missing '+docs.join(', '):''),!docs.length],
 ['Privacy contact configured',!!security.value.policy?.contact],
 ['Recent successful local readiness probe',!!live?.ready&&!!probe?.last?.ok&&!probe.stale],
 ['Local snapshot and successful recovery check',!!live?.latest&&!!probe?.recovery?.ok],
 ['Maintenance off and no unresolved incidents',!ops.value.maintenance&&!ops.value.incidents?.some(i=>i.status!=='Resolved')]
 ]
 const stamp=JSON.stringify([launchRelease,local?.host,local?.team,dep.value.approved,web.etag,bill.etag,security.value.policy?.contact,Object.keys(legalLibrary).map(id=>legal.value[id]?.versions?.[0]?.number)])
 const merchant=!!local&&env.STRIPE_LIVE_SECRET?.startsWith('sk_live_')===true
 const authorized=merchant&&env.ARGOV_LIVE_APPROVAL==='APPROVED'
 return {checks,stamp,merchant,authorized,host:local?.host,catalog:bill.value.plans||billingDefaults.plans}
}
async function activationAPI(req,env,json){
 if(!isPlatformOwner(req,env))return json({error:'Owner access required.'},403)
 const query=new URL(req.url).searchParams
 if(req.method==='GET'&&query.has('orders')){
  const prefix='commercial/accounts/',db=env.BUCKET
  const page=await db.list({prefix,limit:20,cursor:query.get('cursor')||undefined})
  const accounts=[]
  for(const entry of page.objects){
   if(!entry.key.startsWith(prefix))continue
   const account=await (await db.get(entry.key))?.json()
   if(account)accounts.push(account)
  }
  return json({accounts,next:page.truncated?page.cursor:null})
 }
 const {value:s,etag}=await readMeter(env.BUCKET,launchKey,{mode:'preview',emails:[],events:[]})
 const e=await launchEvidence(env)
 if(req.method==='GET')return json({mode:s.mode,emails:s.emails,events:s.events,version:etag,release:launchRelease,checks:e.checks,host:e.host,merchant:e.merchant,authorized:e.authorized,test:testKeys(env),approved:s.signoff?.stamp===e.stamp,current:s.stamp===e.stamp,stamp:e.stamp})
 if(req.method!=='POST')return json({error:'Use POST.'},405)
 const b=await req.json().catch(()=>null)
 if(b?.version!==etag)return json({error:'Settings changed. Refresh first.'},409)
 if(b.mode==='approve'){
  if(b.confirm!=='APPROVE'||!Array.isArray(b.reviews)||b.reviews.length!==launchReviews.length||!b.reviews.every(v=>v===true)||e.stamp!==b.stamp||!e.checks.every(x=>x[1]))return json({error:'Complete all release checks and owner confirmations.'},409)
  s.signoff={stamp:e.stamp,time:Date.now()}
  s.events=[{time:s.signoff.time,actor:req.headers.get('oai-authenticated-user-email'),mode:'Approved for paid activation',release:launchRelease,count:s.emails.length},...(s.events||[])].slice(0,100)
  return await writeMeter(env.BUCKET,launchKey,s,etag)?json({ok:true}):json({error:'Refresh first.'},409)
 }
 if(b.mode==='rollback'){
  if(b.confirm!=='ROLLBACK'||s.lastPilot?.stamp!==e.stamp||!e.checks.every(x=>x[1]))return json({error:'Previous pilot is unavailable or needs fresh review.'},409)
  Object.assign(b,{mode:'pilot',emails:s.lastPilot.emails,stamp:e.stamp,confirm:'PILOT',rollback:true})
 }
 if(!['paused','pilot','paid'].includes(b.mode)||b.confirm!==b.mode.toUpperCase())return json({error:'Type the requested confirmation.'},400)
 if(b.mode!=='paused'){
  if(!Array.isArray(b.emails)||!b.emails.length||b.emails.length>100||!b.emails.every(x=>typeof x==='string'&&x.length<=254&&/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(x)))return json({error:'List 1–100 valid email addresses.'},400)
  if(!e.checks.every(x=>x[1])||e.stamp!==b.stamp)return json({error:'Refresh and complete the activation checks.'},409)
  if(b.mode==='paid'&&(!e.authorized||b.finance!==true))return json({error:'Merchant authorization and financial review required.'},403)
  if(b.mode==='paid'&&s.signoff?.stamp!==e.stamp)return json({error:'Record approval in Launch Center before paid activation.'},409)
  s.emails=[...new Set(b.emails.map(v=>v.toLowerCase()))]
  s.stamp=e.stamp
 }
 if(b.mode==='pilot')s.lastPilot={emails:s.emails,stamp:s.stamp}
 if(b.mode!=='paid')delete s.signoff
 s.mode=b.mode
 s.events=[{time:Date.now(),actor:req.headers.get('oai-authenticated-user-email'),mode:b.rollback===true&&b.mode==='pilot'?'Restored pilot':b.mode,release:launchRelease,count:s.emails.length},...(s.events||[])].slice(0,100)
 return await writeMeter(env.BUCKET,launchKey,s,etag)?json({ok:true}):json({error:'Refresh first.'},409)
}
async function customerGate(req,env,json,uid,path){
 const db=env.BUCKET
 const fail=(error,status=403)=>json({error,onboarding:true},status)
 const state=await (await db.get(launchKey))?.json()
 if(!state||state.mode==='preview')return path==='/api/access'?json({mode:'preview'}):null
 const email=(req.headers.get('oai-authenticated-user-email')||'').trim().toLowerCase()
 if(!['paid','pilot'].includes(state.mode)||!state.emails.includes(email))return fail('Customer access is paused or this email is not on the invitation list.')
 const e=await launchEvidence(env)
 if(state.stamp!==e.stamp)return fail('This release is awaiting a new owner review.')
 if(path==='/api/support')return null
 const suffix=encodeURIComponent(uid)
 const registered=!!(await (await db.get('website/users/'+suffix))?.json())?.registered
 const docs=await (await db.get('platform/legal-v1'))?.json()
 const history=(await (await db.get('legal/choices/'+suffix))?.json())?.history||[]
 const accepted=['terms','ai'].every(id=>{
  const last=history.find(x=>x.id===id)
  return last?.decision==='Accept'&&last.number===docs?.[id]?.versions?.[0]?.number
 })
 const key='commercial/accounts/'+suffix
 const {value:ledger,etag}=await readMeter(db,key,{orders:[]})
 const active=ledger.until>Date.now()
 const eligible=registered&&accepted&&(state.mode==='pilot'||active)
 if(path==='/api/access'){
  if(req.method==='GET')return json({mode:state.mode,registered,accepted,eligible,active,plan:ledger.plan,until:ledger.until,orders:ledger.orders.slice(0,20),pending:ledger.pending?{plan:ledger.pending.plan,period:ledger.pending.period,amount:ledger.pending.amount}:null,checkout:e.authorized,stamp:e.stamp})
  if(req.method!=='POST'||state.mode!=='paid'||!e.merchant)return fail('Checkout unavailable.')
  return checkoutAPI(req,env,json,e,key,ledger,etag,registered&&accepted)
 }
 if(path==='/api/website'){
  if(req.method==='GET')return null
  const b=await req.clone().json().catch(()=>null)
  if(b?.action==='contact'||(b?.action==='register'&&accepted))return null
 }
 if(!eligible)return fail('Complete onboarding at /welcome before opening Studio.')
 return null
}
async function checkoutAPI(req,env,json,e,key,ledger,etag,ready){
 const b=await req.json().catch(()=>null)
 const fail=(error,status=409)=>json({error},status)
 const write=async()=>{const result=await writeMeter(env.BUCKET,key,ledger,etag);if(result)etag=result.etag;return !!result}
 let p=ledger.pending
 if(b?.action==='buy'){
  if(!ready||!e.authorized||e.stamp!==b.stamp||!e.checks.every(x=>x[1])||ledger.until>Date.now())return fail('Checkout paused, pricing changed or access already active.')
  const plan=e.catalog.find(v=>v.name===b.plan)
  if(!plan||!['monthly','annual'].includes(b.period)||b.amount!==plan[b.period])return fail('Choose a plan.',400)
  if(!p){
   ledger.account=req.headers.get('oai-authenticated-user-email')
   p=ledger.pending={id:crypto.randomUUID(),plan:plan.name,period:b.period,amount:plan[b.period],created:Date.now(),host:e.host}
   if(!await write())return fail('Order changed. Refresh.')
  }
  if(p.plan!==b.plan||p.period!==b.period||p.amount!==plan[b.period]||p.host!==e.host)return fail('Check the pending order first.')
 }else if(b?.action!=='verify'||!p)return fail('No pending order.')
 const headers={Authorization:'Bearer '+env.STRIPE_LIVE_SECRET}
 let endpoint='https://api.stripe.com/v1/checkout/sessions',body
 if(!p.session){
  if(!e.authorized||!ready||Date.now()-p.created>23*3600000||p.host!==e.host||!e.checks.every(x=>x[1]))return fail('Owner reconciliation required before retrying.')
  if(b.action!=='buy')return fail('Retry the original plan to recover the checkout link.')
  headers['Idempotency-Key']=p.id
  const redirect='https://'+p.host+'/welcome#access'
  body=new URLSearchParams({mode:'payment',client_reference_id:p.id,success_url:redirect,cancel_url:redirect,'line_items[0][price_data][currency]':'usd','line_items[0][price_data][unit_amount]':String(p.amount),'line_items[0][price_data][product_data][name]':'Argov Studio '+p.plan+' · '+p.period+' access','line_items[0][quantity]':'1','payment_method_types[0]':'card'})
 }else endpoint+='/'+encodeURIComponent(p.session)
 try{
  const r=await fetch(endpoint,{method:body?'POST':'GET',headers,body,redirect:'error',signal:AbortSignal.timeout(15000)})
  if(!r.ok)return fail('Stripe could not confirm the order. Retry the same order or contact support.',502)
  const d=await r.json()
  if(d.livemode!==true||!d.id?.startsWith('cs_live_')||p.session&&d.id!==p.session||d.mode!=='payment'||d.client_reference_id!==p.id||d.amount_total!==p.amount||d.currency!=='usd')return fail('Order verification failed.',502)
  p.session=d.id
  if(d.status==='complete'&&d.payment_status==='paid'){
   ledger.until=endOfTerm(Date.now(),p.period);ledger.plan=p.plan
   ledger.orders.unshift({...p,verified:Date.now(),until:ledger.until});delete ledger.pending
  }else if(d.status==='expired')delete ledger.pending
  if(!await write())return fail('Order changed. Refresh.')
  if(d.status==='open'&&d.url&&b.action==='buy'&&new URL(d.url).origin==='https://checkout.stripe.com')return json({url:d.url})
  return json({message:ledger.pending?'Payment not yet confirmed.':d.status==='expired'?'Checkout expired.':'Payment verified.'})
 }catch{return fail('Payment status unknown. Retry the same order.',502)}
}
