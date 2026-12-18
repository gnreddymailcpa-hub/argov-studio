async function legalCall(body,suffix=''){
 const r=await fetch('/api/legal'+suffix,{method:body?'POST':'GET',headers:{'Content-Type':'application/json'},body:body?JSON.stringify(body):undefined,cache:'no-store',signal:AbortSignal.timeout(15000)})
 const data=await r.json()
 if(!r.ok)throw Error(data.error||'Refresh to check the current record.')
 return data
}
let preferenceSerial=0
function applyThemePreference(s,restore){
 const previous=themeStorage
 themeStorage=s.remember?'argovTheme.'+s.storage:null
 try{
  if(previous&&previous!==themeStorage)localStorage.removeItem(previous)
  if(themeStorage){
   $('themeHint')?.remove()
   const saved=restore&&!themeChosen?read(themeStorage,null):null
   setTheme(saved==='dark'||saved==='light'?saved:document.documentElement.dataset.theme)
  }
 }catch{}
}
async function loadThemePreference(){
 const serial=++preferenceSerial
 try{
  const s=await legalCall(null,'?preference')
  if(serial===preferenceSerial)applyThemePreference(s,true)
 }catch{if(serial===preferenceSerial)themeStorage=null}
}
function legalCenter(root){
 root.replaceChildren()
 const top=el(root,'div','','row')
 action(top,'← Back',render)
 el(top,'h2','Legal & compliance')
 action(top,'Data controls and requests',()=>{if(location.hash==='#p20')render();else go('p20')})
 const status=el(root,'p','Loading documents…')
 status.setAttribute('role','status')
 const body=el(root,'div','','deploy')
 let s,busy=false,selected='privacy',mode='documents'
 const date=t=>new Date(t).toLocaleString()
 function saveFile(name,value){
  const a=document.createElement('a')
  a.href=URL.createObjectURL(new Blob([JSON.stringify(value,null,2)],{type:'application/json'}))
  a.download=name+'.json';a.click()
  setTimeout(()=>URL.revokeObjectURL(a.href),10000)
 }
 async function load(change){
  if(busy)return
  busy=true;body.inert=true
  try{
   if(change){
    await legalCall({...change,version:s.version,revision:s.revision})
    if(change.id==='cookies'&&change.decision==='Decline')applyThemePreference({remember:false})
   }
   s=await legalCall()
   preferenceSerial++
   applyThemePreference(s,false)
   status.textContent=change?'Saved · '+date(Date.now()):'Choices are recorded for your signed-in account.'
   draw()
  }catch(e){status.textContent=e.message}
  finally{busy=false;body.inert=false}
 }
 action(top,'Refresh',()=>load())
 function log(parent,items){
  if(!items.length)el(parent,'p','No choices recorded.')
  for(const i of items)el(parent,'p',date(i.time)+' · '+s.entries.find(x=>x.id===i.id).title+' · '+(i.number?'v'+i.number:'Built-in preference')+' · '+i.decision)
 }
 function draw(){
  body.replaceChildren()
  const nav=el(body,'div','','row')
  const tabs=[['documents','Documents'],['choices','My choices']]
  if(s.admin)tabs.push(['edit','Manage drafts'],['records','Account records'])
  for(const [id,label] of tabs)action(nav,label,()=>{mode=id;draw()},mode===id)
  const panel=el(body,'section','','dcbox')
  const h=t=>el(panel,'h3',t),p=t=>el(panel,'p',t)
  const storage=()=>{
   h('Optional browser storage')
   p('Essential authentication cookies support sign-in. Allow Studio to remember your display theme on this browser? Your account choice and time are recorded. You can change this later. Clear browser storage separately on other devices.')
   const row=el(panel,'div','','row')
   for(const decision of ['Allow','Decline'])action(row,decision==='Allow'?'Remember theme':s.remember?'Withdraw and remove theme':'Essential only',()=>load({action:'choice',id:'cookies',number:s.entries.find(e=>e.id==='cookies').current?.number||0,decision}))
   p(s.remember?'Theme storage allowed':'Optional storage off')
  }
  if(mode==='choices'){
   storage()
   h('Choice history');log(panel,s.history)
   action(panel,'Download my history',()=>saveFile('my-choices',s.history))
   return
  }
  if(mode==='records'){
   h('Account decisions')
   p('Owner access only. Protect downloaded records and follow the approved retention schedule.')
   const list=el(panel,'div')
   async function records(cursor=''){
    try{
     const result=await legalCall(null,'?records=1&cursor='+encodeURIComponent(cursor))
     list.replaceChildren()
     if(!result.records.length)el(list,'p','No account decisions recorded.')
     for(const item of result.records){
      const box=el(list,'details');el(box,'summary',item.account);log(box,item.history)
     }
     action(list,'Download this page',()=>saveFile('account-decisions',result.records))
     if(cursor)action(list,'First page',()=>records())
     if(result.cursor)action(list,'Next page',()=>records(result.cursor))
    }catch(e){status.textContent=e.message}
   }
   records();return
  }
  const editing=mode==='edit'
  if(editing){
   h('Review before publishing')
   p('These templates require legal review. Replace every bracketed prompt and verify the text against this installation. Publishing makes a saved version visible to signed-in users here. It does not change platform settings.')
   action(panel,'Download review pack',()=>saveFile('argov-legal-review',s.entries))
  }
  const links=el(panel,'div','','row')
  for(const d of s.entries)action(links,d.title,()=>{selected=d.id;draw()},d.id===selected)
  const doc=s.entries.find(d=>d.id===selected),v=doc.current
  h(doc.title)
  p(v?'Published v'+v.number+' · '+date(v.time):'No published version yet.')
  if(editing){
   const box=el(panel,'textarea')
   box.setAttribute('aria-label',doc.title+' draft');box.rows=15;box.maxLength=20000;box.value=doc.draft
   box.style.width='100%'
   const row=el(panel,'div','','row')
   action(row,'Save private draft',()=>load({action:'draft',id:selected,text:box.value}),true)
   action(row,'Publish reviewed version',()=>{
    if(box.value!==doc.draft){status.textContent='Save your changes before publishing.';return}
    if(confirm('Confirm legal review is complete and publish this saved document to signed-in users?'))load({action:'publish',id:selected,reviewed:true})
   })
   for(const old of doc.versions){
    const detail=el(panel,'details');el(detail,'summary','v'+old.number+' · '+date(old.time));el(detail,'pre',old.text)
   }
   return
  }
  if(v)el(panel,'pre',v.text)
  if(selected==='cookies'){storage();return}
  if(selected==='dpa'){p('Execute a separate agreement through authorized representatives. Viewing this page does not sign it.');return}
  if(!v)return
  const last=s.history.find(i=>i.id===selected&&i.number===v.number)
  p(last?'Your latest choice · '+last.decision+' · '+date(last.time):'No choice recorded for this version.')
  const row=el(panel,'div','','row')
  const agreement=['terms','ai'].includes(selected)
  for(const decision of agreement?['Accept','Decline']:['Acknowledge'])action(row,decision,()=>load({action:'choice',id:selected,number:v.number,decision}))
  p(agreement?'This records your decision. Workspace access is unchanged.':'Acknowledgment records that you saw the notice.')
 }
 load()
}
