async function policyRequest(data,sessionOnly=false){
 const r=await fetch(sessionOnly?'/api/security?session':'/api/security',{method:data?'POST':'GET',headers:{'Content-Type':'application/json'},body:data?JSON.stringify(data):undefined,signal:AbortSignal.timeout(15000)})
 const j=await r.json()
 if(!r.ok)throw Error(j.error||'Security service unavailable.')
 return j
}
function clearSession(){
 key='';tokens.clear();sessionAccess.clear();connection();revision++
 document.querySelectorAll('input[type=password]').forEach(f=>f.value='')
 if($('modal').open)$('modal').close()
}
function watchSession(){
 let last=Date.now(),minutes=15
 function refresh(){policyRequest(null,true).then(j=>minutes=j.policy.idle).catch(()=>{})}
 function check(){
 if(Date.now()-last>=minutes*60000&&(key||tokens.size||sessionAccess.size)){
 clearSession();stopFlowSession();stopTeam()
 syncText('Session credentials cleared after inactivity. Reconnect before running agents.')
 }
 }
 for(let event of ['pointerdown','keydown'])window.addEventListener(event,()=>{check();last=Date.now()},{capture:true,passive:true})
 window.addEventListener('pagehide',clearSession)
 window.addEventListener('pageshow',e=>{if(e.persisted)location.reload()})
 document.addEventListener('visibilitychange',check)
 refresh();setInterval(check,15000);setInterval(refresh,300000)
}
async function externalCheck(){
 const r=await fetch(scopedPath('/api/external-check'),{signal:AbortSignal.timeout(12000)})
 if(!r.ok)throw Error('External requests are paused or access has changed.')
}
async function deriveBackupKey(pass,salt){
 const key=await crypto.subtle.importKey('raw',new TextEncoder().encode(pass),'PBKDF2',false,['deriveKey'])
 return crypto.subtle.deriveKey({name:'PBKDF2',salt,iterations:600000,hash:'SHA-256'},key,{name:'AES-GCM',length:256},false,['encrypt','decrypt'])
}
async function sealBackup(pass,data){
 const salt=crypto.getRandomValues(new Uint8Array(16)),iv=crypto.getRandomValues(new Uint8Array(12))
 const plain=new TextEncoder().encode(JSON.stringify(data))
 const encrypted=await crypto.subtle.encrypt({name:'AES-GCM',iv},await deriveBackupKey(pass,salt),plain)
 return new Blob(['ARGOV01',salt,iv,encrypted])
}
async function unsealBackup(pass,blob){
 if(blob.size>33000000||await blob.slice(0,7).text()!=='ARGOV01')throw Error('Choose an Argov encrypted backup.')
 const bytes=new Uint8Array(await blob.arrayBuffer())
 const plain=await crypto.subtle.decrypt({name:'AES-GCM',iv:bytes.slice(23,35)},await deriveBackupKey(pass,bytes.slice(7,23)),bytes.slice(35))
 const data=JSON.parse(new TextDecoder().decode(plain))
 if(!Array.isArray(data.agents)||!data.agents.every(a=>a&&typeof a.nameInput==='string'&&typeof a.goal==='string'&&Array.isArray(a.steps)))throw Error('Invalid workspace format.')
 return data
}
function encryptedBackup(){
 const box=modal('Encrypted workspace backup')
 el(box,'p','Use a unique passphrase of at least 14 characters. Store it separately. Argov cannot recover it. This includes saved conversations, notes and agent configurations.')
 const pass=el(box,'input');pass.type='password';pass.autocomplete='new-password'
 const check=el(box,'input');check.type='password';check.placeholder='Repeat passphrase';check.autocomplete='new-password'
 const result=el(box,'p')
 action(box,'Encrypt and download',async()=>{
 if(pass.value.length<14||pass.value!==check.value){result.textContent='Check length and matching passphrases.';return}
 try{
 const file=await sealBackup(pass.value,snapshot())
 pass.value=check.value=''
 const link=el(box,'a','Download encrypted file');link.download='argov-'+new Date().toISOString().slice(0,10)+'.argov';link.href=URL.createObjectURL(file);link.click()
 setTimeout(()=>URL.revokeObjectURL(link.href),60000)
 }catch{result.textContent='Backup failed. Keep the workspace open and retry.'}
 },true)
}
function restoreBackup(){
 const box=modal('Restore personal workspace')
 el(box,'p','Choose a trusted encrypted backup. Restoring replaces your personal workspace. It does not change organization workspaces or server records. Back up your current workspace first.')
 let file=el(box,'input');file.type='file';file.accept='.argov'
 let pass=el(box,'input');pass.type='password';pass.autocomplete='off';pass.placeholder='Backup passphrase'
 let status=el(box,'p')
 action(box,'Verify file',async()=>{
 try{
 const data=await unsealBackup(pass.value,file.files[0]);pass.value=''
 if(!confirm('Replace this personal workspace with '+data.agents.length+' agents from the backup?'))return
 await replacePersonal(data)
 }catch(e){status.textContent=e.name==='OperationError'?'Incorrect passphrase or file integrity check failed.':e.message}
 })
}
async function replacePersonal(data){
 if(orgId!==null||!cloud.enabled||cloud.pending||cloud.saving||cloud.conflict)throw Error('Use your personal workspace and resolve unsaved changes first.')
 const response=await fetch('/api/workspace',{method:'PUT',headers:{'Content-Type':'application/json'},body:JSON.stringify({version:cloud.version,data})})
 if(!response.ok)throw Error('Replacement not confirmed. Reload before retrying.')
 clearSession();location.reload()
}
function reviewReferenceControls(controls){
 el(controls,'p','Clear your private shadow review references across all workspaces, including ones you have left. Audit records stay intact.')
 action(controls,'Forget all my review references',async()=>{
  if(!confirm('Turn off all your private consistency checks and erase their references?'))return
  try{
   const result=await fetch('/api/shadow-memory',{method:'POST',headers:{'Content-Type':'application/json'},
    body:JSON.stringify({operation:'forget_all'})})
   if(!result.ok||(await result.json()).enabled!==false)throw Error()
   alert('Private review references cleared.')
  }catch{alert('Unable to confirm removal. Please retry.')}
 })
}
async function privacyPage(){
 const root=el(page,'div'),status=el(root,'p','Checking security settings…')
 let state
 try{state=await policyRequest()}catch(e){status.textContent=e.message;action(root,'Retry',render);return}
 const {policy:p,version,admin}=state
 status.textContent='Signed in · '+cloud.account+' · Session keys clear after '+p.idle+' idle minutes. This does not sign you out.'
 const top=el(root,'div','','row')
 action(top,'Clear session keys',()=>{clearSession();status.textContent='Session keys cleared. Requests already sent may finish.'})
 action(top,'Refresh',render)
 if(state.limited){
  const session=el(root,'section')
  el(session,'h2','Security & Privacy')
  el(session,'p','Your private chat history and new activity records belong to your account. Organization drafts and approved documents can be shared with members.')
  el(session,'p','The workspace AI provider receives your requests and matching document passages. Check its processing region before sending sensitive information.')
  reviewReferenceControls(session)
  if(visiblePage(17))action(session,'Review AI provider',()=>openCosts())
  if(visiblePage(18))action(session,'Download encrypted workspace copy',encryptedBackup)
  if(visiblePage(18))el(session,'small','Includes the workspace snapshot and saved chats. Library and document revision history require a server backup.')
  el(session,'p','Legal management, retention changes and privacy request administration are unavailable in this staging build.')
  return
 }
 action(top,'Legal & compliance',()=>legalCenter(root),true)
 const logout=el(top,'a','Sign out');logout.href='/signout-with-chatgpt?return_to=%2F';logout.target='_top';logout.onclick=clearSession
 function send(parent,title,make){
 let info=el(parent,'p'),button=btn(title,async()=>{
 button.disabled=true
 try{await policyRequest({...make(),version});render()}catch(e){info.textContent=e.message}finally{button.disabled=false}
 })
 parent.append(button)
 }
 function select(parent,items,selected){
 let menu=el(parent,'select')
 for(let opt of items)menu.add(new Option(opt,opt,false,opt===selected))
 return menu
 }
 const grid=el(root,'div','','cards')
 const controls=el(grid,'section');el(controls,'h2','Data controls')
 el(controls,'p','Workspace backup includes workspace content only. For account records, use a privacy request.')
 if(!orgId||cloud.org?.role==='Owner'){
 action(controls,'Encrypted backup',encryptedBackup,true)
 if(!orgId){
 action(controls,'Restore backup',restoreBackup)
 action(controls,'Clear personal workspace',async()=>{
 if(!confirm('This removes personal agents, knowledge, teams, skills, preferences and workspace histories from the cloud. It leaves organization, billing, usage, marketplace and privacy records and downloaded files intact. Continue?'))return
 if(prompt('Type CLEAR to confirm permanent replacement.')!=='CLEAR')return
 try{await replacePersonal({agents:[],docs:[],custom:[],events:[],logs:[],teams:[],prefs:{tone:'Warm and concise',review:true}})}catch(e){alert(e.message)}
 })
 if(cloud.admin)action(controls,'Remove legacy browser copy',()=>{
 if(!confirm('Remove the old Argov workspace copy stored in this browser? This does not delete cloud records or downloads.'))return
 for(const k of ['studio1','studioDocs','customSkills','studioEvents','toolHistory','studioTeams','studioPrefs'])localStorage.removeItem(k)
 location.reload()
 })
 }
 action(controls,'Prune history',()=>{
 const days=Number(prompt('Keep the last how many days of workspace analytics, workflow, team and tool history? Enter 1–3650.'))
 if(!Number.isInteger(days)||days<1||days>3650)return
 if(!confirm('Remove older workspace history once? This does not affect cost, admin or security records.'))return
 const cutoff=Date.now()-days*86400000
 for(const list of [events,logs,...teams.map(t=>t.runs),...agents.flatMap(a=>(a.flows||[]).map(f=>f.runs))])if(list)for(let i=list.length-1;i>=0;i--)if(list[i].time<cutoff)list.splice(i,1)
 queueSave()
 })
 }
 el(controls,'p','Use Memory to disable recall and erase saved conversations for a specific agent.')
 action(controls,'Memory',()=>go('p11'))
 reviewReferenceControls(controls)
 const requests=el(grid,'section');el(requests,'h2','Privacy request')
 el(requests,'p','Requests go to the Argov platform owner. Include the affected workspace and records. Do not include credentials or sensitive documents.')
 if(p.contact)el(requests,'p','Contact · '+p.contact)
 const kind=select(requests,['Access','Correction','Deletion','Restriction','Portability','Objection','Withdraw consent','Grievance'],'Access')
 let note=el(requests,'textarea');note.maxLength=500;note.placeholder='Optional context'
 send(requests,'Submit request',()=>({action:'request',kind:kind.value,note:note.value}))
 const inbox=el(root,'section');el(inbox,'h2',admin?'Privacy request inbox':'Your requests')
 if(!state.requests.length)el(inbox,'p','No requests.')
 for(let r of state.requests){
 let d=el(inbox,'details');el(d,'summary',r.kind+' · '+r.status+' · '+new Date(r.time).toLocaleDateString())
 el(d,'p',r.email+' · '+r.id);el(d,'p',r.note);if(r.response)el(d,'p',r.response)
 if(admin){
 let next=select(d,['In review','Closed'],r.status),answer=el(d,'textarea');answer.maxLength=500;answer.placeholder='Outcome visible to requester. Closing does not erase data.'
 send(d,'Record response',()=>({action:'resolve',id:r.id,status:next.value,response:answer.value}))
 }
 }
 const policies=el(root,'section');el(policies,'h2','Argov Technologies · Private pilot')
 for(const [title,copy] of [
 ['Privacy notice','We use your sign-in identity to control access. Cloud records include agent settings, documents, optional memory, activity, usage, organization memberships, requests and sandbox transactions. Organization owners and editors can access shared content. Marketplace submissions become visible to eligible users after approval.'],
 ['AI and connected services','Model requests send instructions, selected references, saved context and inputs to the configured AI provider. Connected providers receive approved inputs. Tool results can return to the model. Each service may have its own retention terms.'],
 ['Retention and rights','Workspace content persists until removed. Recall is optional and retains up to 12 messages per chat. Other logs and account records have separate retention periods. Request access, correction, objection or erasure here. The owner reviews requests, including any records that must be retained.'],
 ['Pilot terms','Use only authorized data and services. Do not submit secrets in prompts. Verify AI outputs before relying on them. Provider charges may apply. Sandbox purchases have no financial value. No uptime guarantee is offered. Report suspected misuse through the grievance option.']
 ]){let d=el(policies,'details');el(d,'summary',title);el(d,'p',copy)}
 if(!admin)return
 let adminBox=el(root,'section');el(adminBox,'h2','Platform security controls')
 el(adminBox,'p','Applies across workspaces. Pauses affect new requests. In-flight or external activity may still complete. Browser-based REST and MCP checks apply to the Studio interface only.')
 function field(text,value,type){let l=el(adminBox,'label',text+' '),f=el(l,'input');f.type=type;if(type==='checkbox'){f.checked=value;f.style.width='auto'}else f.value=value;return f}
 const ai=field('Pause AI requests',p.pauseAI,'checkbox'),external=field('Pause external calls',p.pauseExternal,'checkbox'),rpm=field('AI attempts per workspace per minute (1–300)',p.perMinute,'number'),idle=field('Clear keys after idle minutes (1–120)',p.idle,'number'),contact=field('Privacy contact email',p.contact,'email')
 const retention=field('Closed privacy request retention in days · 0 keeps records',p.retention||0,'number')
 el(adminBox,'p','Expired closed requests are hidden on read and removed on the next security record update. Review legal holds before enabling.')
 send(adminBox,'Save security policy',()=>({action:'policy',retention:+retention.value,pauseAI:ai.checked,pauseExternal:external.checked,perMinute:+rpm.value,idle:+idle.value,contact:contact.value.trim()}))
 const log=el(adminBox,'details');el(log,'summary','Security change history')
 for(let e of state.events)el(log,'p',new Date(e.time).toLocaleString()+' · '+e.actor+' · '+e.action+' · '+(e.id||JSON.stringify(e.policy)))
}
