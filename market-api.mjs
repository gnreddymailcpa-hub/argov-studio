function initialMarket(){
 let items=[]
 function add(type,name,summary,payload,price=0){
 items.push({id:'argov-'+items.length,type,name,summary,payload,price,status:'Published',author:'',creator:{name:'Argov Technologies',bio:'Official starter collection for Argov Studio.'},reviews:[]})
 }
 add('Agent','Inbox triage','Sort requests by urgency and draft a response.',{goal:'Prioritize an incoming customer request and prepare a reply.',tone:'Warm and concise',steps:['Identify impact and urgency','List missing facts','Draft a reply and flag escalations']})
 add('Agent','Launch planner','Turn a product brief into a phased launch checklist.',{goal:'Create a launch plan from supplied facts.',tone:'Professional',steps:['Define audience and success measures','Sequence milestones and dependencies','Identify risks and owners']},1200)
 add('Agent','Interview coach','Practice an interview one question at a time.',{goal:'Run a practice interview for the requested role.',tone:'Warm and concise',steps:['Ask for role and level','Ask one relevant question','Give specific feedback before proceeding']})
 add('Skill','Decision memo','Compare alternatives using consistent criteria.',{body:'State the decision, constraints and options. Compare each on cost, risk and time. Recommend one and flag assumptions.'})
 add('Skill','Plain language editor','Rewrite technical material for a general audience.',{body:'Preserve figures, qualifications and intent. Replace jargon with everyday language and keep sentences short.'})
 add('Skill','Project retrospective','Extract lessons and practical follow-up tasks.',{body:'Separate expectations from observed outcomes. Identify evidence for each gap. Propose one measurable change per issue.'},500)
 add('Workflow','Priority routing','Route urgent text without an AI key.',{nodes:[{type:'branch',value:'urgent',yes:[{type:'text',value:'Priority · {{value}}'}],no:[{type:'text',value:'Standard · {{value}}'}]}]})
 add('Workflow','Brief to proposal','Draft a proposal, pause for approval and refine the result.',{nodes:[{type:'ai',value:'Create a short proposal with scope and assumptions.'},{type:'approval',value:'Continue to final editing?'},{type:'ai',value:'Improve clarity and include the next decision.'}]},900)
 for(const [tool,title,summary] of [['calculate','Calculator','Evaluate an arithmetic expression.'],['statistics','Number summary','Find the total, average and range.'],['count_words','Text counter','Count words, characters and lines.'],['format_json','JSON formatter','Validate and indent JSON.'],['search_notes','Knowledge search','Search an agent’s attached notes.']])add('Tool',title,summary,{tool})
 return {items,profiles:[],installs:[],settings:{commission:15,submissions:true,premium:true,reviews:true}}
}
const marketPath='platform/market-v1'
async function marketAPI(req,env,json,identity,origin,isJSON){
 const db=env.BUCKET,org=new URL(req.url).searchParams.get('org')
 const error=(msg,status=400)=>json({error:msg},status),deny=()=>error('Marketplace action unavailable.',403)
 if(!identity)return deny()
 if(!db)return error('Storage unavailable.',503)
 try{
 let admin=isPlatformOwner(req,env)&&org===null,scope='person-'+encodeURIComponent(identity),canBuy=true
 if(org!==null){
 if(!uuidPattern.test(org))return deny()
 let tenant=await (await db.get('organizations/'+org))?.json()
 const member=tenant?.members.find(m=>m.uid===identity)
 if(!member||member.suspended||tenant.suspended||member.role==='Viewer')return deny()
 scope='org-'+org;canBuy=member.role==='Owner'
 }
 const {value:m,etag}=await readMeter(db,marketPath,initialMarket())
 const profile=m.profiles.find(p=>p.uid===identity)
 const receipt=id=>m.installs.find(r=>r.scope===scope&&r.item===id)
 const view=i=>{
 const own=i.author===identity,installed=!!receipt(i.id)
 return {id:i.id,type:i.type,name:i.name,summary:i.summary,price:i.price,creator:i.creator,official:!i.author,status:i.status,own,installed,
 reason:admin||own?i.reason:undefined,payload:admin||own||installed||!i.price?i.payload:undefined,
 count:m.installs.filter(r=>r.item===i.id).length,
 reviews:i.reviews.map(r=>({id:r.id,stars:r.stars,text:r.text,mine:r.uid===identity}))}
 }
 if(req.method==='GET'){
 let transactions=m.installs.filter(r=>r.price&&(admin||org===null&&r.author===identity||r.scope===scope)).map(r=>({name:r.name,id:r.id,time:r.time,price:r.price,fee:r.fee,creator:r.author===identity,buyer:r.scope===scope}))
 return json({admin,canBuy,settings:m.settings,version:etag,profile:profile&&{name:profile.name,bio:profile.bio},transactions,
 items:m.items.filter(i=>admin||i.status==='Published'||org===null&&i.author===identity).map(view)})
 }
 if(!origin||!isJSON||req.method!=='POST')return deny()
 let raw=await req.text()
 if(raw.length>60000)return error('Package too large.',413)
 let b
 try{b=JSON.parse(raw)}catch{return error('Invalid request.')}
 const conflict=()=>error('Catalog changed. Refresh before trying again.',409)
 if(b?.version!==etag)return conflict()
 let i=m.items.find(item=>item.id===b.id),result={ok:true}
 const s=m.settings
 try{
 switch(b.action){
 case 'settings':
 if(!admin)return deny()
 if(!Number.isInteger(b.commission)||b.commission<0||b.commission>100||![b.submissions,b.premium,b.reviews].every(v=>typeof v==='boolean'))return error('Check marketplace settings.')
 m.settings={commission:b.commission,submissions:b.submissions,premium:b.premium,reviews:b.reviews};break
 case 'profile':{
 if(org!==null)return deny()
 const p={uid:identity,name:marketText(b.name,60),bio:marketText(b.bio,300)}
 if(profile)Object.assign(profile,p);else m.profiles.push(p)
 break}
 case 'submit':
 if(!profile||org!==null||!s.submissions)return deny()
 if(!Number.isInteger(b.price)||b.price<0||b.price>1000000||b.price&&!s.premium)return error('Invalid listing price.')
 if(m.items.filter(y=>y.author===identity&&y.status==='Pending').length>=20)return error('Wait for pending submissions to be reviewed.')
 m.items.push({id:crypto.randomUUID(),name:marketText(b.name,80),summary:marketText(b.summary,300),type:b.type,price:b.price,payload:marketPackage(b.type,b.payload),author:identity,creator:{name:profile.name,bio:profile.bio},status:'Pending',reviews:[]});break
 case 'moderate':
 if(!admin||!i||!['Published','Rejected','Hidden'].includes(b.status))return deny()
 i.status=b.status;i.reason=b.status==='Published'?'':marketText(b.reason,240);break
 case 'withdraw':
 if(!i||i.author!==identity||org!==null)return deny()
 i.status='Withdrawn';break
 case 'install':{
 if(!i||i.status!=='Published')return deny()
 const existing=receipt(i.id)
 if(i.price&&!existing&&(!canBuy||!s.premium||!b.simulate||b.price!==i.price||i.author===identity))return deny()
 if(existing)return json({item:view(i)})
 m.installs.push({id:crypto.randomUUID(),item:i.id,scope,author:i.author,time:Date.now(),name:i.name,price:i.price,fee:Math.round(i.price*s.commission/100)})
 result={item:view(i)};break}
 case 'review':
 if(!s.reviews||!i||i.status!=='Published'||i.author===identity||!receipt(i.id))return deny()
 if(!Number.isInteger(b.stars)||b.stars<1||b.stars>5)return error('Choose 1–5 stars.')
 i.reviews=i.reviews.filter(r=>r.uid!==identity)
 i.reviews.push({id:crypto.randomUUID(),uid:identity,stars:b.stars,text:marketText(b.text,500)});break
 case 'deleteReview':
 if(!i||!i.reviews.some(r=>r.id===b.review&&(admin||r.uid===identity)))return deny()
 i.reviews=i.reviews.filter(r=>r.id!==b.review);break
 default:return error('Unknown marketplace action.')
 }
 }catch(e){return error(e.message)}
 if(JSON.stringify(m).length>5000000)return error('Pilot catalog capacity reached.',413)
 return await writeMeter(db,marketPath,m,etag)?json(result):conflict()
 }catch{return error('Marketplace unavailable. Refresh to check the latest state.',503)}
}
