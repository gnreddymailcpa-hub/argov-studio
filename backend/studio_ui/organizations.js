const orgId=typeof window==='undefined'?null:new URL(location.href).searchParams.get('org')
function scopedPath(path){return orgId===null?path:path+'?org='+encodeURIComponent(orgId)}
function switchWorkspace(id){
 if(cloud.pending||cloud.saving||cloud.conflict)return alert('Finish saving or back up unsaved changes before switching.')
 location.assign(id?'/?org='+encodeURIComponent(id)+'#p15':'/#p15')
}
async function prepareWorkspaceChange(){
 if(cloud.pending&&!cloud.saving)await flush()
 for(let i=0;i<260&&cloud.saving;i++)await new Promise(resolve=>setTimeout(resolve,100))
 if(cloud.saving||cloud.pending||cloud.conflict)throw Error('Resolve unsaved changes before creating or joining a workspace.')
}
async function orgRequest(id,body){
 const r=await fetch('/api/organizations'+(id?'?org='+encodeURIComponent(id):''),{method:body?'POST':'GET',signal:AbortSignal.timeout(25000),headers:{'Content-Type':'application/json'},body:body?JSON.stringify(body):undefined})
 const result=await r.json()
 if(!r.ok)throw Error(result.error||'Organization unavailable.')
 return result
}
async function organizationsPage(){
 const mount=el(page,'div')
 if(!cloud.enabled)return el(mount,'p','Sign in and reload with cloud storage to manage organizations.')
 let top=el(mount,'div','','row')
 if(orgId)action(top,'Personal workspace',()=>switchWorkspace(null))
 action(top,'Refresh usage',render)
 let message=el(mount,'p','Loading memberships…');message.setAttribute('role','status')
 function button(box,title,fn,primary=false){
 let b=btn(title,async()=>{
 b.disabled=true
 try{await fn()}catch(e){message.textContent=e.message;message.scrollIntoView({block:'nearest'})}
 finally{b.disabled=false}
 })
 if(primary)b.className='primary'
 box.append(b)
 }
 function input(box,title,type='text'){
 let field=el(box,'input');field.type=type;field.placeholder=title;field.setAttribute('aria-label',title);return field
 }
 let list,info
 try{
 list=(await orgRequest()).organizations
 if(orgId)info=await orgRequest(orgId)
 }catch(e){message.textContent=e.message;return}
 message.textContent='Switching reloads the workspace and clears session API keys. Editors share agent settings, notes and memory. Chats and individual activity stay private.'
 let options=el(mount,'div','','row')
 for(let item of list)if(item.id!==orgId)action(options,item.name,()=>switchWorkspace(item.id))
 if(info){
 let summary=el(mount,'section');summary.style.marginTop='16px'
 el(summary,'span',info.role,'tag');el(summary,'h2',info.name);el(summary,'p',info.plan+' plan'+(info.caps?' · Maximum '+info.caps.seats+' seats and '+info.caps.limit+' requests per month':''))
 el(summary,'p',info.count+' / '+info.seats+' seats occupied · '+info.used+' / '+info.limit+' AI requests · '+info.month+' UTC')
 let meter=el(summary,'progress');meter.max=info.limit||1;meter.value=info.used
 el(summary,'p','Counts provider attempts, including failures, retries and individual agent calls. Resets monthly. This is not a spending cap.')
 if(info.role==='Viewer'||cloud.org.role==='Viewer'){
 el(summary,'h2','Read-only agent catalog')
 if(!agents.length)el(summary,'p','No agents yet.')
 for(let x of agents)el(summary,'p',x.nameInput+(x.published?' · Published':' · Draft'))
 }else action(summary,'Open agent library',()=>go('p1'),true)
 enterpriseLink(summary,info.brand)
 if(info.role==='Owner'){
 action(summary,'Subscription and usage',()=>go('p18'),true)
 const update=async data=>{await orgRequest(orgId,data);render()}
 let cards=el(mount,'div','','cards'),invite=el(cards,'section'),caps=el(cards,'section')
 el(invite,'h2','Invite a member')
 el(invite,'p','Share the single-use code yourself. It expires in seven days. Recipients also need access to this staging environment.')
 let email=input(invite,'Member email','email'),r=el(invite,'div','','row'),role=el(r,'select')
 role.add(new Option('Viewer · catalog only','Viewer'));role.add(new Option('Editor · edit and run','Editor'));role.add(new Option('Owner · manage and approve','Owner'))
 button(r,'Create code',async()=>{
 let result=await orgRequest(orgId,{action:'invite',email:email.value,role:role.value})
 let b=modal('Invitation created');el(b,'p','No email was sent. Copy this code now. Issuing a new one replaces it.')
 let code=el(b,'textarea');code.readOnly=true;code.value=result.code;code.select();render()
 },true)
 el(caps,'h2','Workspace limits')
 el(caps,'label','Seats including outstanding invitations')
 let seats=input(caps,'Seats','number');seats.value=info.seats
 el(caps,'label','Monthly AI requests · zero pauses AI')
 let limit=input(caps,'Requests','number');limit.value=info.limit
 button(caps,'Save limits',()=>update({action:'limits',seats:Number(seats.value),limit:Number(limit.value)}))
 let members=el(mount,'section');el(members,'h2','Members and invitations')
 for(let m of info.members){
 let row=el(members,'div','','row');el(row,'b',m.email);el(row,'small',m.role+(m.suspended?' · Suspended':''))
 let owners=info.members.filter(x=>x.role==='Owner').length
 if(m.role==='Owner'&&(owners<2||m.self))continue
 let next=m.role==='Owner'?'Editor':m.role==='Editor'?'Viewer':'Editor'
 button(row,'Make '+next,()=>{if(confirm('Change '+m.email+' to '+next+'?'))return update({action:'role',uid:m.uid,role:next})})
 button(row,'Remove',()=>{if(confirm('Remove access for '+m.email+'?'))return update({action:'remove',uid:m.uid})})
 }
 for(let m of info.invites){
 let row=el(members,'div','','row');el(row,'b',m.email);el(row,'small',m.role+' · expires '+new Date(m.expiry).toLocaleDateString())
 button(row,'Revoke',()=>update({action:'revoke',email:m.email}))
 }
 }
 }
 let boxes=el(mount,'div','','cards'),create=el(boxes,'section'),join=el(boxes,'section')
 el(create,'h2','Create organization');el(create,'p','Start with an empty workspace. Personal agents stay separate.')
 let name=input(create,'Organization name')
 button(create,'Create workspace',async()=>{await prepareWorkspaceChange();let result=await orgRequest(null,{action:'create',name:name.value});switchWorkspace(result.id)},true)
 el(join,'h2','Join by invitation')
 el(join,'p','Sign in with the email address used by the owner.')
 let code=input(join,'Invitation code')
 button(join,'Accept invitation',async()=>{
 let [id,token,extra]=code.value.trim().split('.')
 if(!id||!token||extra)throw Error('Paste the complete invitation code.')
 await prepareWorkspaceChange()
 await orgRequest(id,{action:'join',code:token});switchWorkspace(id)
 })
}
