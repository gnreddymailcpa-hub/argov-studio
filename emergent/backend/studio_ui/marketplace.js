let marketView='Discover',marketFilter='All',marketQuery='',marketNotice=''
function installPackage(item,destination){
 const p=item.payload
 if(item.type==='Agent'){
 const x=fresh([item.name,p.goal,p.steps,'',''])
 x.tone=p.tone;x.review=true;agents.push(x);save()
 return 'edit-'+(agents.length-1)
 }
 if(item.type==='Skill'){
 let name=item.name,j=2
 while([...custom,...builtins].some(s=>s.name.toLowerCase()===name.toLowerCase()))name=item.name+' ('+(j++)+')'
 custom.unshift({name,body:p.body});persist('customSkills',custom)
 return 'p8'
 }
 const x=agents[destination]
 if(!x)throw Error('Choose a draft agent first.')
 target=destination
 if(item.type==='Workflow'){
 x.flows??=[];x.flows.push({name:item.name,input:'',nodes:p.nodes,runs:[]});flowIndex=x.flows.length-1;save()
 return 'p13'
 }
 if(item.type==='Tool'&&Object.hasOwn(kit,p.tool)){
 x.permissions??={};if(!allowed(x).includes(p.tool))x.permissions[p.tool]='Ask first'
 save();return 'p9'
 }
 throw Error('Unsupported package.')
}
async function marketplacePage(){
 const root=el(page,'div')
 if(!cloud.enabled)return el(root,'p','Open a signed-in cloud workspace to use the marketplace.')
 const status=el(root,'p','Loading Argov Marketplace…');status.setAttribute('role','status')
 const endpoint=scopedPath('/api/market')
 let data
 async function request(body){
 const res=await fetch(endpoint,{method:body?'POST':'GET',headers:{'Content-Type':'application/json'},body:body?JSON.stringify({...body,version:data.version}):undefined,signal:AbortSignal.timeout(25000)})
 const j=await res.json()
 if(!res.ok)throw Error(j.error||'Marketplace unavailable.')
 return j
 }
 try{data=await request()}catch(e){status.textContent=e.message;action(root,'Retry',render);return}
 status.textContent=marketNotice||'Private pilot · Premium purchases are simulations. No real payments or payouts.'
 marketNotice=''
 const {admin,settings,items,profile,transactions}=data
 const tabs=el(root,'div','','row')
 let views=['Discover','Library','Test receipts']
 if(orgId===null)views.push('Creator studio')
 if(admin)views.push('Moderation')
 if(!views.includes(marketView))marketView='Discover'
 for(let title of views)action(tabs,title,()=>{marketView=title;marketQuery='';marketFilter='All';render()},marketView===title)
 action(tabs,'Refresh',render)
 function post(parent,label,make,success,primary=false,after){
 const message=el(parent,'small')
 let b=btn(label,async()=>{
 b.disabled=true
 try{
 const payload=make()
 if(!payload)return
 const response=await request(payload)
 if($('modal').open)$('modal').close()
 if(after)after(response);else{marketNotice=success;render()}
 }catch(e){message.textContent=e.message}
 finally{b.disabled=false}
 })
 if(primary)b.className='primary'
 parent.append(b)
 }
 function field(box,label,value='',multi=false){
 el(box,'label',label);let input=el(box,multi?'textarea':'input');input.value=value;if(multi)input.rows=4;return input
 }
 function select(box,options,chosen){
 let menu=el(box,'select')
 options.forEach(([id,name])=>menu.add(new Option(name,id,false,id===chosen)))
 return menu
 }
 function details(box,item){
 let d=el(box,'details');el(d,'summary','Creator · '+item.creator.name+(item.official?' · Official':''))
 el(d,'p',item.creator.bio)
 if(item.payload){
 let more=el(box,'details');el(more,'summary','Inspect package')
 let pre=el(more,'pre',JSON.stringify(item.payload,null,2));pre.style.cssText='white-space:pre-wrap;overflow-wrap:anywhere;max-height:300px;overflow:auto'
 }
 }
 function comments(box,item){
 let group=el(box,'details')
 el(group,'summary',item.reviews.length+' reviews')
 for(let r of item.reviews){
 el(group,'p','★'.repeat(r.stars)+' · '+r.text)
 if(admin||r.mine)post(group,'Remove review',()=>({action:'deleteReview',id:item.id,review:r.id}),'Review removed.')
 }
 if(item.installed&&!item.own&&settings.reviews&&item.status==='Published'){
 let old=item.reviews.find(r=>r.mine)
 let score=select(group,[5,4,3,2,1].map(k=>[k,k+' stars']),old?.stars||5)
 let text=field(group,'Review visible to other users',old?.text||'',true)
 post(group,'Save review',()=>({action:'review',id:item.id,text:text.value,stars:+score.value}),'Review saved.')
 }
 }
 function listing(group,item){
 let card=el(group,'section','','listing')
 let header=el(card,'div','','row')
 el(header,'span',item.type,'tag')
 el(header,'b',item.price?billUSD(item.price)+' test':'Free')
 if(item.status!=='Published'||marketView==='Moderation')el(card,'small',item.status)
 el(card,'h2',item.name);el(card,'p',item.summary)
 let n=item.reviews.length
 el(card,'small',(n?'★ '+(item.reviews.reduce((a,r)=>a+r.stars,0)/n).toFixed(1)+' · ':'')+item.count+' installs')
 details(card,item);comments(card,item)
 if(item.reason)el(card,'p',item.reason)
 if(marketView==='Moderation'){
 let reason=field(card,'Reason for rejection or hiding')
 for(const value of ['Published','Rejected','Hidden'])if(value!==item.status)post(card,({Published:'Approve',Rejected:'Reject',Hidden:'Hide'})[value],()=>({action:'moderate',status:value,reason:reason.value,id:item.id}),'Updated listing.',value==='Published')
 return
 }
 if(marketView==='Creator studio'){
 if(item.status!=='Withdrawn')post(card,'Withdraw',()=>confirm('Withdraw this listing? Existing copies remain.')&&{action:'withdraw',id:item.id},'Listing withdrawn.')
 return
 }
 if(item.status!=='Published')return
 const paid=item.price&&!item.installed
 if(paid&&(!settings.premium||!data.canBuy||item.own))return el(card,'p',item.own?'Your listing':'Test purchase unavailable.')
 let dest
 if(['Workflow','Tool'].includes(item.type)){
 if(!agents.length)return action(card,'Create a draft first',()=>go('p2'))
 el(card,'label','Destination agent')
 dest=select(card,agents.map((a,i)=>[i,a.nameInput]),target)
 }
 let label=paid?'Simulate purchase & install':item.installed?'Install again':'Install'
 if(item.type==='Tool')label='Add with approval'
 post(card,label,()=>{
 if(paid&&!confirm('Simulate '+billUSD(item.price)+' for '+item.name+'? No money will move.'))return
 return {action:'install',id:item.id,simulate:!!paid,price:item.price}
 },'',true,response=>{go(installPackage(response.item,Number(dest?.value||0)))})
 }
 if(marketView==='Test receipts'){
 const panel=el(root,'section');el(panel,'h2','Sandbox transactions')
 action(panel,'Open billing sandbox',()=>go('p18'))
 const sold=transactions.filter(t=>t.creator),sum=(arr,key)=>arr.reduce((v,t)=>v+t[key],0)
 if(sold.length)el(panel,'p','Your simulated creator share · '+billUSD(sum(sold,'price')-sum(sold,'fee')))
 if(admin)el(panel,'p','All test sales · '+billUSD(sum(transactions,'price'))+' · Commission '+billUSD(sum(transactions,'fee')))
 el(panel,'p','Premium installs are recorded here. No payment gateway, AI credits or live subscription is involved.')
 for(let t of transactions){
 let d=el(panel,'details');el(d,'summary',t.name+' · '+billUSD(t.price)+' · '+new Date(t.time).toLocaleDateString())
 el(d,'p',t.id+' · '+(t.buyer?'Workspace purchase':t.creator?'Creator sale':'Platform sale'))
 if(t.creator||admin)el(d,'p','Commission '+billUSD(t.fee)+' · Creator share '+billUSD(t.price-t.fee))
 }
 if(!transactions.length)el(panel,'p','No test transactions yet.')
 return
 }
 if(marketView==='Moderation'){
 let panel=el(root,'section');el(panel,'h2','Marketplace settings')
 let rate=field(panel,'Commission percentage · future test sales',settings.commission);rate.type='number'
 const controls={}
 for(let [key,title] of [['submissions','Accept creator submissions'],['premium','Allow premium test purchases'],['reviews','Accept reviews']]){
 let l=el(panel,'label',title+' '),c=el(l,'input');c.type='checkbox';c.style.width='auto';c.checked=settings[key];controls[key]=c
 }
 post(panel,'Save marketplace settings',()=>({action:'settings',commission:Number(rate.value),submissions:controls.submissions.checked,premium:controls.premium.checked,reviews:controls.reviews.checked}),'Settings saved.',true)
 el(panel,'p','Review the creator profile and package before approving. Hiding stops new installs and does not remove existing copies.')
 }
 if(marketView==='Creator studio'){
 let panel=el(root,'section');el(panel,'h2','Creator profile')
 const name=field(panel,'Public display name',profile?.name||''),bio=field(panel,'Short bio',profile?.bio||'',true)
 post(panel,'Save profile',()=>({action:'profile',name:name.value,bio:bio.value}),'Profile saved for future submissions.')
 if(profile&&settings.submissions){
 let sources=[...agents.map(x=>['Agent',x.nameInput,x]),...custom.map(x=>['Skill',x.name,x]),...agents.flatMap(a=>(a.flows||[]).map(f=>['Workflow',a.nameInput+' / '+f.name,f]))]
 if(sources.length){
 let card=el(root,'section');el(card,'h2','Submit for review')
 el(card,'p','Only submit content you can share. Check the full instructions below for sensitive text. Agent notes, memory, credentials, permissions, chat and workflow inputs are excluded.')
 let source=select(card,sources.map(([type,title],i)=>[i,type+' · '+title]),0)
 let title=field(card,'Listing title'),summary=field(card,'Description','',true),price=field(card,'Test price in USD · 0 for free',0)
 price.type='number';price.step='.01';price.min=0;price.disabled=!settings.premium
 let preview=el(card,'pre');preview.style.cssText='white-space:pre-wrap;overflow-wrap:anywhere;max-height:260px;overflow:auto'
 function pack(){let [type,,x]=sources[source.value];return marketPackage(type,x)}
 source.onchange=()=>{title.value=sources[source.value][1];try{preview.textContent=JSON.stringify(pack(),null,2)}catch(e){preview.textContent=e.message}}
 source.onchange()
 post(card,'Submit for approval',()=>({action:'submit',name:title.value,summary:summary.value,type:sources[source.value][0],price:Math.round(Number(price.value)*100),payload:pack()}),'Submitted for admin review.',true)
 }else el(panel,'p','Create a draft, custom skill or workflow to submit.')
 }else el(panel,'p',settings.submissions?'Save a profile before submitting.':'Submissions are paused.')
 el(root,'h2','Your submissions')
 }
 if(marketView==='Discover'){
 let hero=el(root,'section','','hero');el(hero,'h1','Argov Marketplace');el(hero,'p','Start with a ready-made agent, add a skill or install a workflow. Nothing runs on installation.')
 }
 let filters=el(root,'div','','row'),search=el(filters,'input');search.placeholder='Search listings and creators';search.value=marketQuery
 let type=select(filters,['All','Agent','Skill','Workflow','Tool'].map(v=>[v,v==='All'?'All types':v]),marketFilter)
 let price=select(filters,[['all','All prices'],['free','Free'],['paid','Premium']],'all')
 let grid=el(root,'div','','cards')
 function draw(){
 grid.replaceChildren();marketQuery=search.value;marketFilter=type.value
 const visible=items.filter(i=>marketView==='Moderation'||(marketView==='Creator studio'?i.own:i.status==='Published'&&(marketView!=='Library'||i.installed)))
 visible.sort((a,b)=>Number(b.status==='Pending')-Number(a.status==='Pending'))
 for(let i of visible){
 if(type.value!=='All'&&i.type!==type.value||price.value==='free'&&i.price||price.value==='paid'&&!i.price)continue
 if(!(i.name+' '+i.summary+' '+i.creator.name).toLowerCase().includes(search.value.trim().toLowerCase()))continue
 listing(grid,i)
 }
 if(!grid.children.length)el(grid,'p','No listings match this view.')
 }
 search.oninput=type.onchange=price.onchange=draw;draw()
}
