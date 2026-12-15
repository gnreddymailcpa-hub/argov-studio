const domainOK=value=>typeof value==='string'&&value.length<=253&&value.includes('.')&&/[a-z]$/.test(value)&&value.split('.').every(v=>/^[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?$/.test(v))
function inviteAllowed(org,email){
 const domains=org.governance?.domains
 return !domains?.length||domains.includes(email.toLowerCase().split('@').at(-1))
}
function snapshots(data){
 return JSON.stringify(data.agents.filter(a=>a.published).map(a=>a.published))
}
function clientCard(org){
 return {id:org.id,name:org.name,plan:org.plan||'Pilot',seats:org.seats,count:org.members.length,
 used:org.month===new Date().toISOString().slice(0,7)?org.used:0,limit:org.limit,
 branding:org.branding?org.brand||null:null,canBrand:!!(org.branding&&org.delegateBrand),revision:org.enterpriseRev||''}
}
function validCompanyLogo(logo){
 if(logo===undefined||logo==='')return true
 if(typeof logo!=='string'||logo.length>32800||!/^data:image\/png;base64,[a-zA-Z0-9+/]+={0,2}$/.test(logo))return false
 try{
 const img=atob(logo.slice(22))
 if(img.length<45||img.length>24576||img.slice(0,8)!=='\x89PNG\r\n\x1a\n'||img.slice(12,16)!=='IHDR')return false
 const dims=new DataView(Uint8Array.from(img.slice(16,24),c=>c.charCodeAt(0)).buffer)
 return [0,4].every(k=>dims.getUint32(k)>0&&dims.getUint32(k)<=512)
 }catch{return false}
}
function validBrand(b){
 if(!b||typeof b!=='object')return false
 for(const [key,max] of [['name',36],['company',55],['mark',4],['support',120],['message',160]]){
  if(typeof b[key]!=='string'||b[key].length>max||/[\x00-\x1f]/.test(b[key]))return false
 }
 return validCompanyLogo(b.logo)&&b.name.trim()&&b.company.trim()&&b.mark.trim()&&(!b.support||/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(b.support))&&
 ['#5742d9','#1658b5','#096958','#922d65','#a34015','#243149'].includes(b.color)
}
async function enterpriseAPI(req,env,json,uid){
 const db=env.BUCKET,url=new URL(req.url),id=url.searchParams.get('org')
 const fail=(error,status=400)=>json({error},status)
 const denied=()=>fail('Active organization owner access required.',403)
 if(!uuidPattern.test(id))return denied()
 const read=async key=>{const o=await db.get('organizations/'+key);return o?{org:await o.json(),etag:o.etag}:null}
 const own=await read(id)
 if(!own||own.org.suspended||!own.org.members.some(m=>m.uid===uid&&!m.suspended&&m.role==='Owner'))return denied()
 const agency=own.org.plan==='Agency'
 const authorized=o=>o&&o.agency===id&&!o.suspended&&!o.members.some(m=>m.uid===uid&&m.suspended)
 if(req.method==='GET'){
  const o=own.org
  if(url.searchParams.has('clients')){
   if(!agency)return denied()
   const prefix='agency-index/'+id+'/'
   const list=await db.list({prefix,limit:20,cursor:url.searchParams.get('cursor')||undefined})
   const clients=[]
   for(const item of list.objects){
    const target=item.key.slice(prefix.length)
    if(!item.key.startsWith(prefix)||!uuidPattern.test(target))continue
    const client=(await read(target))?.org
    if(authorized(client))clients.push(clientCard(client))
   }
   return json({clients,next:list.truncated?list.cursor:null})
  }
  return json({...clientCard(o),canBrand:!!o.branding,agency,partner:o.agency||'',delegated:!!o.delegateBrand,
   governance:o.governance||{domains:[],ownerPublish:false},request:o.setupRequest||null,audit:o.audit||[]})
 }
 if(req.method!=='POST')return denied()
 const raw=await req.text()
 if(raw.length>40000)return fail('Settings are too long.')
 let b
 try{b=JSON.parse(raw)}catch{return fail('Invalid settings.')}
 if(!b||typeof b!=='object')return fail('Invalid settings.')
 let target=own
 if(b.client!==undefined){
  if(!agency||!uuidPattern.test(b.client)||b.action!=='brand')return denied()
  target=await read(b.client)
  if(!authorized(target?.org)||!target.org.delegateBrand)return denied()
 }
 const o=target.org
 const stale=()=>fail('Workspace settings changed. Refresh before saving.',409)
 if(b.revision!==(o.enterpriseRev||''))return stale()
 let detail
 if(b.action==='brand'){
  if(!o.branding)return denied()
  if(b.brand!==null&&!validBrand(b.brand))return fail('Check the brand name, initials, company, color and support email.')
  o.brand=b.brand===null?null:Object.fromEntries(['name','company','mark','message','support','color'].map(k=>[k,b.brand[k].trim()]))
  if(o.brand&&b.brand.logo)o.brand.logo=b.brand.logo
  detail=(target===own?'':'Agency '+id+' · ')+(o.brand?.name||'Brand reset')
 }else if(b.action==='governance'){
  if(!Array.isArray(b.domains)||b.domains.length>12||!b.domains.every(domainOK)||typeof b.ownerPublish!=='boolean')return fail('Use up to 12 exact email domains without @ or wildcards.')
  o.governance={domains:[...new Set(b.domains)],ownerPublish:b.ownerPublish}
  const count=o.invites.length
  o.invites=o.invites.filter(i=>inviteAllowed(o,i.email))
  detail=(b.domains.join(', ')||'All invite domains')+' · Owner publishing '+b.ownerPublish+' · Revoked '+(count-o.invites.length)
 }else if(b.action==='setup'){
  if((b.host!==''&&!domainOK(b.host))||!['','Microsoft Entra ID','Google Workspace','Okta','Other'].includes(b.sso))return fail('Check the proposed hostname and identity provider.')
  o.setupRequest=b.host||b.sso?{host:b.host,sso:b.sso,status:'Requested',time:Date.now()}:null
  detail=o.setupRequest?[b.host,b.sso].join(' · '):'Request withdrawn'
 }else return fail('Unsupported action.')
 o.enterpriseRev=crypto.randomUUID()
 audit(o,req.headers.get('oai-authenticated-user-email')||uid,b.action,detail)
 return await db.put('organizations/'+o.id,JSON.stringify(o),{onlyIf:{etagMatches:target.etag}})?json({ok:true}):stale()
}
