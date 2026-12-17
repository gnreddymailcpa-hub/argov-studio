async function knowledgePage(wrap=el(page,'section'),imported=null){
 wrap.replaceChildren()
 const notice=el(wrap,'p',imported?'Document saved. Refreshing library…':'Loading documents…')
 notice.setAttribute('role','status')
 const url=scopedPath('/api/knowledge')
 async function api(body){
  const response=await fetch(url,body?{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)}:{})
  const data=await response.json()
  if(!response.ok)throw Error(data.error||'Document unavailable.')
  return data
 }
 function run(box,label,job,primary=false){
  action(box,label,async()=>{
   try{notice.textContent='';await job()}
   catch(e){notice.textContent=e.message;notice.scrollIntoView({block:'nearest'})}
  },primary)
 }
 try{
  const data=await api(),agent=agents[idx],edit=data.role!=='Viewer'
  const saved=data.items.find(item=>item.id===imported)
  notice.textContent=imported?'Document saved.':''
  if(saved){
   const h=saved.history.find(item=>item.number===saved.version)
   notice.textContent='Imported '+h.name+' · '+h.count+' passages. '+(data.personal?'Select Link to draft below.':'Submit for approval before linking to your agent.')
   notice.style.fontWeight='bold'
   data.items=[saved,...data.items.filter(item=>item!==saved)]
  }
  if(edit)action(wrap,'Dataset Library · Excel, CSV and PostgreSQL',()=>datasetPage(wrap),true)
  el(wrap,'h2','Document library')
  el(wrap,'p','Search your documents locally. Linked agents send matching passages to the workspace model. Published agents keep their versions until republished.')
  const upload=(box,doc)=>{
   const file=el(box,'input');file.type='file';file.accept='.pdf,.docx,.xlsx,.csv,.txt,.md';file.style.maxWidth='100%'
   file.setAttribute('aria-label',doc?'Replacement document':'New document')
   const label=doc?'Upload new version':'Import document'
   const button=btn(label,async()=>{
    if(button.disabled)return
    const f=file.files[0]
    button.disabled=file.disabled=true
    try{
     if(!f||!f.size||f.size>2000000)throw Error('Choose a non-empty file up to 2 MB.')
     button.textContent='Importing…'
     status.textContent='Reading '+f.name+'…'
     const content=await new Promise((ok,fail)=>{const r=new FileReader();r.onload=()=>ok(r.result.split(',')[1]);r.onerror=r.onabort=()=>fail(Error('Cannot read file.'));r.readAsDataURL(f)})
     status.textContent='Extracting text from '+f.name+'…'
     const result=await api({action:doc?'edit':'create',id:doc?.id,revision:doc?.revision,name:f.name,file:content})
     if(wrap.isConnected)await knowledgePage(wrap,result.id)
    }catch(e){
     status.textContent='Import failed. '+e.message
     status.scrollIntoView({block:'nearest'})
    }finally{
     button.disabled=file.disabled=false
     button.textContent=label
    }
   })
   if(!doc)button.className='primary'
   box.append(button)
   const status=el(box,'div')
   status.setAttribute('role','status')
   status.style.cssText='flex-basis:100%;font-weight:600;overflow-wrap:anywhere'
   file.addEventListener('change',()=>{status.textContent=''})
  }
  if(edit){
   el(wrap,'small','PDF, DOCX, XLSX, CSV, TXT or Markdown · 2 MB · 250,000 extracted characters for XLSX/CSV, 100,000 for other files · 1,500 passages. Remove sensitive information before uploading.')
   upload(el(wrap,'div','','row'))
   const select=el(wrap,'select');select.setAttribute('aria-label','Target agent')
   agents.forEach((x,i)=>select.add(new Option(x.nameInput||'Untitled agent',i)))
   select.value=idx;select.onchange=()=>{idx=Number(select.value);a=agents[idx];render()}
   select.style.maxWidth='100%'
   for(const ref of agent?.knowledgeRefs||[]){
    const doc=data.items.find(x=>x.id===ref.id)
    const name=doc?.history.find(x=>x.number===ref.version)?.name||'Unavailable'
    run(wrap,'Remove '+name+' v'+ref.version+' from draft',()=>{agent.knowledgeRefs=agent.knowledgeRefs.filter(x=>x!==ref);save();render()})
   }
  }
  if(!data.items.length)el(wrap,'p','No documents yet. Import a file or use a shared document once it is approved.')
  for(const doc of data.items){
   const card=el(wrap,'section');card.style.cssText='margin-top:16px;overflow-wrap:anywhere'
   const version=el(card,'select');version.style.maxWidth='100%';version.setAttribute('aria-label','Document version')
   for(const h of doc.history)version.add(new Option(h.name+' · v'+h.number+' · '+h.count+' passages',h.number))
   version.value=doc.version
   const detail=el(card,'div')
   function draw(){
    detail.replaceChildren()
    const v=Number(version.value),base={id:doc.id,revision:doc.revision,version:v}
    el(detail,'p',doc.deprecated?'Withdrawn':doc.review===v?'Awaiting review':doc.released===v?'Approved for organization':doc.mine?'Private version':'Earlier approved version')
    if(doc.deprecated)return
    const query=el(detail,'input');query.placeholder='Search this version';query.style.maxWidth='100%'
    const row=el(detail,'div','','row'),results=el(detail,'div')
    function lookup(action){return async()=>{
     const out=await api({...base,action,query:query.value})
     results.replaceChildren()
     if(!out.results.length)el(results,'p','No matching passages.')
     for(const part of out.results){el(results,'strong',part.location);el(results,'p',part.text)}
    }}
    run(row,'Search',lookup('search'));run(row,'Read version',lookup('read'))
    if(!edit)return
    if(agent&&(data.personal||doc.released===v)){
     run(row,'Link to draft',()=>{
      const refs=(agent.knowledgeRefs||[]).filter(x=>x.id!==doc.id)
      if(refs.length>=5)throw Error('Remove a link first. Five documents per agent.')
      agent.knowledgeRefs=[...refs,{id:doc.id,version:v}];save();render()
     },true)
    }
    function change(label,action){
     run(row,label,async()=>{
      if(!confirm(label+'? '+(action==='deprecate'?'Linked runs will be blocked.':'This applies to version '+v+'.')))return
      await api({...base,action});render()
     })
    }
    if(doc.mine){
     if(!data.personal&&v===doc.version&&!doc.review&&doc.released!==v)change('Submit for approval','submit')
     if(v!==doc.version)change('Restore as new version','rollback')
     const more=el(detail,'details');el(more,'summary','Replace document');upload(more,doc)
    }
    if(!doc.mine&&data.role==='Owner'&&doc.review===v){change('Approve','approve');change('Reject','reject')}
    if(doc.mine||(data.role==='Owner'&&doc.released))change('Withdraw document','deprecate')
   }
   version.onchange=draw;draw()
  }
 }catch(e){notice.textContent=(imported?'Document saved. Reload the library. ':'')+e.message}
}
