const kit={
 calculate:['Calculator','One operation, such as 120 * 1.15',v=>{
 let m=v.trim().match(/^(-?\d+(?:\.\d+)?)\s*([+*/-])\s*(-?\d+(?:\.\d+)?)$/)
 if(!m)throw Error('Enter two numbers and +, -, * or /')
 let [,l,op,r]=m,x=+l,y=+r
 let n={'+':x+y,'-':x-y,'*':x*y,'/':x/y}[op]
 if(!Number.isFinite(n))throw Error('Invalid calculation')
 return String(+n.toPrecision(14))}],
 statistics:['Number summary','Numbers separated by commas or spaces',v=>{
 let ns=v.trim().split(/[\s,]+/).map(Number)
 if(!ns.every(Number.isFinite))throw Error('Use numbers only')
 let total=ns.reduce((a,b)=>a+b,0)
 return JSON.stringify({count:ns.length,total,average:total/ns.length,min:Math.min(...ns),max:Math.max(...ns)})}],
 count_words:['Text counter','Count characters, words and lines',v=>JSON.stringify({characters:[...v].length,words:v.trim().split(/\s+/).length,lines:v.split('\n').length})],
 format_json:['JSON formatter','Validate and indent JSON',v=>JSON.stringify(JSON.parse(v),null,2)],
 search_notes:['Knowledge search','Find lines containing an exact phrase in attached notes',(v,x)=>x.notes.split('\n').filter(line=>line.toLowerCase().includes(v.trim().toLowerCase())).slice(0,10).join('\n')||'No matching lines.']
}
function allowed(x){return Object.keys(kit).filter(k=>['Ask first','Allow'].includes(x.permissions?.[k]))}
function execute(x,k,v,pre){
 let state='Failed';execute.confirmed=false
 try{
 if(!allowed(x).includes(k)){state='Blocked';throw Error('Tool disabled')}
 if(typeof v!=='string'||!v.trim()||v.length>12000)throw Error('Provide up to 12,000 characters.')
 if(x.permissions[k]==='Ask first'&&!pre){if(!confirm(x.nameInput+' · '+kit[k][0]+'\nAllow this input?\n'+v)){state='Declined';throw Error('Tool declined')}execute.confirmed=true}
 let output=kit[k][2](v,x)
 if(output.length>20000)throw Error('Output too long. Narrow your input.')
 state='Completed';return output
 }finally{
 logs.unshift({agent:x.nameInput,tool:Object.hasOwn(kit,k)?kit[k][0]:'Unknown',state,time:Date.now()});logs.length=Math.min(logs.length,500);persist('toolHistory',logs)
 }
}
function toolCards(parent,x){
 el(parent,'p','Permissions apply to the selected draft. Publish again to update its runnable copy. Manual and workflow tests run on the server. In AI chat, results return to the configured AI provider.')
 if(!x)return
 let cards=el(parent,'div','','cards')
 for(let [k,[label,desc]] of Object.entries(kit)){
 let c=el(cards,'section');el(c,'h2',label);el(c,'p',desc)
 let select=el(c,'select');select.setAttribute('aria-label',label+' permission')
 for(let mode of ['Disabled','Ask first','Allow'])select.add(new Option(mode,mode,false,mode===(x.permissions?.[k]||'Disabled')))
 let test=btn('Test tool',()=>manual(x,k));test.disabled=!allowed(x).includes(k)
 select.onchange=()=>{x.permissions??={};x.permissions[k]=select.value;save();test.disabled=!allowed(x).includes(k)}
 el(c,'div','','row').append(test)
 }
}
function manual(x,k){
 let b=modal(kit[k][0]);el(b,'p',kit[k][1]);let input=el(b,'textarea');input.rows=4
 let result=el(b,'pre');result.style.whiteSpace='pre-wrap';result.style.overflowWrap='anywhere'
 action(b,'Run tool',async()=>{try{result.textContent=await runTool(x,k,input.value,'library')}catch(e){result.textContent=e.message}},true)
}
function runner(){
 let box=$('runner');box.replaceChildren()
 $('message').placeholder='Send a message to your agent…'
 datasetChatSource(box)
 let r=el(box,'div','','row')
 for(let k of allowed(a))action(r,kit[k][0],()=>manual(a,k))
 for(let op of externalFunctions(a))action(r,op.label,()=>manualExternal(a,op))
 if(allowed(a).length)el(box,'small','Click to run locally. AI chat may also call enabled tools.')
}
function logPage(){
 el(page,'p','Last 500 tool attempts in this browser. Inputs and outputs are excluded.')
 let c=el(page,'section')
 if(!logs.length)el(c,'p','Run a tool from the Tools Library or an agent chat to see its history.')
 for(let item of logs){let row=el(c,'div','','row');el(row,'small',new Date(item.time).toLocaleString());el(row,'b',item.agent);el(row,'span',item.tool);el(row,'span',item.state,'tag')}
}
async function runTool(x,k,v,source){
 let ok=x.permissions?.[k]!=='Ask first'||confirm(x.nameInput+' · '+kit[k][0]+'\nAllow this input?\n'+v)
 if(!ok)throw Error('Tool declined')
 let r=await fetch(scopedPath('/api/tool-authorize'),{method:'POST',signal:AbortSignal.timeout(15000),headers:{'Content-Type':'application/json'},body:JSON.stringify({execute:true,agentId:x.agentId,tool:k,value:String(v??''),confirmed:x.permissions?.[k]==='Ask first',source})})
 let j=await r.json().catch(()=>({}))
 if(!r.ok)throw Error(j.error||'Tool not authorized · HTTP '+r.status)
 if(typeof j.output!=='string')throw Error('Server did not return a tool result.')
 logs.unshift({agent:x.nameInput,tool:kit[k][0],state:'Completed',time:Date.now()});logs.length=Math.min(logs.length,500);persist('toolHistory',logs)
 return j.output
}
var chatSession=''
function promptConfig(x,memory){return {nameInput:x.nameInput,goal:x.goal,tone:x.tone,steps:x.steps,review:x.review,notes:x.notes,skills:x.skills,memory}}
async function requestAI(input,instructions,build,v){
 let confirmations=[]
 const agent=a
 chatSession||=crypto.randomUUID()
 let tools=build?[]:allowed(agent).map(name=>({type:'function',name,description:kit[name][1],parameters:{type:'object',properties:{value:{type:'string'}},required:['value'],additionalProperties:false},strict:true}))
 // External connectors require a separate manual review and are never exposed to the model.
 for(let round=0;round<=3;round++){
 let r=await fetch(scopedPath('/api/run'),{signal:AbortSignal.timeout(65000),method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({agent:agent.nameInput,agentId:build?undefined:agent.agentId,mode:!build&&agents[idx]?.published===agent?'published':'draft',kind:build?'Builder':'Chat',key,input,...(build?{instructions}:{config:promptConfig(agent,agents[idx]?.memory)}),session:chatSession,confirmations,tools:round===3?[]:tools})}),j=await r.json()
 if(revision!==v)throw Error('Configuration changed. Run again.')
 record(build,r.ok)
 if(!r.ok)throw Error(j.error)
 if(!j.call)return j
 let call=j.call
 if(!tools.some(t=>t.name===call.name)||round===3)throw Error('Tool unavailable')
 let output=call.name.startsWith('external_')?await invokeExternal(agent,call.name,JSON.parse(call.arguments),true):execute(agent,call.name,JSON.parse(call.arguments).value)
 if(execute.confirmed)confirmations.push(call.call_id)
 if(v!==revision)throw Error('Agent changed during request.')
 input=[...input,{type:'function_call',call_id:call.call_id,name:call.name,arguments:call.arguments},{type:'function_call_output',call_id:call.call_id,output}]
 }
}
