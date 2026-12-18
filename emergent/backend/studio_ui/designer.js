// Keep the proposal in this view only. Save through the existing workspace queue.
function designAgent(parent,showTemplates=false,adapt=null){
 if(cloud.org?.role==='Viewer')return
 const root=el(parent,'section','','designer')
 const endpoint=scopedPath('/api/run'), workspace=agents
 const questions=[
  ['What should this agent accomplish?','Draft a weekly summary of customer returns'],
  ['Who will use the result?','Customer support leads'],
  ['Which approved sources should it use?','Returns workbook and policy, or none'],
  ['Who should review the draft?','Support manager']
 ]
 const answers=[]
 let proposal,request,done=false
 const current=()=>root.isConnected&&workspace===agents&&endpoint===scopedPath('/api/run')&&!done
 function button(row,text,fn,primary=false){
  const b=btn(text,fn)
  if(primary)b.className='primary'
  row.append(b)
  return b
 }
 function reset(){
  request?.abort()
  request=null
  answers.length=0
  proposal=null
  discuss()
 }
 function field(container,title,value,limit){
  const label=el(container,'label',title)
  const input=el(label,'textarea')
  input.rows=2
  input.maxLength=limit
  input.value=value
  return input
 }
 function icon(host,path){
  const ns='http://www.w3.org/2000/svg',svg=document.createElementNS(ns,'svg')
  svg.setAttribute('viewBox','0 0 24 24')
  svg.setAttribute('aria-hidden','true')
  const shape=document.createElementNS(ns,'path')
  shape.setAttribute('d',path)
  svg.append(shape)
  host.prepend(svg)
 }
 function welcome(){
  const hero=el(root,'div','','build-start')
  const mark=el(hero,'div','','build-mark')
  icon(mark,'M10 3Q11 12 19 13Q11 14 10 22Q9 14 1 13Q9 12 10 3Z M19 2V8 M16 5H22')
  el(hero,'h2','What should your agent do?')
  el(hero,'p','Describe a task in your own words. You can edit the draft before saving.')
  const box=el(hero,'div','','build-box')
  const input=el(box,'textarea')
  input.setAttribute('aria-label',questions[0][0])
  input.placeholder='Example: Turn meeting notes into follow-up emails…'
  input.maxLength=800
  input.rows=3
  const hint=el(box,'p')
  hint.setAttribute('role','status')
  const tools=el(box,'div','','build-tools')
  const attach=button(tools,'Upload SOP',()=>{panel.open=!panel.open})
  icon(attach,'M20 11L11 20A6 6 0 0 1 3 12L13 2A4 4 0 0 1 19 8L9 18A2 2 0 0 1 6 15L15 6')
  function begin(quick){
   if(request||!current())return
   if(!input.value.trim()){hint.textContent='Describe a task to get started.';input.focus();return}
   answers.push(input.value.trim())
   if(quick)review()
   else discuss()
  }
  const guide=button(tools,'Guide me',()=>input.value.trim()?begin(false):discuss(true))
  guide.title='Answer three more questions about your audience, sources and reviewer'
  const preview=button(tools,'Preview draft',()=>begin(true),true)
  icon(preview,'M4 12H20 M13 5L20 12L13 19')
  input.onkeydown=e=>{
   if(e.key==='Enter'&&(e.ctrlKey||e.metaKey)&&!e.isComposing){e.preventDefault();begin(true)}
  }
  const panel=procedure(box)
  attach.setAttribute('aria-expanded','false')
  panel.ontoggle=()=>attach.setAttribute('aria-expanded',String(panel.open))
  input.oninput=()=>{hint.textContent=''}
  const samples=el(hero,'div','','build-samples')
  for(const [title,text] of [
   ['Analyze a dataset','Summarize an approved dataset, flag missing values and compare results by group.'],
   ['Draft replies','Draft replies to customer questions using our approved returns policy.'],
   ['Summarize meetings','Turn meeting notes into a summary with decisions, owners and next steps.']
  ])button(samples,title,()=>{input.value=text;hint.textContent='';input.focus()})
  const more=el(hero,'div','','build-links')
  button(more,'Browse templates',catalogue)
  if(agents.length)button(more,'Adapt an agent',chooseAgent)
  button(more,'Start blank',()=>review({name:'',goal:'',steps:[''],back:reset}))
 }
 function discuss(guided=false){
  root.replaceChildren()
  if(!answers.length&&!guided)return welcome()
  el(root,'small','GUIDED SETUP   ·   '+(answers.length+1)+' / 4')
  el(root,'h2','Describe your process')
  el(root,'p','Keep sensitive details out of your answers.')
  for(const [i,text] of answers.entries()){
   el(root,'small',questions[i][0])
   el(root,'div',text,'design-reply')
  }
  const i=answers.length
  const input=field(root,questions[i][0],'',i?220:800)
  input.placeholder=questions[i][1]
  const hint=el(root,'p')
  hint.setAttribute('role','status')
  const row=el(root,'div','','row')
  function next(quick){
   if(!input.value.trim()){hint.textContent='Enter an answer to continue.';input.focus();return}
   answers.push(input.value.trim())
   if(quick||answers.length===questions.length)review()
   else discuss()
  }
  button(row,i===3?'Review draft':'Continue',()=>next(false),true)
  button(row,'Back',()=>{const last=answers.pop();discuss();root.querySelector('textarea').value=last||''})
  button(row,'Cancel',reset)
  input.focus()
 }
 function catalogue(){
  root.replaceChildren()
  el(root,'h2','Choose a template')
  el(root,'p','Preview and edit the instructions before saving.')
  const cards=el(root,'div','','cards')
  for(const t of templates.slice(0,-1)){
   const card=el(cards,'section')
   el(card,'h3',t[0])
   el(card,'p',t[1])
   button(card,'Use template',()=>review({...fresh(t),name:t[0],back:catalogue}),true)
  }
  button(root,'Other starting points',reset)
 }
 function chooseAgent(){
  root.replaceChildren()
  el(root,'h2','Adapt an agent')
  el(root,'p','Copy the goal and steps only. Review them for sensitive content.')
  const list=el(root,'div','','row')
  for(const agent of agents)button(list,agent.nameInput||'Untitled',()=>adaptAgent(agent))
  button(root,'Other starting points',reset)
 }
 function adaptAgent(agent){
  if(!current()||!agents.includes(agent))return reset()
  review({name:(agent.nameInput||'Agent').slice(0,75)+' copy',goal:agent.goal||'',
   steps:agent.steps?.length?[...agent.steps]:[''],back:chooseAgent})
 }
 function procedure(box){
  const panel=el(box,'details','','procedure')
  el(panel,'summary','Start from a procedure (SOP)')
  el(panel,'p','Preview sends a file to the workspace server for text extraction. No AI call or library upload. Use non-sensitive text, up to 2 MB and 200 lines. Scans need OCR.')
  const file=el(panel,'input')
  file.type='file'
  file.accept='.txt,.md,.pdf,.docx'
  file.setAttribute('aria-label','Procedure file')
  const status=el(panel,'p')
  status.setAttribute('role','status')
  button(panel,'Preview procedure',async()=>{
   const f=file.files[0]
   if(!f?.size||f.size>2000000){status.textContent='Choose a non-empty file up to 2 MB.';return}
   const controller=request=new AbortController()
   const controls=[...root.querySelectorAll('button,input,textarea')].filter(b=>b.textContent!=='Cancel')
   controls.forEach(c=>c.disabled=true)
   status.textContent='Reading procedure…'
   const timer=setTimeout(()=>controller.abort(),30000)
   try{
    const content=await new Promise((ok,fail)=>{
     const reader=new FileReader()
     reader.onload=()=>ok(reader.result.split(',')[1])
     reader.onerror=fail
     reader.readAsDataURL(f)
    })
    if(!current()||request!==controller)return
    const r=await fetch(scopedPath('/api/procedure-preview'),{method:'POST',signal:controller.signal,
     headers:{'Content-Type':'application/json'},body:JSON.stringify({name:f.name,content})})
    const data=await r.json()
    if(!current()||request!==controller)return
    if(!r.ok){status.textContent=data.error||data.detail||'Preview unavailable.';return}
    choose(f.name,data)
   }catch{status.textContent='Preview failed. Check access and try a smaller file.'}
   finally{
    clearTimeout(timer)
    controls.forEach(c=>c.disabled=false)
    if(request===controller)request=null
   }
  })
  return panel
 }
 function choose(filename,data){
  root.replaceChildren()
  const ctx=data.context
  el(root,'h2','Choose procedure steps')
  el(root,'p',filename+' · Check the extracted order against the original. Select up to 12 instructions you trust. Shorten long lines to 500 characters.')
  const title=field(root,'Agent name',(ctx.title||filename.replace(/\.[^.]+$/,'')).slice(0,80),80)
  const goal=field(root,'Purpose',ctx.purpose||'Prepare a draft following the selected procedure.',800)
  const audience=field(root,'Audience',ctx.audience||'Workspace users',220)
  const sources=field(root,'Approved sources',ctx.sources||'Ask for approved material before proceeding.',220)
  const reviewer=field(root,'Human reviewer',ctx.reviewer||'Confirm the responsible reviewer before use.',220)
  const choices=data.candidates.map(line=>{
   const item=el(root,'div','','design-reply')
   const label=el(item,'label',line.location+(line.listed?' · List item':''))
   const box=document.createElement('input')
   box.type='checkbox'
   label.prepend(box)
   const text=field(item,'Extracted text',line.text,500)
   if(line.text.length>500)el(item,'small','Shorten before selecting.')
   return {box,text}
  })
  const hint=el(root,'p')
  hint.setAttribute('role','status')
  const row=el(root,'div','','row')
  button(row,'Review selected steps',()=>{
   const selected=choices.filter(c=>c.box.checked).map(c=>c.text.value.trim())
   if(!selected.length||selected.length>12||selected.some(s=>!s||s.length>500)){
    hint.textContent='Select 1–12 non-empty steps of up to 500 characters each.';return
   }
   const values=[goal,audience,sources,reviewer].map(f=>f.value.trim())
   if(!title.value.trim()||values.some(s=>!s)){hint.textContent='Complete all five fields.';return}
   answers.splice(0,answers.length,...values)
   const nodes=[...root.childNodes]
   review({name:title.value.trim(),steps:selected,back:()=>{root.replaceChildren(...nodes);title.focus()}})
  },true)
  button(row,'Cancel',reset)
  title.focus()
 }
 function review(sourceDraft){
  const [outcome,audience='Workspace users',source='Approved material supplied by the user',reviewer='A human reviewer']=answers
  const goal=[outcome,'Audience: '+audience,'Sources: '+source,'Review by: '+reviewer].join('\n')
  proposal=sourceDraft?{...sourceDraft,goal:sourceDraft.goal??goal}:{name:outcome.slice(0,60),goal,steps:[
   'Check that the required material is available and approved. Ask for missing information.',
   'Prepare the requested draft for '+audience+'. Use only supported facts.',
   'Identify evidence and uncertainties. Leave the decision to '+reviewer+'.'
  ]}
  root.replaceChildren()
  el(root,'small','REVIEW   ·   UNSAVED')
  el(root,'h2','Review your agent')
  const name=field(root,'Agent name',proposal.name,80)
  name.rows=1
  const purpose=field(root,'Goal, audience, sources and reviewer',proposal.goal,1800)
  purpose.rows=5
  el(root,'p','Sources and reviewers are instructions only. Link approved data and configure approval rules separately. No tools, connections or schedules are granted.')
  if(proposal.notes)el(root,'p','Template reference notes: '+proposal.notes)
  if(proposal.sample)el(root,'p','Sample input: '+proposal.sample)
  const list=el(root,'div')
  let fields
  function draw(steps){
   list.replaceChildren()
   fields=steps.map((step,i)=>field(list,'Step '+(i+1),step,500))
  }
  draw(proposal.steps)
  const edit=el(root,'div','','row')
  button(edit,'Add step',()=>{
   if(request||fields.length>=12)return
   fields.push(field(list,'Step '+(fields.length+1),'',500))
   fields.at(-1).focus()
  })
  button(edit,'Remove last step',()=>{
   if(!request&&fields.length>1)fields.pop().parentElement.remove()
  })
  const extras=el(root,'details','','build-extra')
  el(extras,'summary','Skills and related work')
  const included=discoverDraft(extras,current,()=>[name.value,purpose.value,...(sourceDraft?fields.map(f=>f.value):[])].join(' '))
  const ai=el(root,'details','','build-extra')
  el(ai,'summary','Refine steps with AI')
  const change=field(ai,'Optional guidance for AI','',400)
  change.placeholder='For example, add a check for duplicate records.'
  el(ai,'small','Suggest steps sends the goal, current steps and guidance to the workspace model and may incur charges. It replaces the proposed steps only.')
  const notice=el(root,'p')
  notice.setAttribute('role','status')
  const row=el(root,'div','','row')
  const saveButton=button(row,'Create draft',async()=>{
   if(!current()||request)return
   if(!cloud.enabled||cloud.conflict||cloud.org?.role==='Viewer'){notice.textContent='Check workspace access and resolve any save conflict first.';return}
   const steps=fields.map(f=>f.value.trim())
   if(!name.value.trim()||!purpose.value.trim()||steps.some(s=>!s)){notice.textContent='Complete the name, goal and every step.';return}
   if(agents.some(item=>item.nameInput?.trim().toLowerCase()===name.value.trim().toLowerCase())){notice.textContent='An agent already has this name. Choose another name or open the existing agent.';return}
   if(cloud.pending&&!cloud.saving){
    root.inert=true
    try{await flush()}finally{root.inert=false}
   }
   if(!current()||request||cloud.pending||cloud.saving||cloud.conflict){
    notice.textContent='Wait for cloud sync or resolve the save conflict before creating a draft.'
    return
   }
   const picked=included()
   const draft=fresh([name.value.trim(),purpose.value.trim(),steps,proposal.notes||'',proposal.sample||''])
   draft.tone=prefs.tone
   draft.review=prefs.review
   draft.permissions={}
   if(picked.length)draft.skills=picked
   done=true
   root.inert=true
   notice.textContent='Saving draft…'
   try{await saveWorkspace(draft)}finally{root.inert=false}
   if(!root.isConnected||workspace!==agents||endpoint!==scopedPath('/api/run'))return
   if(!draft.agentId||!agents.includes(draft)){
    done=false
    notice.textContent=cloud.conflict
     ?'Workspace changed. Draft not saved. Copy your answers before reloading.'
     :'Save unconfirmed. Keep this tab open and check My Agents in another tab before retrying.'
    return
   }
   go('edit-'+agents.indexOf(draft))
  },true)
  const suggest=button(ai,'Suggest steps with AI',async()=>{
   if(request||!current()||!purpose.value.trim())return
   const input=[purpose.value.trim(),'Current steps:',...fields.map(f=>f.value.trim()),'Guidance: '+change.value.trim()].join('\n')
   if(input.length>4000){notice.textContent='Shorten the goal, steps or guidance to fit 4,000 characters.';return}
   const active=request=new AbortController()
   const controls=[saveButton,suggest,purpose,change,...fields]
   controls.forEach(c=>c.disabled=true)
   const timer=setTimeout(()=>active.abort(),65000)
   notice.textContent='Preparing suggested steps…'
   try{
    const r=await fetch(endpoint,{method:'POST',signal:active.signal,headers:{'Content-Type':'application/json'},
     body:JSON.stringify({kind:'Builder',input})})
    const data=await r.json()
    if(!current()||request!==active)return
    if(!r.ok){notice.textContent=data.error||'AI drafting is unavailable.';return}
    const steps=JSON.parse(data.text)
    if(!Array.isArray(steps)||steps.length<3||steps.length>6||steps.some(s=>typeof s!=='string'||!s.trim()||s.length>500))throw Error()
    draw(steps)
    notice.textContent='Suggested steps ready. Check them before creating the draft.'
   }catch{
    if(current()&&request===active)notice.textContent='No usable suggestion. Your steps are unchanged.'
   }finally{
    clearTimeout(timer)
    controls.forEach(c=>c.disabled=false)
    if(request===active)request=null
   }
  })
  button(row,sourceDraft?.goal!==undefined?'Back':'Edit answers',()=>{
   request?.abort()
   request=null
   if(sourceDraft){sourceDraft.back();return}
   const last=answers.pop()
   discuss()
   root.querySelector('textarea').value=last
  })
  button(row,'Cancel',()=>{reset();request=null})
  name.focus()
 }
 if(adapt)adaptAgent(adapt)
 else if(showTemplates)catalogue()
 else discuss()
}
