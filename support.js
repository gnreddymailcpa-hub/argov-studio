function supportDesk(){
 document.title='Support desk · Argov Studio'
 const main=$('content')
 main.replaceChildren();main.hidden=false
 const nav=document.querySelector('nav')
 nav.replaceChildren()
 add(nav,'a','Product').href='/welcome'
 add(nav,'a','Manual').href='/api/manual'
 add(nav,'a','Security & privacy').href='/#p20'
 add(main,'div','Argov Technologies · Customer care','eyebrow')
 add(main,'h2','Support desk')
 const links=add(main,'div','','row'),feedback=add(main,'p','','note'),body=add(main,'div')
 feedback.setAttribute('role','status')
 let mode=location.hash==='#queue'?'Queue':'My tickets',data,selected='',query='',filter='All'
 const when=t=>new Date(t).toLocaleString()
 const picker=(parent,title,values,current)=>{
  const menu=add(add(parent,'label',title),'select')
  for(const v of values)menu.add(new Option(v||'Unassigned',v,false,current===v))
  return menu
 }
 async function api(change,query=''){
  const response=await fetch('/api/support'+query,{method:change?'POST':'GET',headers:{'Content-Type':'application/json'},body:change?JSON.stringify(change):undefined,cache:'no-store',signal:AbortSignal.timeout(20000)})
  const r=await response.json()
  if(!response.ok)throw Error(r.error||'Refresh and try again.')
  return r
 }
 function load(change){
  return task(async()=>{
   feedback.textContent='Loading…'
   let result
   if(change){
    result=await api(change);selected=result.id||''
    if(change.action==='open'){mode='My tickets';filter='All';query=''}
   }
   const queue=mode==='Queue'
   data=await api(null,queue?'?queue=1':'')
   while(data.next){
    const page=await api(null,'?queue=1&after='+encodeURIComponent(data.next))
    data.tickets.push(...page.tickets);data.next=page.next
   }
   data.tickets.sort((a,b)=>b.updated-a.updated)
   feedback.textContent=(result?'Saved. ':'')+(result?.notification==='Failed'?'Email delivery failed. The update is saved in Studio. ':result?.notification==='Accepted'?'Email accepted for delivery. ':'')+'Updated '+when(Date.now())
   links.replaceChildren();body.replaceChildren()
   const items=['My tickets','New ticket','Knowledge base']
   if(data.staff)items.push('Queue')
   if(data.owner)items.push('Settings')
   for(const item of items)button(links,item,()=>{mode=item;query='';filter='All';selected='';load()},item===mode?'primary':'')
   button(links,'Refresh',()=>load())
   if(mode==='New ticket')compose()
   else if(mode==='Knowledge base')knowledge()
   else if(mode==='Settings')settings()
   else tickets(queue)
  })
 }
 function compose(){
  const f=add(body,'form','','card')
  add(f,'h3','How can we help?')
  add(f,'p','Include the steps you tried and what happened. Leave out passwords, payment details and API keys.')
  const topic=picker(f,'Topic',['Support','Sales','Account','Billing'],'Support')
  const title=field(f,'Subject','',100),message=field(f,'Description','',1800,true)
  add(f,'button','Submit ticket','primary')
  f.onsubmit=e=>{e.preventDefault();load({action:'open',topic:topic.value,title:title.value,message:message.value,rev:data.revision})}
 }
 function knowledge(){
  const input=field(body,'Search articles','',120),list=add(body,'div')
  input.oninput=()=>{
   list.replaceChildren()
   for(const a of data.articles){
    if(!(a.title+' '+a.body).toLowerCase().includes(input.value.trim().toLowerCase()))continue
    const d=add(list,'details');add(d,'summary',a.title);add(d,'p',a.body)
   }
   if(!list.children.length)add(list,'p','No articles match. Open a ticket for help.')
  }
  input.oninput()
 }
 function settings(){
  const cfg=data.settings,f=add(body,'form','','card')
  add(f,'h3','Routing & service levels')
  add(f,'p','Targets use elapsed hours from creation. Priority changes recalculate the target before the first reply. A missed first response is flagged on refresh.')
  const row=add(f,'div','','row')
  const hours=field(row,'Normal hours',cfg.hours,3),urgent=field(row,'Urgent hours',cfg.urgent,3)
  const agents=field(f,'Staff emails · one per line',cfg.agents.join('\n'),8000,true)
  agents.required=false
  add(f,'p','Staff need sign-in access. They can see only tickets assigned to their verified email. Removing staff revokes that access. Reassign their tickets in Queue.')
  const l=add(f,'label'),mail=add(l,'input')
  mail.type='checkbox';mail.disabled=!data.ready;mail.checked=data.ready&&cfg.email
  add(l,'span',' Send email updates via Resend')
  add(f,'p',data.ready?'Only ticket references and a sign-in link are sent.':'Disabled until RESEND_API_KEY, ALERT_FROM and SUPPORT_EMAIL are configured on the server.')
  add(f,'h3','Knowledge base')
  const articles=add(f,'div'),entries=new Set()
  function article(a){
   const box=add(articles,'details');box.open=!a
   add(box,'summary',a?.title||'New article')
   const item={title:field(box,'Title',a?.title,100),body:field(box,'Article',a?.body,2500,true)}
   entries.add(item)
   button(box,'Remove article',()=>{box.remove();entries.delete(item)})
  }
  cfg.articles.forEach(article)
  const actions=add(f,'div','','row')
  button(actions,'Add article',()=>article())
  add(actions,'button','Save support settings','primary')
  f.onsubmit=e=>{
   e.preventDefault()
   if(mail.checked&&!cfg.email&&!confirm('Enable real email notifications for future ticket activity?'))return
   load({action:'settings',version:data.version,hours:+hours.value,urgent:+urgent.value,email:mail.checked,agents:agents.value.split(/[\s,]+/).filter(Boolean),articles:[...entries].map(x=>({title:x.title.value,body:x.body.value}))})
  }
 }
 function tickets(queue){
  const all=data.tickets
  if(queue){
   const grid=add(body,'div','','grid pricing')
   const active=all.filter(t=>t.status!=='Closed'),rated=all.filter(t=>t.rating)
   const measured=all.filter(t=>t.first||t.late)
   const metric=(label,n)=>{const c=add(grid,'div','','card');add(c,'small',label);add(c,'div',String(n),'price')}
   metric('Open tickets',active.length)
   metric('Escalated',active.filter(t=>t.escalated).length)
   metric('First reply on time',measured.length?Math.round(100*measured.filter(t=>!t.late).length/measured.length)+'%':'—')
   metric('Satisfaction',rated.length?(rated.reduce((n,t)=>n+t.rating,0)/rated.length).toFixed(1)+' / 5':'—')
   add(body,'small',(data.owner?'All tickets':'Assigned tickets')+' · '+(all.length-active.length)+' closed · '+measured.length+' answered or overdue · '+rated.length+' ratings','note')
  }
  const row=add(body,'div','','row')
  const search=field(row,'Search tickets',query,120)
  const menu=picker(row,'Show',['All','Open','Escalated','Overdue','Closed'],filter)
  const list=add(body,'div')
  function draw(){
   list.replaceChildren()
   for(const m of all){
    if(![m.title,m.topic,m.account,m.id,m.agent].join(' ').toLowerCase().includes(query.toLowerCase()))continue
    if(filter==='Open'&&m.status==='Closed'||filter==='Closed'&&m.status!=='Closed'||filter==='Escalated'&&(!m.escalated||m.status==='Closed')||filter==='Overdue'&&(!m.late||m.first))continue
    const box=add(list,'details');box.open=m.id===selected
    add(box,'summary','#'+m.id.slice(0,8)+' · '+m.title+' · '+m.status+(m.escalated&&m.status!=='Closed'?' · Escalated':''))
    add(box,'p',[m.topic,m.priority,m.account,queue?m.agent||'Unassigned':'',when(m.time)].filter(Boolean).join(' · '))
    add(box,'small',m.first?'First reply '+when(m.first)+(m.late?' · Late':' · On time'):(m.late?'Overdue since ':'First reply due ')+when(m.due))
    for(const part of m.thread){
     const msg=add(box,'div','',part.from==='Support'?'answer':'question')
     add(msg,'strong',part.from+' · '+when(part.time))
     add(msg,'div',part.message).style.whiteSpace='pre-wrap'
    }
    const send=change=>load({id:m.id,rev:m.rev,key:m.key,...change})
    if(queue&&data.owner){
     const routing=add(box,'div','','row')
     const agent=picker(routing,'Assign to',['',...data.settings.agents],m.agent)
     const priority=picker(routing,'Priority',['Normal','Urgent'],m.priority)
     button(routing,'Save routing',()=>send({action:'assign',agent:agent.value,priority:priority.value}))
    }
    if(queue&&m.status!=='Closed'&&!m.escalated)button(box,'Escalate to owner',()=>send({action:'escalate'}))
    const form=add(box,'form'),reply=field(form,queue?'Reply to customer':'Follow up','',1800,true)
    const next=queue?picker(form,'New status',['In review','Waiting for customer','Closed'],'In review'):null
    add(form,'button',queue?'Post reply':m.status==='Closed'?'Reopen and send':'Send follow-up','primary')
    form.onsubmit=e=>{e.preventDefault();send({action:queue?'respond':'follow',status:next?.value,message:reply.value})}
    if(m.rating)add(box,'p','Customer rating · '+m.rating+' / 5')
    else if(!queue&&m.status==='Closed'){
     const stars=add(box,'div','','row');add(stars,'p','Rate support · 1 poor to 5 excellent')
     for(let n=1;n<=5;n++)button(stars,n+' ★',()=>send({action:'rate',rating:n}))
    }
    if(queue&&m.events?.length){
     const log=add(box,'details');add(log,'summary','Staff activity')
     for(const e of m.events)add(log,'p',[when(e.time),e.actor,e.action,e.agent,e.status].filter(Boolean).join(' · '))
    }
   }
   if(!list.children.length)add(list,'p','No matching tickets. Choose New ticket to start a conversation.','note')
  }
  search.oninput=()=>{query=search.value;draw()}
  menu.onchange=()=>{filter=menu.value;draw()}
  draw()
 }
 load()
}
