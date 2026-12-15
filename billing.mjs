const billingDefaults={
 plans:[['Starter',1900,19000],['Professional',4900,49000],['Business',14900,149000],['Agency',39900,399000]].map(([name,monthly,annual])=>({name,monthly,annual})),
 tax:0,trial:14,coupon:'',discount:0,expiry:'',pack:2500,gateway:'disabled'
}
const validAmount=v=>Number.isSafeInteger(v)&&v>=100&&v<=10000000
function validateCatalog(c){
 return c&&Array.isArray(c.plans)&&c.plans.length===4&&c.plans.every((p,i)=>p?.name===billingDefaults.plans[i].name&&validAmount(p.monthly)&&validAmount(p.annual))&&validAmount(c.pack)&&Number.isInteger(c.tax)&&c.tax>=0&&c.tax<=10000&&Number.isInteger(c.trial)&&c.trial>=0&&c.trial<=90&&typeof c.coupon==='string'&&/^[A-Z0-9_-]{0,24}$/.test(c.coupon)&&Number.isInteger(c.discount)&&c.discount>=0&&c.discount<=10000&&(!c.expiry||/^\d{4}-\d{2}-\d{2}$/.test(c.expiry)&&Number.isFinite(Date.parse(c.expiry)))&&['disabled','stripe','razorpay'].includes(c.gateway)
}
function invoiceQuote(c,b){
 const credit=b.plan==='Credits',plan=c.plans.find(p=>p.name===b.plan)
 if(!credit&&(!plan||!['monthly','annual'].includes(b.period)))return null
 const amount=credit?c.pack:plan[b.period],coupon=String(b.coupon||'').trim().toUpperCase()
 if(coupon&&(coupon!==c.coupon||!c.discount||c.expiry&&c.expiry<new Date().toISOString().slice(0,10)))return null
 const discount=coupon?Math.round(amount*c.discount/10000):0
 const tax=Math.round((amount-discount)*c.tax/10000)
 return {plan:b.plan,period:credit?'once':b.period,amount,discount,coupon,tax,total:amount-discount+tax}
}
function testKeys(env){
 return {stripe:!!env.STRIPE_TEST_SECRET?.startsWith('sk_test_'),razorpay:!!(env.RAZORPAY_TEST_ID?.startsWith('rzp_test_')&&env.RAZORPAY_TEST_SECRET)}
}
async function testGateway(env,i,origin,verify){
 const stripe=i.gateway==='stripe'
 if(!testKeys(env)[i.gateway])throw Error('Missing test credentials')
 let endpoint=stripe?'https://api.stripe.com/v1/checkout/sessions':'https://api.razorpay.com/v1/payment_links'
 let headers={Authorization:stripe?'Bearer '+env.STRIPE_TEST_SECRET:'Basic '+btoa(env.RAZORPAY_TEST_ID+':'+env.RAZORPAY_TEST_SECRET)}
 let body
 if(verify)endpoint+='/'+encodeURIComponent(i.reference)
 else if(stripe){
 headers['Idempotency-Key']=i.id
 headers['Content-Type']='application/x-www-form-urlencoded'
 body=new URLSearchParams({mode:'payment',client_reference_id:i.id,success_url:origin+'#p18',cancel_url:origin+'#p18','line_items[0][price_data][currency]':'usd','line_items[0][price_data][unit_amount]':String(i.total),'line_items[0][price_data][product_data][name]':'Argov Studio test · '+i.plan+' '+i.period,'line_items[0][quantity]':'1'})
 }else{
 headers['Content-Type']='application/json'
 body=JSON.stringify({amount:i.total,currency:'USD',reference_id:i.id,description:'Argov Studio test · '+i.plan+' '+i.period,notify:{sms:false,email:false},reminder_enable:false})
 }
 const res=await fetch(endpoint,{method:verify?'GET':'POST',headers,body,redirect:'error',signal:AbortSignal.timeout(18000)})
 if(!res.ok)throw Error('Test provider unavailable')
 const d=await res.json()
 if(stripe&&(d.livemode!==false||!d.id?.startsWith('cs_test_')))throw Error('Invalid Stripe mode')
 if(!verify){
 const link=new URL(stripe?d.url:d.short_url)
 if(!d.id||link.protocol!=='https:'||!(stripe?link.hostname==='checkout.stripe.com':['rzp.io','rzp.to','razorpay.com'].includes(link.hostname)))throw Error('Unexpected checkout')
 return {link:link.href,reference:d.id}
 }
 return d.id===i.reference&&(stripe?d.client_reference_id===i.id&&d.payment_status==='paid'&&d.amount_total===i.total&&d.currency==='usd':d.reference_id===i.id&&d.status==='paid'&&d.amount_paid===i.total&&d.currency==='USD')
}
function endOfTerm(start,period){
 const d=new Date(start),day=d.getUTCDate()
 d.setUTCDate(1);d.setUTCMonth(d.getUTCMonth()+(period==='annual'?12:1))
 const last=new Date(d);last.setUTCMonth(last.getUTCMonth()+1,0)
 d.setUTCDate(Math.min(day,last.getUTCDate()))
 return d.getTime()
}
async function billingAPI(req,env,json,identity,origin,isJSON){
 const db=env.BUCKET,admin=isPlatformOwner(req,env),url=new URL(req.url),org=url.searchParams.get('org')
 const fail=(error,status=400)=>json({error},status)
 if(!identity)return fail('Sign in first.',401)
 if(!db)return fail('Storage unavailable.',503)
 try{
 let scope='person-'+encodeURIComponent(identity),name=req.headers.get('oai-authenticated-user-email')||'Personal'
 if(org!==null){
 if(!uuidPattern.test(org))return fail('Invalid organization.')
 const o=await (await db.get('organizations/'+org))?.json()
 if(o?.suspended||!o?.members.some(m=>m.uid===identity&&m.role==='Owner'&&!m.suspended))return fail('Only the organization owner can access billing.',403)
 scope='org-'+org;name=o.name
 }
 const path='billing-test/'+scope,settings='platform/billing-test'
 const {value:c,etag:revision}=await readMeter(db,settings,billingDefaults)
 const {value:l,etag}=await readMeter(db,path,{name,credits:0,invoices:[],revenue:0})
 const conflict=()=>fail('Billing changed. Refresh before continuing.',409)
 if(req.method==='GET'){
 if(url.searchParams.has('summary')){
 if(!admin)return fail('Admin access required.',403)
 const list=await db.list({prefix:'billing-test/',limit:25,cursor:url.searchParams.get('cursor')||undefined})
 let revenue=0,mrr=0,active=0,trials=0
 for(let {key} of list.objects){
 const item=await (await db.get(key)).json(),sub=item.subscription
 revenue+=item.revenue
 if(sub?.until>Date.now()){
 if(sub.trial)trials++
 else{active++;mrr+=sub.period==='annual'?sub.net/12:sub.net}
 }
 }
 return json({revenue,mrr,active,trials,next:list.truncated?list.cursor:null})
 }
 const config=admin?c:{plans:c.plans,pack:c.pack,tax:c.tax,trial:c.trial,gateway:c.gateway}
 return json({config,revision,etag,ledger:l,keys:admin?testKeys(env):undefined,admin})
 }
 if(!origin||!isJSON||req.method!=='POST')return fail('Invalid request.',403)
 const raw=await req.text()
 if(raw.length>12000)return fail('Request too large.',413)
 let b
 try{b=JSON.parse(raw)}catch{return fail('Invalid JSON.')}
 if(!b?.action)return fail('Missing action.')
 if(b.action==='settings'){
 if(!admin)return fail('Admin access required.',403)
 if(revision!==b.revision)return conflict()
 const cfg=b.config
 if(!validateCatalog(cfg))return fail('Check amounts, trial length, tax and coupon settings.')
 if(cfg.gateway!=='disabled'&&!testKeys(env)[cfg.gateway])return fail('Configure test credentials before enabling this provider.')
 const safe=Object.fromEntries(Object.keys(billingDefaults).map(k=>[k,cfg[k]]))
 safe.plans=cfg.plans.map(({name,monthly,annual})=>({name,monthly,annual}))
 return await writeMeter(db,settings,safe,revision)?json({ok:true}):conflict()
 }
 if(etag!==b.etag||revision!==b.revision)return conflict()
 const now=Date.now()
 if(b.action==='trial'){
 if(!c.trial||l.tried||l.subscription?.until>now||!c.plans.some(p=>p.name===b.plan))return fail('Trial unavailable.')
 l.tried=true;l.subscription={plan:b.plan,trial:true,until:now+c.trial*86400000}
 }else if(b.action==='cancel'){
 if(!l.subscription||l.subscription.until<=now)return fail('No active term.')
 l.subscription.until=now;l.subscription.cancelled=true
 }else if(['quote','invoice'].includes(b.action)){
 const q=invoiceQuote(c,b)
 if(!q)return fail('Check the plan, coupon or expiration date.')
 if(b.action==='quote')return json(q)
 if(l.invoices.some(i=>i.state==='Pending'))return fail('Resolve the pending invoice first.')
 if(l.invoices.length>=500)return fail('Pilot invoice limit reached.')
 l.invoices.unshift({...q,id:crypto.randomUUID(),time:now,state:'Pending',gateway:b.test?'simulation':c.gateway})
 if(!b.test&&(c.gateway==='disabled'||q.total===0))return fail('Use simulation for this invoice.')
 }else{
 const i=l.invoices.find(item=>item.id===b.id)
 if(!i||i.state!=='Pending')return fail('No pending invoice.')
 if(b.action==='void')i.state='Void'
 else if(b.action==='checkout'){
 if(i.gateway!==c.gateway||i.reference||i.gateway==='simulation')return fail('Test checkout unavailable.')
 Object.assign(i,await testGateway(env,i,url.origin+'/'+(org?'?org='+org:''),false))
 }else if(b.action==='settle'){
 if(i.gateway!=='simulation'&&(!i.reference||!await testGateway(env,i,url.origin,true)))return fail('Test payment not confirmed.')
 i.state='Test paid';i.paid=now;l.revenue+=i.amount-i.discount
 if(i.plan==='Credits')l.credits+=i.amount
 else{
 const existing=l.subscription
 const start=existing?.plan===i.plan&&!existing.trial&&existing.until>now?existing.until:now
 l.subscription={plan:i.plan,period:i.period,net:i.amount-i.discount,until:endOfTerm(start,i.period)}
 }
 }else return fail('Unknown action.')
 }
 return await writeMeter(db,path,l,etag)?json({ok:true}):conflict()
 }catch{return fail('Could not confirm test billing status. Refresh and check the provider before retrying.',503)}
}
