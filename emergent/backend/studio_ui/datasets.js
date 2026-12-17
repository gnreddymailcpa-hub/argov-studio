async function datasetPage(wrap,message=''){
 wrap.replaceChildren()
 const url=scopedPath('/api/datasets')
 const status=el(wrap,'p',message)
 status.setAttribute('role','status')
 let busy=false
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
 function upload(box,item){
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
   run(preview,'Import selected sheets',async()=>{
    const sheets=selected()
    if(!sheets.length)throw Error('Select at least one sheet.')
    await api({...payload,action:item?'edit':'create',id:item?.id,revision:item?.revision,sheets})
    await datasetPage(wrap,'Saved '+f.name+' privately.')
   },true)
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
  upload(wrap)
  if(!data.personal)el(wrap,'p','Submit a version for review. Another Owner must approve it before linking.')
  const target=el(wrap,'select')
  target.setAttribute('aria-label','Target agent')
  target.style.maxWidth='100%'
  agents.forEach((agent,i)=>target.add(new Option(agent.nameInput||'Untitled agent',i)))
  target.value=idx
  const list=el(wrap,'div')
  function draw(){
   list.replaceChildren()
   const agent=agents[target.value]
   const refs=agent?.datasetRefs||[]
   function link(id,version){
    const next=refs.filter(r=>r.id!==id)
    if(version)next.push({id,version})
    if(next.length>5)throw Error('Link up to five datasets.')
    agent.datasetRefs=next
    save()
    status.textContent='Draft link updated. Check cloud save before publishing.'
    draw()
   }
   function ask(ref,mode){
    const version=data.items.find(x=>x.id===ref.id&&!x.deprecated)?.history.find(h=>h.number===ref.version)
    if(!version)return
    const panel=el(list,'details')
    el(panel,'summary','Ask dataset · '+mode+' · '+version.name+' v'+ref.version)
    const sheet=version.profile[0].sheet
    const examples=['Summary','Missing values in '+sheet,'How many rows in '+sheet+'?','Count distinct '+version.profile[0].columns[0].name+' in '+sheet]
    const names=version.profile.map(p=>p.sheet)
    if(names.includes('ADSL')&&names.includes('ADAE'))examples.push('How many subjects had adverse events?','Match ADSL and ADAE on USUBJID')
    if(names.includes('ADAE')&&version.profile.some(p=>p.sheet==='ADSL'&&p.columns.some(c=>c.name==='ARM')))examples.push('How many subjects had adverse events by arm?')
    if(version.profile.some(p=>p.sheet==='ADSL'&&p.columns.some(c=>c.name==='AGE')))examples.push('Average AGE in ADSL','Summary AGE in ADSL')
    const group=version.profile.flatMap(p=>p.columns.filter(c=>c.distinct>1&&c.distinct<=20&&p.rows>=5*c.distinct).map(c=>'Count by '+c.name+' in '+p.sheet))
    examples.push(...group.slice(0,2))
    el(panel,'p','Use exact column names. Try summary, missing, count by or median followed by a column and “in” plus the sheet name.')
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
      if(!agent.agentId||!question)throw Error('Save the agent and enter a question.')
      const response=await fetch(scopedPath('/api/run'),{method:'POST',headers:{'Content-Type':'application/json'},
       body:JSON.stringify({agentId:agent.agentId,kind:'Chat',mode,dataset:ref,input:question})})
      const payload=await response.json()
      if(!response.ok)throw Error(payload.error||payload.detail||'Calculation unavailable.')
      if(question===input.value.trim())datasetReport(result,question,payload,mode,agent.agentId,ref)
     }catch(e){result.textContent=e.message}
     status.textContent=''
    },true)
   }
   for(const ref of agent?.published?.datasetRefs||[])ask(ref,'published')
   for(const ref of refs){
    ask(ref,'draft')
    const v=data.items.find(x=>x.id===ref.id)?.history.find(h=>h.number===ref.version)
    run(list,'Unlink '+(v?.name||'unavailable dataset')+' v'+ref.version,()=>link(ref.id))
   }
   if(!data.items.length)el(list,'p','No datasets yet.')
   for(const item of data.items){
    const box=el(list,'section','','card')
    box.style.overflowWrap='anywhere'
    const change=(label,action,version)=>run(box,label,async()=>{
     await api({action,id:item.id,revision:item.revision,version})
     await datasetPage(wrap,'Dataset updated.')
    })
    el(box,'h3',item.history.at(-1).name)
    el(box,'p',item.owner)
    if(item.deprecated){el(box,'p','Withdrawn');continue}
    for(const h of [...item.history].reverse()){
     const v=h.number
     const details=el(box,'details')
     details.open=v===item.version
     el(details,'summary','v'+v+' · '+(item.released===v?'Approved':item.review===v?'Awaiting review':item.mine?'Private or previous version':'Previous version'))
     profile(details,h.profile)
     if(agent&&(data.personal||item.released===v))run(details,'Link v'+v+' to draft',()=>link(item.id,v),true)
    }
    if(item.mine){
     if(!data.personal&&!item.review&&item.released!==item.version)change('Submit for approval','submit',item.version)
     const replace=el(box,'details')
     el(replace,'summary','Upload new version')
     upload(replace,item)
     run(box,'Withdraw dataset',async()=>{
      if(!confirm('Withdraw this dataset and disable its links?')){status.textContent='';return}
      await api({action:'deprecate',id:item.id,revision:item.revision})
      await datasetPage(wrap,'Dataset withdrawn.')
     })
    }else if(item.review&&data.role==='Owner'){
     change('Approve v'+item.review,'approve',item.review)
     change('Reject v'+item.review,'reject',item.review)
    }
   }
  }
  target.onchange=draw
  draw()
 }catch(e){status.textContent=e.message}
}
