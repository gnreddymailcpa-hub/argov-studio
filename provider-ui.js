const sessionAccess=new Map()
async function providerFetch(payload){
 const r=await fetch(scopedPath('/api/providers'),{method:payload?'POST':'GET',headers:{'Content-Type':'application/json'},body:payload?JSON.stringify(payload):undefined,signal:AbortSignal.timeout(35000)})
 const obj=await r.json()
 if(!r.ok)throw Error(obj.error||'Refresh to verify the connection.')
 return obj
}
function providerCard(c){
 const [id,desc,sample]=operations[c.op]
 return {...c,kind:'Provider',label:providerLabel(c.op),operation:providerLabel(c.op),url:providers[id][0]+(c.phone?' · Phone ID '+c.phone:''),description:desc,schema:{type:'object',properties:Object.fromEntries(Object.keys(sample).map(k=>[k,k==='values'?{type:'array',items:{type:'string'}}:{type:'string'}])),required:Object.keys(sample),additionalProperties:false}}
}
function tokenDialog(id){
 if(sessionAccess.delete(id))return render()
 const box=modal(providers[id][0]+' access')
 el(box,'p','Use a short-lived '+providers[id][3]+'. Held in this tab and sent through Argov to the provider only on approval. Reload to clear. Never enter your password or a refresh token.')
 let input=el(box,'input');input.type='password';input.autocomplete='off';input.placeholder='Access token'
 action(box,'Use for this session',()=>{if(!input.value.trim())return;sessionAccess.set(id,input.value.trim());input.value='';$('modal').close();render()},true)
}
async function managedCall(c,args){
 const token=sessionAccess.get(operations[c.op][0])
 if(!token)throw Error('Set a session access token under Integrations.')
 return (await providerFetch({op:c.op,phone:c.phone,args,token,approved:true})).result
}
async function providerPanel(parent,admin,x){
 const box=el(parent,'section');box.style.margin='16px 0'
 el(box,'h2',admin?'Integration controls':'Provider APIs')
 el(box,'p',admin?'Choose which provider actions are available. Changes apply to managed connections on the next request, including published agents. Custom REST and MCP tools have separate permissions.':'Session tokens are separate for each provider. Add a tool, enable it below and review the request before running it.')
 let status=el(box,'p','Checking configuration…')
 status.setAttribute('role','status')
 let data
 try{data=await providerFetch();if(!data.settings)throw Error('Provider settings unavailable.')}catch(e){status.textContent=e.message;action(box,'Retry',render);return}
 status.textContent=admin?'Start with read access. The optional organization ID restricts access to one workspace. A blank ID makes enabled actions available to all eligible workspaces, including personal ones.':'Your provider issues the access token. Sign-in and automatic renewal are not enabled.'
 action(box,'Refresh',render)
 const cards=el(box,'div','','cards')
 for(const [id,[name,readScope,writeScope,auth]] of Object.entries(providers)){
 const card=el(cards,'section'),config=data.settings[id]||{mode:'off'}
 const mode=config.mode
 el(card,'span',({off:'Unavailable',read:'Read only',write:'Reads and writes'})[mode],'tag')
 el(card,'h2',name)
 const ops=Object.entries(operations).filter(([,v])=>v[0]===id)
 el(card,'p',ops.map(([,v])=>v[1]).join(' · '))
 let details=el(card,'details');el(details,'summary','Token permissions')
 el(details,'p',auth+' · Read: '+readScope+(writeScope?' · Write: '+writeScope:''))
 if(auth.startsWith('Google'))el(details,'small','Use the scope prefix https://www.googleapis.com/auth/')
 if(admin){
 let menu=el(card,'select');menu.setAttribute('aria-label',name+' access')
 for(let [value,label] of [['off','Disabled'],['read','Read only'],['write','Read and write']])if(value!=='write'||writeScope)menu.add(new Option(label,value,false,value===mode))
 function input(label,v){el(card,'label',label);let f=el(card,'input');f.value=v||'';return f}
 let org=input('Organization ID · optional',config.org),phone,version
 if(id==='whatsapp'){phone=input('Meta phone number ID',config.phone);version=input('Graph API version · vNN.0',config.version)}
 let feedback=el(card,'p')
 const save=btn('Save '+name,async()=>{
 if(!confirm('Apply '+menu.value+' access for '+name+' to '+(org.value.trim()||'all eligible workspaces')+'?'))return
 save.disabled=true
 try{await providerFetch({action:'configure',etag:data.etag,id,mode:menu.value,org:org.value.trim(),phone:phone?.value.trim(),version:version?.value.trim()});render()}catch(e){feedback.textContent=e.message;save.disabled=false}
 })
 card.append(save)
 }else if(mode!=='off'&&(!config.org||config.org===orgId)){
 let has=sessionAccess.has(id)
 el(card,'small',has?'Token entered · unverified':'No token in this tab')
 let row=el(card,'div','','row')
 action(row,has?'Forget token':'Set token',()=>tokenDialog(id))
 for(let [op,v] of ops){
 if(v[3]&&mode!=='write')continue
 const added=x.connections?.some(c=>c.kind==='Provider'&&c.op===op&&c.phone===config.phone)
 if(added){el(card,'p',v[1]+' · Added');continue}
 action(el(card,'div','','row'),'＋ '+v[1],()=>{
 x.connections??=[]
 if(x.connections.length>=24)return alert('Maximum 24 tools per agent.')
 x.connections.push(providerCard({op,phone:config.phone,enabled:false}));save();render()
 })
 }
 }else el(card,'small','Ask the platform owner to configure access.')
 }
 if(admin){
 let history=el(box,'details');el(history,'summary','Provider settings history')
 for(let entry of data.log||[])el(history,'p',new Date(entry.time).toLocaleString()+' · '+providers[entry.id][0]+' · '+entry.mode+' · '+(entry.org||'All workspaces'))
 }
}

function providerInputs(box,c){
 const fields={}
 for(const [k,example] of Object.entries(operations[c.op][2])){
 el(box,'label',k==='values'?'Row · one cell per line':k.replace(/[A-Z]/g,t=>' '+t.toLowerCase()))
 let f=el(box,k==='text'||k==='values'?'textarea':'input')
 f.placeholder=Array.isArray(example)?example.join('\n'):example
 fields[k]=f
 }
 if(!Object.keys(fields).length)el(box,'p','No additional input needed.')
 return ()=>{
 const args={}
 for(let [k,f] of Object.entries(fields)){
 if(!f.value.trim())throw Error('Complete all fields before review.')
 args[k]=k==='values'?f.value.split('\n'):f.value.trim()
 }
 return args
 }
}
