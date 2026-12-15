const legalLibrary={
 privacy:['Privacy notice','Argov Technologies processes account identifiers, workspace settings, agent instructions, uploaded knowledge, conversation history, usage and security records to provide and protect Studio. Organization administrators may manage shared content and membership.\n\nRunning an agent can send instructions, selected context and user input to a model provider. Connected tools may receive data needed for the requested action. Review destinations and permissions before use.\n\nUse Security & Privacy to request access, correction, deletion, restriction or portability. Clearing a workspace leaves separate account, audit, billing and backup records.\n\n[Identify legal entity, contact, role, applicable grounds, sources, recipients, transfers, safeguards, retention periods, rights, complaint routes and effective date.]'],
 terms:['Terms of service','Use Argov Studio only with authority to act for yourself or your organization. Protect access credentials and review agent permissions before connecting services. You are responsible for rights to the content you supply and actions you authorize.\n\nAI output can be inaccurate. Verify important results and require human oversight before consequential actions. Service access may be restricted to address abuse or security risks. Export needed records before closing an account.\n\n[Specify contracting entity, eligibility, license and ownership, subscriptions, cancellation, refunds, warranties, liability, termination, remedies, dispute process, changes, applicable law and effective date.]'],
 cookies:['Cookies and device storage','The authentication and hosting services may use essential session and security cookies. Disabling them may prevent access. You can use the theme switch without saving a preference. If you opt in, Studio saves your theme in browser local storage until you withdraw permission or clear browser data.\n\nUse Legal & compliance to change this choice. Your signed-in profile records the choice and time. Withdrawal removes the stored theme on this browser. Clear storage separately on other devices.\n\n[Confirm the deployment-specific cookie inventory, names, providers, purposes, lifetimes, legal basis, contacts and effective date.]'],
 dpa:['Data processing agreement','For customer-controlled personal data, the parties must document processing instructions, purposes, data categories, data subjects and duration before processing begins. Define confidentiality, access restrictions, encryption, backup, restoration and security testing obligations.\n\nDocument subprocessor approval and flow-down terms, transfer safeguards, incident reporting, cooperation with rights requests and assessments, audit procedures and return or deletion at termination.\n\n[Complete party names and roles, instructions, security annex, subprocessors, regions, transfer instruments, timelines, exceptions, precedence and signatures. Execute separately with authorized parties.]'],
 ai:['AI and acceptable use','Use agents only for authorized purposes. Limit access to necessary tools, data and budgets. Do not use Studio for unauthorized access, deception, harassment, exploitation, unlawful discrimination or harmful automation. Do not supply sensitive information without authority and appropriate safeguards.\n\nCheck outputs for error and bias. Provide appropriate disclosures and human review before decisions affecting people. Treat external content as untrusted. Stop unexpected actions, revoke affected credentials and report abuse promptly.\n\n[Specify restricted sectors, prohibited uses, complaint and appeal channels, enforcement, connected provider requirements and effective date.]'],
 retention:['Retention and deletion','Workspace content persists until removed. Use encrypted export before clearing personal workspace data. History pruning affects selected workspace activity only. Organization records are managed separately. Submit a deletion request for other data. Closing a request records an outcome and does not itself erase account data.\n\nDeleted data may remain in backups pending rotation. Document legal holds and ensure restored records are reconciled with prior deletion requests.\n\n[Specify each data category, purpose, retention trigger, period, disposal procedure, responsible party, legal exceptions, backup expiry, verification and contact.]']
}
async function legalAPI(req,env,json,uid){
 const db=env.BUCKET,admin=isPlatformOwner(req,env)
 const url=new URL(req.url),key='platform/legal-v1',prefix='legal/choices/',personal=prefix+encodeURIComponent(uid)
 const fail=(error,status=400)=>json({error},status)
 if(req.method==='GET'&&url.searchParams.has('records')){
  if(!admin)return fail('Owner access required.',403)
  const page=await db.list({prefix,limit:20,cursor:url.searchParams.get('cursor')||undefined})
  const records=[]
  for(const item of page.objects){
   if(!item.key.startsWith(prefix))continue
   const row=await db.get(item.key)
   if(row){const {account,history}=await row.json();records.push({account,history})}
  }
  return json({records,cursor:page.truncated?page.cursor:null})
 }
 const {value:docs,etag}=await readMeter(db,key,{})
 const {value:ledger,etag:revision}=await readMeter(db,personal,{history:[]})
 const current=id=>docs[id]?.versions?.[0]
 const choice=id=>ledger.history.find(x=>x.id===id)
 if(req.method==='GET'){
  const pref=choice('cookies')
  const remember=pref?.decision==='Allow'&&pref.number===(current('cookies')?.number||0)
  if(url.searchParams.has('preference'))return json({remember,storage:remember?ledger.storage:null})
  const entries=Object.entries(legalLibrary).map(([id,[title,template]])=>({
   id,title,current:current(id),...(admin?{draft:docs[id]?.draft??template,versions:docs[id]?.versions||[]}:{} )
  }))
  return json({admin,entries,version:admin?etag:undefined,revision,history:ledger.history,remember,storage:remember?ledger.storage:null})
 }
 if(req.method!=='POST')return fail('Use POST.',405)
 const raw=await req.text()
 if(raw.length>50000)return fail('Document exceeds the size limit.',413)
 let b
 try{b=JSON.parse(raw)}catch{return fail('Invalid input.')}
 if(typeof b?.id!=='string'||!Object.hasOwn(legalLibrary,b.id))return fail('Choose a document.')
 const id=b.id,actor=req.headers.get('oai-authenticated-user-email')||uid
 const stale=()=>fail('This record changed. Refresh and review the latest version.',409)
 if(b.action==='choice'){
  if(revision!==b.revision||b.number!==(current(id)?.number||0))return stale()
  const allowed=id==='cookies'?['Allow','Decline']:['terms','ai'].includes(id)?['Accept','Decline']:['Acknowledge']
  if(id==='dpa'||(!current(id)&&id!=='cookies')||!allowed.includes(b.decision))return fail('Invalid choice.')
  if(choice(id)?.number===b.number&&choice(id)?.decision===b.decision)return json({ok:true})
  ledger.account=actor
  if(id==='cookies')ledger.storage=b.decision==='Allow'?crypto.randomUUID():null
  ledger.history.unshift({id,number:b.number,decision:b.decision,time:Date.now()})
  if(!await writeMeter(db,personal,ledger,revision))return stale()
  return json({ok:true})
 }
 if(!admin)return fail('Owner access required.',403)
 if(b.version!==etag)return stale()
 const doc=docs[id]??={versions:[]}
 if(b.action==='draft'){
  if(typeof b.text!=='string'||!b.text.trim()||b.text.length>20000)return fail('Enter 1–20,000 characters.')
  doc.draft=b.text.trim()
 }else if(b.action==='publish'){
  if(!doc.draft||doc.draft===current(id)?.text||b.reviewed!==true||/\[[^\]]+\]/.test(doc.draft))return fail('Save a changed draft, replace bracketed prompts and confirm review first.')
  doc.versions.unshift({number:doc.versions.length+1,text:doc.draft,time:Date.now()})
 }else return fail('Unknown action.')
 return await writeMeter(db,key,docs,etag)?json({ok:true}):stale()
}
