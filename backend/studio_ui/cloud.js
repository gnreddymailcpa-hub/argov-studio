const cloud={chatVersions:{},enabled:false,version:'',pending:false,saving:false,conflict:false}
function snapshot(){return {agents,docs,custom,prefs,events,logs,teams}}
function restore(data){
 if(!Array.isArray(data?.agents)||['teams','docs','custom','events','logs'].some(k=>data[k]!==undefined&&!Array.isArray(data[k])))throw Error('Invalid workspace format.')
 agents=data.agents
 for(const [dest,src] of [[teams,data.teams],[docs,data.docs],[custom,data.custom],[events,data.events],[logs,data.logs]])dest.splice(0,dest.length,...(src||[]))
 prefs.tone=data.prefs?.tone||'Warm and concise';prefs.review=data.prefs?.review!==false
}
const original=structuredCloneSafe(snapshot())
function structuredCloneSafe(x){return JSON.parse(JSON.stringify(x))}
function syncText(text){$('sync').textContent=text}
async function boot(){
 if(typeof window==='undefined')return render()
 document.querySelector('main').hidden=true
 document.querySelector('header').hidden=true
 sidebar.hidden=true;onhashchange=null
 syncText('Opening private workspace…')
 try{
 let r=await fetch(scopedPath('/api/workspace'),{signal:AbortSignal.timeout(20000)}),j=await r.json()
 if(j.onboarding){location.replace('/welcome#access');return}
 if(!r.ok)throw Error(j.error)
 cloud.release=j.release;cloud.admin=j.admin===true
 cloud.publishStatus=j.publishStatus||{}
 cloud.org=j.organization;navigation();cloud.account=j.account;cloud.version=j.version
 for(let x of j.data?.agents||[]){if(x.chatRevision)cloud.chatVersions[x.agentId]=x.chatRevision;delete x.chatRevision}
 if(j.data){restore(j.data);cloud.lastShared=sharedKey()}
 else if(!cloud.admin)restore({agents:[fresh(templates[0])]})
 else if(teams.length||read('studio1',null)||docs.length||custom.length||events.length||logs.length){
 if(!confirm('Import your existing browser workspace into '+j.account+'? Cancel starts a fresh cloud workspace. Your browser copy stays unchanged.'))restore({agents:[fresh(templates[0])],prefs:{tone:'Warm and concise',review:true}})
 }
 cloud.enabled=true
 loadThemePreference()
 syncText('Cloud ready · '+cloud.account)
 if(!j.data)queueSave()
 }catch(e){
 cloud.enabled=false
 if(orgId){
 syncText('Workspace unavailable. Check membership, suspension or connectivity. ')
 action($('sync'),'Retry',()=>location.reload());action($('sync'),'Personal workspace',()=>location.assign('/#p15'));return
 }
 syncText('Cloud unavailable. Reload to reopen your private workspace. ')
 action($('sync'),'Retry cloud',()=>location.reload())

 return
 }
 applyEnterprise()
 launch()
}
function launch(){
 watchSession()
 const switcher=$('switcher')
 switcher.textContent=cloud.org?cloud.org.name+' · '+cloud.org.role:'Personal workspace'
 switcher.onclick=()=>go('p15')
 sidebar.hidden=false;onhashchange=render;render()
 document.addEventListener('visibilitychange',()=>{if(document.hidden&&cloud.pending)flush()})
 window.addEventListener('beforeunload',e=>{if(cloud.pending||cloud.saving){e.preventDefault();e.returnValue=''}})
}
function queueSave(){
 if(!cloud.enabled||cloud.conflict)return
 cloud.pending=true;clearTimeout(cloud.timer)
 syncText('Saving to cloud…');cloud.timer=setTimeout(flush,450)
}
function flush(){return saveWorkspace()}
async function saveWorkspace(draft){
 if(!cloud.enabled||cloud.saving||cloud.conflict||(!draft&&!cloud.pending))return
 if(draft)syncText('Saving draft…')
 cloud.saving=true;cloud.pending=false
 try{
 if(!draft&&cloud.lastShared===sharedKey()&&agents.every(x=>x.agentId))return await saveConversations()
 // Keep an unconfirmed proposal out of the catalogue and unrelated autosaves.
 const sent=draft?[...agents,draft]:agents.slice(),sentKey=sharedKey()
 const r=await fetch(scopedPath('/api/workspace'),{method:'PUT',signal:AbortSignal.timeout(25000),headers:{'Content-Type':'application/json'},body:JSON.stringify({chatVersions:cloud.chatVersions,version:cloud.version,data:{...snapshot(),agents:sent}})})
 let j=await r.json()
 if(draft&&r.ok){
  if(!j.version||!Array.isArray(j.ids)||j.ids.length!==sent.length||!j.ids.at(-1))throw Error('Missing draft confirmation.')
  agents.push(draft)
 }
 if(r.ok&&Array.isArray(j.ids))j.ids.forEach((id,i)=>{let x=sent[i];if(x&&agents.includes(x))x.agentId=id})
 let blocked=r.ok&&Array.isArray(j.notices)?j.notices:[],x0=id=>agents.find(y=>y.agentId===id)?.nameInput
 for(let n of blocked){let x=agents.find(y=>y.agentId===n.agentId);if(x){if(n.published)x.published=n.published;else delete x.published}}
 if(blocked.length){persist('studio1',agents);if(typeof render==='function')render()}
 if(r.ok&&!j.version)throw Error('Missing cloud save confirmation.')
 if(!r.ok){cloud.conflict=r.status===409;throw Error(j.error)}
 Object.assign(cloud.chatVersions,j.chatVersions)
 cloud.version=j.version;cloud.saving=false;cloud.lastShared=cloud.pending?sentKey:sharedKey()
 if(blocked.length){cloud.notice=blocked.map(n=>(n.name||x0(n.agentId)||'Agent')+': '+n.error).join(' ');for(const n of blocked)cloud.publishStatus[n.agentId]=n.decision?.effect==='REQUIRE_APPROVAL'?'pending':'blocked';if(typeof render==='function')render()}
 if(cloud.pending)return flush()
 syncText(cloud.notice?cloud.notice+' · Cloud saved':'Cloud saved · '+cloud.account)
 }catch(e){
 cloud.saving=false
 if(draft&&!draft.agentId&&!cloud.pending){
  syncText(cloud.conflict?'Workspace changed · Draft not saved':'Draft save unconfirmed · Check before retrying')
  return
 }
 cloud.pending=true
 syncText('Unsaved · '+e.message+' ')
 if(!cloud.conflict)action($('sync'),'Retry',flush)
 action($('sync'),'Download backup',encryptedBackup)
 }
}
const CONVO=['recall','draftChat','liveChat']
// Organization activity follows the signed-in member, independent of shared workspace edits.
function sharedKey(){return JSON.stringify({...snapshot(),...(orgId?{events:undefined,logs:undefined}:{}),agents:agents.map(x=>Object.fromEntries(Object.entries(x).filter(([k])=>!CONVO.includes(k))))})}
async function saveConversations(){
 // chat history is private per user and saved without the shared workspace version, so colleagues never conflict
 let r=await fetch(scopedPath('/api/conversations'),{method:'PUT',signal:AbortSignal.timeout(25000),headers:{'Content-Type':'application/json'},body:JSON.stringify({activity:orgId?{events,logs}:undefined,chatVersions:cloud.chatVersions,agents:agents.map(x=>Object.fromEntries(Object.entries(x).filter(([k])=>k==='agentId'||CONVO.includes(k))))})})
 let j=await r.json().catch(()=>({}))
 if(r.status===409)cloud.conflict=true
 if(r.ok)Object.assign(cloud.chatVersions,j.chatVersions)
 if(!r.ok)throw Error(j.error||'Conversation not saved · HTTP '+r.status)
 cloud.saving=false
 if(cloud.pending)return flush()
 syncText(cloud.notice?cloud.notice+' · Cloud saved':'Cloud saved · '+cloud.account)
}
function remember(){
 let x=agents[idx]
 if(!x?.recall)return
 x[a===x?'draftChat':'liveChat']=history.slice(-12)
 persist('studio1',agents)
}
function accountPage(p){
 let c=el(page,'section');c.style.marginTop='18px'
 if(p===12){
 el(c,'h2',cloud.account||'Browser workspace')
 el(c,'p','Agent settings are shared within the workspace. Conversations stay private to your account. Protect backup copies because they can include conversations.')
 let row=el(c,'div','','row');if(!orgId||cloud.org?.role==='Owner')action(row,'Encrypted backup',encryptedBackup,true)
 if(cloud.enabled){
 if(cloud.admin&&!orgId&&read('studio1',null))action(row,'Import browser agents',()=>{if(confirm('Append agents from the earlier browser copy? This may create duplicates.')){agents.push(...structuredCloneSafe(original.agents).map(x=>({...x,agentId:undefined})));queueSave();render()}})
 let link=el(row,'a','Sign out');link.onclick=clearSession;link.href='/signout-with-chatgpt?return_to=%2F';link.target='_top'
 }
 return
 }
 if(!agents.length)return action(c,'Create agent',()=>go('p2'))
 if(target>=agents.length)target=0
 let x=agents[target],sel=el(c,'select')
 agents.forEach((y,i)=>sel.add(new Option(y.nameInput,i,false,target===i)))
 sel.onchange=()=>{target=+sel.value;render()}
 el(c,'h2','Remembered context')
 el(c,'p','These notes apply to draft test chats right away. Your changes are saved as a draft. Publish to make them available to users of the published agent. Notes and recalled messages go to the configured AI provider with the next request. Avoid secrets.')
 let area=el(c,'textarea');area.rows=6;area.maxLength=4000;area.placeholder='Preferences, background or recurring instructions';area.value=x.memory||''
 area.oninput=()=>{x.memory=area.value;persist('studio1',agents)}
 let l=el(c,'label','Remember up to 12 recent messages per chat '),check=el(l,'input');check.type='checkbox';check.style.width='auto';check.checked=!!x.recall
 check.onchange=()=>{x.recall=check.checked;if(!x.recall){delete x.draftChat;delete x.liveChat}persist('studio1',agents);render()}
 el(c,'p','Disabling recall clears saved messages. Draft and published conversations stay separate.')
 for(let [k,t] of [['draftChat','Draft'],['liveChat','Published']]){
 let d=el(c,'details');el(d,'summary',t+' · '+(x[k]?.length||0)+' messages')
 for(let m of x[k]||[])el(d,'p',m.role+' — '+m.content)
 }
 let row=el(c,'div','','row');action(row,'Open builder',()=>go('edit-'+target),true)
 action(row,'Forget all',()=>{if(confirm('Clear notes and both conversations for this agent?')){delete x.memory;delete x.draftChat;delete x.liveChat;x.recall=false;persist('studio1',agents);render()}})
}
