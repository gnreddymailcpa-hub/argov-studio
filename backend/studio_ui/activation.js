function activationPanel(root){
 root.replaceChildren()
 const nav=el(root,'div','','row')
 action(nav,'← Super Admin',render)
 el(nav,'h2','Commercial activation')
 action(nav,'Refresh',()=>load())
 const info=el(root,'p','Checking installation…')
 info.setAttribute('role','status')
 const body=el(root,'div','','deploy')
 let busy=false
 async function load(change){
  if(busy)return
  busy=true;body.inert=true
  try{
   const r=await fetch('/api/activation',{method:change?'POST':'GET',headers:{'Content-Type':'application/json'},body:change?JSON.stringify(change):undefined,cache:'no-store'})
   const s=await r.json()
   if(!r.ok)throw Error(s.error||'Unable to load settings.')
   if(change){busy=false;return await load()}
   info.textContent=(s.host||'Private Site')+' · v'+s.release+' · '+s.mode.toUpperCase()
   body.replaceChildren()
   const card=name=>{const c=el(body,'section','','dcbox');el(c,'h3',name);return c}
   const ready=s.checks.every(x=>x[1])
   const c=card('Launch requirements')
   el(c,'p','Hosting access stays unchanged. Install behind Cloudflare Access and allow only the intended customers. The private Site cannot accept payments.')
   for(const [label,ok] of s.checks)el(c,'p',(ok?'✓ Complete · ':'○ Required · ')+label)
   const links=el(c,'div','','row')
   action(links,'Deployment Center',()=>deploymentCenter(root))
   action(links,'Legal library',()=>legalCenter(root))
   action(links,'Privacy settings',()=>go('p20'))
   el(links,'a','Review website').href='/welcome#manage'
   action(links,'Download report',()=>{
    const a=document.createElement('a')
    a.href=URL.createObjectURL(new Blob([JSON.stringify({time:new Date(),release:s.release,host:s.host,checks:s.checks,mode:s.mode,current:s.current,events:s.events},null,2)],{type:'application/json'}))
    a.download='argov-launch.json';a.click();setTimeout(()=>URL.revokeObjectURL(a.href),10000)
   })
   const m=card('Merchant settings')
   el(m,'p','Sandbox keys detected · Stripe '+(s.test.stripe?'yes':'no')+' · Razorpay '+(s.test.razorpay?'yes':'no'))
   action(m,'Sandbox and pricing',()=>go('p18'))
   el(m,'p','Stripe live key present · '+(s.merchant?'yes':'no')+' · Server authorization · '+(s.authorized?'enabled':'disabled'))
   el(m,'p','Keep secrets in the server .env. Key presence does not verify a merchant account. Live access uses single payments in USD with manual renewals. All plans grant the same personal access. Organization limits remain separately managed.')
   if(!s.approved)el(m,'p','Paid activation requires final sign-off in Launch Center.')
   action(m,'Launch Center',()=>launchCenter(root))
   const a=card('Controlled customer access')
   el(a,'p','Preview follows the existing identity gate. Pause blocks non-owner workspace access. Pilot allows listed customers without payment. Paid requires a verified order. Changes affect existing customers too. Owner access remains available.')
   if(['pilot','paid'].includes(s.mode)&&!s.current)el(a,'p','Access suspended because the reviewed configuration changed. Complete review and reapply the mode.')
   const emails=el(el(a,'label','Allowed customer emails · one per line, up to 100'),'textarea')
   emails.rows=5;emails.style.width='100%';emails.value=s.emails.join('\n')
   const row=el(a,'label','','dcitem'),check=el(row,'input');check.type='checkbox'
   el(row,'span','Argov has approved live transactions, pricing, taxes, refunds, reconciliation and support for this deployment.')
   const buttons=el(a,'div','','row')
   for(const [mode,name,enabled] of [['paused','Pause access',true],['pilot','Apply free pilot',ready],['paid','Apply paid access',ready&&s.authorized&&s.approved]]){
    const button=btn(name,()=>{
     if(mode==='paid'&&!check.checked){info.textContent='Confirm financial approval first.';return}
     const confirm=prompt('This changes access for all non-owner accounts. Type '+mode.toUpperCase()+' to continue.')
     if(confirm!==null)load({mode,confirm,finance:check.checked,version:s.version,stamp:s.stamp,emails:emails.value.split(/[\s,]+/).filter(Boolean)})
    })
    button.disabled=!enabled;buttons.append(button)
   }
   el(a,'p','Applying a mode replaces the allowed list. Pausing does not cancel an already issued Stripe checkout. Close outstanding sessions in Stripe when stopping sales.')
   const orders=card('Stripe order reconciliation')
   el(orders,'p','Match the order reference and checkout session against Stripe. Verify returns and disputes directly in the merchant dashboard.')
   const list=el(orders,'div')
   async function reconcile(cursor=''){
    try{
     const response=await fetch('/api/activation?orders=1&cursor='+encodeURIComponent(cursor),{cache:'no-store'})
     if(!response.ok)throw Error('Cannot load orders.')
     const data=await response.json()
     list.replaceChildren()
     if(!data.accounts.length)el(list,'p','No live orders recorded.')
     for(const account of data.accounts){
      const details=el(list,'details')
      el(details,'summary',account.account+' · '+(account.pending?'Pending':account.until>Date.now()?'Active':'Expired'))
      for(const item of [account.pending,...account.orders].filter(Boolean)){
       el(details,'p',item.plan+' · '+item.period+' · USD '+(item.amount/100).toFixed(2)+' · '+(item.verified?'Verified '+new Date(item.verified).toLocaleString():'Awaiting verification'))
       el(details,'pre',item.id+' · '+(item.session||'No session confirmed'))
      }
     }
     if(data.next)action(list,'Next accounts',()=>reconcile(data.next))
    }catch(e){info.textContent=e.message}
   }
   action(orders,'Load recent accounts',()=>reconcile())
   const log=card('Activation history')
   if(!s.events.length)el(log,'p','No activation decisions yet.')
   for(const x of s.events)el(log,'p',new Date(x.time).toLocaleString()+' · '+x.mode+' · '+x.count+' listed · '+x.actor)
  }catch(e){info.textContent=e.message}
  finally{busy=false;body.inert=false}
 }
 load()
}
