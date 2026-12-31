// Only fixed operation names cross the isolated frame boundary.
async function openTrialLens(agent){
 const version=cloud.version,agentId=agent.agentId
 const dialog=el(document.body,'dialog')
 dialog.style.cssText='width:98vw;max-width:1500px;height:96vh;max-height:96vh;padding:10px'
 const top=el(dialog,'div','','row')
 el(top,'b','TrialLens · '+agent.nameInput)
 action(top,'Close and clear',()=>dialog.close())
 const status=el(dialog,'small','Checking Studio permissions…')
 status.role='status'
 const controller=new AbortController()
 const channel=new MessageChannel()
 dialog.onclose=()=>{controller.abort();channel.port1.close();dialog.remove()}
 dialog.showModal()
 async function permit(operation){
  if(!cloud.enabled||cloud.saving||cloud.pending||cloud.conflict||version!==cloud.version)throw Error('Finish saving and reopen TrialLens.')
  const res=await fetch(scopedPath('/api/triallens'),{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({agentId,version,operation}),signal:AbortSignal.any([controller.signal,AbortSignal.timeout(15000)])})
  const reply=await res.json()
  if(!res.ok||reply.authorized!==true)throw Error(reply.error||'Permission denied.')
  return reply
 }
 try{
  const authorized=await permit('open')
  if(!dialog.open)return
  const frame=el(dialog,'iframe')
  frame.title='TrialLens private investigator'
  frame.setAttribute('sandbox','allow-scripts'+(authorized.owner?' allow-downloads':''))
  frame.style.cssText='width:100%;height:calc(100% - 95px);border:0;display:block'
  frame.referrerPolicy='no-referrer'
  // Pass a task label only. Never inject saved instructions, secrets or memory into HTML.
  const focus=/reconcil|linkage|duplicate/i.test(agent.goal)?'linkage':/safety|adverse/i.test(agent.goal)?'safety':/quer(y|ies)/i.test(agent.goal)?'query':'general'
  const scope='Focus · '+focus+' · Local analysis · Studio logs permission checks only. '+(authorized.owner?'Review required for report download.':'Editor session · Downloads disabled.')
  status.textContent=scope
  channel.port1.onmessage=async e=>{
   const op=e.data
   if(!['inspect','investigate','export'].includes(op)||!dialog.open)return
   try{
    const grant=await permit(op)
    if(grant.owner!==authorized.owner)throw Error('Role changed. Reopen the investigator.')
    status.textContent=scope
    channel.port1.postMessage(true)
   }catch(err){status.textContent=err.message;channel.port1.postMessage(false)}
  }
  frame.onload=()=>frame.contentWindow.postMessage({kind:'studio-init',focus},'*',[channel.port2])
  frame.srcdoc=authorized.document
 }catch(err){status.textContent=err.message}
}
