const usd=n=>'$'+(n/1e9).toFixed(9).replace(/0{1,7}$/,'').replace(/\.$/,'')
let costTarget=''
function openCosts(scope=''){costTarget=scope;go('p17')}
async function costsPage(){
 const wrap=el(page,'div'),bar=el(wrap,'div','','row'),notice=el(wrap,'p')
 notice.setAttribute('role','status')
 const admin=false // workspace usage management (cost-admin) is not ported to staging; everyone sees their own workspace usage
 if(!admin)costTarget=''
 const endpoint='/api/cost-admin'
 async function request(url,data){
 const response=await fetch(url,{method:data?'POST':'GET',headers:{'Content-Type':'application/json'},body:data?JSON.stringify(data):undefined,signal:AbortSignal.timeout(30000)})
 const j=await response.json()
 if(!response.ok)throw Error(j.error||'Usage unavailable.')
 return j
 }
 action(bar,'Refresh',render)
 if(admin)action(bar,'My usage',()=>{costTarget='';render()})
 notice.textContent='Reading usage…'
 try{
 if(admin){
 let menu=el(bar,'select');menu.setAttribute('aria-label','Manage usage')
 menu.add(new Option('Manage a metered workspace',''))
 let list=[],next
 do{
 let j=await request(endpoint+'?list=1'+(next?'&cursor='+encodeURIComponent(next):''))
 list.push(...j.items);next=j.next
 }while(next&&wrap.isConnected!==false)
 for(let l of list)menu.add(new Option(l.name+' · '+l.scope.slice(-6),l.scope,false,costTarget===l.scope))
 menu.onchange=()=>{costTarget=menu.value;render()}
 const all=el(wrap,'details');el(all,'summary','Platform totals · '+list.length+' metered workspaces')
 const sum=k=>list.reduce((v,x)=>v+x[k],0)
 el(all,'p',(sum('input')+sum('output')).toLocaleString()+' tokens · '+usd(sum('managed'))+' Argov cost · '+usd(sum('byok'))+' customer-key cost · '+usd(sum('charge')-sum('managed'))+' projected gross profit')
 for(let l of list){
 let r=el(all,'div','','row');action(r,l.name,()=>{costTarget=l.scope;render()});el(r,'small',usd(l.managed+l.byok)+' · '+(l.warnings.join(' · ')||'Within limits'))
 }
 }
 const report=await request(costTarget?endpoint+'?scope='+encodeURIComponent(costTarget):scopedPath('/api/costs'))
 const {usage:u,policy:p}=report
 const settings=await request(scopedPath('/api/models'))
 const rate=settings.active?.rates||report.pricing
 modelPanel(wrap,settings,request)
 notice.textContent=report.month+' UTC · '+report.name+' · '+(settings.active?.model||'Route unavailable')
 if(u.missing)el(wrap,'p',u.missing+' unconfirmed request(s). Estimated cost includes the maximum reserved amount pending reconciliation.','cost-alert')
 if(u.warnings.length)el(wrap,'section',u.warnings.join(' • '),'cost-alert')
 const metrics=el(wrap,'div','','cards')
 for(let [label,value] of [['Total tokens',(u.input+u.output).toLocaleString()],['Estimated provider cost',usd(u.managed+u.byok)],['Managed credits left',p.credits===null?'Unmetered balance':usd(p.credits-u.heldCredits)],['AI requests',String(u.calls)]]){
 let c=el(metrics,'section');el(c,'small',label);el(c,'strong',value,'metric').style.fontSize='23px'
 }
 const section=el(wrap,'section')
 el(section,'h2','Monthly allowances')
 for(let [label,used,max,fmt] of [['Spend',u.managed+u.byok+u.held,p.budget,usd],['Tokens',u.input+u.output+u.heldTokens,p.tokens,n=>n.toLocaleString()]]){
 el(section,'b',label+' · '+fmt(used)+' / '+(max===null?'No cap':fmt(max)))
 if(max!==null){let meter=el(section,'progress');meter.max=max||1;meter.value=used;meter.style.width='100%'}
 }
 el(section,'p','Input '+u.input.toLocaleString()+' (including '+u.cached.toLocaleString()+' cached) · Output '+u.output.toLocaleString()+' · Failed '+u.errors+' · Unconfirmed '+u.missing)
 el(section,'p','Argov key '+usd(u.managed)+' · Customer key '+usd(u.byok)+' · Managed usage at selling rate '+usd(u.charge))
 el(section,'p','Reserved '+usd(u.held)+' and '+u.heldTokens.toLocaleString()+' tokens. Caps include both key types. Credit deductions apply only to managed calls.')
 el(section,'small','Key policy · '+p.keys+' · Warning at '+p.threshold+'% · Estimates start from deployment. No payment is collected.')
 const prices=el(wrap,'section');prices.style.marginTop='16px'
 el(prices,'h2',settings.active?'Active USD rates per million tokens':'Default USD rates per million tokens · AI paused')
 el(prices,'p','Input $'+rate.input+' · Cached $'+rate.cached+' · Output $'+rate.output+' · Managed markup '+rate.markup+'%')
 function amount(box,label,value,step='any'){
 el(box,'label',label)
 const n=el(box,'input');n.type='number';n.step=step;n.min=0;n.placeholder='No limit';n.value=value??''
 return ()=>{if(n.value==='')return null;const v=Number(n.value);if(!Number.isFinite(v)||v<0)throw Error('Enter a nonnegative number.');return v}
 }
 function saveButton(box,title,make){
 let msg=el(box,'p')
 let b=btn(title,async()=>{
 try{let payload=make();if(!confirm(title+'? Future requests will use these settings.'))return
 b.disabled=true;await request(endpoint,payload);render()
 }catch(e){msg.textContent=e.message;b.disabled=false}
 })
 b.className='primary';box.append(b)
 }
 if(admin){
 el(prices,'p','Projected gross margin '+(rate.markup*100/(100+rate.markup)).toFixed(2)+'% before overhead. Verify rates against your provider contract.')
 if(report.scope){
 let policy=el(wrap,'section');policy.style.marginTop='16px';el(policy,'h2','Manage '+report.name);el(policy,'small',report.scope)
 el(policy,'p','Blank limits are unrestricted. Zero blocks usage. One managed credit equals one USD of marked-up usage. Balances carry forward. Spending and token caps reset monthly.')
 let b=amount(policy,'Monthly budget · USD',p.budget===null?null:p.budget/1e9),t=amount(policy,'Monthly token cap',p.tokens,'1'),c=amount(policy,'Set remaining credit balance · USD',p.credits===null?null:p.credits/1e9),w=amount(policy,'Warning percentage',p.threshold,'1')
 let keys=el(policy,'select')
 for(let [k,label] of [['either','Either key'],['customer','Require customer key'],['managed','Require Argov key'],['paused','Pause AI']])keys.add(new Option(label,k,false,p.keys===k))
 let money=f=>f()===null?null:Math.round(f()*1e9)
 saveButton(policy,'Save workspace controls',()=>({action:'policy',scope:report.scope,version:report.etag,budget:money(b),tokens:t(),credits:money(c),threshold:w(),keys:keys.value}))
 for(let [id,h] of Object.entries(report.pending)){
 let row=el(policy,'div','','row');el(row,'small',new Date(h.time).toLocaleString()+' · '+h.agent+' · '+usd(h.cost)+' reserved')
 if(Date.now()-h.time>180000)saveButton(row,'Release after provider review',()=>({action:'release',scope:report.scope,version:report.etag,id}))
 }
 let audit=el(policy,'details');el(audit,'summary','Control history')
 for(let item of report.changes)el(audit,'p',new Date(item.time).toLocaleString()+' · '+item.action+' · '+item.policy.keys+' · Balance '+(item.policy.credits===null?'unlimited':usd(item.policy.credits)))
 let form=el(prices,'details');el(form,'summary','Change platform-wide pricing')
 let input=amount(form,'Standard input',rate.input),cached=amount(form,'Cached input',rate.cached),output=amount(form,'Output',rate.output),markup=amount(form,'Markup %',rate.markup)
 saveButton(form,'Update global rates',()=>({action:'prices',version:report.priceVersion,input:input(),cached:cached(),output:output(),markup:markup()}))
 }else el(prices,'small','Select a metered workspace above or use AI costs beside an organization in Super Admin to edit controls.')
 }
 let past=el(wrap,'section');past.style.marginTop='16px';el(past,'h2','Monthly history')
 for(const [month,m] of Object.entries(report.periods).reverse())el(past,'p',month+' · '+m.calls+' calls · '+(m.input+m.output).toLocaleString()+' tokens · '+usd(m.byok+m.managed))
 el(past,'h2','Recent provider calls')
 el(past,'small','Last 200 attempts. A single workflow, team or chat can make several calls. No prompt text is recorded here.')
 if(!report.history.length)el(past,'p','Run an agent to start tracking usage.')
 for(let h of report.history){
 let d=el(past,'details');el(d,'summary',h.agent+' · '+(h.model||'openai:gpt-4.1-mini')+' · '+h.kind+' · '+(h.state==='Completed'?usd(h.cost):h.state))
 el(d,'p',new Date(h.time).toLocaleString()+' · '+(h.byok?'Customer':'Argov')+' key · '+h.input+' input · '+h.cached+' cached · '+h.output+' output · '+usd(h.charge)+' managed value')
 }
 }catch(e){notice.textContent=e.message}
}

function modelPanel(wrap,data,request){
 const panel=el(wrap,'section'), current=data.active
 el(panel,'h2','AI models and providers')
 el(panel,'p',current?.ready?current.provider+' · '+current.model+' · '+current.region+' · '+current.billing:'AI paused. Ask an owner to check the configured route.')
 el(panel,'small','Region labels come from administrator settings. Confirm data residency with the provider.')
 if(!data.owner)return
 if(data.paused)el(panel,'p','Model calls paused for drift. Open Governance to review the release.')
 if(data.reviewPending){el(panel,'p','Model release awaiting a decision in Governance.');return}
 const form=el(panel,'details')
 el(form,'summary','Manage workspace model')
 if(data.controlled)el(form,'p','Use Governance to change the model or reviewed agents. Here you can add an agent for publication before its independent review.')
 else el(form,'p','Choose one provider and region for all runs, including drafting. Other routes are blocked. Ask your administrator to provision models and keys on the server.')
 const select=el(form,'select')
 select.style.maxWidth='100%'
 select.setAttribute('aria-label','Model and region')
 for(const p of data.profiles){
  const opt=new Option(p.provider+' · '+p.model+' · '+p.region+' · '+p.billing+' · '+p.id,p.id)
  opt.disabled=!p.ready
  select.add(opt)
 }
 select.value=data.policy.id
 select.disabled=!!data.controlled
 const detail=el(form,'div'),notice=el(form,'p')
 notice.setAttribute('role','status')
 function update(){
  detail.replaceChildren()
  const p=data.profiles.find(x=>x.id===select.value)
  if(!p?.ready)return
  const boxes=[]
  if(p.rates){
   el(detail,'p','USD per million tokens · Input '+p.rates.input+' · Cached '+p.rates.cached+' · Output '+p.rates.output)
   if(!data.controlled)el(detail,'p','Approve agents for this route. Unselected agents cannot run.')
   for(const a of data.agents){
    const label=el(detail,'label')
    label.style.display='block'
    const box=el(label,'input')
    box.type='checkbox';box.value=a.asset_id
    box.disabled=data.pinned?.includes(a.asset_id) || false
    box.checked=data.policy.id===p.id&&data.policy.agents.includes(a.asset_id)
    label.append(' '+a.name+' · '+a.asset_id.slice(0,8))
    boxes.push(box)
   }
  }
  action(detail,'Apply model policy',async()=>{
   if(!confirm(data.controlled?'Update publication permissions? Model calls still require an approved release.':'Change the model for future requests, including published agents?'))return
   try{
    await request(scopedPath('/api/models'),{revision:data.policy.revision,id:p.id,region:p.region,fingerprint:p.fingerprint,agents:boxes.filter(b=>b.checked).map(b=>b.value)})
    server=true;connection();render()
   }catch(e){notice.textContent=e.message}
  },true)
 }
 select.onchange=update
 update()
}
