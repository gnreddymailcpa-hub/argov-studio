// Serves the ORIGINAL Node 1.9.1 build with a synthetic identity, for baseline screenshots and contract tests only.
import {createServer} from 'node:http'
import {storage} from '/app/argov-studio/ops/store.mjs'
const app=(await import('/app/argov-studio/dist/server/index.js')).default
const db=storage(process.env.HARNESS_DB||'/tmp/baseline.sqlite')
const owner=process.env.HARNESS_OWNER||'owner@staging.argov.test'
const env={BUCKET:db,ARGOV_ADMIN_EMAIL:owner}
createServer(async(req,res)=>{
 const host=req.headers['x-forwarded-host']||req.headers.host
 const proto=req.headers['x-forwarded-proto']?.split(',')[0]||'http'
 const chunks=[];for await(const c of req)chunks.push(c)
 const h=new Headers()
 for(const n of ['origin','content-type'])if(req.headers[n])h.set(n,req.headers[n])
 h.set('oai-authenticated-user-id',req.headers['x-test-uid']||'uid-owner')
 h.set('oai-authenticated-user-email',req.headers['x-test-email']||owner)
 const r=await app.fetch(new Request(proto+'://'+host+req.url,{method:req.method,headers:h,body:chunks.length?Buffer.concat(chunks):undefined}),env)
 const headers=Object.fromEntries(r.headers);delete headers['content-security-policy']
 res.writeHead(r.status,headers);res.end(Buffer.from(await r.arrayBuffer()))
}).listen(Number(process.env.PORT||3000),'0.0.0.0')
