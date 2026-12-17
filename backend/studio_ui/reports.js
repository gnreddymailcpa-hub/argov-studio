// Render aggregate results only. Filters change the view, never the source calculation.
function datasetReport(root,question,payload,mode,aid,ref){
 root.replaceChildren()
 root.style.whiteSpace='normal'
 const {chart,text,executionId}=payload
 const points=chart?.points||[]
 const stamp=new Date().toISOString()
 const meta=mode+' · Agent '+aid+' · Run '+executionId+' · '+stamp
 const article=el(root,'article')
 article.style.cssText='padding:16px;border:1px solid #8886;border-radius:16px;overflow-wrap:anywhere;margin:12px 0'
 el(article,'strong',question)
 const controls=el(article,'div')
 const plot=el(article,'section')
 const answer=el(article,'details')
 answer.open=!points.length
 el(answer,'summary','Full calculation and source')
 el(answer,'p',text).style.whiteSpace='pre-wrap'
 el(article,'small',meta)
 const exportsBox=el(root,'div')
 let chosen=[],baseline=null
 function download(name,type,contents){
  const url=URL.createObjectURL(new Blob([contents],{type}))
  const link=el(exportsBox,'a')
  link.href=url
  link.download='Argov-'+executionId+'.'+name
  link.click()
  link.remove()
  setTimeout(()=>URL.revokeObjectURL(url),30000)
 }
 const notice=el(exportsBox,'p','Editors need independent Owner approval for each download. External delivery is disabled.')
 notice.setAttribute('role','status')
 const endpoint=scopedPath('/api/run')
 let pending=false
 async function requestFile(format){
  if(pending)return
  pending=true
  notice.textContent='Checking permissions…'
  controls.querySelectorAll('input,select').forEach(x=>x.disabled=true)
  const selection={format,run:executionId,indices:chosen.map(p=>points.indexOf(p)),baseline:baseline?points.indexOf(baseline):null}
  buttons.forEach(b=>b.disabled=true)
  try{
   const res=await fetch(endpoint,{method:'POST',headers:{'Content-Type':'application/json'},
    body:JSON.stringify({agentId:aid,mode,kind:'Chat',dataset:ref,input:question,action:'report.export',export:selection})})
   const data=await res.json()
   if(!res.ok)throw Error(data.error||data.detail||'Report unavailable.')
   if(!article.isConnected||endpoint!==scopedPath('/api/run'))return
   if(typeof data.file!=='string')throw Error('Report unavailable.')
   download(format,'text/'+format+';charset=utf-8',data.file)
   notice.textContent='Report generated. Keep downloaded copies secure.'
  }catch(e){notice.textContent=e.message}
  finally{pending=false;controls.querySelectorAll('input,select').forEach(x=>x.disabled=false);buttons.forEach(b=>b.disabled=!!points.length&&!chosen.length)}
 }
 action(exportsBox,'Download report',()=>requestFile('html'),true)
 if(points.length)action(exportsBox,'Download filtered CSV',()=>requestFile('csv'))
 const buttons=exportsBox.querySelectorAll('button')
 if(!points.length)return
 const fmt=n=>Number(n.toPrecision(10)).toLocaleString('en-US',{maximumSignificantDigits:10})
 const diffUnit=chart.unit==='%'?'percentage points':chart.unit
 const delta=p=>p.value-baseline.value
 controls.style.cssText='display:grid;gap:8px;grid-template-columns:repeat(auto-fit,minmax(min(100%,165px),1fr));margin:12px 0'
 function field(title,options){
  const label=el(controls,'label',title)
  const input=el(label,options?'select':'input')
  input.style.cssText='display:block;max-width:100%;width:100%;box-sizing:border-box'
  input.setAttribute('aria-label',title)
  if(options)options.forEach((name,i)=>input.add(new Option(name,i)))
  input.oninput=draw
  return input
 }
 const filter=field('Filter labels')
 filter.type='search'
 filter.placeholder='Type to narrow results'
 const sort=field('Order',['Original','Highest first','Lowest first'])
 const base=field('Compare with',['No comparison',...points.map(p=>p.label)])
 const view=field('Display',['Bars','Values only'])
 const low=Math.min(0,...points.map(p=>p.value))
 const high=chart.unit==='%'?100:Math.max(0,...points.map(p=>p.value))
 const scale=v=>100*(v-low)/(high-low||1)
 function draw(){
  plot.replaceChildren()
  chosen=points.filter(p=>p.label.toLowerCase().includes(filter.value.toLowerCase().trim()))
  baseline=points[Number(base.value)-1]
  if(+sort.value)chosen.sort((a,b)=>(+sort.value===1?-1:1)*(a.value-b.value))
  buttons.forEach(b=>b.disabled=pending||!chosen.length)
  el(plot,'h3',chart.title)
  el(plot,'p',chart.note)
  el(plot,'small',chosen.length+' of '+points.length+' shown'+(filter.value?' · Filter “'+filter.value+'”':'')+(baseline?' · Compared with '+baseline.label+' ('+fmt(baseline.value)+' '+chart.unit+')':''))
  if(!chosen.length)el(plot,'p','No matches. Clear the filter to see all results.')
  for(const p of chosen){
   const row=el(plot,'div')
   row.style.margin='16px 0'
   const line=el(row,'div')
   line.style.cssText='display:flex;gap:6px;flex-wrap:wrap;justify-content:space-between'
   el(line,'strong',p.label)
   el(line,'span',fmt(p.value)+' '+chart.unit+(p.detail?' · '+p.detail:''))
   if(!+view.value){
    const track=el(row,'div')
    track.style.cssText='position:relative;height:12px;background:#887ce326;border-radius:5px;margin:6px 0'
    const bar=el(track,'div')
    bar.style.cssText='position:absolute;height:100%;border-radius:5px;background:'+(p===baseline?'#00877c':'#7452ed')
    bar.style.left=scale(Math.min(0,p.value))+'%'
    bar.style.width=Math.abs(scale(p.value)-scale(0))+'%'
    if(low<0)el(track,'div').style.cssText='position:absolute;height:100%;border-left:1px solid;left:'+scale(0)+'%'
   }
   if(baseline)el(row,'small',p===baseline?'Reference':(delta(p)>0?'+':'')+fmt(delta(p))+' '+diffUnit)
  }
 }
 draw()
}
