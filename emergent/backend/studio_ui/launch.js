function launchCenter(root){
 root.replaceChildren()
 const nav=el(root,'div','','row')
 action(nav,'← Super Admin',render)
 el(nav,'h2','Launch Center')
 action(nav,'Refresh report',()=>launchCenter(root))
 const status=el(root,'p','Reading release checks…')
 status.setAttribute('role','status')
 const body=el(root,'div','','deploy')
 const card=title=>{const box=el(body,'section','','dcbox');el(box,'h3',title);return box}
 const money=v=>(v/100).toLocaleString('en-US',{style:'currency',currency:'USD'})
 const date=t=>new Date(t).toLocaleString()
 async function api(path,change){
  const res=await fetch('/api/'+path,{method:change?'POST':'GET',headers:{'Content-Type':'application/json'},body:change?JSON.stringify(change):undefined,cache:'no-store',signal:AbortSignal.timeout(20000)})
  const result=await res.json()
  if(!res.ok)throw Error(result.error||'Report unavailable.')
  return result
 }
 async function load(){
  const s=await api('launch')
  const complete=s.checks.filter(x=>x[1]).length,ready=complete===s.checks.length
  status.textContent=(s.host||'Owner-only Site')+' · Release '+s.release+' · '+date(Date.now())
  const top=card(s.stale?'Review required · access held':s.mode==='preview'?'Private preview':s.mode==='paused'?'Customer access paused':s.mode==='pilot'?'Invitation-only pilot':'Paid access configured')
  el(top,'p',complete+' of '+s.checks.length+' release checks complete · '+s.invited+' emails listed')
  const meter=el(top,'progress');meter.max=s.checks.length;meter.value=complete;meter.setAttribute('aria-label','Completed release checks')
  const controls=el(top,'div','','row')
  action(controls,'Deployment Center',()=>deploymentCenter(root))
  action(controls,'Commercial activation',()=>activationPanel(root))
  action(controls,'Legal library',()=>legalCenter(root))
  el(controls,'a','Review website').href='/welcome#manage'
  const check=card('Configuration & evidence')
  for(const [label,ok] of s.checks){
   const row=el(check,'div','','launchLine')
   el(row,'span',ok?'Passed':'Pending',ok?'launchPass':'launchPending')
   el(row,'div',label)
  }
  el(check,'p',s.benchmark?'Local synthetic benchmark · '+(s.benchmark.passed?'Targets met':'Review results')+' · '+date(s.benchmark.time):'No installed benchmark for this release. Run the Capacity test on staging.')
  el(check,'p','Live Stripe key '+(s.merchant?'detected':'absent')+' · server approval '+(s.authorized?'enabled':'disabled')+'. Credentials and synthetic tests do not establish real payment processing or production capacity.')
  const reports=card('Customer onboarding & sales')
  const loading=el(reports,'p','Counting verified orders and customer profiles…')
  const decision=card('Final owner review')
  el(decision,'p',s.approved?'Approval recorded '+date(s.approved):'No current approval. Confirm only checks you have performed. Approval leaves access, pricing and payments unchanged.')
  async function decide(mode,reviews){
   const confirm=prompt('Type '+mode.toUpperCase()+' to '+({approve:'record owner approval',paused:'block non-owner workspace access and clear approval',rollback:'restore free access for the displayed pilot list and clear approval'})[mode]+'.')
   if(confirm===null)return
   body.inert=true
   try{
    await api('activation',{version:s.version,stamp:s.stamp,mode,confirm,reviews})
    launchCenter(root)
   }catch(e){status.textContent=e.message;status.scrollIntoView({block:'nearest'})}
   finally{body.inert=false}
  }
  if(!s.approved){
   const boxes=s.reviewItems.map(text=>{
    const row=el(decision,'label','','dcitem'),box=el(row,'input')
    box.type='checkbox';el(row,'span',text);return box
   })
   const approve=btn('Record owner approval',()=>decide('approve',boxes.map(x=>x.checked)))
   approve.className='primary';approve.disabled=true
   for(const b of boxes)b.onchange=()=>approve.disabled=!ready||!boxes.every(x=>x.checked)
   decision.append(approve)
   if(!ready)el(decision,'small',' Complete pending checks first.')
  }
  const recovery=card('Pause or restore access')
  el(recovery,'p','Pausing blocks non-owner workspace access, including payment verification. Existing Stripe sessions remain valid until expired separately. Neither action changes the deployed software or issues refunds.')
  if(s.mode!=='paused')action(recovery,'Pause customer access',()=>decide('paused'))
  if(s.pilot&&s.mode!=='pilot'){
   const group=el(recovery,'details')
   el(group,'summary','Review previous pilot · '+s.pilot.length+' accounts')
   el(group,'pre',s.pilot.join('\n'))
   if(ready)action(group,'Restore this pilot',()=>decide('rollback'))
   else el(group,'p','Complete pending checks before restoring access.')
  }else el(recovery,'p','No previous pilot available for this configuration.')
  const docs=card('Operating manuals & decisions')
  const links=el(docs,'div','','row')
  for(const [name,url] of [['Release audit','/api/manual?role=audit'],['Administrator manual','/api/manual?role=admin'],['Customer manual','/api/manual'],['Support queue','/support#queue']]){
   const link=el(links,'a',name);link.href=url;link.target='_blank';link.rel='noopener'
  }
  for(const event of s.events.slice(0,10))el(docs,'p',date(event.time)+' · '+event.mode+' · '+event.release+' · '+event.actor)
  const totals={},months={}
  for(const part of ['profiles','orders']){
   let cursor=''
   do{
    if(root.isConnected===false||!body.parentNode&&typeof window!=='undefined')return
    const summary=await api('launch?part='+part+'&cursor='+encodeURIComponent(cursor))
    for(const [key,n] of Object.entries(summary.totals))totals[key]=(totals[key]||0)+n
    for(const [month,n] of Object.entries(summary.months))months[month]=(months[month]||0)+n
    cursor=summary.next
   }while(cursor)
  }
  loading.textContent='All registered profiles in this installation. Agreement and draft counts can overlap.'
  function metrics(rows){
   const grid=el(reports,'div','','opsfields')
   for(const [label,n] of rows){const cell=el(grid,'div','','launchMetric');el(cell,'small',label);el(cell,'strong',String(n))}
  }
  metrics([['Registered profiles',totals.registered],['Accepted current terms & AI policy',totals.accepted],['Retained onboarding drafts or agents',totals.drafts],['Verified gross sales',money(totals.gross)],['Active prepaid terms',totals.active],['Expired terms',totals.expired],['Verified orders',totals.orders],['Pending orders',totals.pending]])
  el(reports,'p',totals.monthly+' monthly purchases · '+totals.annual+' annual purchases. Gross USD by verification month (UTC). Sandbox sales excluded. Fees, taxes, refunds and disputes require Stripe reconciliation.')
  for(const key of Object.keys(months).sort().reverse())el(reports,'p',key+' · '+money(months[key]))
  action(reports,'Download readiness report',()=>{
   const {pilot,stamp,...review}=s
   const link=document.createElement('a')
   link.href=URL.createObjectURL(new Blob([JSON.stringify({generated:new Date(),review,totals,grossUSDcentsByMonth:months},null,2)],{type:'application/json'}))
   link.download='argov-launch-'+s.release+'.json';link.click();setTimeout(()=>URL.revokeObjectURL(link.href),10000)
  })
 }
 load().catch(e=>{status.textContent='Report incomplete. '+e.message})
}
