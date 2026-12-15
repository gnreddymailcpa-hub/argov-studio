function providerRequest(op,args,config){
 const [id,,example]=operations[op]
 if(!args||typeof args!=='object'||Array.isArray(args)||Object.keys(args).some(k=>!Object.hasOwn(example,k)))throw Error('Check argument names against the example.')
 for(const k of Object.keys(example)){
 if(k==='values'){
 if(!Array.isArray(args.values)||!args.values.length||!args.values.every(v=>['string','number','boolean'].includes(typeof v)))throw Error('Provide one row of values.')
 }else if(typeof args[k]!=='string'||!args[k].trim())throw Error('Missing '+k)
 }
 let url,body
 const enc=encodeURIComponent
 if(id==='gmail'){
 url='https://gmail.googleapis.com/gmail/v1/users/me/'
 if(op==='mail')url+='messages?maxResults=20&q='+enc(args.query)
 else{
 if(!/^[^\s,;<>@]+@[^\s,;<>@]+$/.test(args.to)||/[\r\n]/.test(args.subject))throw Error('Check recipient and subject.')
 const encode=v=>btoa(String.fromCharCode(...new TextEncoder().encode(v)))
 let raw=encode('To: '+args.to+'\r\nSubject: =?UTF-8?B?'+encode(args.subject)+'?=\r\nMIME-Version: 1.0\r\nContent-Type: text/plain; charset=UTF-8\r\n\r\n'+args.text)
 url+='drafts';body={message:{raw:raw.replaceAll('+','-').replaceAll('/','_').replace(/=+$/,'')}}
 }
 }else if(id==='calendar'){
 url='https://www.googleapis.com/calendar/v3/calendars/primary/events'
 if(op==='events')url+='?singleEvents=true&orderBy=startTime&maxResults=20&timeMin='+enc(new Date().toISOString())
 else{
 if(!(Date.parse(args.start)<Date.parse(args.end))||![args.start,args.end].every(t=>/(Z|[+-]\d\d:\d\d)$/.test(t)))throw Error('Use ISO times with time zones and an end after the start.')
 body={summary:args.title,start:{dateTime:args.start},end:{dateTime:args.end}}
 }
 }else if(id==='drive')url='https://www.googleapis.com/drive/v3/files?pageSize=20&orderBy=modifiedTime%20desc&fields=files(id,name,webViewLink,modifiedTime)&q=trashed%3Dfalse'
 else if(id==='sheets'){
 if(!/^[\w-]+$/.test(args.spreadsheetId)||/^\.{1,2}$/.test(args.range))throw Error('Invalid spreadsheet or range.')
 url='https://sheets.googleapis.com/v4/spreadsheets/'+args.spreadsheetId+'/values/'+enc(args.range)
 if(op==='append'){url+=':append?valueInputOption=RAW';body={values:[args.values]}}
 }else if(id==='slack'){
 url='https://slack.com/api/'+(op==='channels'?'conversations.list?limit=50&types=public_channel':'chat.postMessage')
 if(op==='post')body={channel:args.channel,text:args.text,unfurl_links:false,unfurl_media:false}
 }else{
 url='https://graph.facebook.com/'+config.version+'/'+config.phone
 if(op==='send'){
 if(!/^\d{7,15}$/.test(args.to))throw Error('Use international digits without a plus sign.')
 url+='/messages';body={messaging_product:'whatsapp',to:args.to,type:'text',text:{body:args.text}}
 }else url+='?fields=display_phone_number,verified_name'
 }
 return {url,body}
}
async function providerAPI(req,env,json,identity,origin,isJSON){
 const owner=isPlatformOwner(req,env),db=env.BUCKET
 const deny=()=>json({error:'Integration unavailable for this account or action.'},403)
 if(!identity)return deny()
 if(!db)return json({error:'Storage unavailable.'},503)
 const path='platform/providers.json',org=new URL(req.url).searchParams.get('org')
 try{
 if(org!==null){
 if(!uuidPattern.test(org))return deny()
 const tenant=await (await db.get('organizations/'+org))?.json()
 const member=tenant?.members.find(m=>m.uid===identity)
 if(!member||member.suspended||member.role==='Viewer'||tenant.suspended)return deny()
 }
 let obj=await db.get(path),data=obj?await obj.json():{settings:{},log:[]}
 if(req.method==='GET'){
 if(owner&&!org)return json({...data,etag:obj?.etag||''})
 let settings={}
 for(let [id,c] of Object.entries(data.settings))if(c.mode!=='off'&&(!c.org||c.org===org))settings[id]={mode:c.mode,phone:c.phone,version:c.version}
 return json({settings})
 }
 if(req.method!=='POST'||!origin||!isJSON)return deny()
 const raw=await req.text()
 if(raw.length>30000)return json({error:'Shorten the request.'},413)
 let b
 try{b=JSON.parse(raw)}catch{return json({error:'Invalid JSON.'},400)}
 if(b?.action==='configure'){
 if(!owner||org!==null)return deny()
 if(!Object.hasOwn(providers,b.id)||!['off','read','write'].includes(b.mode)||b.mode==='write'&&!providers[b.id][2])return deny()
 if(b.org&&(!uuidPattern.test(b.org)||!await db.get('organizations/'+b.org)))return json({error:'Unknown organization.'},400)
 const c={mode:b.mode,org:b.org||''}
 if(b.id==='whatsapp'){
 if((b.mode!=='off'||b.phone||b.version)&&(!/^\d{5,25}$/.test(b.phone)||!/^v\d{1,3}\.\d+$/.test(b.version)))return json({error:'Enter a numeric phone number ID and a supported Graph API version.'},400)
 c.phone=String(b.phone||'');c.version=String(b.version||'')
 }
 if((obj?.etag||'')!==b.etag)return json({error:'Settings changed. Refresh before saving.'},409)
 data.settings[b.id]=c
 data.log.unshift({time:Date.now(),id:b.id,mode:b.mode,org:c.org});data.log=data.log.slice(0,100)
 const saved=await db.put(path,JSON.stringify(data),{onlyIf:obj?{etagMatches:obj.etag}:{etagDoesNotMatch:'*'}})
 return saved?json({ok:true}):json({error:'Settings changed. Refresh before saving.'},409)
 }
 if(!Object.hasOwn(operations,b?.op)||b.approved!==true||typeof b.token!=='string'||!b.token.trim()||/[\r\n]/.test(b.token))return deny()
 const [id,,,write]=operations[b.op],c=data.settings[id]
 if(!c||c.mode==='off'||(write&&c.mode!=='write')||(c.org&&c.org!==org))return deny()
 if(id==='whatsapp'&&c.phone!==b.phone)return json({error:'Business number changed. Refresh the connection.'},409)
 let request
 try{request=providerRequest(b.op,b.args,c)}catch(e){return json({error:e.message},400)}
 let response
 try{
 response=await fetch(request.url,{method:request.body?'POST':'GET',headers:{Authorization:'Bearer '+b.token,'Content-Type':'application/json'},body:JSON.stringify(request.body),redirect:'error',signal:AbortSignal.timeout(25000)})
 }catch{return json({error:'No confirmed response. Check provider activity before retrying.'},502)}
 if(!response.ok)return json({error:'Provider HTTP '+response.status+'. Check token, permissions and inputs before retrying.'},response.status===429?429:400)
 const result=await response.json()
 if(result.ok===false||result.error)return json({error:'Provider rejected the action. Check permissions and inputs.'},400)
 return json({result:JSON.stringify(result).slice(0,20000)})
 }catch{return json({error:'Could not confirm status. Check the provider before retrying.'},503)}
}
