// Both entry points use the governed calculation route. Never include chat
// history, prompt configuration, model keys or tools in a dataset request.
const incidenceQuestion='How many subjects had adverse events by arm?'
async function calculateDataset(agentId,mode,dataset,input){
 if(!agentId||!input)throw Error('Save the agent and enter a question.')
 if(input.length>300)throw Error('Use a dataset question of 300 characters or fewer.')
 const response=await fetch(scopedPath('/api/run'),{method:'POST',headers:{'Content-Type':'application/json'},
  signal:AbortSignal.timeout(30000),body:JSON.stringify({agentId,kind:'Chat',mode,dataset,input})})
 const result=await response.json()
 if(!response.ok)throw Error(result.error||result.detail||'Calculation unavailable.')
 return result
}

// A separate read-only comparison. Never append a draft to chat or report history.
function shadowPanel(box,published){
 const panel=el(box,'details')
 panel.style.cssText='margin:12px 0;padding:12px 16px;border:1px solid #8384b755;border-radius:12px;min-width:0;overflow-wrap:anywhere'
 const title=el(panel,'summary','Shadow review')
 title.style.cssText='font-weight:650;cursor:pointer'
 el(panel,'p','Compare the fixed calculation with a rule-based check. No AI charges, exports or changes to your agent.')
 const goal=el(panel,'select')
 goal.setAttribute('aria-label','Review question')
 goal.style.cssText='width:100%;min-width:0;margin-bottom:10px'
 const memory=el(panel,'div')
 memory.style.cssText='padding:10px 12px;margin:4px 0 14px;border-left:3px solid #8a73ed;background:#8277db0d;border-radius:6px'
 el(memory,'strong','Private consistency check')
 el(memory,'p','Compare future reviews with your first verified result for this question and version. Keep a fingerprint and status for 7 days or 100 reviews. No rows or answers are saved here.')
 const summary=el(memory,'small')
 summary.setAttribute('aria-live','polite')
 summary.style.display='block'
 const manage=el(memory,'button','Enable for 7 days')
 manage.type='button'
 manage.style.marginTop='8px'
 let requestNo=0,enabled=false
 function showMemory(state){
  requestNo++
  enabled=state.enabled
  manage.disabled=false
  manage.textContent=enabled?'Forget and turn off':'Enable for 7 days'
  if(!enabled){summary.textContent='Off · Only this review will run.';return}
  const labels={waiting:'Waiting for the first review',first:'Reference saved',stable:'Matches the first review',changed:'Change detected · Ask an Owner to investigate'}
  summary.textContent=labels[state.status]+' · '+state.count+' of 100 · Expires '+new Date(state.expiresAt).toLocaleString()
 }
 async function loadMemory(operation='status'){
  if(!panel.open||!pin)return
  const seq=++requestNo, endpoint=scopedPath('/api/shadow-memory')
  const body={operation,agentId:agents[idx].agentId,mode:published?'published':'draft',dataset:pin,input:goal.value}
  const current=()=>seq===requestNo&&panel.isConnected&&panel.open&&endpoint===scopedPath('/api/shadow-memory')&&agents[idx]?.agentId===body.agentId
  manage.disabled=true
  button.disabled=true
  summary.textContent='Checking private settings…'
  try{
   const response=await fetch(endpoint,{method:'POST',headers:{'Content-Type':'application/json'},
    signal:AbortSignal.timeout(10000),body:JSON.stringify(body)})
   const state=await response.json()
   if(!current())return
   if(!response.ok||typeof state.enabled!=='boolean')throw Error(state.error||state.detail||'Private settings unavailable.')
   button.disabled=false
   showMemory(state)
  }catch(error){
   if(current()){
    summary.textContent=error.message+' Reopen the review to refresh.'
    button.disabled=false
   }
  }
 }
 manage.onclick=()=>{
  if(enabled&&!confirm('Delete this private reference and stop automatic comparisons?'))return
  clear()
  loadMemory(enabled?'forget':'enable')
 }
 const button=el(panel,'button','Compare in shadow','primary')
 button.type='button'
 const output=el(panel,'div')
 output.setAttribute('role','status')
 output.setAttribute('aria-live','polite')
 let pin,active
 function clear(){
  requestNo++
  summary.textContent=''
  manage.disabled=true
  active?.abort()
  active=null
  output.replaceChildren()
  button.disabled=false
 }
 goal.onchange=()=>{clear();loadMemory()}
 panel.ontoggle=()=>{if(panel.open)loadMemory();else clear()}
 button.onclick=async()=>{
  output.replaceChildren()
  const controller=active=new AbortController()
  const agentId=agents[idx].agentId, rev=revision, endpoint=scopedPath('/api/run')
  const mode=published?'published':'draft'
  const body={agentId,kind:'Chat',mode,dataset:pin,input:goal.value,shadow:true}
  const current=()=>active===controller&&panel.isConnected&&panel.open&&rev===revision&&
   agents[idx]?.agentId===agentId&&endpoint===scopedPath('/api/run')&&goal.value===body.input
  button.disabled=true
  output.textContent='Checking the linked version…'
  const timer=setTimeout(()=>controller.abort(),20000)
  try{
   const response=await fetch(endpoint,{method:'POST',headers:{'Content-Type':'application/json'},
    signal:controller.signal,body:JSON.stringify(body)})
   const data=await response.json()
   if(!current())return
   if(!response.ok||data.shadow?.status!=='matched')throw Error(data.error||data.detail||'Review unavailable.')
   showMemory(data.memory)
   const review=data.shadow
   output.replaceChildren()
   el(output,'h4','Results match · Draft for human review')
   el(output,'small',review.source+' · '+mode+' agent v'+review.agentVersion)
   const draft=el(output,'p',review.draft)
   draft.style.whiteSpace='pre-wrap'
   el(output,'small','Descriptive results only. Review the source and denominators before interpretation.')
   const evidence=el(output,'details')
   evidence.style.margin='12px 0'
   el(evidence,'summary','Fixed result and checks ('+review.checks.length+' of '+review.maxChecks+')')
   el(evidence,'p',review.baseline).style.whiteSpace='pre-wrap'
   if(review.path==='timeout_retry')el(evidence,'p','The first database read timed out. Access was rechecked before one retry on the same source.')
   if(review.path==='group_repeated_events')el(evidence,'p','The check switched to grouping repeated events by subject to avoid double counting.')
   const list=el(evidence,'ol')
   for(const check of review.checks)el(list,'li',check)
   el(evidence,'small','Policy v'+review.plannerVersion+' · Run '+data.executionId)
  }catch(error){
   if(current()&&enabled)await loadMemory()
   if(current())output.textContent='Review stopped. '+(controller.signal.aborted?'Time limit reached.':error.message)
  }finally{
   clearTimeout(timer)
   if(active===controller){
    if(!current())output.replaceChildren()
    button.disabled=false
    active=null
   }
  }
 }
 return ref=>{
  clear()
  pin=ref
  panel.hidden=!pin
  goal.replaceChildren()
  if(!pin)return
  goal.add(new Option('Adverse events by arm',incidenceQuestion))
  if(!pin.id.startsWith('pg_'))goal.add(new Option('Mean age','Average AGE in ADSL'))
  loadMemory()
 }
}

function datasetChatSource(box){
 const published=agents[idx]?.published===a
 const refs=a.datasetRefs||[]
 const draft=agents[idx]?.datasetRefs||[]
 if(!refs.length&&!(published&&draft.length))return
 const label=el(box,'label','Answer from')
 const select=el(label,'select')
 select.id='chatDataset'
 select.style.cssText='display:block;width:100%;min-width:0;margin:6px 0'
 select.setAttribute('aria-label','Answer from')
 const info=el(box,'small')
 const missing='This dataset is linked only to the draft. Test the draft or publish the linked version with any required approval.'
 if(refs.length!==1)select.add(new Option(refs.length?'Choose a linked dataset':'No published dataset',''))
 const options=refs.map(({id,version},i)=>{
  const option=new Option('Dataset #'+id.slice(0,8)+' · v'+version,String(i))
  select.add(option)
  return option
 })
 select.add(new Option('AI chat · no dataset access','ai'))
 const review=shadowPanel(box,published)
 function explain(){
  review(refs[select.value])
  const ai=select.value==='ai'
  info.textContent=ai?'Messages go to the workspace model. AI charges may apply.':
   !refs.length?missing:select.value===''?'Choose one dataset before sending.':
   (published?'Published':'Draft')+' · No AI charge. Dataset answers stay out of saved chat and AI prompts. Try “'+(refs[select.value].id.startsWith('pg_')?incidenceQuestion:'Summary')+'”.'
  $('message').placeholder=ai?'Send a message to your agent…':'Ask about the linked dataset…'
 }
 select.onchange=()=>{
  $('notice').textContent=''
  explain()
 }
 explain()
 if(!refs.length)return
 // Names are display-only. Always use the selected snapshot's ID and version.
 fetch(scopedPath('/api/datasets')).then(r=>r.ok?r.json():null).then(data=>{
  if(!select.isConnected||!data)return
  refs.forEach(({id,version},i)=>{
   const item=data.items.find(x=>x.id===id)
   const v=item?.history.find(h=>h.number===version)
   if(v)options[i].textContent=v.name+' · v'+version+' · #'+id.slice(0,8)+(item.deprecated?' · Withdrawn':'')
  })
 }).catch(()=>{}) // Stable labels remain usable if metadata cannot be loaded.
}

async function datasetChat(select,question,rev){
 const agent=agents[idx]
 const mode=agent.published===a?'published':'draft'
 const ref=a.datasetRefs?.[select.value]
 if(!ref)throw Error(a.datasetRefs?.length?'Choose a linked dataset first.':'Link the dataset and publish the updated draft first.')
 const endpoint=scopedPath('/api/run')
 select.disabled=true
 try{
  const result=await calculateDataset(agent.agentId,mode,ref,question)
  if(rev!==revision||!select.isConnected||endpoint!==scopedPath('/api/run'))return
  // Keep these turns on screen only. Neither recall nor later AI calls
  // should receive questions, column names or results from this channel.
  const chat=$('chat')
  chat.querySelector('.empty')?.remove()
  el(chat,'div',question,'bubble user')
  const answer=el(chat,'div','','bubble assistant')
  el(answer,'div',result.text,'datasetResult')
  const details=el(answer,'details')
  el(details,'summary','Report and downloads')
  datasetReport(el(details,'div'),question,result,mode,agent.agentId,ref)
  chat.scrollTop=chat.scrollHeight
  if($('message').value.trim()===question)$('message').value=''
  $('notice').textContent='Calculated from the linked version · No AI charge'
 }finally{select.disabled=false}
}

async function datasetPage(wrap,message='',selectedAgent=idx,match=null){
 wrap.replaceChildren()
 const url=scopedPath('/api/datasets')
 const status=el(wrap,'p',match?'Loading dataset…':message)
 status.setAttribute('role','status')
 let busy=false
 function reveal(node){
  node.tabIndex=-1
  node.focus({preventScroll:true})
  node.scrollIntoView({block:'center'})
 }
 function date(value){return value?new Date(value).toLocaleString():''}
 function tag(id){return '#'+id.slice(0,8)}
 async function api(body){
  const res=await fetch(url,body?{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)}:{})
  const result=await res.json()
  if(!res.ok)throw Error(result.error||result.detail||'Dataset unavailable.')
  return result
 }
 function run(box,label,job,primary=false){
  const button=btn(label,async()=>{
   if(busy)return
   busy=button.disabled=true
   status.textContent='Working…'
   try{await job()}catch(e){status.textContent=e.message;status.scrollIntoView({block:'nearest'})}
   finally{busy=button.disabled=false}
  })
  if(primary)button.className='primary'
  box.append(button)
 }
 function profile(box,sheets,choose=false){
  const selection=[]
  for(const sheet of sheets){
   const label=el(box,'label')
   if(choose){
    const input=el(label,'input')
    input.type='checkbox'
    input.checked=true
    selection.push({input,name:sheet.sheet})
   }
   el(label,'strong',sheet.sheet+' · '+sheet.rows+' rows · '+sheet.columns.length+' columns')
   const details=el(box,'details')
   el(details,'summary','Column quality')
   for(const col of sheet.columns)el(details,'p',col.name+' · '+col.missing+' missing · '+col.distinct+' distinct')
  }
  return ()=>selection.filter(x=>x.input.checked).map(x=>x.name)
 }
 function upload(box,target,item){
  const file=el(box,'input')
  file.type='file'
  file.accept='.xlsx,.csv'
  file.style.maxWidth='100%'
  file.setAttribute('aria-label',item?'New version':'Choose spreadsheet')
  const preview=document.createElement('div')
  file.onchange=()=>preview.replaceChildren()
  run(box,item?'Preview replacement':'Preview sheets',async()=>{
   preview.replaceChildren()
   const f=file.files[0]
   if(!f||!f.size||f.size>2000000)throw Error('Select a file up to 2 MB.')
   const encoded=await new Promise((ok,fail)=>{
    const reader=new FileReader()
    reader.onload=()=>ok(reader.result.split(',')[1])
    reader.onerror=reader.onabort=()=>fail(Error('Cannot read file.'))
    reader.readAsDataURL(f)
   })
   const payload={name:f.name,file:encoded}
   const data=await api({...payload,action:'preview'})
   status.textContent=''
   if(f!==file.files[0])return
   el(preview,'p','Choose sheets to save')
   const selected=profile(preview,data.profile,true)
   const choices=document.createElement('div')
   preview.onchange=()=>choices.replaceChildren()
   async function commit(existing,separate=false){
    const sheets=selected()
    if(!sheets.length)throw Error('Select at least one sheet.')
    if(existing?.review&&!confirm('Saving a new version cancels the pending review. Continue?')){
     status.textContent='Import cancelled.'
     return
    }
    const result=await api({...payload,action:existing?'edit':'create',id:existing?.id,
                            revision:existing?.revision,sheets,separate})
    if(result.chooseVersion){
     status.textContent=''
     choices.replaceChildren()
     const warning=el(choices,'p','You already have a dataset with this name. The selected data differs. Choose where to save it. Existing links keep their current versions.')
     for(const option of result.chooseVersion){
      run(choices,'Save as v'+(option.version+1)+' · '+tag(option.id)+' · created '+date(option.created),
          ()=>commit(option),true)
     }
     run(choices,'Create separate dataset',()=>commit(null,true))
     action(choices,'Cancel',()=>choices.replaceChildren())
     reveal(warning)
     return
    }
    const note=result.duplicate?'Already imported. No copy was created.':'Saved '+f.name+' privately.'
    await datasetPage(wrap,note,target.value,result)
   }
   run(preview,'Import selected sheets',()=>commit(item),true)
   preview.append(choices)
   preview.scrollIntoView({block:'nearest'})
  },true)
  box.append(preview)
 }
 action(wrap,'Back to documents',()=>knowledgePage(wrap))
 el(wrap,'h2','Dataset Library')
 el(wrap,'p','Preview sends the file to your workspace for validation. Remove sensitive data first. Use XLSX or UTF-8 CSV up to 2 MB with unique headers and no formulas. Only visible sheets with data are included.')
 el(wrap,'p','Link a version, then use Ask dataset below. Calculations run on the workspace server without sending rows to an AI provider.')
 try{
  const data=await api()
  const target=document.createElement('select')
  upload(wrap,target)
  if(data.items.some(x=>x.kind==='postgres'))el(wrap,'p','Select an agent to see its approved PostgreSQL sources.')
  if(!data.personal)el(wrap,'p','Submit a workbook version for review. Another Owner must approve it before linking.')
  wrap.append(target)
  target.setAttribute('aria-label','Target agent')
  target.style.maxWidth='100%'
  agents.forEach((agent,i)=>target.add(new Option(agent.nameInput||'Untitled agent',i)))
  target.value=selectedAgent
  const list=el(wrap,'div')
  function draw(openId){
   list.replaceChildren()
   const agent=agents[target.value]
   const refs=agent?.datasetRefs||[]
   const panels=new Map()
   function openQuestions(id){
    const panel=panels.get(id)
    if(panel){
     panel.open=true
     reveal(panel.querySelector('summary'))
    }
   }
   function link(id,version){
    const next=refs.filter(r=>r.id!==id)
    if(version)next.push({id,version})
    if(next.length>5)throw Error('Link up to five datasets.')
    agent.datasetRefs=next
    save()
    status.textContent='Draft link updated. Check cloud save before publishing.'
    draw(version?id:null)
   }
   function ask(ref,mode){
    const version=data.items.find(x=>x.id===ref.id&&!x.deprecated)?.history.find(h=>h.number===ref.version)
    if(!version)return
    const panel=el(list,'details')
    if(mode==='draft')panels.set(ref.id,panel)
    el(panel,'summary','Ask dataset · '+mode+' · '+version.name+' v'+ref.version+' · '+tag(ref.id))
    const pg=ref.id.startsWith('pg_')
    const sheet=version.profile[0]?.sheet
    const examples=pg?[incidenceQuestion]:['Summary','Missing values in '+sheet,'How many rows in '+sheet+'?','Count distinct '+version.profile[0].columns[0].name+' in '+sheet]
    const names=version.profile.map(p=>p.sheet)
    if(names.includes('ADSL')&&names.includes('ADAE'))examples.push('How many subjects had adverse events?','Match ADSL and ADAE on USUBJID')
    if(names.includes('ADAE')&&version.profile.some(p=>p.sheet==='ADSL'&&p.columns.some(c=>c.name==='ARM')))examples.push('How many subjects had adverse events by arm?')
    if(version.profile.some(p=>p.sheet==='ADSL'&&p.columns.some(c=>c.name==='AGE')))examples.push('Average AGE in ADSL','Summary AGE in ADSL')
    const group=version.profile.flatMap(p=>p.columns.filter(c=>c.distinct>1&&c.distinct<=20&&p.rows>=5*c.distinct).map(c=>'Count by '+c.name+' in '+p.sheet))
    examples.push(...group.slice(0,2))
    el(panel,'p',pg?'PostgreSQL · one approved calculation · cutoff '+version.cutoff:'Use exact column names. Try summary, missing, count by or median followed by a column and “in” plus the sheet name.')
    const input=el(panel,'input')
    input.style.width='100%'
    input.style.boxSizing='border-box'
    input.maxLength=300
    input.setAttribute('aria-label','Dataset question')
    input.value=examples[0]
    const result=el(panel,'div')
    result.style.whiteSpace='pre-wrap'
    result.style.overflowWrap='anywhere'
    result.setAttribute('role','status')
    for(const example of examples)action(panel,example,()=>{input.value=example;result.textContent=''})
    input.oninput=()=>{result.textContent=''}
    run(panel,'Calculate',async()=>{
     const question=input.value.trim()
     result.textContent='Calculating…'
     try{
     const payload=await calculateDataset(agent.agentId,mode,ref,question)
      if(question===input.value.trim())datasetReport(result,question,payload,mode,agent.agentId,ref)
     }catch(e){result.textContent=e.message}
     status.textContent=''
    },true)
   }
   for(const ref of agent?.published?.datasetRefs||[])ask(ref,'published')
   for(const ref of refs){
    ask(ref,'draft')
    const v=data.items.find(x=>x.id===ref.id)?.history.find(h=>h.number===ref.version)
    run(list,'Unlink '+(v?.name||'unavailable dataset')+' v'+ref.version+' · '+tag(ref.id),()=>link(ref.id))
   }
   if(!data.items.length)el(list,'p','No datasets yet.')
   for(const item of data.items){
    if(item.agentId&&item.agentId!==agent?.agentId)continue
    const box=el(list,'section','','card')
    box.style.overflowWrap='anywhere'
    const change=(label,action,version)=>run(box,label,async()=>{
     await api({action,id:item.id,revision:item.revision,version})
     await datasetPage(wrap,'Dataset updated.',target.value)
    })
    el(box,'h3',item.history.at(-1).name)
    el(box,'p',item.owner+' · '+tag(item.id))
    if(item.deprecated){el(box,'p','Withdrawn');continue}
    for(const h of [...item.history].reverse()){
     const v=h.number
     const details=el(box,'details')
     const found=match?.id===item.id&&(match.version||item.version)===v
     const linked=refs.some(r=>r.id===item.id&&r.version===v)
     const published=agent?.published?.datasetRefs?.some(r=>r.id===item.id&&r.version===v)
     details.open=found||v===item.version||linked||published
     el(details,'summary','v'+v+' · '+(item.released===v?'Approved':item.review===v?'Awaiting review':item.mine?'Private or previous version':'Previous version'))
     if(found){
      const notice=el(details,'p',message)
      status.textContent=''
      match=null
      reveal(notice)
     }
     if(h.cutoff)el(details,'p','Read-only · '+incidenceQuestion+' · cutoff '+h.cutoff)
     if(h.uploadedAt)el(details,'p','Uploaded '+date(h.uploadedAt))
     if(linked){
      el(details,'p','Already linked to '+(agent.nameInput||'Untitled agent')+' · draft')
      action(details,'Ask dataset',()=>openQuestions(item.id),true)
     }
     if(published)el(details,'p','Linked to published agent')
     profile(details,h.profile)
     if(agent&&!linked&&(data.personal||item.released===v))run(details,'Link v'+v+' to draft',()=>link(item.id,v),true)
    }
    if(item.mine){
     if(!data.personal&&!item.review&&item.released!==item.version)change('Submit for approval','submit',item.version)
     const replace=el(box,'details')
     el(replace,'summary','Upload new version')
     upload(replace,target,item)
     run(box,'Withdraw dataset',async()=>{
      if(!confirm('Withdraw this dataset and disable its links?')){status.textContent='';return}
      await api({action:'deprecate',id:item.id,revision:item.revision})
      await datasetPage(wrap,'Dataset withdrawn.',target.value)
     })
    }else if(item.review&&data.role==='Owner'){
     change('Approve v'+item.review,'approve',item.review)
     change('Reject v'+item.review,'reject',item.review)
    }
   }
   if(openId)openQuestions(openId)
  }
  target.onchange=()=>draw()
  draw()
  if(match)status.textContent='The dataset is unavailable. Refresh the library.'
 }catch(e){status.textContent=e.message}
}
