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
 function discuss(){
  root.replaceChildren()
  el(root,'small','GUIDED SETUP   ·   '+(answers.length+1)+' / 4')
  el(root,'h2','Describe your process')
  el(root,'p','Answer four questions or go straight to a draft. Discussion stays on this page. Keep confidential data out of your answers.')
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
  if(!i)button(row,'Quick draft',()=>next(true))
  button(row,'Cancel',reset)
  if(!i){
   procedure()
   const row=el(root,'div','','row')
   button(row,'Start blank',()=>review({name:'',goal:'',steps:[''],back:reset}))
   button(row,'Browse templates',catalogue)
   if(agents.length)button(row,'Adapt an agent',chooseAgent)
  }
  if(i){
   button(row,'Back',()=>{const last=answers.pop();discuss();root.querySelector('textarea').value=last})
   input.focus()
  }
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
 function procedure(){
  const panel=el(root,'details','','procedure')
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
  const included=discoverDraft(root,current,()=>[name.value,purpose.value,...(sourceDraft?fields.map(f=>f.value):[])].join(' '))
  const change=field(root,'Optional guidance for AI','',400)
  change.placeholder='For example, add a check for duplicate records.'
  el(root,'small','Suggest steps sends the goal, current steps and guidance to the workspace model and may incur charges. It replaces the proposed steps only.')
  const notice=el(root,'p')
  notice.setAttribute('role','status')
  const row=el(root,'div','','row')
  const saveButton=button(row,'Create draft',()=>{
   if(!current()||request)return
   if(!cloud.enabled||cloud.conflict||cloud.org?.role==='Viewer'){notice.textContent='Check workspace access and resolve any save conflict first.';return}
   const steps=fields.map(f=>f.value.trim())
   if(!name.value.trim()||!purpose.value.trim()||steps.some(s=>!s)){notice.textContent='Complete the name, goal and every step.';return}
   if(agents.some(item=>item.nameInput?.trim().toLowerCase()===name.value.trim().toLowerCase())){notice.textContent='An agent already has this name. Choose another name or open the existing agent.';return}
   const picked=included()
   done=true
   const draft=fresh([name.value.trim(),purpose.value.trim(),steps,proposal.notes||'',proposal.sample||''])
   draft.tone=prefs.tone
   draft.review=prefs.review
   draft.permissions={}
   if(picked.length)draft.skills=picked
   agents.push(draft)
   save()
   go('edit-'+(agents.length-1))
  },true)
  const suggest=button(row,'Suggest steps with AI',async()=>{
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
