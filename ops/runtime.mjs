import {randomUUID} from 'node:crypto'
import app from '../dist/server/index.js'
export function runtime(cfg,env,check){
 const rates=new Map()
 return async function handle(req){
 const path=new URL(req.url).pathname
 const reply=(status,message)=>new Response(JSON.stringify({error:message}),{status,headers:{'Content-Type':'application/json','Cache-Control':'no-store'}})
 if(path==='/healthz')return new Response('ok')
 if(path==='/readyz')return new Response(env.BUCKET.ready()?'ready':'unavailable',{status:env.BUCKET.ready()?200:503})
 const identity=await check(req.headers.get('cf-access-jwt-assertion'))
 if(!identity)return reply(401,'Sign in through Cloudflare Access.')
 if(path==='/signout-with-chatgpt')return Response.redirect(cfg.origin+'/cdn-cgi/access/logout',302)
 const now=Date.now(),mutating=req.method!=='GET'
 if(mutating&&req.headers.get('origin')!==cfg.origin)return reply(403,'Invalid origin')
 const k=identity.id+'-'+mutating
 let rate=rates.get(k)
 if(!rate||rate.until<=now){
 for(let [name,v] of rates)if(v.until<=now)rates.delete(name)
 rate={used:0,until:now+60000};rates.set(k,rate)
 }
 if(++rate.used>(mutating?180:480))return reply(429,'Request limit reached. Retry in one minute.')
 const headers=new Headers({'oai-authenticated-user-id':identity.id,'oai-authenticated-user-email':identity.email})
 for(const name of ['origin','content-type','content-length'])if(req.headers.has(name))headers.set(name,req.headers.get(name))
 const target=new URL(cfg.origin);target.pathname=path;target.search=new URL(req.url).search
 const response=await app.fetch(new Request(target,{method:req.method,headers,body:req.body,duplex:'half'}),env)
 response.headers.set('Strict-Transport-Security','max-age=31536000')
 response.headers.set('X-Request-ID',randomUUID())
 response.headers.set('X-Content-Type-Options','nosniff')
 return response
 }
}
