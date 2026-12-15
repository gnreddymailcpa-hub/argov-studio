import {createServer} from 'node:http'
import {storage,prune} from './store.mjs'
import {config,accessVerifier} from './access.mjs'
import {runtime} from './runtime.mjs'
process.umask(0o077)
const cfg=config(process.env)
const db=storage('/data/argov.sqlite')
const env={BUCKET:db,RESEND_API_KEY:process.env.RESEND_API_KEY,ALERT_FROM:process.env.ALERT_FROM,SUPPORT_EMAIL:process.env.SUPPORT_EMAIL,STRIPE_TEST_SECRET:process.env.STRIPE_TEST_SECRET,RAZORPAY_TEST_ID:process.env.RAZORPAY_TEST_ID,RAZORPAY_TEST_SECRET:process.env.RAZORPAY_TEST_SECRET,STRIPE_LIVE_SECRET:process.env.STRIPE_LIVE_SECRET,ARGOV_LIVE_APPROVAL:process.env.ARGOV_LIVE_APPROVAL,ARGOV_ADMIN_EMAIL:cfg.owner,OPENAI_API_KEY:process.env.OPENAI_API_KEY}
import {observe} from './metrics.mjs'
const metrics=observe(db)
function benchmark(){
 try{return JSON.parse(readFileSync('/data/capacity-1.9.1.json','utf8'))}
 catch(e){return e.code==='ENOENT'?null:{invalid:true}}
}
import {readdirSync,readFileSync,statfsSync} from "node:fs"
env.deployment={host:new URL(cfg.origin).hostname,team:process.env.ACCESS_TEAM.toLowerCase(),
 status(){
 const disk=statfsSync('/data')
 const cpu=process.cpuUsage()
 return {db:metrics(),benchmark:benchmark(),rss:Math.round(process.memoryUsage().rss/1048576),
 freeGiB:+(disk.bavail*disk.bsize/1073741824).toFixed(2),
 cpuSeconds:Math.round((cpu.user+cpu.system)/1000000),host:this.host,team:this.team,ready:db.ready(),uptime:Math.floor(process.uptime()),latest:readdirSync("/backups").filter(f=>/^argov-[0-9T.Z-]+[.]sqlite$/.test(f)).sort().pop()||null}},
 async snapshot(){await db.snapshot("/backups");prune("/backups")}
}
import {monitor} from './monitor.mjs'
env.monitor=monitor(db,env.deployment,process.env)
const handle=runtime(cfg,env,accessVerifier(cfg))
let pending=0
const server=createServer({requestTimeout:65000,headersTimeout:15000,maxHeaderSize:32768},async(req,res)=>{
 if(pending>=100){res.writeHead(503);res.end();return}
 pending++
 const started=Date.now()
 try{
 if(!['GET','POST','PUT'].includes(req.method)){res.writeHead(405);res.end();return}
 const url=new URL(req.url,cfg.origin)
 if(url.origin!==cfg.origin){res.writeHead(400);res.end();return}
 const max=url.pathname==='/api/workspace'?32000000:500000
 const chunks=[];let size=0
 for await(const chunk of req){
 size+=chunk.length
 if(size>max){res.writeHead(413);res.end();return}
 chunks.push(chunk)
 }
 const request=new Request(url,{method:req.method,body:size?Buffer.concat(chunks):undefined,headers:req.headers})
 const result=await handle(request)
 res.writeHead(result.status,Object.fromEntries(result.headers))
 res.end(Buffer.from(await result.arrayBuffer()))
 if(!['/healthz','/readyz'].includes(url.pathname))console.log(JSON.stringify({time:new Date().toISOString(),status:result.status,ms:Date.now()-started,id:result.headers.get('x-request-id')}))
 }catch{if(!res.headersSent)res.writeHead(503);res.end('Service unavailable');console.error('Request failed')}
 finally{pending--}
})
async function snapshot(){
 try{await db.snapshot('/backups');prune('/backups');console.log('Local backup verified')}
 catch{console.error('ALERT: local backup failed')}
}
function probe(){env.monitor.tick().catch(()=>console.error('Monitor tick failed. Check disk and database.'))}
server.listen(8080,'0.0.0.0',()=>{console.log('Argov Studio listening on internal port 8080');probe()})
setInterval(probe,60000).unref()
process.on('SIGUSR2',snapshot)
for(const signal of ['SIGTERM','SIGINT'])process.once(signal,()=>server.close(()=>{db.close();process.exit(0)}))
