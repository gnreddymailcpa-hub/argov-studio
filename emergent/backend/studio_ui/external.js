const tokens=new Map()
function endpoint(raw){
 const u=new URL(raw)
 if(u.protocol!=='https:'||u.username||u.password||u.hash||u.search||u.origin===location.origin)throw Error('Use a separate HTTPS endpoint without credentials, query or fragment.')
 return u.href
}
function parameters(value){
 if(!value||Array.isArray(value)||typeof value!=='object')throw Error('Enter a JSON object.')
 return value
}
async function transport(c,body,session={}){
 await externalCheck()
 const url=new URL(endpoint(c.url)),method=c.kind==='GET'?'GET':'POST'
 const headers={Accept:'application/json'}
 if(tokens.has(c.url))headers.Authorization='Bearer '+tokens.get(c.url)
 if(c.kind==='MCP'){
 headers.Accept='application/json, text/event-stream'
 if(session.id)headers['Mcp-Session-Id']=session.id
 if(session.protocol)headers['MCP-Protocol-Version']=session.protocol
 }
 const options={method,headers,credentials:'omit',referrerPolicy:'no-referrer',redirect:'error',cache:'no-store',signal:AbortSignal.timeout(25000)}
 if(method==='GET'){
 for(let [name,val] of Object.entries(body)){
 if(typeof val==='object')throw Error('Use simple query values.')
 url.searchParams.set(name,String(val))
 }
 }else{headers['Content-Type']='application/json';options.body=JSON.stringify(body)}
 let response
 try{response=await fetch(url.href,options)}catch{throw Error('No confirmed response. Check HTTPS, browser CORS permissions and connection status before retrying.')}
 if(!response.ok)throw Error('HTTP '+response.status+' · Check authorization and endpoint.')
 if(c.kind==='MCP'){
 session.id=response.headers.get('Mcp-Session-Id')||session.id
 if(!body.id)return
 }
 let sse=response.headers.get('content-type')?.includes('text/event-stream')
 let text='',decoder=new TextDecoder(),reader=response.body?.getReader()
 if(reader)try{
 while(true){
 let {done,value}=await reader.read()
 text+=decoder.decode(value,{stream:!done})
 if(text.length>500000)throw Error('Response exceeds 500,000 characters.')
 if(sse&&c.kind==='MCP'){
 for(let block of text.split(/\r?\n\r?\n/)){
 let data=block.split(/\r?\n/).filter(l=>l.startsWith('data:')).map(l=>l.slice(5)).join('\n')
 if(data)try{let msg=JSON.parse(data);if(msg.id===body.id)return msg}catch{}
 }
 }
 if(done)break
 }
 }finally{await reader.cancel().catch(()=>{})}
 if(c.kind!=='MCP')return text||'HTTP '+response.status+' · Empty response'
 return JSON.parse(text)
}
async function mcp(c,operation,args){
 let session={},id=0
 async function rpc(method,params){
 let message=await transport(c,{jsonrpc:'2.0',method,params,id:++id},session)
 if(message.id!==id||message.error||!message.result)throw Error(message.error?.message||'Unexpected MCP reply.')
 return message.result
 }
 let init=await rpc('initialize',{protocolVersion:'2025-06-18',capabilities:{},clientInfo:{name:'Argov Studio',version:'7.0'}})
 if(!['2025-06-18','2025-03-26','2025-11-25'].includes(init.protocolVersion))throw Error('Unsupported MCP protocol version.')
 session.protocol=init.protocolVersion
 await transport(c,{jsonrpc:'2.0',method:'notifications/initialized'},session)
 if(operation){
 let result=await rpc('tools/call',{name:operation,arguments:args})
 if(result.isError)throw Error('MCP tool reported an error. Check the provider before retrying.')
 return JSON.stringify(result.structuredContent??result.content)
 }
 let found=[],cursor
 do{
 let page=await rpc('tools/list',cursor?{cursor}:{})
 found.push(...page.tools);cursor=page.nextCursor
 if(id>12)throw Error('Too many pages of tools.')
 }while(cursor)
 return found
}
function externalFunctions(x){
 return (x.connections||[]).flatMap((c,i)=>!c.enabled?[]:[{
 type:'function',name:'external_'+i,label:c.label,
 description:(c.label+' · '+(c.operation||c.kind)+' · '+c.description).slice(0,800),
 parameters:c.schema||{type:'object',properties:{},additionalProperties:true}
 }])
}
function approveExternal(c,args,ai){
 return new Promise(resolve=>{
 let b=modal('Review external request')
 el(b,'b',c.kind+' · '+(c.operation||c.label))
 el(b,'p',c.url)
 el(b,'p',c.operation==='postgrest_read'&&c.url.startsWith('Private read · ')?'Read up to ten rows from the approved view. No arguments are sent to a model.':'Server-managed credentials. '+(ai?'The response will go to the configured AI provider. ':'')+'This request may change external data.')
 let pre=el(b,'pre',JSON.stringify(args,null,2));pre.style.cssText='white-space:pre-wrap;overflow-wrap:anywhere;max-height:35vh;overflow:auto'
 let yes=false
 $('modal').onclose=()=>{if($('modal').open)return;$('modal').onclose=null;resolve(yes)}
 action(b,'Cancel',()=>$('modal').close())
 action(b,'Approve once',()=>{yes=true;$('modal').close()},true)
 })
}
async function invokeExternal(x,name,args,ai){
 if(!externalFunctions(x).some(t=>t.name===name))throw Error('Integration disabled.')
 const original=x.connections[Number(name.slice(9))]
 const c=original.kind==='Provider'?providerCard(original):original
 let state='Failed'
 try{
 parameters(args)
 if(!await approveExternal(c,args,ai)){state='Declined';throw Error('Request cancelled.')}
 if(!c.enabled||!x.connections.includes(original))throw Error('Integration removed.')
 if(!c.id||ai)throw Error('Use an administrator-configured connector with manual confirmation.')
 const {id,kind,url,label,operation,revision}=c
 const response=await fetch(connectorPath(x),{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({id,args,confirmed:true,reviewed:{id,kind,url,label,operation,revision}})})
 const data=await response.json()
 if(!response.ok)throw Error(data.error||'Connector unavailable.')
 let result=data.output
 state='Completed'
 return result.length>20000?result.slice(0,20000)+' [truncated]':result
 }finally{
 logs.unshift({agent:x.nameInput,tool:c.label,state,time:Date.now()});logs.length=Math.min(logs.length,500);persist('toolHistory',logs)
 }
}
function manualExternal(x,op){
 let b=modal(op.label)
 const c=x.connections[Number(op.name.slice(9))]
 let readArgs
 if(c.kind==='Provider')readArgs=providerInputs(b,c)
 else{
 el(b,'p','Arguments · JSON object')
 let schema=el(b,'details');el(schema,'summary','Input schema');el(schema,'p',JSON.stringify(op.parameters))
 let input=el(b,'textarea');input.rows=6;input.value='{}'
 readArgs=()=>parameters(JSON.parse(input.value))
 }
 let error=el(b,'p')
 action(b,'Review request',async()=>{
 let args
 try{args=readArgs()}catch(e){error.textContent=e.message;return}
 $('modal').close()
 setTimeout(async()=>{
 let result
 try{result=await invokeExternal(x,op.name,args,false)}catch(e){result=e.message}
 if(!$('modal').open){let out=el(modal(op.label),'pre',result);out.style.cssText='white-space:pre-wrap;overflow-wrap:anywhere'}
 },50)
 },true)
}
function connectorPath(x){
 const url=new URL(scopedPath('/api/connectors'),location.origin)
 url.searchParams.set('agentId',x.agentId)
 return url
}
function integrationPage(){
 connectionLibrary(agents[target]||agents[0])
 let box=el(page,'section');box.style.marginTop='16px'
 el(box,'h2','External tools')
 el(box,'p','An administrator supplies approved HTTPS destinations and credentials. You review each request before sending it.')
 if(!agents.length)return action(box,'Create agent',()=>go('p2'))
 if(target>=agents.length)target=0
 let x=agents[target],bar=el(box,'div','','row'),select=el(bar,'select')
 agents.forEach((item,i)=>select.add(new Option(item.nameInput,i,false,i===target)))
 select.onchange=()=>{target=+select.value;render()}
 action(bar,'Open builder',()=>go('edit-'+target))

 el(box,'p','Enable a saved connector to run it manually or from an interactive workflow.')
 for(let [i,c] of (x.connections||[]).entries()){
 let card=el(box,'section');el(card,'b',c.label+' · '+(c.operation||c.kind));el(card,'p',c.url)
 let r=el(card,'div','','row')
 action(r,c.enabled?'Disable':'Enable',()=>{c.enabled=!c.enabled;save();render()},!c.enabled)
 if(c.enabled)action(r,'Run',()=>manualExternal(x,externalFunctions(x).find(t=>t.name==='external_'+i)))
 action(r,'Remove',()=>{x.connections.splice(i,1);save();render()})
 }
 const catalog=el(box,'section')
 el(catalog,'h2','Approved REST and MCP tools')
 if(!x.agentId)return el(catalog,'p','Save this agent first.')
 fetch(connectorPath(x)).then(async r=>{
 const data=await r.json()
 if(!r.ok)throw Error(data.error)
 if(!data.tools.length)el(catalog,'p','No destinations approved for this agent yet.')
 for(const tool of data.tools){
 const card=el(catalog,'div')
 el(card,'b',tool.label+' · '+tool.kind)
 el(card,'p',tool.url)
 if(!(x.connections||[]).some(c=>c.id===tool.id))action(card,'Add to agent',()=>{
 x.connections??=[]
 if(x.connections.length>=24)return alert('Maximum 24 external tools per agent.')
 x.connections.push({...tool,enabled:false});save();render()
 })
 }
 }).catch(e=>el(catalog,'p',e.message))
}

async function connectionLibrary(agent){
 const box=el(page,'section'),path=scopedPath('/api/connections')
 const request=async body=>{
  const response=await fetch(path,body?{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)}:{})
  if(!body&&response.status===403)return null
  const data=await response.json()
  if(!response.ok)throw Error(data.error||'Connection unavailable.')
  return data
 }
 try{
  const data=await request()
  if(!data){box.remove();return}
  el(box,'h2','Connection library')
  if(data.privateOnly){
   const notice=el(box,'div')
   notice.style.cssText='border-left:3px solid #8270e8;background:#8270e810;border-radius:8px;padding:12px 14px;margin:12px 0;overflow-wrap:anywhere'
   el(notice,'strong','Private connectors only')
   el(notice,'p','Only approved PostgreSQL and PostgREST reads are available. A credential change requires a new agent grant.')
   if(!data.connections.length)return el(box,'p','No private route is available. Ask your administrator to check the destination and credential settings.')
  }
  if(!data.connections.length)return el(box,'p','No providers configured. Ask your administrator to add a connection.')
  el(box,'p','Grant access to the selected agent. For REST and MCP, add and enable the tool below. For preset reads, send {}.')
  for(const c of data.connections){
   const card=el(box,'section')
   el(card,'b',c.label+' · '+c.provider)
   el(card,'p',c.url+' · '+c.operation).style.overflowWrap='anywhere'
   if(c.private?.blocked){
    el(card,'p','Access blocked. Ask your administrator to provision a newer credential generation.')
    continue
   }
   if(c.private){
    el(card,'p','Declared region · '+c.private.region+'  /  Credential generation · '+c.private.generation)
    if(c.provider==='postgrest')el(card,'p','Read-only preview · Up to 10 rows. After rotating credentials, remove the old tool and add the newly granted one.')
   }
   el(card,'p',(c.connected?'Configured':'Credentials needed')+' · '+c.agents.length+' agents')
   if(c.provider==='postgres')el(card,'p','v'+c.version+' · cutoff '+c.cutoff+'. Grant access, then link this source in Knowledge Base → Dataset Library. Revoking access disables existing links.')
   if(c.check)el(card,'p',c.check.status+' · '+new Date(c.check.time).toLocaleString())
   const bar=el(card,'div','','row')
   function button(label,op){
    action(bar,label,async()=>{
     if(!confirm(label+' — '+c.label+'?'))return
     const tab=op==='authorize'?window.open('about:blank','_blank'):null
     if(op==='authorize'&&!tab)return alert('Allow pop-ups for Studio to connect this account.')
     if(tab)tab.opener=null
     try{
      const result=await request({id:c.id,rev:c.rev,action:op,agentId:agent?.agentId})
      if(result.url&&tab)tab.location.replace(result.url)
      render()
     }catch(e){tab?.close();alert(e.message)}
    })
   }
   if(c.oauth&&!c.connected)button('Connect','authorize')
   if(c.connected)button('Check health','check')
   if(agent?.agentId){
    if(c.agents.includes(agent.agentId))button('Revoke access for '+agent.nameInput,'revoke')
    else if(c.connected)button('Grant access to '+agent.nameInput,'grant')
   }
   if(c.connected||c.agents.length)button(c.oauth?'Disconnect':'Revoke all access','disconnect')
  }
 }catch(e){el(box,'p','Unable to load connections. Refresh to retry.')}
}
