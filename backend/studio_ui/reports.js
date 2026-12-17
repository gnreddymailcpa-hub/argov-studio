// Render aggregate results only. Filters change the view, never the source calculation.
function datasetReport(root,question,payload,mode,aid){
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
 function report(){
  const copy=article.cloneNode(true)
  copy.querySelector('div').remove()
  copy.querySelector('details').open=true
  const head='<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta http-equiv="Content-Security-Policy" content="default-src &apos;none&apos;; style-src &apos;unsafe-inline&apos;"><title>Argov analytics</title><style>body{max-width:820px;margin:4% auto;padding:12px;font:16px/1.55 system-ui;color:#191e39}small{color:#555}section>div{break-inside:avoid}*{print-color-adjust:exact}</style><body><h2>Argov Studio · Analytics</h2>'
  download('html','text/html;charset=utf-8',head+copy.outerHTML+'</body></html>')
 }
 action(exportsBox,'Download report',report,true)
 if(!points.length)return
 const fmt=n=>Number(n.toPrecision(10)).toLocaleString('en-US',{maximumSignificantDigits:10})
 const diffUnit=chart.unit==='%'?'percentage points':chart.unit
 const delta=p=>p.value-baseline.value
 function csv(){
  function cell(v){
   if(typeof v==='number')return String(v)
   let s=String(v??'')
   if(/^[\s\uFEFF]*[=+@\-＝＋＠－]|^[\t\r\n]/u.test(s))s="'"+s
   return '"'+s.replaceAll('"','""')+'"'
  }
  const rows=[['Group','Value','Unit','Detail','Reference','Difference','Difference unit','Measure','Source','Question','Mode','Agent','Run','UTC'],
   ...chosen.map(p=>[p.label,p.value,chart.unit,p.detail,baseline?.label,baseline?delta(p):'',baseline?diffUnit:'',
    chart.note,text.split('\n').at(-1),question,mode,aid,executionId,stamp])]
  download('csv','text/csv;charset=utf-8','\uFEFF'+rows.map(row=>row.map(cell).join(',')).join('\r\n'))
 }
 action(exportsBox,'Download filtered CSV',csv)
 const buttons=exportsBox.querySelectorAll('button')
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
  buttons.forEach(b=>b.disabled=!chosen.length)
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
