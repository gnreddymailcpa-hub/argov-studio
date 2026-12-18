// Match only user-visible metadata. Never search conversations, rows, runs or provider credentials.
function discoveryRank(query, candidates){
 const ignored=new Set('the and for from with that this which who using use user users workspace draft create build agent prepare should want help please into only approved sources audience review reviewer human material supplied'.split(' '))
 const synonyms=[
  'return returns refund refunds','email emails mail','calculate calculator calculation arithmetic',
  'average mean statistics statistical','count counter counting','workflow workflows routing route',
  'subjects subject patients patient','adverse adae','summarize summarise summary summaries',
  'schedule scheduling calendar','translate translation','duplicate duplicates','quality validation validate'
 ]
 const aliases=new Map()
 for(const group of synonyms)for(const word of group.split(' '))aliases.set(word,group.split(' ')[0])
 function tokens(s){
  return new Set((String(s||'').normalize('NFKC').toLowerCase().match(/[\p{L}\p{N}]+/gu)||[])
   .filter(t=>t.length>2&&!ignored.has(t)).map(t=>aliases.get(t)||t))
 }
 const terms=tokens(query)
 const ranked=[]
 for(const c of candidates){
  const title=tokens(c.name),description=tokens(c.description)
  const hits=[...terms].filter(t=>title.has(t)||description.has(t))
  const score=hits.reduce((n,t)=>n+(title.has(t)?3:1),0)
  if(score)ranked.push({...c,score,hits})
 }
 const counts=new Map()
 return ranked.sort((a,b)=>b.score-a.score||a.name.localeCompare(b.name)).filter(c=>{
  counts.set(c.kind,(counts.get(c.kind)||0)+1)
  return counts.get(c.kind)<=2
 })
}

function discoverDraft(parent,current,query){
 const role=cloud.org?.role||'Owner'
 const eligible=()=>current()&&cloud.enabled&&['Editor','Owner'].includes(role)&&(cloud.org?.role||'Owner')===role
 if(!eligible())return ()=>[]
 const box=el(parent,'div','','discovery')
 el(box,'h3','Reuse what you have')
 el(box,'p','Matches use names and related words. Only checked built-in skills are copied when you create the draft. Opening another page discards this proposal.')
 const rows=el(box,'div')
 const status=el(box,'p')
 status.setAttribute('role','status')
 const selected=new Set()
 function local(){
  const options=[]
  agents.forEach((agent,i)=>{
   if(!agent?.nameInput)return
   options.push({kind:'Agent',name:agent.nameInput,description:agent.goal,open:()=>{
    if(agents[i]===agent)go('edit-'+i)
   }})
   if(visiblePage(13)&&Array.isArray(agent.flows))agent.flows.forEach((flow,j)=>{
    if(flow?.name)options.push({kind:'Workflow',name:flow.name,note:'In '+agent.nameInput,open:()=>{
     if(agents[i]===agent&&agent.flows[j]===flow){target=i;flowIndex=j;go('p13')}
    }})
   })
  })
  if(visiblePage(8))for(const skill of builtins)options.push({kind:'Built-in skill',name:skill.name,description:skill.body,note:skill.body,skill})
  if(visiblePage(9))for(const [key,[name,help]] of Object.entries(kit)){
   const keywords={statistics:'average mean minimum maximum total',calculate:'arithmetic'}
   options.push({kind:'Tool',name,description:help+' '+(keywords[key]||''),note:'Disabled in new drafts. Review in Tools Library.'})
  }
  return options
 }
 function renderMatches(extra=[]){
  rows.replaceChildren()
  const ranked=discoveryRank(query(),[...local(),...extra])
  for(const skill of selected)if(!ranked.some(c=>c.skill===skill))ranked.unshift({skill,name:skill.name,kind:'Selected skill',hits:[],note:skill.body})
  if(!ranked.length)el(rows,'p','No matches. Try a specific task or source name.')
  for(const c of ranked){
   const card=el(rows,'div','','design-reply')
   el(card,'small',c.kind+(c.hits.length?' · Related terms · '+c.hits.slice(0,4).join(', '):''))
   el(card,'h4',c.name)
   if(c.note)el(card,'p',c.note)
   if(c.open)card.append(btn('Open '+c.name,()=>{if(eligible())c.open()}))
   if(c.skill){
    const label=el(card,'label','Include '+c.name)
    const check=document.createElement('input')
    check.type='checkbox'
    check.checked=selected.has(c.skill)
    check.onchange=()=>check.checked?selected.add(c.skill):selected.delete(c.skill)
    label.prepend(check)
   }
  }
 }
 renderMatches()
 const refresh=btn('Find library matches',async()=>{
  if(!eligible()||refresh.disabled)return
  refresh.disabled=true
  status.textContent='Checking workspace access…'
  const extra=[]
  const missing=[]
  await Promise.all(['library','datasets'].map(async key=>{
   try{
    const r=await fetch(scopedPath('/api/'+key),{cache:'no-store',signal:AbortSignal.timeout(12000)})
    if(!r.ok)throw Error()
    const data=await r.json()
    if(data.role!==role||data.personal!==!cloud.org||!Array.isArray(data.items))throw Error()
    for(const item of data.items){
     if(item.deprecated||item.agentId||item.kind==='postgres'||(key==='library'&&item.kind!=='skill'))continue
     if(data.personal&&!item.mine)continue
     const version=data.personal?item.version:item.released
     if(!Number.isInteger(version)||version<1||!Array.isArray(item.history))continue
     const entry=item.history.find(v=>v.number===version)
     const name=key==='library'?entry?.content?.name:entry?.name
     if(typeof name!=='string'||!name)continue
     const note=(data.personal?'Personal':'Released')+' · v'+version+' · '+(key==='library'?'Use from Asset Library after saving.':'Link from Dataset Library after saving.')
     extra.push({kind:key==='library'?'Library skill':'Dataset',name,note})
    }
   }catch{missing.push(key)}
  }))
  if(!eligible()||!box.isConnected)return
  refresh.disabled=false
  renderMatches(extra)
  status.textContent=missing.length?'Could not check '+missing.join(', ')+'. Unavailable results omitted.':'Updated using current draft wording. No assets linked.'
  refresh.textContent='Refresh matches'
 })
 box.append(refresh)
 return ()=>eligible()?[...selected].map(skill=>({...skill})):[]
}
