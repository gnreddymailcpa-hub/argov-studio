async function adminPage(){
 if(!cloud.admin)return el(page,'p','Open your personal workspace with the Argov platform owner account to manage organizations.')
 const root=el(page,'div'),bar=el(root,'div','','row')
 el(bar,'span','Argov Technologies · Owner','tag')
 el(bar,'a','Tenant subscriptions').href='/tenants'
 el(bar,'a','Website & enquiries').href='/welcome#manage'
 action(bar,'Launch Center',()=>launchCenter(root),true)
 action(bar,'Commercial activation',()=>activationPanel(root))
 el(bar,'a','Support desk').href='/support#queue'
 action(bar,'Refresh',render)
 action(bar,'AI costs',()=>openCosts())
 action(bar,'Security',()=>go('p20'))
 action(bar,'Legal & compliance',()=>legalCenter(root))
 action(bar,'Billing settings',()=>go('p18'))
 action(bar,'Marketplace',()=>{marketView='Moderation';marketQuery='';marketFilter='All';go('p19')})
 action(bar,"Deployment Center",()=>deploymentCenter(root),true)
 const status=el(root,'p','Reading organization records…')
 status.setAttribute('role','status')
 providerPanel(root,true)
 const rows=[]
 let cursor,elapsed=0,modelKey
 async function api(body){
 const r=await fetch('/api/admin'+(cursor?'?cursor='+encodeURIComponent(cursor):''),{method:body?'POST':'GET',headers:{'Content-Type':'application/json'},body:body?JSON.stringify(body):undefined,signal:AbortSignal.timeout(30000)})
 const result=await r.json()
 if(!r.ok)throw Error(result.error||'Cannot access admin data.')
 return result
 }
 try{
 do{
 const batch=await api()
 rows.push(...batch.items);cursor=batch.next;elapsed+=batch.elapsed;modelKey=batch.modelKey
 }while(cursor&&root.isConnected!==false)
 }catch(e){status.textContent=e.message;return}
 const metrics=el(root,'div','','cards'),usage=el(root,'section')
 const controls=el(root,'div','','row'),search=el(controls,'input')
 search.placeholder='Find an organization or member email'
 search.setAttribute('aria-label',search.placeholder)
 let filter=el(controls,'select')
 for(let label of ['All organizations','Active','Suspended','At request limit'])filter.add(new Option(label,label))
 const customers=el(root,'div'),historyPanel=el(root,'section')
 function stats(){
 metrics.replaceChildren();usage.replaceChildren();historyPanel.replaceChildren()
 let unique=new Set(rows.flatMap(org=>org.members.map(m=>m.uid)))
 const total=key=>rows.reduce((sum,o)=>sum+o[key],0)
 for(let [label,n] of [['Organizations',rows.length],['Distinct members',unique.size],['Agents',total('agentCount')],['Monthly AI attempts',total('used')]]){
 let m=el(metrics,'section');el(m,'small',label);el(m,'strong',String(n),'metric')
 }
 let active=rows.filter(o=>!o.suspended)
 el(usage,'h2','Organization usage · '+new Date().toISOString().slice(0,7)+' UTC')
 el(usage,'p',active.length+' active · '+(rows.length-active.length)+' suspended · '+total('pending')+' pending invitations')
 let plans=new Map()
 for(let o of rows)plans.set(o.plan,(plans.get(o.plan)||0)+1)
 let distribution=el(usage,'div','','row')
 for(let [plan,n] of plans)el(distribution,'span',plan+' · '+n,'tag')
 el(usage,'small','Excludes personal workspaces. Attempts include retries and provider failures. Plan assignments do not charge customers.')
 el(historyPanel,'h2','Recent audit events')
 let entries=rows.flatMap(o=>o.audit.map(event=>({...event,name:o.name}))).sort((a,b)=>b.time-a.time).slice(0,100)
 if(!entries.length)el(historyPanel,'p','New administrative changes will appear here.')
 for(const event of entries){
 let line=el(historyPanel,'div','','row')
 el(line,'small',new Date(event.time).toLocaleString())
 el(line,'b',event.name+' · '+event.action)
 el(line,'span',event.detail)
 el(line,'small',event.actor)
 }
 }
 async function change(org,body,question){
 if(!confirm(question+'\nOrganization: '+org.name))return
 customers.inert=true
 try{
 let fresh=await api({...body,id:org.id,version:org.version})
 Object.assign(org,fresh);stats();draw(org.id)
 status.textContent='Saved · '+org.name+' · '+new Date().toLocaleTimeString()
 }catch(e){let b=modal('Change not confirmed');el(b,'p',e.message)}
 finally{customers.inert=false}
 }
 function draw(openId){
 customers.replaceChildren()
 const q=search.value.trim().toLowerCase()
 for(let org of rows){
 if(![org.name,org.id,...org.members.map(m=>m.email)].some(s=>s.toLowerCase().includes(q)))continue
 if(filter.selectedIndex===1&&org.suspended||filter.selectedIndex===2&&!org.suspended||filter.selectedIndex===3&&org.used<org.limit)continue
 let card=el(customers,'section');card.style.margin='14px 0'
 let panel=el(card,'details');panel.open=org.id===openId
 el(panel,'summary',org.name+' · '+org.plan+' · '+(org.suspended?'Suspended':'Active'))
 el(panel,'small',org.id)
 partnerControls(panel,org,rows,change)
 let area=el(panel,'div','','cards')
  action(panel,'AI costs',()=>openCosts('org-'+org.id))
 let settings=el(area,'div'),members=el(area,'div')
 el(settings,'label','Administrative plan')
 let plan=el(settings,'select')
 for(let label of ['Pilot','Free','Starter','Professional','Business','Agency','Enterprise'])plan.add(new Option(label,label,false,org.plan===label))
 function amount(label,n,max){
 el(settings,'label',label)
 let f=el(settings,'input');f.type='number';f.value=n;f.min=0;f.max=max;return f
 }
 let seats=amount('Seats including invitations',org.seats,100),limit=amount('Monthly request cap',org.limit,1000000)
 let r=el(settings,'div','','row')
 action(r,'Apply plan',()=>{if(!seats.value||!limit.value)return alert('Fill in both limits.');change(org,{action:'plan',plan:plan.value,seats:+seats.value,limit:+limit.value},'Set '+plan.value+' with '+seats.value+' seats and '+limit.value+' requests per month? These become hard caps.')},true)
 action(r,org.suspended?'Reactivate':'Suspend',()=>change(org,{action:org.suspended?'reactivate':'suspend'},org.suspended?'Restore workspace access?':'Block all members from workspace reads, saves and new AI requests?'))
 el(members,'h2','Members')
 for(let member of org.members){
 let row=el(members,'div','','row')
 el(row,'b',member.email);el(row,'small',member.role+(member.suspended?' · Suspended':''))
 if(member.role==='Owner')continue
 let role=member.role==='Editor'?'Viewer':'Editor'
 action(row,'Make '+role,()=>change(org,{action:'role',uid:member.uid,role},'Change '+member.email+' to '+role+'?'))
 action(row,member.suspended?'Restore':'Pause',()=>change(org,{action:member.suspended?'restore member':'pause member',uid:member.uid},'Change access for '+member.email+' in this organization?'))
 }
 el(card,'p',org.members.length+' / '+org.seats+' seats · '+org.used+' / '+org.limit+' requests')
 let meter=el(card,'progress');meter.max=org.limit||1;meter.value=org.used;meter.style.width='100%'
 }
 if(!customers.children.length)el(customers,'p',rows.length?'No matching organizations.':'No organizations yet. Create one under Organizations to see it here.')
 }
 search.oninput=()=>draw();filter.onchange=()=>draw()
 status.textContent='Admin API responding · Storage read in '+elapsed+' ms · '+(modelKey?'Server key configured':'Session keys only')+' · '+new Date().toLocaleTimeString()
 stats();draw()
}

function deploymentCenter(root){
 root.replaceChildren()
 const top=el(root,'div','','row')
 action(top,'← Super Admin',render)
 el(top,'h2','Deployment Center')
 action(top,'Refresh checks',()=>load())
 const error=el(root,'p')
 error.setAttribute('role','alert')
 const body=el(root,'div','','deploy')
 let state,step=0,busy=false
 const checks=[
 'Server has Docker Compose, encrypted storage and a firewall.',
 'HTTPS certificate is valid. Access requires MFA and rejects an unapproved account.',
 'Server secrets are protected and the owner can sign in.',
 'Studio is healthy and a saved test agent survives a restart.',
 'An encrypted off-site backup was restored on an isolated server.',
 'Load testing met our response time and error targets.',
 'Monitoring, incident alerts and rollback have been tested.',
 'Legal and privacy review is complete for the intended customers.'
 ]
 async function load(change,next=step){
  if(busy)return
  busy=true
  body.inert=true
  error.textContent=change?'Saving…':'Checking deployment records…'
  try{
   const res=await fetch('/api/deployment',change?{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({...change,version:state.version})}:{cache:'no-store'})
   const result=await res.json()
   if(!res.ok)throw Error(result.error||'Refresh checks and try again.')
   state=result
   error.textContent=''
   show(next)
  }catch(e){error.textContent=e.message+' If the problem continues, check your connection and sign in again.'}
  finally{busy=false;body.inert=false}
 }
 function show(n){
  step=n
  body.replaceChildren()
  const s=state,l=s.local
  const summary=el(body,'div','','dcbox')
  el(summary,'span',(l?'Installed server':'Private Site')+'  ·  v'+s.release,'tag')
  el(summary,'h3',s.approved?'Owner approval recorded':s.checks.length+' of 8 checks confirmed')
  const meter=el(summary,'progress')
  meter.max=8;meter.value=s.checks.length;meter.setAttribute('aria-label','Owner confirmations')
  el(summary,'p',l?'Server configuration comes from .env.':'This plan stays on the private Site. Your server starts with separate data. Remote health is unknown.')
  const nav=el(body,'div','','row')
  ;['Setup','Install','Health & recovery','Capacity','Launch review','Operations'].forEach((t,i)=>action(nav,(i+1)+' · '+t,()=>show(i),n===i))
  const card=el(body,'div','','dcbox')
  if(n===5)return operationsPanel(card,s.local)
  const title=t=>el(card,'h3',t),p=t=>el(card,'p',t),code=t=>el(card,'pre',t)
  if(n===0){
   title('Choose your server address')
   p('Use a Linux server with Docker Engine, Compose v2 and encrypted storage. Changing the saved setup clears confirmations and approval.')
   function field(label,value,hint){
    const box=el(card,'label',label),input=el(box,'input')
    input.placeholder=hint;input.value=value;input.readOnly=!!l
    return ()=>input.value.trim().toLowerCase()
   }
   const host=field('Studio hostname',l?.host||s.host,'studio.company.com')
   const team=field('Cloudflare Zero Trust team slug',l?.team||s.team,'company')
   p('For company.cloudflareaccess.com enter company. Keep passwords, keys and tokens on the server.')
   action(card,'Save and continue',()=>load({action:'setup',host:host(),team:team()},1),true)
  }else if(n===1){
   if(!s.team){p('Save your server address in Setup first.');return}
   title('Protect https://'+s.host)
   p('In Cloudflare Zero Trust, add a self-hosted Access application covering every path. Allow only the owner and require MFA. Create a managed Tunnel to http://studio:8080 for the same hostname. Keep port 8080 private.')
   if(cloud.release){
    const links=el(card,'div','','row')
    el(links,'a','Download v'+s.release+' ZIP').href='/api/release'
    const guide=el(links,'a','Read installation guide');guide.href='/api/deployment-guide';guide.target='_blank';guide.rel='noopener'
    p('Compare the archive SHA-256 before extracting.')
    code(cloud.release)
   }
   title('Run from the extracted folder')
   code('bash deploy.sh')
   p('The installer creates .env on first run. Enter the following values when prompted. For updates, keep the existing .env and volumes.')
   code('ARGOV_HOST='+s.host+'\nACCESS_TEAM='+s.team+'\nACCESS_AUD    Access application audience\nARGOV_ADMIN_EMAIL    Owner login email\nTUNNEL_TOKEN    Secret from Cloudflare')
   p('Leave OPENAI_API_KEY empty until spend controls are ready. Live payments stay disabled.')
   action(card,'Check installation',()=>show(2),true)
  }else if(n===2){
   title('Current environment')
   p('Deployment records readable · '+new Date(s.checked).toLocaleString())
   if(l){
    p(l.host+' · SQLite '+(l.ready?'responding':'unavailable')+' · '+l.uptime+' seconds online')
    p('Latest local backup · '+(l.latest||'None recorded'))
    action(card,'Create verified local backup',()=>load({action:'snapshot'}))
   }else p('The Site uses managed storage. Run these commands on your Docker server to check Studio and the tunnel.')
   code('docker compose ps\ndocker compose exec -T studio node ops/health.mjs\ndocker compose logs --tail=50 studio')
   p('If unhealthy, check the Access audience, tunnel route and volume permissions. Verify HTTPS and MFA in a private browser window.')
   title('Back up and recover SQLite')
   p('Run the first command to encrypt a backup. Store the .argov and .sha256 files off-site. The second command replaces the database after confirmation. Test on an isolated server first.')
   code('bash backup.sh\nbash restore.sh /path/to/backup.argov')
   title('Roll back a release')
   p('Save a backup, then run bash deploy.sh from the last trusted release using the same .env and Compose project. Verify health and saved agents before reopening access.')
   action(card,'Check capacity',()=>show(3),true)
  }else if(n===3){
   title('Capacity report')
   const report=l?l.benchmark:s.benchmark
   if(l){
    p('Studio process · '+l.rss+' MiB in memory · '+l.cpuSeconds+' CPU seconds since startup · '+l.freeGiB+' GiB free on the data volume')
    const stat=m=>m.count?m.p95+' ms ('+m.count+' samples)':'waiting for activity'
    p('SQLite p95 · Reads '+stat(l.db.get)+' · Writes '+stat(l.db.put))
    p('Refresh checks for current readings. SQLite timings use up to 1,000 recent calls per operation.')
   }
   if(report?.rows?.length===4){
    el(card,'span',(l?'Installed server · synthetic test':'Cloud development machine · sample only')+' · v'+report.release,'tag')
    p(new Date(report.started).toLocaleString()+' · '+report.cpuThreads+' CPU threads available · Node '+report.node)
    p(report.workload)
    p('Each session makes 100 requests. The default target is zero errors and 95% of requests within '+report.targets.p95ms+' ms. These short runs cannot establish sustained production capacity.')
    const wrap=el(card,'div')
    wrap.style.overflowX='auto'
    const table=el(wrap,'table','','capacityTable')
    const header=el(table,'tr')
    for(const name of ['Sessions','Req/s','p95 ms','p99 ms','Errors','Peak MiB','CPU %¹','Target'])el(header,'th',name)
    for(const r of report.rows){
     const row=el(table,'tr')
     for(const v of [r.users,r.rps,r.p95,r.p99,r.errors,r.peakMiB,r.cpuPercentOfCore,r.pass?'Met':'Missed'])el(row,'td',String(v))
    }
    p('¹ CPU as a percentage of one core. Peak memory is cumulative for the benchmark process.')
    const first=report.rows.find(r=>!r.pass)
    const high=first||report.rows.at(-1)
    title(first?'Investigate at '+first.users+' sessions':'All four sample levels met the target')
    p('At '+high.users+' sessions, SQLite p95 was '+high.db.get.p95+' ms for reads and '+high.db.put.p95+' ms for writes.')
    p(first?(first.errors?'Review failed operations and disk space before repeating the test.':high.cpuPercentOfCore>=90?'Compare a faster CPU and repeat the test.':'Check disk latency and competing workloads. Repeat before increasing load.'):'Next, repeat on staging with realistic workspace sizes, network traffic and provider latency. Measure sustained load before setting customer limits.')
    action(card,'Download JSON report',()=>{
     const link=document.createElement('a')
     link.href=URL.createObjectURL(new Blob([JSON.stringify(report,null,2)],{type:'application/json'}))
     link.download='argov-'+(l?'server':'sample')+'-capacity.json'
     link.click()
     setTimeout(()=>URL.revokeObjectURL(link.href),10000)
    })
   }else p(report?'Report unreadable. Run the test again.':'No benchmark saved for this release.')
   title('Run on your staging server')
   p('From the installed release folder, run this once during a quiet period. It uses a temporary SQLite database on the data volume and shares CPU and disk with Studio.')
   code('docker compose run --rm --no-deps -T -e TMPDIR=/data studio node ops/benchmark.mjs --record')
   p('Open Capacity on that installation and select Refresh checks. Exit 2 means a target was missed. Results never approve launch automatically.')
   action(card,'Review launch checks',()=>show(4),true)
  }else{
   title('Owner confirmations')
   p('Confirm each item only after reviewing evidence. Approval records a decision here. It does not certify compliance, publish Studio or activate payments.')
   if(!s.team)p('Save your setup to enable confirmations.')
   checks.forEach((text,i)=>{
    const row=el(card,'label','','dcitem'),box=el(row,'input')
    box.type='checkbox';box.disabled=!s.team;box.checked=s.checks.includes(i)
    el(row,'span',(i+1)+'. '+text)
    box.onchange=()=>{const done=box.checked;box.checked=!done;load({action:'check',id:i,done})}
   })
   if(s.approved){
    p('Approved '+new Date(s.approved).toLocaleString())
    action(card,'Withdraw approval',()=>load({action:'revoke'}))
   }else if(s.checks.length===8)action(card,'Record owner approval',()=>{if(confirm('Approve this release review for '+s.host+'?'))load({action:'approve'})},true)
   title('Recent decisions')
   for(const entry of s.history)p(new Date(entry.time).toLocaleString()+' · '+entry.event)
  }
 }
 load()
}

function operationsPanel(card,local){
 const status=el(card,'p','Reading operations…')
 status.setAttribute('role','status')
 const area=el(card,'div')
 let version,busy=false
 async function run(change){
  if(busy)return
  busy=true;area.inert=true
  status.textContent=change?'Applying change…':'Reading operations…'
  try{
   const r=await fetch('/api/operations',change?{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({version,...change})}:{cache:'no-store'})
   const s=await r.json()
   if(!r.ok)throw Error(s.error||'Unable to load operations.')
   version=s.version
   draw(s)
   status.textContent=change?'Updated · '+new Date().toLocaleTimeString():'Last refreshed · '+new Date().toLocaleTimeString()
  }catch(e){status.textContent=e.message}
  finally{busy=false;area.inert=false}
 }
 const date=t=>new Date(t).toLocaleString()
 function draw(s){
  area.replaceChildren()
  const title=t=>el(area,'h3',t),p=t=>el(area,'p',t)
  const live=s.live,active=s.incidents.filter(i=>i.status!=='Resolved')
  const bar=el(area,'div','','row')
  el(bar,'span',s.maintenance?'Maintenance active':'Maintenance off','tag')
  el(bar,'span',active.length+' active incidents','tag')
  action(bar,'Refresh operations',()=>run())
  title('Service health')
  if(live){
   const last=live.last
   p(live.stale?'No recent probe. Inspect the monitor logs.':(last.ok?'Ready':'Probe failed')+' · '+last.ms+' ms · '+date(last.time))
   if(live.count)p(((live.count-live.failed)*100/live.count).toFixed(2)+'% of observed probes passed · '+live.count+' samples · '+live.failed+' failed · about '+live.gaps+' missed between samples')
   p('Last 24 hours of local readiness checks. Gaps are excluded. Use independent monitoring for public access and outages.')
   if(local)p(local.freeGiB+' GiB free · '+local.rss+' MiB used by Studio · '+local.uptime+' seconds online')
   title('Backup and recovery')
   p('Latest local snapshot · '+(local?.latest||'None found'))
   p(live.next>Date.now()?'Next snapshot due around '+date(live.next):'Snapshot due or waiting for the next probe.')
   const d=live.recovery
   p(d?(d.ok?'Verified copy of '+d.latest:'Copy verification failed')+' · '+date(d.time):'No recovery check recorded.')
   p('Copy the latest snapshot to a temporary folder and check SQLite integrity. Live data stays in place. Test the encrypted off-site restore separately.')
   action(area,'Verify snapshot copy',()=>run({action:'drill'}))
  }else p('Private Site · No background server monitor. Install Studio to run scheduled snapshots, recovery checks and alerts. Settings and incidents stay in this environment.')
  title('Schedule and alert thresholds')
  const fields=el(area,'div','','opsfields')
  const inputs={}
  for(const [key,name] of [['hours','Backup interval (hours)'],['minDisk','Minimum free disk (GiB)'],['maxMemory','Maximum Studio memory (MiB)'],['maxLatency','Maximum probe time (ms)']]){
   const input=el(el(fields,'label',name),'input')
   input.type='number';input.value=String(s[key]);inputs[key]=input
  }
  p('The server checks once a minute and keeps the 14 newest local snapshots. A shorter interval reduces the recovery window.')
  title('External notifications')
  p('Send automatic alert and recovery messages only. Configure Resend or a trusted HTTPS webhook in the server .env and redeploy before enabling.')
  for(const key of ['email','webhook']){
   const row=el(area,'label','','dcitem'),input=el(row,'input')
   input.type='checkbox';input.disabled=!s.ready[key];input.checked=s.ready[key]&&s[key];inputs[key]=input
   const delivery=live?.delivery?.[key]
   el(row,'span',(key==='email'?'Email via Resend':'HTTPS webhook')+(s.ready[key]?'':' · Unconfigured')+(delivery?' · Last attempt '+(delivery.ok?'accepted':'failed')+' '+date(delivery.time):''))
  }
  action(area,'Save monitoring settings',()=>run({action:'configure',...Object.fromEntries(Object.entries(inputs).map(([k,v])=>[k,v.type==='checkbox'?v.checked:Number(v.value)]))}),true)
  title('Incident log')
  const input=el(el(area,'label','Incident title · omit secrets and personal data'),'input')
  input.maxLength=100
  action(area,'Open incident',()=>run({action:'open',title:input.value}))
  for(const item of [...active,...s.incidents.filter(i=>i.status==='Resolved').slice(0,5)]){
   const box=el(area,'div','','dcbox')
   el(box,'strong',item.title)
   el(box,'p',item.status+' · '+(item.automatic?'Monitor':'Owner')+' · '+date(item.updated||item.opened))
   if(item.status==='Open')action(box,'Acknowledge',()=>run({action:'ack',id:item.id}))
   if(!item.automatic&&item.status!=='Resolved')action(box,'Resolve',()=>run({action:'resolve',id:item.id}))
  }
  title('Emergency maintenance')
  p('Block new non-owner API requests in this environment. The owner keeps access. Existing jobs and browser-local work may continue.')
  action(area,s.maintenance?'End maintenance':'Start maintenance',()=>{
   if(confirm(s.maintenance?'Restore API access for other users?':'Block non-owner API requests now?'))run({action:'maintenance',enabled:!s.maintenance})
  })
  const log=el(area,'details')
  el(log,'summary','Recent operations history')
  for(const entry of s.events)el(log,'p',date(entry.time)+' · '+entry.event)
 }
 run()
}
