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
 el(b,'p',((c.kind==='Provider'?sessionAccess.has(operations[c.op][0]):tokens.has(c.url))?'Includes a session bearer token. ':'No token. ')+(ai?'The response will go to OpenAI. ':'')+'This request may change external data.')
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
 let result=c.kind==='Provider'?await managedCall(c,args):c.kind==='MCP'?await mcp(c,c.operation,args):await transport(c,args)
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
function integrationPage(){
 let box=el(page,'section');box.style.marginTop='16px'
 el(box,'h2','External tools')
 el(box,'p','Connect trusted HTTPS services with browser CORS support. Each call requires approval. Connection settings sync to your account. Bearer tokens stay in this tab and apply to the exact endpoint. Never put secrets in URLs or descriptions.')
 if(!agents.length)return action(box,'Create agent',()=>go('p2'))
 if(target>=agents.length)target=0
 let x=agents[target],bar=el(box,'div','','row'),select=el(bar,'select')
 agents.forEach((item,i)=>select.add(new Option(item.nameInput,i,false,i===target)))
 select.onchange=()=>{target=+select.value;render()}
 action(bar,'Open builder',()=>go('edit-'+target))
 providerPanel(box,false,x)
 el(box,'p','Enable a tool for this draft, then republish to update its live copy.')
 for(let [i,c] of (x.connections||[]).entries()){
 let card=el(box,'section');el(card,'b',c.label+' · '+(c.operation||c.kind));el(card,'p',c.url)
 let r=el(card,'div','','row')
 action(r,c.enabled?'Disable':'Enable',()=>{c.enabled=!c.enabled;save();render()},!c.enabled)
 if(c.enabled)action(r,'Run',()=>manualExternal(x,externalFunctions(x).find(t=>t.name==='external_'+i)))
 if(c.kind!=='Provider')action(r,tokens.has(c.url)?'Forget token':'Set token',()=>{
 if(tokens.delete(c.url))return render()
 let b=modal('Session token');el(b,'p',c.url);let field=el(b,'input');field.type='password';field.autocomplete='off'
 action(b,'Use for this endpoint',()=>{if(field.value.trim())tokens.set(c.url,field.value.trim());field.value='';$('modal').close();render()})
 })
 action(r,'Remove',()=>{x.connections.splice(i,1);save();render()})
 }
 let form=el(box,'details');el(form,'summary','＋ Add REST or MCP connection')
 let kind=el(form,'select')
 for(let [value,title] of [['MCP','MCP · Streamable HTTP'],['GET','REST · GET'],['POST','REST · POST']])kind.add(new Option(title,value))
 function field(label,placeholder){el(form,'label',label);let f=el(form,'input');f.placeholder=placeholder;return f}
 let label=field('Name','Inventory'),url=field('Endpoint','https://example.com/mcp'),token=field('Optional bearer token','Session only'),desc=field('Usage and expected inputs','Look up stock using a product ID')
 token.type='password';token.autocomplete='off'
 let status=el(form,'p'),choices=el(form,'div')
 function add(c){
 x.connections??=[]
 if(x.connections.length>=24)return alert('Maximum 24 external tools per agent.')
 x.connections.push({...c,enabled:false});save();render()
 }
 let submit=btn('Discover MCP tools',async()=>{
 choices.replaceChildren();submit.disabled=true
 try{
 let c={kind:kind.value,url:endpoint(url.value),label:label.value.trim(),description:desc.value.trim()}
 if(!c.label)throw Error('Enter a name.')
 if(token.value.trim())tokens.set(c.url,token.value.trim())
 token.value=''
 if(c.kind!=='MCP')return add(c)
 if(!confirm('Connect and list tools at '+c.url+(tokens.has(c.url)?' using your session token?':'?')))return
 status.textContent='Discovering tools…'
 let tools=await mcp(c)
 status.textContent=tools.length+' tools found. Select one to add.'
 for(let t of tools){
 let d=el(choices,'details');el(d,'summary',t.name);el(d,'p',t.description);el(d,'p',JSON.stringify(t.inputSchema))
 action(d,'Add tool',()=>add({...c,label:c.label+' · '+t.name,operation:t.name,schema:t.inputSchema,description:c.description||t.description||''}))
 }
 }catch(e){status.textContent=e.message}finally{submit.disabled=false}
 })
 kind.onchange=()=>{submit.textContent=kind.value==='MCP'?'Discover MCP tools':'Save REST tool';choices.replaceChildren()}
 form.append(submit)
}
