const pages=['Dashboard','My Agents','Create Agent','Templates','Integrations','Knowledge Base','Analytics','Settings','Asset Library','Tools Library','Execution History','Memory','Account','Workflows','Teams','Organizations','Super Admin','AI Costs','Billing','Marketplace','Security & Privacy','Quick guide','Review inbox']
const paths=['M3 3h7v7H3z M14 3h7v7h-7z M3 14h7v7H3z M14 14h7v7h-7z','M4 7h16v13H4z M12 7V3 M9 13v1 M15 13v1','M12 4v16M4 12h16','M3 4h18v16H3z M3 10h18 M11 10v10','M9 15l6-6 M7 10l-3 3a5 5 0 007 7l3-3 M10 7l3-3a5 5 0 017 7l-3 3','M3 5q5-2 9 1q4-3 9-1v15q-5-2-9-1q-4-1-9 1z M12 6v13','M4 20V10 M12 20V4 M20 20v-7','M3 6h18 M3 12h18 M3 18h18 M8 4v4 M16 10v4 M9 16v4']
paths.push('M12 2l3 7 7 3-7 3-3 7-3-7-7-3 7-3z',paths[4],paths[6],paths[5],paths[7],'M3 3h6v6H3z M15 15h6v6h-6z M9 6h9v9')
paths.push('M4 20v-3a4 4 0 014-4h3a4 4 0 014 4v3 M9 4a3 3 0 100 6 3 3 0 000-6 M16 5a3 3 0 010 6 M17 14q4 0 4 6')
paths.push('M3 21h18 M5 21V3h10v18 M15 10h5v11 M8 7h4 M8 11h4 M8 15h4')
paths.push('M12 2L3 6v6q1 7 9 10 8-3 9-10V6z M8 12l3 3 5-6')
paths.push('M12 2v20 M17 6H9a3 3 0 000 6h6a3 3 0 010 6H7')
paths.push('M3 5h18v14H3z M3 10h18 M6 15h4')
paths.push('M4 9v12h16V9 M2 9l3-6h14l3 6q-3 5-7 0-3 5-6 0-4 5-7 0 M10 21v-6h4v6')
paths.push('M12 2L3 6v6q1 7 9 10 8-3 9-10V6z M9 12l2 2 4-5')
paths.push(paths[5],paths[20])
const sidebar=document.querySelector('aside'),page=$('page')
const groups=[
 ['', [0]],
 ['Build',[1,2,13,14,8]],
 ['Connect',[5,4,9]],
 ['Operate',['operations',10,6,17,11]],
 ['Govern',[22,'governance',20]],
 ['Workspace',[15,18,12,7,16,'guide','support']]
]
const destinations={
 operations:['Operations & alerts','/operations',6],governance:['Governance','/governance',20],
 guide:['Quick guide','#p21',5],support:['Support desk','/support',12]
}
const navNames={8:'Asset Library · Skills',4:'Apps & Integrations',10:'Activity',17:'AI Usage & Costs'}
const navButton=el(sidebar,'button','Menu')
navButton.className='navToggle'
navButton.setAttribute('aria-expanded','false')
function menu(open){
 sidebar.classList.toggle('expanded',open)
 navButton.setAttribute('aria-expanded',String(open))
}
navButton.onclick=()=>menu(!sidebar.classList.contains('expanded'))
sidebar.onkeydown=e=>{if(e.key==='Escape'){menu(false);navButton.focus()}}
sidebar.onclick=e=>{if(e.target.closest('a'))menu(false)}
function visiblePage(id){
 const role=cloud.org?.role||'Owner'
 if(id===22)return !!cloud.org&&['Owner','Editor'].includes(role)
 if(id===16)return cloud.admin===true
 if(role==='Viewer')return [0,1,15,20,21,'governance','guide','support'].includes(id)
 return role==='Owner'||![17,18,'operations'].includes(id)
}
function navigation(){
 for(const n of sidebar.querySelectorAll('h3,a'))n.remove()
 for(const [title,items] of groups){
  const available=items.filter(visiblePage)
  if(!available.length)continue
  if(title)el(sidebar,'h3',title)
  for(const id of available){
   const [label,url,icon]=destinations[id]||[navNames[id]||pages[id],'#p'+id,id]
   const link=el(sidebar,'a',label)
   link.href=['governance','operations'].includes(id)?scopedPath(url):url
   if(id===16)link.id='adminLink'
   const svg=document.createElementNS('http://www.w3.org/2000/svg','svg')
   svg.setAttribute('aria-hidden','true');svg.setAttribute('viewBox','0 0 24 24')
   const path=document.createElementNS(svg.namespaceURI,'path')
   path.setAttribute('d',paths[icon]);svg.append(path);link.prepend(svg)
  }
 }
}
function reviewInbox(){
 const box=el(page,'section','','inbox-intro')
 el(box,'h2','Run and publication approvals')
 el(box,'p','Check requests and decisions. After an approved workflow request, resume the original run from its history.')
 const link=el(box,'a','Open approvals →')
 link.href=scopedPath('/reviews')
 link.target='_top'
 el(page,'h2','Team results')
 el(page,'p','A different Owner can release a final answer to its requester. This never authorizes a run.')
 teamInbox(true)
 el(page,'a','Back to Teams').href='#p14'
}
function quickGuide(){
 const viewer=cloud.org?.role==='Viewer'
 const steps=viewer?[['Browse agents','See the names and publication status of agents in this organization.',1],['Workspace access','Ask an Owner for Editor access to create or run agents.',15]]:
 [['Start with one agent','Choose a template or a blank draft. Describe one business outcome.',2],
 ['Reuse a skill','Select a saved agent and attach a skill from the shared library.',8],
 ['Connect knowledge','Import a document, then link the version your agent should use.',5],
 ['Test and publish','Edit the agent, test its answers, and publish when ready. Review approval requests in Governance.',1],
 ['Operate','Reuse steps in a workflow. Add an Owner review before sensitive work.',13]]
 for(const [title,detail,id] of steps){
  const card=el(page,'section');el(card,'h2',title);el(card,'p',detail)
  action(card,pages[id],()=>go('p'+id))
 }
 el(page,'a','Open Governance').href=scopedPath('/governance')
}
function viewerCatalog(){
 const box=el(page,'section')
 el(box,'h2','Read-only agent catalog')
 el(box,'p','Ask a workspace Owner for Editor access to create or run agents.')
 for(const x of agents)el(box,'p',x.nameInput+(x.published?' · Published':' · Draft'))
 if(!agents.length)el(box,'p','No agents yet.')
}
async function platformControls(){
 const box=el(page,'section')
 el(box,'a','Tenant subscriptions and deployment checks').href='/tenants'
 el(box,'p','Manage organization plans, limits and trials. Payments are disabled.')
 el(box,'a','Administrator security').href='/admin-security'
 const status=el(box,'p','Checking schedules…')
 async function update(enabled){
  try{
   const r=await fetch('/api/runtime-settings',enabled===undefined?{}:{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({enabled})})
   const data=await r.json()
   if(!r.ok)throw Error(data.error)
   status.textContent=data.scheduled+' scheduled · '+data.paused+' paused'
   const button=btn(data.enabled?'Pause all schedules':'Enable scheduling',async()=>{
    if(!confirm('Change scheduling for all organizations?'))return
    button.remove();await update(!data.enabled)
   })
   box.append(button)
  }catch(e){status.textContent=e.message}
 }
 await update()
}
sidebar.setAttribute('aria-label','Workspace navigation')
let themeStorage=null,themeChosen=false
function setTheme(value){
 if(typeof window==='undefined')return
 document.documentElement.dataset.theme=value
 $('theme').textContent=value==='dark'?'Light mode':'Dark mode'
 try{if(themeStorage)localStorage.setItem(themeStorage,JSON.stringify(value))}catch{}
}
setTheme('light')
$('theme').onclick=()=>{
 themeChosen=true
 if(!themeStorage){
  let note=$('themeHint')
  if(!note){
   note=el($('theme').parentElement,'small')
   note.id='themeHint'
   note.setAttribute('role','status')
  }
  note.textContent='Theme resets on reload unless storage is enabled.'
 }
 setTheme(document.documentElement.dataset.theme==='dark'?'light':'dark')
}
sidebar.prepend(document.querySelector('header strong').cloneNode(true))
function el(parent,tag,t,cl){let x=document.createElement(tag);x.textContent=t||'';if(cl)x.className=cl;parent.append(x);return x}
function action(parent,text,fn,primary){let b=btn(text,fn);if(primary)b.className='primary';parent.append(b)}
function go(path){location.hash=path}
let adaptNext=null
function publicationLabel(x){
 const status=cloud.publishStatus?.[x.agentId]
 const base=x.published?'Published':'Draft'
 const suffix={pending:'awaiting approval',approved:'approved, publish again',rejected:'rejected',expired:'approval expired',blocked:'blocked'}[status]
 if(!suffix)return base
 return base+' · '+(x.published?'new version ':status==='pending'?'':'publish request ')+suffix
}
function library(home){
if(home){
let h=el(page,'section','','hero');el(h,'h1',cloud.org?.brand?.message||'Build. Automate. Scale.');el(h,'p','Create an agent, connect its tools and run your first workflow.');action(h,'＋ Create agent',()=>go('p2'));action(h,'Explore workflows',()=>go('p13'));action(h,'Quick guide',()=>go('p21'))
let metrics=el(page,'div','','cards')
for(let [label,count] of [['All agents',agents.length],['Published here',agents.filter(x=>x.published).length],['Draft only',agents.filter(x=>!x.published).length]]){let m=el(metrics,'section');el(m,'small',label);el(m,'strong',String(count),'metric')}
el(page,'h2','Your agents')}
let cards=el(page,'div','','cards')
agents.forEach((x,i)=>{let c=el(cards,'section');el(c,'span',publicationLabel(x),'tag');el(c,'h2',x.nameInput||'Untitled');el(c,'p',x.goal.slice(0,120));let r=el(c,'div','','row');action(r,'Edit',()=>go('edit-'+i),true);if(x.published)action(r,'Run',()=>go('run-'+i));if(!home){if(x.agentId&&cloud.org?.role!=='Viewer')action(r,'TrialLens',()=>openTrialLens(x));action(r,'Adapt as new',()=>{adaptNext=x;go('p2')});if(x.published&&ownerPublicationOnly())return;if(x.published)action(r,'Unpublish',()=>{delete x.published;delete cloud.publishStatus?.[x.agentId];save();render()});action(r,'Delete',()=>{let b=modal('Delete this agent?');action(b,'Confirm deletion',()=>{agents.splice(i,1);save();$('modal').close();render()})})}})
if(!agents.length)action(page,'Create your first agent',()=>go('p2'))
}
function render(){
const adapt=adaptNext;adaptNext=null
stopTeam();stopFlowSession()
let hash=location.hash.slice(1),match=hash.match(/^(edit|run)-(\d+)$/),p=match?1:Number(hash.match(/^p(22|21|20|1[0-9]|[0-9])$/)?.[1]||0)
if(!visiblePage(p)||(match&&cloud.org?.role==='Viewer')){match=null;p=0}
navButton.textContent='☰  '+pages[p]
menu(false)
revision++;document.title=(match?'Agent builder':pages[p])+' · '+(cloud.org?.brand?.name||'Argov Studio')
for(const link of Array.from(sidebar.children)){
 const selected=link.getAttribute?.('href')==='#p'+(p===3?2:p)
 link.classList.toggle('active',selected)
 if(selected)link.setAttribute('aria-current','page');else link.removeAttribute('aria-current')
 if(selected&&typeof window!=='undefined'&&window.innerWidth<=760)link.scrollIntoView({block:'nearest',inline:'center'})
}
page.replaceChildren();page.hidden=!!match;document.querySelector('main').hidden=!match;document.querySelector('header').hidden=!match
if(match){idx=+match[2];if(!agents[idx]||match[1]==='run'&&!agents[idx].published)return go('p1');route();configure();if(ownerPublicationOnly())$('publish').hidden=true;$('saved').querySelector('button')?.addEventListener('click',()=>go('edit-'+idx));return}
el(page,'h1',pages[p])
if(p===22)return reviewInbox()
if(p===21)return quickGuide()
if(p<2&&cloud.org?.role==='Viewer')return viewerCatalog()
if(p===0&&cloud.org?.brand)enterpriseLink(page,cloud.org.brand);else if(p===0)el(page,'a','Explore Argov Studio').href='/welcome';if(p<2)return library(!p)
if(p===2||p===3)return designAgent(page,p===3,p===2?adapt:null)
if(p===5)knowledgePage();if(p===20)return privacyPage();if(p===19){
 el(page,'p','Marketplace purchases are disabled in staging. Browse starter skills from your Asset Library.')
 assetView='Starter collection';return extensions(8)
}
if(p===18)return billingPage();if(p===17)return costsPage();if(p===16)return platformControls();if(p===15)return organizationsPage();if(p===14)return teamPage();if(p===13)return flowPage();if(p>=11)return accountPage(p);if(p>=8)return extensions(p);toolsPage(p)
}
$('list').onchange=()=>go('edit-'+$('list').value)
$('create').onclick=()=>go('p2')
onhashchange=render
function read(k,d){try{return JSON.parse(localStorage.getItem(k))??d}catch{return d}}
const docs=read('studioDocs',[]),events=read('studioEvents',[]),prefs=read('studioPrefs',{tone:'Warm and concise',review:true})
function persist(k,d){if(cloud.enabled){queueSave();return true}try{localStorage.setItem(k,JSON.stringify(d));return true}catch{alert('Browser storage unavailable or full. Changes are temporary.');return false}}
function record(build,ok){events.unshift({agent:a.nameInput,type:build?'Workflow':'Chat',ok,time:Date.now()});events.length=Math.min(events.length,500);persist('studioEvents',events)}
function toolsPage(p){
let c=el(page,'section');c.style.marginTop='20px'
if(p===4){
 integrationPage()
el(c,'h2','AI models and providers')
el(c,'p','Review the workspace model, processing region and token prices before sending data.')
if(visiblePage(17))action(c,'Manage models',()=>openCosts(),true);else el(c,'p','Ask an Owner to change the model.')
el(c,'p','To try a workflow without an API key, open an agent and use Check workflow.')
}
if(p===5){
const legacy=el(c,'details');el(legacy,'summary','Paste text or review older sources');c=legacy;el(c,'p','Paste text or load a plain text or Markdown file. Attach a copy to an agent draft. Changes to the original will not update existing copies.')
let title=el(c,'input');title.placeholder='Source title';let body=el(c,'textarea');body.rows=5;body.placeholder='Reference text';let file=el(c,'input');file.type='file';file.accept='.txt,.md';file.onchange=async()=>{let f=file.files[0];if(!f)return;if(f.size>40000)return alert('Choose a file under 40 KB.');title.value=f.name;body.value=await f.text()}
action(c,'Save source',()=>{if(!title.value.trim()||!body.value.trim()||body.value.length>40000)return alert('Add a title and up to 40,000 characters.');docs.push({title:title.value,text:body.value});persist('studioDocs',docs);render()},true)
docs.forEach((d,i)=>{let card=el(c,'section');card.style.marginTop='12px';let detail=el(card,'details');el(detail,'summary',d.title);el(detail,'p',d.text);let r=el(card,'div','','row'),select=el(r,'select');agents.forEach((x,j)=>select.add(new Option(x.nameInput,j)));if(agents.length)action(r,'Attach to draft',()=>{let x=agents[select.value];x.notes+='\n'+d.title+'\n'+d.text;save();go('edit-'+select.value)},true);action(r,'Remove source',()=>{let b=modal('Remove from library?');action(b,'Remove',()=>{docs.splice(i,1);persist('studioDocs',docs);$('modal').close();render()})})})
}
if(p===6){
el(c,'h2','AI requests in this workspace');el(c,'p','Last 500 server responses. Message content is excluded.')
let ok=events.filter(e=>e.ok).length;el(c,'strong',ok+' successful · '+(events.length-ok)+' failed')
if(!events.length)el(c,'p','Generate steps or send a test chat to see activity here.')
for(let e of events){let r=el(c,'div','','row');el(r,'small',new Date(e.time).toLocaleString());el(r,'b',e.agent);el(r,'span',e.type+' · '+(e.ok?'Success':'Failed'))}}
if(p===7){
el(c,'h2','Defaults for new agents');let t=$('tone').cloneNode(true);t.removeAttribute('id');t.value=prefs.tone;c.append(t);let l=el(c,'label','Request human review '),rev=el(l,'input');rev.type='checkbox';rev.style.width='auto';rev.checked=prefs.review
action(c,'Save defaults',()=>{prefs.tone=t.value;prefs.review=rev.checked;if(persist('studioPrefs',prefs))status.textContent='Defaults saved.'},true)
let status=el(c,'p');el(c,'p','Agents, published snapshots, knowledge and activity stay in this workspace. See Account for sync status and backups.')
action(c,'Clear analytics',()=>{let box=modal('Clear request history?');action(box,'Confirm',()=>{events.length=0;persist('studioEvents',events);$('modal').close();render()})})}
}
