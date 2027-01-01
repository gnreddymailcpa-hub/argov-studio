// Stage 23 · one library per workspace. Legacy skills stay editable without migration.
let assetView='My Assets'
async function assetLibrary(bar,agent){
 const root=el(page,'div')
 const info=el(root,'p','Loading your library…')
 const tabs=el(root,'div','','row')
 const tools=el(root,'div','','row')
 const search=el(tools,'input')
 search.type='search';search.placeholder='Search skills and templates';search.setAttribute('aria-label',search.placeholder)
 const type=el(tools,'select')
 type.setAttribute('aria-label','Asset type')
 for(const [id,name] of [['','All types'],['skill','Skills'],['template','Templates']])type.add(new Option(name,id))
 const content=el(root,'div')
 info.setAttribute('role','status')
 let state,busy=false
 async function request(data){
 const res=await fetch(scopedPath('/api/library'),data?{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(data)}:{})
 const result=await res.json()
 if(!res.ok)throw Error(result.error||'Library unavailable.')
 return result
 }
 async function refresh(message){
 state=await request()
 if(!root.isConnected)return
 info.textContent=message||(state.personal?'Your private collection. Use a version in a draft or customize a separate copy.':'New assets are private until shared. A different owner reviews releases for the organization.')
 draw()
 }
 async function change(action,item,fields={},message='Saved.',after){
 if(busy)return
 busy=true
 try{
 const result=await request({action,id:item?.id,revision:item?.revision,...fields})
 if(!root.isConnected)return
 if($('modal').open)$('modal').close()
 if(after)after(result)
 if(['create','duplicate','customize'].includes(action)){assetView='My Assets';search.value='';type.value=''}
 if(root.isConnected)await refresh(message)
 }catch(e){alert(e.message)}finally{busy=false}
 }
 function importFile(item){
 const box=modal(item?'Import a new version':'Import SKILL.md')
 el(box,'p','Choose a UTF-8 Markdown file with a YAML name and description. Only reference text is imported. No tools or scripts run.')
 const file=el(box,'input')
 file.type='file';file.accept='.md';file.setAttribute('aria-label','Skill file')
 const status=el(box,'p')
 status.setAttribute('role','status')
 file.onchange=async()=>{
 const selected=file.files[0]
 if(!selected)return
 if(!/\.md$/i.test(selected.name)||selected.size>96000){status.textContent='Choose a Markdown file up to 96,000 bytes.';return}
 file.disabled=true
 try{
 const markdown=new TextDecoder('utf-8',{fatal:true}).decode(await selected.arrayBuffer())
 const result=await request({action:'preview_md',markdown})
 if(!root.isConnected||!file.isConnected||!$('modal').open)return
 $('modal').close()
 edit('skill',item,result.content)
 }catch(e){file.disabled=false;status.textContent=e.message}
 }
 }
 function download(item,version){
 change('export_md',item,{version},'Exported v'+version+'. Importing creates a draft without approval.',r=>{
 const a=document.createElement('a')
 a.href=URL.createObjectURL(new Blob([r.markdown],{type:'text/markdown;charset=utf-8'}))
 a.download='SKILL.md';a.click();setTimeout(()=>URL.revokeObjectURL(a.href),1500)
 })
 }
 function testSkill(item,version,snapshot){
 const box=modal('Test reference · v'+version)
 el(box,'p','Check Markdown round trip, separation from system instructions and exact text in the skill body. No model call. Test phrases are saved for review.')
 el(box,'p',snapshot.body).style.cssText='white-space:pre-wrap;max-height:11rem;overflow:auto;overflow-wrap:anywhere'
 const input=label=>{
 const field=el(el(box,'label',label),'input')
 field.maxLength=160
 return field
 }
 const expected=input('Must contain')
 const forbidden=input('Must not contain (optional)')
 action(box,'Run test',()=>change('test_skill',item,{version,expected:expected.value,forbidden:forbidden.value},'Test recorded. Check the result on the skill card.'),true)
 }
 function decide(item,version,decision){
 const box=modal((decision==='approve'?'Release ':'Reject ')+item.history.find(r=>r.number===version).content.name+' · v'+version)
 el(box,'p',decision==='approve'?'Release this exact version to the organisation. Existing pins stay unchanged.':'Close this review. Any earlier release stays available.')
 const reason=el(el(box,'label','Review reason'),'textarea')
 reason.maxLength=150
 action(box,'Confirm '+(decision==='approve'?'release':'rejection'),()=>change(decision,item,{version,reason:reason.value},'Independent decision recorded.'),true)
 }
 function evidence(parent,rev){
 if(rev.test){
 const t=rev.test
 el(parent,'p',t.passed?'Reference test passed':'Reference test failed','tag')
 el(parent,'p','Required “'+t.expected+'”'+(t.forbidden?' · Excluded “'+t.forbidden+'”':''))
 el(parent,'small','Tested '+new Date(t.at).toLocaleString()+' · '+t.digest.slice(0,12))
 }
 if(rev.decision)el(parent,'p',(rev.decision.action==='approve'?'Approved':'Rejected')+' · '+new Date(rev.decision.at).toLocaleString()+' · '+rev.decision.reason)
 }
 function edit(kind,item,source,customize=false){
 const title=kind==='skill'?'skill':'template'
 const box=modal((item?(customize?'Customize ':'Edit '):'Create ')+title)
 function field(label,value,lines){
 const wrapper=el(box,'label',label)
 const input=el(wrapper,lines?'textarea':'input')
 if(lines)input.rows=lines
 input.value=value||''
 return input
 }
 const name=field('Name',source?.name)
 const description=kind==='skill'?field('Description',source?.description,2):null
 const body=field(kind==='skill'?'Skill reference and expected output':'Agent goal',source?.body,5)
 const steps=kind==='template'?field('Steps · one per line',source?.steps?.join('\n'),5):null
 el(box,'p','Use only reusable content. Leave out credentials, private messages and customer information.')
 action(box,item&&!customize?'Save new version':'Save to My Assets',()=>{
 const value={name:name.value,description:description?.value,body:body.value,steps:steps?.value.split('\n').map(x=>x.trim()).filter(Boolean)}
 change(item?(customize?'customize':'edit'):'create',item,{kind,content:value},'Saved. Existing agents keep their versions.')
 },true)
 }
 function use(item,version){
 if(item.kind==='skill'&&!agent)return alert('Create or select an agent first.')
 if(item.kind==='skill'&&agent.skills?.some(s=>s.name===item.history.find(h=>h.number===version).content.name&&s.libraryId!==item.id))return alert('Remove the same-name skill before using this one.')
 if(item.kind==='skill'&&agent.skills?.some(s=>s.libraryId===item.id)&&!confirm('Replace the pinned version on this draft? The published version stays unchanged.'))return
 change('use',item,{version},'Added to draft. Test it before publishing.',result=>{
 const ref={libraryId:result.libraryId,libraryVersion:result.libraryVersion}
 const value=result.content
 if(item.kind==='template'){
 agents.push({...fresh([value.name,value.body,value.steps,'','']),templateRef:ref})
 save();go('edit-'+(agents.length-1))
 }else{
 agent.skills??=[]
 const i=agent.skills.findIndex(s=>s.libraryId===item.id)
 const copy={...value,...ref}
 if(i<0)agent.skills.push(copy);else agent.skills[i]=copy
 save()
 }
 })
 }
 function cardFor(cards,item){
 const shared=assetView==='Organization Library'
 const version=shared?item.released:assetView==='Shared with Me'?item.sharedVersion:item.version
 const snapshot=item.history.find(v=>v.number===version)?.content
 if(!snapshot)return
 const card=el(cards,'section')
 const label=item.deprecated?'Deprecated':item.review===version?'In review':item.released===version?'Released':item.sharedVersion===version?'Shared':'Private'
 el(card,'span',(item.kind==='skill'?'Skill':'Template')+' · v'+version+' · '+label,'tag')
 el(card,'h2',snapshot.name)
 el(card,'small','Owner · '+item.owner)
 if(snapshot.description&&snapshot.description!==snapshot.name)el(card,'p',snapshot.description)
 const rev=item.history.find(r=>r.number===version)
 if(item.kind==='skill'){
 evidence(card,rev)
 if(!state.personal&&item.mine&&!item.review&&!item.deprecated&&!rev.test&&!rev.decision&&item.released!==version)
 el(card,'p','Pass a reference test, then submit this version to a different organisation Owner.')
 }
 const preview=el(card,'p',snapshot.body);preview.style.cssText='white-space:pre-wrap;overflow-wrap:anywhere;max-height:180px;overflow:auto'
 if(snapshot.steps){const list=el(card,'ol');snapshot.steps.forEach(step=>el(list,'li',step))}
 const pinned=agent?.skills?.find(s=>s.libraryId===item.id)
 if(pinned)el(card,'p','Selected draft uses v'+pinned.libraryVersion)
 if(item.source)el(card,'small','Copied from '+item.source.id.slice(0,8)+' · v'+item.source.version)
 const row=el(card,'div','','row')
 const writable=state.role!=='Viewer'
 if(writable&&item.kind==='skill'){
 action(row,'Export SKILL.md',()=>download(item,version))
 if(item.mine&&!shared&&!item.deprecated){
 action(row,'Import new version',()=>importFile(item))
 if(!item.review&&item.released!==version&&!rev.decision)action(row,'Test skill',()=>testSkill(item,version,snapshot))
 if(rev.decision?.action==='reject')el(card,'p','Edit and save a new version to request another review.')
 }
 }
 if(writable&&!item.deprecated){
 if(state.personal||item.released===version){
 if(pinned?.libraryVersion===version)action(row,'Remove from draft',()=>{agent.skills=agent.skills.filter(s=>s.libraryId!==item.id);save();draw()})
 else action(row,pinned?'Use v'+version:'Use',()=>use(item,version),true)
 }
 action(row,'Duplicate',()=>change('duplicate',item,{version},'Independent copy saved.'))
 action(row,'Customize',()=>edit(item.kind,item,snapshot,true))
 if(item.mine&&!shared){
 action(row,'Edit',()=>edit(item.kind,item,snapshot))
 if(!state.personal){
 action(row,'Share',()=>{
 const box=modal('Share v'+version)
 el(box,'p','Only this version goes to the selected workspace member. Copies they make remain independent.')
 const email=el(box,'input');email.type='email';email.placeholder='Member email'
 action(box,'Share version',()=>change('share',item,{email:email.value,version},'Version shared.'),true)
 })
 if(item.shareCount)action(row,'Revoke shares ('+item.shareCount+')',()=>change('unshare',item,{},'Direct shares revoked.'))
 if(!item.review&&item.released!==version&&(item.kind!=='skill'||(rev.test?.passed&&!rev.decision)))action(row,'Submit for review',()=>change('submit',item,{version},'Another owner can now review this version.'))
 }
 }
 if(!item.mine&&state.role==='Owner'&&item.review===version){
 if(item.kind==='skill'){
 if(rev.test?.passed)action(row,'Approve for organization',()=>decide(item,version,'approve'),true)
 else el(card,'p','Reject this untested submission and request a new version.')
 action(row,'Reject',()=>decide(item,version,'reject'))
 }else{
 action(row,'Approve for organization',()=>{if(confirm('Release this version to every workspace member?'))change('approve',item,{version},'Released to the organization.')},true)
 action(row,'Reject',()=>change('reject',item,{version},'Review closed.'))
 }
 }
 }
 const details=el(card,'details')
 el(details,'summary','Version history · '+item.history.length+' / Dependencies · '+item.uses.length)
 for(const use of item.uses)el(details,'p',use.name+' · '+use.mode+' · v'+use.version)
 for(const rev of [...item.history].reverse()){
 const d=el(details,'details')
 el(d,'summary','v'+rev.number+' · '+rev.content.name+' · '+new Date(rev.at).toLocaleDateString())
 if(rev.content.description)el(d,'p',rev.content.description)
 el(d,'p',rev.content.body)
 if(item.kind==='skill'){
 evidence(d,rev)
 if(writable)action(d,'Export v'+rev.number,()=>download(item,rev.number))
 }
 for(const step of rev.content.steps||[])el(d,'p',step)
 if(writable&&item.mine&&!item.deprecated&&rev.number!==item.version)action(d,'Restore as new version',()=>change('rollback',item,{version:rev.number},'Restored as a new version.'))
 }
 if(writable&&!item.deprecated&&(item.mine||(state.role==='Owner'&&item.released)))action(details,'Deprecate',()=>{
 if(confirm('Prevent new uses? Existing drafts and publications keep their copies.'))change('deprecate',item,{},'Deprecated.')
 })
 }
 function draw(){
 tabs.replaceChildren();content.replaceChildren()
 const views=['My Assets','Shared with Me','Organization Library','Argov Certified','Marketplace','Starter collection']
 if(state.role==='Owner'&&!state.personal)views.push('Review queue')
 for(const view of views){
 const button=btn(view,()=>{if(view==='Marketplace'){if(location.hash==='#p19'){assetView='Starter collection';draw();return}return go('p19')};assetView=view;draw()})
 button.setAttribute('aria-pressed',String(view===assetView));if(view===assetView)button.className='primary'
 tabs.append(button)
 }
 if(!views.includes(assetView))assetView='My Assets'
 tools.hidden=['Argov Certified','Starter collection'].includes(assetView)
 if(assetView==='Argov Certified')return el(content,'p','No certified assets are available. Built-in examples are in Starter collection.')
 if(assetView==='Starter collection'){
 const old=el(content,'div','','row')
 legacySkills(old,agent,content,s=>edit('skill',null,s),state.role!=='Viewer')
 return
 }
 const cards=el(content,'div','','cards')
 const filter=search.value.trim().toLowerCase()
 for(const item of state.items){
 if(type.value&&type.value!==item.kind)continue
 if(assetView==='My Assets'&&!item.mine)continue
 if(assetView==='Organization Library'&&!item.released)continue
 if(assetView==='Shared with Me'&&!item.sharedVersion)continue
 if(assetView==='Review queue'&&(!item.review||item.mine))continue
 if(!item.history.some(v=>(v.content.name+' '+v.content.body).toLowerCase().includes(filter)))continue
 cardFor(cards,item)
 }
 if(!cards.children.length)el(content,'p',filter?'No matching assets.':assetView==='My Assets'?'Create a reusable skill or save a template from the selected draft.':'No assets in this view.')
 }
 search.oninput=draw;type.onchange=draw
 try{
 await refresh()
 if(state.role!=='Viewer'){
 action(bar,'＋ New skill',()=>edit('skill'),true)
 action(bar,'Import SKILL.md',()=>importFile(null))
 action(bar,'＋ New template',()=>edit('template',null,agent?{name:agent.nameInput,body:agent.goal,steps:agent.steps}:null))
 }
 action(bar,'Refresh',()=>refresh().catch(e=>alert(e.message)))
 }catch(e){info.textContent=e.message;action(bar,'Retry',render)}
}
