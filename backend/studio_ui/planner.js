// Preview is ephemeral. Saving creates an ordinary editable workflow, never a run.
function planWorkflow(agent,addFlow){
 if(!cloud.enabled||!cloud.org||!['Owner','Editor'].includes(cloud.org.role))return
 const panel=el(page,'details','','planner')
 panel.classList.add('plan-start')
 panel.open=!agent.flows?.length
 el(panel,'summary','Plan a workflow')
 el(panel,'h2','What should happen next?')
 el(panel,'p','Preview a route for free. Nothing runs until you save and start it.')
 const box=el(panel,'div','','build-box')
 const label=el(box,'label')
 const input=el(label,'textarea')
 input.setAttribute('aria-label','Business request')
 input.rows=2
 input.maxLength=400
 input.placeholder='Route urgent tickets'
 const source=el(box,'select')
 source.setAttribute('aria-label','Plan source')
 source.add(new Option('No dataset · text routes',''))
 const pins=agent.datasetRefs||[]
 pins.forEach((ref,i)=>source.add(new Option((ref.id.startsWith('pg_')?'PostgreSQL':'Workbook')+' · '+ref.id.slice(0,8)+' · v'+ref.version,String(i))))
 source.hidden=!pins.length
 const controls=el(box,'div','','build-tools')
 const examples=el(panel,'div','','build-samples')
 el(panel,'small','Keep sensitive data out. Plan with AI may cost credits and supports up to four conditions. Dataset plans support adverse events by arm only.')
 const notice=el(panel,'p')
 notice.setAttribute('role','status')
 const result=el(panel,'div')
 const url=scopedPath('/api/workflows/plan')
 let generation=0
 function clear(){
  generation++
  notice.textContent=''
  result.replaceChildren()
 }
 input.oninput=source.onchange=clear
 const options=['Route tickets containing "urgent"','Prepare a review handoff','How many subjects had adverse events by arm?']
 options.forEach((text,i)=>examples.append(btn(['Priority routing','Prepare a review handoff','Events by arm'][i],()=>{
  clear()
  input.value=text
  source.value=i===2&&pins.length===1?'0':''
  if(i===2)notice.textContent=pins.length?'Check the linked dataset version.':'Link a dataset in Knowledge Base and save this agent first.'
  input.focus()
 })))
 function ready(){
  return !flowSession&&panel.isConnected&&url===scopedPath('/api/workflows/plan')&&agent===agents[target]&&agent.agentId&&
   cloud.enabled&&!cloud.saving&&!cloud.pending&&!cloud.conflict&&['Owner','Editor'].includes(cloud.org?.role)
 }
 const preview=btn('Preview plan',()=>prepare(false))
 const ai=btn('Plan with AI',()=>prepare(true))
 async function prepare(useAI){
  clear()
  if(!ready()){notice.textContent='Finish the active run, wait for cloud sync or reload the saved agent.';return}
  if(!input.value.trim()){notice.textContent='Enter a request or select an example.';return}
  const token=generation,version=cloud.version
  const body={agentId:agent.agentId,version,request:input.value.trim()}
  if(source.value!=='')body.dataset=pins[source.value]
  if(useAI){
   if(!confirm('Send the business request to the workspace model? AI charges may apply even if the plan is rejected or cancelled. No dataset rows are sent.'))return
   body.confirmAI=true
  }
  ai.disabled=preview.disabled=true
  notice.textContent='Checking the saved agent and routing policy…'
  try{
   const response=await fetch(useAI?scopedPath('/api/workflows/plan-ai'):url,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body),signal:AbortSignal.timeout(useAI?65000:15000)})
   const data=await response.json()
   if(token!==generation||!panel.isConnected)return
   if(!response.ok){notice.textContent=data.error||data.detail||'Plan unavailable.';return}
   if(!ready()||cloud.version!==version)throw Error()
   notice.textContent=useAI?'AI proposal · Check every condition. No workflow saved or run.':'Preview only · No workflow saved or run.'
   el(result,'h3',data.flow.name)
   const list=el(result,'ol')
   for(const step of data.steps)el(list,'li',step)
   el(result,'p','Saving adds an editable workflow. Check its steps and enter any trigger input before Run. After Owner approval, resume from run history. Permissions are checked again at execution.')
   const name=el(el(result,'label','New workflow name'),'input')
   name.maxLength=80
   name.value=data.flow.name
   result.append(btn('Save as workflow',()=>{
    if(token!==generation||!ready()||version!==cloud.version){clear();notice.textContent='Workspace changed. Preview again.';return}
    const value=name.value.trim()
    if(!value||(agent.flows||[]).some(f=>f.name?.trim().toLowerCase()===value.toLowerCase())){
     notice.textContent='Choose a unique workflow name.';return
    }
    generation++
    addFlow({...data.flow,name:value})
   }))
  }catch{if(token===generation){clear();notice.textContent='Unable to prepare this plan. Check sync and try again.'}}
  finally{ai.disabled=preview.disabled=false}
 }
 preview.className='primary'
 controls.append(btn('Cancel plan',()=>{clear();input.value='';source.value='';panel.open=false}),ai,preview)
 input.onkeydown=e=>{
  if(e.key==='Enter'&&(e.ctrlKey||e.metaKey)&&!e.isComposing){e.preventDefault();preview.click()}
 }
}
