const builtins=[
['Email drafting','Draft a specific subject, short message and one clear next step.'],
['Complaint resolution','Acknowledge the impact, check policy, propose a remedy and flag exceptions.'],
['FAQ answers','Match the question to a reference, quote the relevant line and flag gaps.'],
['Lead qualification','Evaluate fit, timing and budget. Explain your rating and ask about unknowns.'],
['Sales follow-up','Recap the prospect’s needs and request one concrete next step.'],
['Proposal writing','Outline scope, deliverables, timeline, exclusions and missing estimates.'],
['Meeting notes','Separate decisions, unresolved issues and tasks with owners and due dates.'],
['Scheduling','Collect time zones and availability. Suggest overlapping slots without booking.'],
['Task planning','Break work into ordered milestones with dependencies and acceptance checks.'],
['Translation','Ask for the target language if missing. Preserve formatting, names and tone.'],
['Executive summary','Lead with the decision, then list supporting evidence and risks.'],
['Data extraction','Extract requested fields into JSON. Use null for missing values.'],
['Data quality','Check for missing values, inconsistent units and duplicate rows. Report affected records.'],
['Expense sorting','Group expenses by category and currency. Flag ambiguous items for review.'],
['Variance analysis','Compare actuals to targets. Show absolute and percentage changes with units.'],
['Market research','Summarize supplied market evidence by segment. Distinguish assumptions from facts.'],
['Competitor comparison','Compare named vendors on identical criteria and label unknowns.'],
['SEO outline','Identify search intent and propose a title, headings and reader questions.'],
['Social copy','Draft three audience-specific posts with distinct hooks and a call to action.'],
['Contract review','Extract parties, dates, obligations and terms to review with counsel. Cite sections.']
].map(([name,body])=>({name,body}))
const custom=read('customSkills',[]),logs=read('toolHistory',[])
let target=0
function assign(x,s){
 x.skills??=[]
 let i=x.skills.findIndex(y=>y.name===s.name)
 if(i<0)x.skills.push({...s});else x.skills.splice(i,1)
 save()
}
function editSkill(item){
 let box=modal(item?'Edit skill':'Create skill')
 let name=el(box,'input');name.placeholder='Skill name';name.value=item?.name||''
 let body=el(box,'textarea');body.rows=8;body.placeholder='Instructions and expected output';body.value=item?.body||''
 let file=el(box,'input');file.type='file';file.accept='.md'
 el(box,'p','Optional SKILL.md import. Review instructions before saving. Assigned copies stay unchanged until removed and added again.')
 file.onchange=async()=>{let f=file.files[0];if(!f)return;if(f.size>20000)return alert('Maximum 20 KB');let raw=(await f.text()).replaceAll('\r','');let meta=raw.match(/^---\n([\s\S]*?)\n---\n/);name.value=meta?.[1].match(/^name:\s*(.+)$/m)?.[1]||f.name.replace(/\.md$/i,'');body.value=raw.slice(meta?.[0].length||0)}
 action(box,'Save skill',()=>{
 let s={name:name.value.trim(),body:body.value.trim()}
 if(!s.name||!s.body||[...builtins,...custom].some(y=>y!==item&&y.name.toLowerCase()===s.name.toLowerCase()))return alert('Provide a unique name and instructions.')
 if(item)Object.assign(item,s);else custom.unshift(s)
 persist('customSkills',custom);$('modal').close();render()
 },true)
}
function extensions(p){
 if(p===10)return logPage()
 if(target>=agents.length)target=0
 let bar=el(page,'div','','row')
 if(agents.length){el(bar,'b','Draft');let sel=el(bar,'select');agents.forEach((x,i)=>sel.add(new Option(x.nameInput,i,false,target===i)));sel.onchange=()=>{target=+sel.value;render()};action(bar,'Open builder',()=>go('edit-'+target))}
 else action(bar,'Create agent',()=>go('p2'))
 let x=agents[target]
 if(p===9)return toolCards(page,x)
 assetLibrary(bar,x)
 return
}
function legacySkills(bar,x,mount,copy,writable){
 if(writable)el(bar,'p','Use Import SKILL.md above or save a starter to My Assets for testing and review.')
 el(mount,'p','Add instructions to a draft. Test in chat, then publish again to update the runnable version.')
 let search=el(mount,'input');search.placeholder='Search skills'
 let cards=el(mount,'div','','cards')
 function list(){cards.replaceChildren()
 for(let s of [...custom,...builtins]){
 if(!(s.name+' '+s.body).toLowerCase().includes(search.value.toLowerCase()))continue
 let card=el(cards,'section');el(card,'span',custom.includes(s)?'Custom':'Built-in','tag');el(card,'h2',s.name);el(card,'p',s.body)
 let row=el(card,'div','','row')
 if(writable&&x&&(!cloud.org||!custom.includes(s))){let on=x.skills?.some(y=>y.name===s.name);action(row,on?'Remove from draft':'＋ Add to draft',()=>{assign(x,s);list()},!on)}
 if(writable)action(row,'Save to My Assets',()=>copy(s))
 if(writable&&custom.includes(s))action(row,'Edit',()=>editSkill(s))
 action(row,'SKILL.md ↓',()=>{let l=document.createElement('a');l.download='SKILL.md';l.href=URL.createObjectURL(new Blob(['---\nname: '+s.name+'\ndescription: '+JSON.stringify(s.body.slice(0,150))+'\n---\n'+s.body]));l.click();setTimeout(()=>URL.revokeObjectURL(l.href),1000)})
 }if(!cards.children.length)el(cards,'p','No matching skills.')}
 search.oninput=list;list()
}
function configure(){
 target=idx
 let owner=agents[idx];if(owner.recall){history=[...(owner[a===owner?"draftChat":"liveChat"]||[])];if(history.length){show();$("message").value=""}}
 let box=$('abilities');box.replaceChildren()
 let r=el(box,'div','','row');action(r,'Skills · '+(a.skills?.length||0),()=>go('p8'));action(r,'Tools & permissions',()=>go('p9'))
 action(r,'Integrations',()=>go('p4'))
 action(r,'Workflows',()=>go('p13'))
 for(let s of a.skills||[]){let d=el(box,'details');el(d,'summary',s.name+(s.libraryVersion?' · v'+s.libraryVersion:''));el(d,'p',s.body);action(d,'Remove',()=>{assign(a,s);configure()})}
 runner()
}
