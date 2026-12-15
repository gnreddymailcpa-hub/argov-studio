function ownerPublicationOnly(){return !!cloud.org?.ownerPublish&&cloud.org.role!=='Owner'}
function enterpriseIdentity(node,brand){
 node.replaceChildren()
 if(brand.logo){
  const image=el(node,'img','','companyLogo')
  image.alt='';image.src=brand.logo
 }else{
 const mark=el(node,'span',brand.mark,'companyMark')
 mark.style.background=brand.color
 }
 const caption=el(node,'span',brand.name)
 el(caption,'small',brand.company)
}
function applyEnterprise(){
 const b=cloud.org?.brand
 if(!b)return
 document.documentElement.style.setProperty('--purple',b.color)
 document.documentElement.classList.add('customBrand')
 for(const node of document.querySelectorAll('aside > strong, header > strong'))enterpriseIdentity(node,b)
 document.querySelector('.topline b').textContent=b.name
}
function enterpriseLink(parent,brand){
 if(brand?.support)el(parent,'a','Support · '+brand.support).href='mailto:'+encodeURIComponent(brand.support).replace('%40','@')
}
function partnerControls(panel,org,rows,change){
 const area=el(panel,'details','','enterprise')
 el(area,'summary','White-label & enterprise'+(org.setupRequest?' · '+org.setupRequest.status:''))
 el(area,'p','Assign an active Agency workspace to share organization name, branding, plan, seat count and usage. This grants no membership or agent access.')
 const check=(label,value)=>{
  const wrap=el(area,'label','','checkrow'),input=el(wrap,'input')
  input.type='checkbox';input.checked=value;el(wrap,'span',label);return input
 }
 const enabled=check('Allow custom workspace branding',org.branding)
 const agency=el(el(area,'label','Assigned agency'),'select')
 agency.add(new Option('No agency',''))
 for(const row of rows)if(row.id!==org.id&&((row.plan==='Agency'&&!row.suspended)||org.agency===row.id))agency.add(new Option(row.name+' · '+row.id.slice(0,8),row.id))
 agency.value=org.agency
 const delegate=check('Allow the agency owner to edit branding',org.delegateBrand)
 function sync(){
  delegate.disabled=!agency.value||!enabled.checked
  if(delegate.disabled)delegate.checked=false
 }
 enabled.onchange=sync;agency.onchange=()=>{delegate.checked=false;sync()};sync()
 action(area,'Save enterprise access',()=>change(org,{action:'enterprise',agency:agency.value,branding:enabled.checked,delegateBrand:delegate.checked},'Save client permissions? Turning off branding clears the custom identity.'))
 const r=org.setupRequest
 if(!r)return
 el(area,'h3','Deployment request')
 el(area,'p',[r.host,r.sso].filter(Boolean).join(' · ')+' · '+r.status)
 el(area,'p','Review status is administrative only. DNS, certificates and identity providers require separate configuration.')
 const menu=el(area,'select')
 for(const label of ['In review','Needs information','Reviewed'])menu.add(new Option(label,label,false,label===r.status))
 action(area,'Update request',()=>change(org,{action:'review setup',status:menu.value},'Update the request status?'))
}
async function enterpriseRequest(body,query=''){
 const res=await fetch(scopedPath('/api/enterprise')+query,{method:body?'POST':'GET',headers:{'Content-Type':'application/json'},body:body?JSON.stringify(body):undefined,signal:AbortSignal.timeout(20000)})
 const data=await res.json()
 if(!res.ok)throw Error(data.error||'Enterprise settings unavailable.')
 return data
}
function enterprisePage(root){
 root.replaceChildren()
 const bar=el(root,'div','','row')
 action(bar,'← Organizations',render)
 el(bar,'h2','White-label & enterprise')
 action(bar,'Refresh',()=>enterprisePage(root))
 const status=el(root,'p','Checking workspace permissions…')
 status.setAttribute('role','status')
 const body=el(root,'div','','deploy')
 let busy=false
 const field=(parent,label,value='',max=160)=>{
  const f=el(el(parent,'label',label),'input')
  f.type='text';f.value=value;f.maxLength=max;return f
 }
 const select=(parent,label,options,value)=>{
  const menu=el(el(parent,'label',label),'select')
  for(const [id,title] of options)menu.add(new Option(title,id,false,value===id))
  return menu
 }
 async function task(fn){
  if(busy)return
  busy=true;body.inert=true
  try{await fn()}catch(e){status.textContent=e.message;status.scrollIntoView({block:'nearest'})}
  finally{body.inert=false;busy=false}
 }
 function brandEditor(parent,data,client){
  const previous=data.branding||{}
  const demo=el(parent,'div','','brandDemo')
  const identity=el(demo,'strong'),subtitle=el(demo,'p'),help=el(demo,'small')
  const fields=el(parent,'div','','opsfields')
  const name=field(fields,'Product name',previous.name||data.name.slice(0,36),36)
  const company=field(fields,'Company name',previous.company||data.name.slice(0,55),55)
  const mark=field(fields,'Monogram (1–4 characters)',previous.mark||data.name.slice(0,2).toUpperCase(),4)
  const color=select(fields,'Accent color',[['#5742d9','Violet'],['#1658b5','Blue'],['#096958','Teal'],['#922d65','Berry'],['#a34015','Copper'],['#243149','Slate']],previous.color)
  const support=field(fields,'Support email (optional)',previous.support,120)
  const message=field(parent,'Dashboard welcome message',previous.message)
  let logo=previous.logo||''
  const upload=el(el(parent,'label','Optional square PNG logo · up to 512 × 512 and 24 KiB'),'input')
  upload.type='file';upload.accept='image/png'
  upload.onchange=async()=>{
   const file=upload.files[0]
   if(!file)return
   try{
    if(file.type!=='image/png'||file.size>24576)throw Error()
    const src=await new Promise((resolve,reject)=>{const reader=new FileReader();reader.onload=()=>resolve(reader.result);reader.onerror=reject;reader.readAsDataURL(file)})
    const image=new Image();image.src=src;await image.decode()
    if(image.naturalWidth>512||image.naturalHeight>512)throw Error()
    logo=src;paint()
   }catch{upload.value='';alert('Choose a valid PNG up to 24 KiB and 512 × 512 pixels.')}
  }
  action(parent,'Use monogram instead',()=>{logo='';upload.value='';paint()})
  const values=()=>({logo,name:name.value,company:company.value,mark:mark.value,color:color.value,support:support.value,message:message.value})
  function paint(){
   const b=values()
   demo.style.background='linear-gradient(120deg,#14192f,'+b.color+')'
   enterpriseIdentity(identity,b)
   subtitle.textContent=b.message;help.textContent=b.support
  }
  for(const input of [name,company,mark,color,support,message])input.oninput=paint
  paint()
  const row=el(parent,'div','','row')
  const update=brand=>task(async()=>{
   if(!client&&(cloud.pending||cloud.saving||cloud.conflict))throw Error('Finish saving workspace changes first.')
   await enterpriseRequest({action:'brand',revision:data.revision,brand,client})
   if(client){await load();status.textContent='Saved for '+data.name+'. Client members see changes after reloading.'}
   else location.reload()
  })
  action(row,'Apply branding',()=>update(values()),true)
  action(row,'Restore Argov branding',()=>{if(confirm('Remove custom branding for '+data.name+'?'))update(null)})
 }
 async function load(){
  const s=await enterpriseRequest()
  status.textContent=s.name+' · '+s.plan+' · Owner controls'
  body.replaceChildren()
  const card=title=>{const c=el(body,'section','','dcbox');el(c,'h3',title);return c}
  if(s.agency){
   const clients=card('Agency portfolio')
   el(clients,'p','Assigned clients only. Monthly AI attempts reset on the first day of the UTC month.')
   const totals=el(clients,'p')
   const rows=el(clients,'div')
   let cursor='',count=0,used=0,seats=0
   async function more(){
    const result=await enterpriseRequest(null,'&clients=1&cursor='+encodeURIComponent(cursor))
    for(const client of result.clients){
     count++;used+=client.used;seats+=client.count
     const d=el(rows,'details','','enterprise')
     el(d,'summary',client.name+' · '+client.plan)
     el(d,'p',client.count+' / '+client.seats+' seats · '+client.used+' / '+client.limit+' AI attempts')
     if(client.canBrand)brandEditor(d,client,client.id)
     else el(d,'p','Reporting only · '+(client.branding?.name||'Argov Studio'))
    }
    cursor=result.next;next.hidden=!cursor
    totals.textContent=count+' clients loaded · '+seats+' occupied seats · '+used+' AI attempts'
   }
   const next=btn('More clients',()=>task(more));clients.append(next)
   await more()
  }
  const brand=card('Workspace identity')
  if(s.partner)el(brand,'p','Assigned agency · '+s.partner+(s.delegated?' · Branding access':' · Reporting only'))
  if(s.canBrand)brandEditor(brand,s)
  else el(brand,'p','The platform owner can enable branding in Super Admin → White-label & enterprise for this organization.')
  const policy=card('Access & publishing')
  const domains=field(policy,'Allowed invitation domains · comma separated',s.governance.domains.join(', '),3100)
  el(policy,'p','Leave blank to allow any domain. Exact domains only. Saving revokes pending invitations outside the list. Current memberships stay unchanged.')
  const line=el(policy,'label','','dcitem'),publish=el(line,'input')
  publish.type='checkbox';publish.checked=s.governance.ownerPublish;el(line,'span','Only owners can change published agent snapshots')
  action(policy,'Save policies',()=>task(async()=>{
   if(!confirm('Apply policies and revoke any incompatible invitations?'))return
   await enterpriseRequest({action:'governance',revision:s.revision,domains:domains.value.split(',').map(v=>v.trim().toLowerCase()).filter(Boolean),ownerPublish:publish.checked})
   await load();status.textContent='Policies saved. Members should refresh before editing.'
  }),true)
  const setup=card('Custom domain & single sign-on')
  el(setup,'p','Request an infrastructure review. This form does not change access, configure DNS or activate SSO. Leave both fields empty to withdraw.')
  if(s.request)el(setup,'span',s.request.status,'tag')
  const host=field(setup,'Requested hostname',s.request?.host,253)
  const sso=select(setup,'Identity provider',[['','No request'],...['Microsoft Entra ID','Google Workspace','Okta','Other'].map(t=>[t,t])],s.request?.sso)
  action(setup,'Save request',()=>task(async()=>{
   await enterpriseRequest({action:'setup',revision:s.revision,host:host.value.trim().toLowerCase(),sso:sso.value})
   await load();status.textContent='Request updated.'
  }))
  const audit=card('Workspace audit history')
  el(audit,'p','Latest 200 administrative events. Exports include account identifiers.')
  action(audit,'Export audit JSON',()=>{
   const link=document.createElement('a')
   link.href=URL.createObjectURL(new Blob([JSON.stringify(s.audit,null,2)],{type:'application/json'}))
   link.download='workspace-audit.json';link.click();setTimeout(()=>URL.revokeObjectURL(link.href),10000)
  })
  for(const e of s.audit.slice(0,10))el(audit,'p',new Date(e.time).toLocaleString()+' · '+e.actor+' · '+e.action+' · '+e.detail)
 }
 task(load)
}
