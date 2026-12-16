const pages=['Dashboard','My Agents','Create Agent','Templates','Integrations','Knowledge Base','Analytics','Settings','Skills Library','Tools Library','Execution History','Memory','Account','Workflows','Teams','Organizations','Super Admin','AI Costs','Billing','Marketplace','Security & Privacy']
const paths=['M3 3h7v7H3z M14 3h7v7h-7z M3 14h7v7H3z M14 14h7v7h-7z','M4 7h16v13H4z M12 7V3 M9 13v1 M15 13v1','M12 4v16M4 12h16','M3 4h18v16H3z M3 10h18 M11 10v10','M9 15l6-6 M7 10l-3 3a5 5 0 007 7l3-3 M10 7l3-3a5 5 0 017 7l-3 3','M3 5q5-2 9 1q4-3 9-1v15q-5-2-9-1q-4-1-9 1z M12 6v13','M4 20V10 M12 20V4 M20 20v-7','M3 6h18 M3 12h18 M3 18h18 M8 4v4 M16 10v4 M9 16v4']
paths.push('M12 2l3 7 7 3-7 3-3 7-3-7-7-3 7-3z',paths[4],paths[6],paths[5],paths[7],'M3 3h6v6H3z M15 15h6v6h-6z M9 6h9v9')
paths.push('M4 20v-3a4 4 0 014-4h3a4 4 0 014 4v3 M9 4a3 3 0 100 6 3 3 0 000-6 M16 5a3 3 0 010 6 M17 14q4 0 4 6')
paths.push('M3 21h18 M5 21V3h10v18 M15 10h5v11 M8 7h4 M8 11h4 M8 15h4')
paths.push('M12 2L3 6v6q1 7 9 10 8-3 9-10V6z M8 12l3 3 5-6')
paths.push('M12 2v20 M17 6H9a3 3 0 000 6h6a3 3 0 010 6H7')
paths.push('M3 5h18v14H3z M3 10h18 M6 15h4')
paths.push('M4 9v12h16V9 M2 9l3-6h14l3 6q-3 5-7 0-3 5-6 0-4 5-7 0 M10 21v-6h4v6')
paths.push('M12 2L3 6v6q1 7 9 10 8-3 9-10V6z M9 12l2 2 4-5')
const sidebar=document.querySelector('aside'),page=$('page')
const groups=[['Studio',[0,1,2,3,13,14,19]],['Resources',[8,9,4,5,11]],['Manage',[15,6,17,18,10,12,7,20,16]]]
sidebar.innerHTML=groups.map(([title,items])=>'<h3>'+title+'</h3>'+items.map(i=>'<a '+(i===16?'id=adminLink hidden ':'')+'href="#p'+i+'"><svg aria-hidden="true" viewBox="0 0 24 24"><path d="'+paths[i]+'"/></svg>'+pages[i]+'</a>').join('')).join('')
el(sidebar,'a','Support desk').href='/support'
const guideLink=el(sidebar,'a','Customer manual');guideLink.href='/api/manual';guideLink.target='_blank';guideLink.rel='noopener'
sidebar.setAttribute('aria-label','Workspace navigation')
let themeStorage=null
function setTheme(value){
 if(typeof window==='undefined')return
 document.documentElement.dataset.theme=value
 $('theme').textContent=value==='dark'?'Light mode':'Dark mode'
 try{if(themeStorage)localStorage.setItem(themeStorage,JSON.stringify(value))}catch{}
}
setTheme('light')
$('theme').onclick=()=>setTheme(document.documentElement.dataset.theme==='dark'?'light':'dark')
sidebar.prepend(document.querySelector('header strong').cloneNode(true))
function el(parent,tag,t,cl){let x=document.createElement(tag);x.textContent=t||'';if(cl)x.className=cl;parent.append(x);return x}
function action(parent,text,fn,primary){let b=btn(text,fn);if(primary)b.className='primary';parent.append(b)}
function go(path){location.hash=path}
function start(t){agents.push({...fresh(t),...prefs});save();go('edit-'+(agents.length-1))}
function publicationLabel(x){
 const status=cloud.publishStatus?.[x.agentId]
 const base=x.published?'Published':'Draft'
 const suffix={pending:'awaiting approval',approved:'approved, publish again',rejected:'rejected',expired:'approval expired',blocked:'blocked'}[status]
 if(!suffix)return base
 return base+' · '+(x.published?'new version ':status==='pending'?'':'publish request ')+suffix
}
function library(home){
if(home){
let h=el(page,'section','','hero');el(h,'h1',cloud.org?.brand?.message||'Build. Automate. Scale.');el(h,'p','Create an agent, connect its tools and run your first workflow.');action(h,'＋ Create agent',()=>go('p2'));action(h,'Explore workflows',()=>go('p13'))
let metrics=el(page,'div','','cards')
for(let [label,count] of [['All agents',agents.length],['Published here',agents.filter(x=>x.published).length],['Draft only',agents.filter(x=>!x.published).length]]){let m=el(metrics,'section');el(m,'small',label);el(m,'strong',String(count),'metric')}
el(page,'h2','Your agents')}
let cards=el(page,'div','','cards')
agents.forEach((x,i)=>{let c=el(cards,'section');el(c,'span',publicationLabel(x),'tag');el(c,'h2',x.nameInput||'Untitled');el(c,'p',x.goal.slice(0,120));let r=el(c,'div','','row');action(r,'Edit',()=>go('edit-'+i),true);if(x.published)action(r,'Run',()=>go('run-'+i));if(!home){action(r,'Duplicate',()=>{agents.push({...structuredClone(x),agentId:undefined,flows:undefined,memory:undefined,recall:undefined,draftChat:undefined,liveChat:undefined,nameInput:x.nameInput+' copy',published:undefined});save();render()});if(x.published&&ownerPublicationOnly())return;if(x.published)action(r,'Unpublish',()=>{delete x.published;delete cloud.publishStatus?.[x.agentId];save();render()});action(r,'Delete',()=>{let b=modal('Delete this agent?');action(b,'Confirm deletion',()=>{agents.splice(i,1);save();$('modal').close();render()})})}})
if(!agents.length)action(page,'Create your first agent',()=>go('p2'))
}
function render(){
stopTeam();stopFlowSession()
let hash=location.hash.slice(1),match=hash.match(/^(edit|run)-(\d+)$/),p=match?1:Number(hash.match(/^p(20|1[0-9]|[0-9])$/)?.[1]||0)
if(cloud.org?.role==='Viewer'&&p!==20){match=null;p=15}
revision++;document.title=(match?'Agent builder':pages[p])+' · '+(cloud.org?.brand?.name||'Argov Studio')
for(const link of Array.from(sidebar.children)){
 const selected=link.getAttribute?.('href')==='#p'+p
 link.classList.toggle('active',selected)
 if(selected)link.setAttribute('aria-current','page');else link.removeAttribute('aria-current')
 if(selected&&typeof window!=='undefined'&&window.innerWidth<=760)link.scrollIntoView({block:'nearest',inline:'center'})
}
page.replaceChildren();page.hidden=!!match;document.querySelector('main').hidden=!match;document.querySelector('header').hidden=!match
if(match){idx=+match[2];if(!agents[idx]||match[1]==='run'&&!agents[idx].published)return go('p1');route();configure();if(ownerPublicationOnly())$('publish').hidden=true;$('saved').querySelector('button')?.addEventListener('click',()=>go('edit-'+idx));return}
el(page,'h1',pages[p]);if(p===0&&cloud.org?.brand)enterpriseLink(page,cloud.org.brand);else if(p===0)el(page,'a','Explore Argov Studio').href='/welcome';if(p<2)return library(!p)
if(p===2||p===3){el(page,'p','Choose a starting point. Each selection creates an editable draft.');let cards=el(page,'div','','cards');for(let t of (p===2?[templates.at(-1),...templates.slice(0,-1)]:templates.slice(0,-1))){let c=el(cards,'section');el(c,'h2',t[0]);el(c,'p',t[1]||'Describe your own agent from scratch.');action(c,t[1]?'Use template':'Start blank',()=>start(t),true)}return}
if(p===20)return privacyPage();if(p===19)return marketplacePage();if(p===18)return billingPage();if(p===17)return costsPage();if(p===16)return adminPage();if(p===15)return organizationsPage();if(p===14)return teamPage();if(p===13)return flowPage();if(p>=11)return accountPage(p);if(p>=8)return extensions(p);toolsPage(p)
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
el(c,'span',key?'Session key entered':server?'Server key configured':'Key required','tag')
el(c,'h2','OpenAI · GPT-4.1 mini')
el(c,'p','Generate workflow steps and run chats. Messages, instructions and attached notes go to OpenAI. Keys entered here expire on reload. API charges may apply.')
action(c,'Manage connection',()=>$('connect').click(),true)
el(c,'p','To try a workflow without an API key, open an agent and use Check workflow.')
}
if(p===5){
el(c,'h2','Add reference material');el(c,'p','Paste text or load a plain text or Markdown file. Attach a copy to an agent draft. Changes to the original will not update existing copies.')
let title=el(c,'input');title.placeholder='Source title';let body=el(c,'textarea');body.rows=5;body.placeholder='Reference text';let file=el(c,'input');file.type='file';file.accept='.txt,.md';file.onchange=async()=>{let f=file.files[0];if(!f)return;if(f.size>40000)return alert('Choose a file under 40 KB.');title.value=f.name;body.value=await f.text()}
action(c,'Save source',()=>{if(!title.value.trim()||!body.value.trim()||body.value.length>40000)return alert('Add a title and up to 40,000 characters.');docs.push({title:title.value,text:body.value});persist('studioDocs',docs);render()},true)
docs.forEach((d,i)=>{let card=el(page,'section');card.style.marginTop='12px';let detail=el(card,'details');el(detail,'summary',d.title);el(detail,'p',d.text);let r=el(card,'div','','row'),select=el(r,'select');agents.forEach((x,j)=>select.add(new Option(x.nameInput,j)));if(agents.length)action(r,'Attach to draft',()=>{let x=agents[select.value];x.notes+='\n'+d.title+'\n'+d.text;save();go('edit-'+select.value)},true);action(r,'Remove source',()=>{let b=modal('Remove from library?');action(b,'Remove',()=>{docs.splice(i,1);persist('studioDocs',docs);$('modal').close();render()})})})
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
