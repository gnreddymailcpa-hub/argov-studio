const teams=read('studioTeams',[])
let teamIndex=0,activeTeam=null
function stopTeam(){if(activeTeam){activeTeam.cancelled=true;activeTeam.controller.abort();activeTeam=null}}
function storeTeams(){persist('studioTeams',teams)}
function sampleTeam(id){
 return {id,name:'Decision brief',objective:'Recommend a support channel for a small online shop.',context:'Two staff members cover support. Most questions arrive after hours. Compare email and live chat.',manager:{role:'Manager',task:'Break down the decision into focused assignments.'},members:[
 {role:'Researcher',task:'Extract evidence and identify missing information.'},
 {role:'Analyst',task:'Compare the options against the evidence and risks.'},
 {role:'Writer',task:'Draft a concise recommendation with next steps.'}
 ],reviewer:{role:'Reviewer',task:'Resolve conflicts and deliver a clear recommendation with caveats.'},parallel:false,runs:[]}
}
function teamAgent(slot){
 if(!slot.role.trim()||!slot.task.trim())throw Error('Fill in every role and assignment.')
 if(!slot.agentId)return
 const agent=agents.find(x=>x.agentId===slot.agentId)
 if(!agent)throw Error('Reselect the missing agent for '+slot.role)
 return agent
}
async function teamCall(slot,data,rule,s,preview){
 checkSession(s)
 let agent=teamAgent(slot)
 s.note('Working · '+slot.role)
 const output=rule==='plan'?JSON.stringify(data.specialists.map(m=>m.task)):'Preview only · '+slot.task
 checkSession(s)
 s.note('Done · '+slot.role,output)
 return output
}
async function orchestrate(t,objective,s,preview){
 if(!objective.trim()||!t.members.length)throw Error('Set an objective and add a specialist.')
 for(let m of [t.manager,...t.members,t.reviewer])teamAgent(m)
 if(!preview){
 if(cloud.pending&&!cloud.saving)await flush()
 checkSession(s)
 if(cloud.saving||cloud.pending||cloud.conflict)throw Error('Finish saving your team before running.')
 s.note('Running saved team on server…')
 const r=await fetch(scopedPath('/api/teams/run'),{method:'POST',headers:{'Content-Type':'application/json'},signal:s.controller?.signal||AbortSignal.timeout(300000),body:JSON.stringify({teamId:t.id,version:cloud.version,objective,...(s.humanReview?{humanReview:true}:{})})})
 const result=await r.json()
 checkSession(s)
 if(!r.ok)throw Error(result.error||'Team stopped.')
 if(s.humanReview){
  if(!result.reviewId||result.status!=='pending')throw Error('Review submission was not confirmed.')
  return 'Submitted for independent Owner review · '+result.reviewId.slice(0,8)
 }
 s.note('Manager plan',result.plan.join('\n'))
 result.contributions.forEach(item=>s.note('Done · '+item.role,item.output))
 return result.text
 }
 let shared={objective,context:t.context}
 let plan=await teamCall(t.manager,{...shared,specialists:t.members.map(({role,task})=>({role,task}))},'plan',s,preview)
 let assignments
 try{assignments=JSON.parse(plan)}catch{}
 if(!Array.isArray(assignments)||assignments.length!==t.members.length||!assignments.every(x=>typeof x==='string'&&x.trim()))throw Error('Manager returned an incomplete plan. Review the manager instructions and retry.')
 let results=[]
 async function work(m,i){
 let data={...shared,assignment:assignments[i]}
 if(!t.parallel)data.previous=results.slice()
 return {role:m.role,output:await teamCall(m,data,'Complete only your assignment. Keep the handoff under 300 words.',s,preview)}
 }
 if(t.parallel)results=await Promise.all(t.members.map(work))
 else for(let i=0;i<t.members.length;i++)results.push(await work(t.members[i],i))
 return teamCall(t.reviewer,{...shared,results},'Review all contributions and return the complete final answer, marking uncertainties.',s,preview)
}
function teamInbox(expanded=false){
 if(!cloud.org||!['Owner','Editor'].includes(cloud.org.role))return
 const panel=el(page,'details','','planner')
 el(panel,'summary','Team reviews')
 el(panel,'p','Latest 50 submissions · Available for seven days. Owners review the submitted text. Approval releases it to the requester only within Studio.')
 const note=el(panel,'p')
 note.setAttribute('role','status')
 const list=el(panel,'div')
 const url=scopedPath('/api/teams/reviews')
 let busy=false
 async function load(vote){
  if(busy||url!==scopedPath('/api/teams/reviews'))return
  busy=true
  list.replaceChildren()
  note.textContent='Checking reviews…'
  try{
   if(vote){
    const sent=await fetch(url,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(vote)})
    if(!sent.ok)throw Error('Decision unavailable. Refresh reviews.')
   }
   const response=await fetch(url,{cache:'no-store'})
   if(!response.ok)throw Error('Reviews unavailable. Check your membership.')
   const data=await response.json()
   if(!panel.isConnected||url!==scopedPath('/api/teams/reviews'))return
   note.textContent=data.items.length?'Choose a submission to view its status.':'No submissions.'
   for(const item of data.items){
    const card=el(list,'details')
    el(card,'summary',item.team+' · '+item.status+' · '+item.id.slice(0,8))
    el(card,'small','Submitted by '+item.author+' · '+new Date(item.created).toLocaleString())
    if(item.workflowRunId)el(card,'p','Workflow run · '+item.workflowRunId).style.overflowWrap='anywhere'
    if(item.text)el(card,'pre',item.text).style.cssText='white-space:pre-wrap;overflow-wrap:anywhere'
    if(item.reviewer)el(card,'p','Reviewed by '+item.reviewer+' · '+new Date(item.decided).toLocaleString())
    if(item.canDecide&&item.text){
     const row=el(card,'div','','row')
     for(const [label,decision] of [['Approve','approved'],['Reject','rejected']]){
      action(row,label,()=>{if(confirm(label+' this exact team result?'))load({id:item.id,digest:item.digest,decision})})
     }
    }
   }
  }catch(e){note.textContent=e.message}
  finally{busy=false}
 }
 action(panel,'Refresh reviews',()=>load())
 panel.ontoggle=()=>{if(panel.open)load();else list.replaceChildren()}
 if(expanded)panel.open=true
 return ()=>{if(panel.open)load();else panel.open=true}
}
function teamPage(){
 const refreshInbox=teamInbox()
 let bar=el(page,'div','','row work-bar')
 function addTeam(sample,objective=''){
 let t=sampleTeam(crypto.randomUUID())
 if(!sample){t.name='New team';t.objective=objective;t.context='';t.members=[{role:'Specialist',task:'Complete the assigned task.'}];t.reviewer.task='Check the work and produce a final answer.'}
 teams.push(t);teamIndex=teams.length-1;storeTeams();render()
 }
 if(teamIndex>=teams.length)teamIndex=0
 let t=teams[teamIndex]
 if(!t){
  const hero=el(page,'div','','team-start')
  el(hero,'h2','What should your team achieve?')
  el(hero,'p','Give a manager, specialist and reviewer one shared goal.')
  const box=el(hero,'div','','build-box')
  const goal=el(box,'textarea')
  goal.rows=3
  goal.setAttribute('aria-label','Shared objective')
  goal.placeholder='Compare customer feedback and draft a recommendation…'
  const buttons=el(box,'div','','build-tools')
  action(buttons,'Build sample team',()=>addTeam(true))
  action(buttons,'Create team',()=>addTeam(false,goal.value.trim()),true)
  el(hero,'p','Creating a team saves it to this workspace. Preview handoffs for free before making AI calls.')
  return
 }
 const sel=el(bar,'select')
 sel.setAttribute('aria-label','Saved team')
 teams.forEach((item,i)=>sel.add(new Option(item.name,i,false,i===teamIndex)))
 sel.onchange=()=>{teamIndex=+sel.value;render()}
 action(bar,'＋ New team',()=>addTeam(false))
 action(bar,'Use decision brief',()=>addTeam(true))
 let grid=el(page,'div','','grid');grid.style.marginTop='16px'
 let editor=el(grid,'section'),monitor=el(grid,'section')
 function field(parent,obj,k,title,long=false){
 el(parent,'label',title);let input=el(parent,long?'textarea':'input');input.value=obj[k];input.oninput=()=>{obj[k]=input.value;storeTeams();if(k==='name')bar.children[0].options[teamIndex].text=input.value}
 }
 field(editor,t,'name','Team name')
 field(editor,t,'objective','Shared objective',true)
 field(editor,t,'context','Shared context',true)
 let mode=el(editor,'select')
 mode.add(new Option('Sequential · pass prior work forward','chain',false,!t.parallel))
 mode.add(new Option('Parallel · independent assignments','parallel',false,t.parallel))
 mode.onchange=()=>{t.parallel=mode.value==='parallel';storeTeams();render()}
 let canvas=el(editor,'div','','flow')
 function role(m,heading,i){
 let card=el(canvas,'section');card.style.cssText='padding:13px;margin:10px 0'
 el(card,'span',heading,'tag')
 let select=el(card,'select')
 select.add(new Option('Choose a saved agent · required for live runs','',false,!m.agentId))
 agents.forEach((x,j)=>select.add(new Option(x.nameInput+' · draft',j+1,false,!!m.agentId&&m.agentId===x.agentId)))
 if(m.agentId&&!agents.some(x=>x.agentId===m.agentId))select.add(new Option('Missing agent · reassign','missing',false,true))
 select.onchange=()=>{
 if(select.value==='missing')return
 let x=agents[Number(select.value)-1]
 if(x&&!x.agentId){x.agentId=crypto.randomUUID();persist('studio1',agents)}
 m.agentId=x?.agentId;storeTeams()
 }
 field(card,m,'role','Role');field(card,m,'task','Assignment',true)
 if(i!==undefined){
 let r=el(card,'div','','row')
 if(i>0)action(r,'Move up',()=>{t.members.splice(i-1,0,t.members.splice(i,1)[0]);storeTeams();render()})
 if(t.members.length>1)action(r,'Remove',()=>{t.members.splice(i,1);storeTeams();render()})
 }
 }
 role(t.manager,'01 · Delegate')
 t.members.forEach((m,i)=>role(m,(t.parallel?'Parallel ':'Step ')+(i+2),i))
 if(t.members.length<5)action(canvas,'＋ Add specialist',()=>{t.members.push({role:'Specialist',task:'Complete the assigned task.'});storeTeams();render()})
 role(t.reviewer,'Final review')
 action(editor,'Delete team',()=>{if(confirm('Remove this team and its run history?')){teams.splice(teamIndex,1);storeTeams();render()}})
 el(monitor,'h2','Preview or run')
 el(monitor,'p','Preview is free. Run team returns the result directly.'+(refreshInbox?' Choose Owner review to hold the result for a different Owner.':''))
 el(monitor,'p','Live runs use up to '+(t.members.length+2)+' AI calls. Assigned drafts contribute their instructions, skills, reference notes and memory. Their outputs can reach other roles. External tools are disabled here.')
 let buttons=el(monitor,'div','','row'),preview=btn('Preview handoffs',()=>startRun(true)),live=btn('Run team',()=>startRun(false)),stop=btn('Stop',stopTeam)
 preview.className='primary';stop.disabled=true;buttons.append(preview,live,stop)
 if(refreshInbox)action(buttons,'Run for Owner review',()=>startRun(false,true))
 let status=el(monitor,'p','Ready'),result=el(monitor,'div'),trace=el(monitor,'div')
 const history=el(monitor,'details','','build-extra');el(history,'summary','Recent runs');let past=el(history,'div')
 function recent(){past.replaceChildren();for(let log of t.runs)el(past,'p',log.state+' · '+log.mode+' · '+new Date(log.time).toLocaleString())}
 recent()
 async function startRun(dry,humanReview=false){
 if(activeTeam)return
 if(!dry){
  const outcome=humanReview?'Share the final draft with organization Owners for seven days for independent review.':'Show the final result directly without Owner review.'
  if(!confirm('Use up to '+(t.members.length+2)+' potentially paid AI calls? '+outcome))return
 }
 if(!dry&&!key&&!server)return $('connect').click()
 let s=activeTeam={humanReview,controller:new AbortController(),cancelled:false,note(label,text){status.textContent=label;if(text){let d=el(trace,'details');el(d,'summary',label);let body=el(d,'p',text);body.style.cssText='white-space:pre-wrap;overflow-wrap:anywhere'}}}
 editor.inert=bar.inert=preview.disabled=live.disabled=true;stop.disabled=false
 result.replaceChildren();trace.replaceChildren()
 let state=dry?'Preview':'Completed'
 try{
 let output=await orchestrate(t,t.objective,s,dry)
 if(humanReview){
  state='Submitted for review'
  el(result,'p',output)
  status.textContent=state
  refreshInbox()
  return
 }
 el(result,'b',dry?'Preview · no AI calls':'Final output')
 let content=el(result,'p',output);content.style.cssText='white-space:pre-wrap;overflow-wrap:anywhere'
 if(!dry)action(result,'Download result',()=>{let link=document.createElement('a');link.href=URL.createObjectURL(new Blob([output],{type:'text/plain'}));link.download='team-result.txt';link.click();setTimeout(()=>URL.revokeObjectURL(link.href),1000)})
 status.textContent=state
 }catch(e){state=s.cancelled?'Stopped':'Failed';s.controller.abort();status.textContent=s.cancelled?state:e.message}
 finally{
 if(activeTeam===s)activeTeam=null
 t.runs.unshift({state,time:Date.now(),mode:t.parallel?'Parallel':'Sequential'});t.runs.length=Math.min(30,t.runs.length);storeTeams();recent()
 editor.inert=bar.inert=preview.disabled=live.disabled=false;stop.disabled=true
 }
 }
}
