const launchReviews=[
 'An invited test customer accepted current policies, registered and opened a draft.',
 'An uninvited identity was denied and a support ticket reached the assigned team.',
 'The production domain, MFA, alert delivery and sustained workload were verified.',
 'An off-site restore and a return to the previous release were rehearsed.',
 'Legal and finance reviewers approved the offer, tax treatment and refund process.'
]
async function launchReport(req,env,json){
 if(!isPlatformOwner(req,env))return json({error:'Owner access required.'},403)
 if(req.method!=='GET')return json({error:'Use GET.'},405)
 const u=new URL(req.url),db=env.BUCKET,part=u.searchParams.get('part')
 if(part){
  if(!['orders','profiles'].includes(part))return json({error:'Unknown report.'},400)
  const prefix=part==='orders'?'commercial/accounts/':'website/users/'
  const list=await db.list({prefix,limit:10,cursor:u.searchParams.get('cursor')||undefined})
  const totals={registered:0,accepted:0,drafts:0,active:0,expired:0,pending:0,gross:0,orders:0,monthly:0,annual:0}
  const months={}
  const docs=part==='profiles'?(await readMeter(db,'platform/legal-v1',{})).value:null
  for(const {key} of list.objects){
   if(!key.startsWith(prefix))continue
   const row=await (await db.get(key))?.json()
   if(!row)continue
   if(part==='profiles'){
    if(!row.registered)continue
    totals.registered++
    const id=key.slice(prefix.length)
    const history=(await (await db.get('legal/choices/'+id))?.json())?.history||[]
    if(['terms','ai'].every(name=>{
     const d=history.find(x=>x.id===name)
     return d?.decision==='Accept'&&d.number===docs[name]?.versions?.[0]?.number
    }))totals.accepted++
    const data=await (await db.get('accounts/'+id+'/studio.json'))?.json()
    if(data?.agents?.some(a=>a?.welcomeId))totals.drafts++
   }else{
    if(row.pending)totals.pending++
    if(row.until)totals[row.until>Date.now()?'active':'expired']++
    for(const order of row.orders||[]){
     if(!order.verified||!Number.isSafeInteger(order.amount))continue
     totals.orders++;totals.gross+=order.amount
     if(['monthly','annual'].includes(order.period))totals[order.period]++
     const month=new Date(order.verified).toISOString().slice(0,7)
     months[month]=(months[month]||0)+order.amount
    }
   }
  }
  return json({totals,months,next:list.truncated?list.cursor:null})
 }
 const {value:s,etag}=await readMeter(db,launchKey,{mode:'preview',emails:[],events:[]})
 const e=await launchEvidence(env),report=env.deployment?.status()?.benchmark
 return json({version:etag,mode:s.mode,release:launchRelease,host:e.host,stamp:e.stamp,checks:e.checks,reviewItems:launchReviews,
  approved:s.signoff?.stamp===e.stamp?s.signoff.time:null,stale:['pilot','paid'].includes(s.mode)&&s.stamp!==e.stamp,
  invited:s.emails.length,merchant:e.merchant,authorized:e.authorized,events:s.events||[],
  pilot:s.lastPilot?.stamp===e.stamp?s.lastPilot.emails:null,
  benchmark:report?.release===launchRelease&&report.rows?.length===4?{time:report.started,passed:report.rows.every(x=>x.pass)}:null})
}
