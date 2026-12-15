function billUSD(cents){return (cents/100).toLocaleString('en-US',{style:'currency',currency:'USD'})}
async function billingPage(){
 const access=await fetch('/api/access').then(r=>r.json())
 if(access.mode==='paid'){
  const card=el(page,'section')
  el(card,'h2','Prepaid Studio access')
  el(card,'p',access.plan+' · Valid through '+new Date(access.until).toLocaleString())
  el(card,'a','Orders and account access').href='/welcome#access'
  return
 }
 const wrap=el(page,'div'),intro=el(wrap,'section','','hero')
 el(intro,'h2','Subscription sandbox')
 el(intro,'p','Test plans, invoices and credit packs. No live charges or changes to your workspace entitlements. Renewals are manual.')
 action(intro,'Refresh billing',render)
 const status=el(wrap,'p','Loading billing…');status.setAttribute('role','status')
 const endpoint=scopedPath('/api/billing')
 async function request(data,url=endpoint){
 const res=await fetch(url,{method:data?'POST':'GET',headers:{'Content-Type':'application/json'},body:data?JSON.stringify(data):undefined,signal:AbortSignal.timeout(30000)})
 const obj=await res.json()
 if(!res.ok)throw Error(obj.error||'Billing unavailable.')
 return obj
 }
 let report
 try{report=await request()}catch(e){status.textContent=e.message;return}
 const {config:c,ledger:l,revision,etag,admin}=report
 status.textContent=l.name+' · USD · '+(c.gateway==='disabled'?'Hosted gateways disabled':c.gateway+' test checkout')
 const sub=l.subscription,active=sub?.until>Date.now()
 function metrics(parent,values){
 let row=el(parent,'div','','cards')
 for(let [label,value] of values){
 let m=el(row,'section');el(m,'small',label);el(m,'strong',value,'metric').style.fontSize='22px'
 }
 }
 metrics(wrap,[['Test plan',active?sub.plan+(sub.trial?' trial':''):sub?.cancelled?'Cancelled':sub?'Expired':'No plan'],['Term ends',active?new Date(sub.until).toLocaleDateString():'—'],['Test credit balance',billUSD(l.credits)]])
 function submit(parent,label,data,ask){
 let b=btn(label,async()=>{
 if(ask&&!confirm(ask))return
 b.disabled=true
 try{await request({etag,revision,...(typeof data==='function'?data():data)});if($('modal').open)$('modal').close();render()}
 catch(e){let msg=el(parent,'p',e.message);msg.setAttribute('role','alert');b.disabled=false}
 })
 parent.append(b)
 }
 if(active)submit(wrap,'End test term now',{action:'cancel'},'End the simulated term immediately? No refund is issued.')
 function breakdown(box,i){
 for(const [k,v] of [['Subtotal',i.amount],['Discount',-i.discount],['Tax',i.tax],['Total',i.total]]){
 let r=el(box,'div','','row');el(r,'strong',k);el(r,'b',billUSD(v))
 }
 }
 if(admin){
 let settings=el(wrap,'details');settings.style.margin='20px 0'
 el(settings,'summary','Super Admin · Pricing, trials and payment gateways')
 const panel=el(settings,'section')
 el(panel,'h2','Platform test settings')
 el(panel,'p','Changes apply to new invoices across workspaces. Existing invoice amounts are preserved.')
 function amount(box,label,value,scale=100){
 el(box,'label',label)
 let field=el(box,'input');field.type='number';field.min=0;field.step=String(1/scale);field.value=value/scale
 return ()=>{if(!field.value||!field.checkValidity())throw Error('Check '+label);return Math.round(Number(field.value)*scale)}
 }
 const cards=el(panel,'div','','cards')
 const plans=c.plans.map(p=>{
 let col=el(cards,'section');el(col,'h2',p.name)
 let m=amount(col,'Monthly USD',p.monthly),y=amount(col,'Annual USD',p.annual)
 return ()=>({name:p.name,monthly:m(),annual:y()})
 })
 let fields=el(panel,'div','','cards'),offers=el(fields,'section'),gateway=el(fields,'section')
 let pack=amount(offers,'Credit pack · USD',c.pack),trial=amount(offers,'Trial days · 0–90',c.trial,1),tax=amount(offers,'Test tax % after discount',c.tax)
 el(offers,'label','Coupon · blank disables')
 let code=el(offers,'input');code.value=c.coupon;code.maxLength=24
 let discount=amount(offers,'Coupon discount %',c.discount)
 el(offers,'label','Last valid day · UTC')
 let expiry=el(offers,'input');expiry.type='date';expiry.value=c.expiry||''
 el(gateway,'h2','Hosted test checkout')
 let select=el(gateway,'select')
 for(let value of ['disabled','stripe','razorpay']){
 const ready=value==='disabled'||report.keys[value]
 let option=new Option(value+(ready?'':' · test keys missing'),value,false,c.gateway===value)
 option.disabled=!ready;select.add(option)
 }
 el(gateway,'p','Configure server secrets through Sites. Live keys are rejected. Use Stripe test cards or Razorpay test payment methods only.')
 el(gateway,'b','Stripe');el(gateway,'p','STRIPE_TEST_SECRET')
 el(gateway,'b','Razorpay');el(gateway,'p','RAZORPAY_TEST_ID and RAZORPAY_TEST_SECRET. USD support is required.')
 el(gateway,'small','The simulator is always available. Tax is a flat test rate, not jurisdiction-specific tax advice.')
 submit(panel,'Save test settings',()=>({action:'settings',config:{plans:plans.map(f=>f()),trial:trial(),tax:tax(),pack:pack(),coupon:code.value.trim().toUpperCase(),discount:discount(),expiry:expiry.value,gateway:select.value}}),'Apply these test settings across Argov Studio?')
 const summary=el(settings,'div')
 action(summary,'Calculate test revenue',async()=>{
 try{
 let cursor,totals={active:0,trials:0,mrr:0,revenue:0}
 do{let batch=await request(null,'/api/billing?summary=1'+(cursor?'&cursor='+encodeURIComponent(cursor):''));cursor=batch.next;for(let k of Object.keys(totals))totals[k]+=batch[k]}while(cursor)
 metrics(summary,[['Active test terms',String(totals.active)],['Active trials',String(totals.trials)],['Monthly equivalent',billUSD(totals.mrr)],['All-time test sales excluding tax',billUSD(totals.revenue)]])
 }catch(e){el(summary,'p',e.message)}
 })
 }
 action(wrap,'Marketplace test receipts',()=>{marketView='Test receipts';go('p19')})
 const pending=l.invoices.find(i=>i.state==='Pending')
 if(pending){
 let box=el(wrap,'section');el(box,'h2','Pending · '+pending.plan+' · '+pending.period);breakdown(box,pending)
 let row=el(box,'div','','row')
 if(pending.gateway==='simulation')submit(row,'Simulate successful payment',{action:'settle',id:pending.id},'Record a test payment only?')
 else if(!pending.link)submit(row,'Create hosted test checkout',{action:'checkout',id:pending.id},'Send this test invoice amount and reference to '+pending.gateway+'?')
 else{
 let link=el(row,'a','Open '+pending.gateway+' test checkout ↗');link.href=pending.link;link.target='_blank';link.rel='noopener noreferrer'
 submit(row,'Verify payment',{action:'settle',id:pending.id})
 }
 submit(row,'Void test invoice',{action:'void',id:pending.id},'Void locally? An existing test checkout may still be open at the gateway.')
 }else{
 let options=el(wrap,'section');el(options,'h2','Choose a test plan')
 let row=el(options,'div','','row'),period=el(row,'select')
 period.add(new Option('Monthly','monthly'));period.add(new Option('Annual','annual'))
 let coupon=el(row,'input');coupon.placeholder='Optional coupon'
 let cards=el(options,'div','','cards')
 function drawPlans(){
 cards.replaceChildren()
 for(let plan of [...c.plans,{name:'Credits',monthly:c.pack,annual:c.pack}]){
 const credit=plan.name==='Credits'
 let card=el(cards,'section');el(card,'span',credit?'One time':period.value,'tag');el(card,'h2',plan.name);el(card,'strong',billUSD(plan[period.value]),'metric')
 if(credit)el(card,'small','Simulation balance only')
 let actions=el(card,'div','','row')
 action(actions,'Review',async()=>{
 const order={plan:plan.name,period:period.value,coupon:coupon.value}
 try{
 const q=await request({...order,action:'quote',revision,etag})
 const b=modal('Review · '+plan.name+' · '+q.period)
 breakdown(b,q)
 el(b,'p',credit?'Test credits do not fund AI calls.':active&&sub.plan!==plan.name?'Settlement replaces your current test term immediately.':'One prepaid test term. No automatic renewal.')
 let r=el(b,'div','','row')
 submit(r,'Create simulated invoice',{...order,action:'invoice',test:true})
 if(c.gateway!=='disabled'&&q.total>0)submit(r,'Invoice for '+c.gateway+' test',{...order,action:'invoice',test:false})
 }catch(e){el(card,'p',e.message)}
 },true)
 if(!credit&&!active&&!l.tried&&c.trial)submit(actions,'Try '+c.trial+' days',{action:'trial',plan:plan.name},'Start the one-time simulated trial for this workspace?')
 }
 }
 period.onchange=drawPlans;drawPlans()
 }
 let list=el(wrap,'section');list.style.marginTop='18px';el(list,'h2','Test invoices')
 if(!l.invoices.length)el(list,'p','No invoices yet.')
 for(let i of l.invoices){
 let d=el(list,'details');el(d,'summary',new Date(i.time).toLocaleDateString()+' · '+i.plan+' · '+billUSD(i.total)+' · '+i.state)
 el(d,'p',i.id+' · '+i.gateway);breakdown(d,i)
 action(d,'Download test invoice',()=>{
 let lines=['ARGOV TECHNOLOGIES · TEST INVOICE · NOT A TAX RECEIPT',l.name,i.id,new Date(i.time).toISOString(),i.plan+' · '+i.period,'Subtotal '+billUSD(i.amount),'Discount '+billUSD(i.discount),'Tax '+billUSD(i.tax),'Total '+billUSD(i.total),i.state+' · '+i.gateway]
 let a=document.createElement('a');a.download='argov-test-'+i.id+'.txt';a.href=URL.createObjectURL(new Blob([lines.join('\n')],{type:'text/plain'}));a.click();setTimeout(()=>URL.revokeObjectURL(a.href),1500)
 })
 }
}
