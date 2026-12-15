import assert from 'node:assert/strict'
import {mkdtempSync,rmSync,copyFileSync} from 'node:fs'
import {tmpdir} from 'node:os'
import {join} from 'node:path'
import {generateKeyPairSync,sign} from 'node:crypto'
import {storage,verifyFile} from './store.mjs'
import {runtime} from './runtime.mjs'
import {config,accessVerifier} from './access.mjs'
import {fixture} from './fixture.mjs'
const temp=mkdtempSync(join(tmpdir(),'argov-check-'))
const db=storage(join(temp,'test.sqlite'))
const {token,request,cfg,verifier}=fixture(db)
try{
 const user=token('owner')
 assert.equal((await request('/', '')).status,401)
 assert.equal((await request('/',token('owner',{exp:1}))).status,401)
 assert.equal((await request('/',token('owner',{aud:['other']}))).status,401)
 assert.equal((await request('/',user)).status,200)
 assert.equal((await request('/api/admin',user)).status,200)
 assert.equal((await request('/api/admin',token('other'))).status,403)
 const path='/api/workspace'
 let save=await request(path,user,{version:'',data:{agents:[{nameInput:'Demo'}]}})
 assert.equal(save.status,200)
 const saved=await save.json()
 assert.equal((await request(path,user,{version:'',data:{agents:[]}})).status,409)
 assert.equal((await (await request(path,token('other'))).json()).data,null)
 const users=Array.from({length:20},(_,i)=>token('user'+i))
 const samples=[]
 const start=performance.now()
 await Promise.all(users.map(async(t,i)=>{
 let version=''
 for(let n=0;n<25;n++){
 const begin=performance.now()
 if(n%5===0){
 let r=await request(path,t,{version,data:{agents:[{nameInput:String(i),notes:'x'.repeat(4096)}]}})
 assert.equal(r.status,200);version=(await r.json()).version
 }else{
 const r=await request(path,t)
 assert.equal(r.status,200);assert.equal((await r.json()).data.agents[0].nameInput,String(i))
 }
 samples.push(performance.now()-begin)
 }
 }))
 samples.sort((a,b)=>a-b)
 console.log('SQLite + signed identity + Worker, in process: 20 users, 400 reads, 100 writes, '+Math.round(performance.now()-start)+' ms total, p95 '+samples[474].toFixed(1)+' ms')
 const file=await db.snapshot(join(temp,'backup'))
 verifyFile(file)
 assert.equal((await request(path,user,{version:saved.version,data:{agents:[]}})).status,200)
 const copy=join(temp,'restored.sqlite')
 copyFileSync(file,copy)
 const restored=storage(copy)
 const read=runtime(cfg,{BUCKET:restored,ARGOV_ADMIN_EMAIL:cfg.owner},verifier)
 assert.equal((await (await read(new Request(cfg.origin+path,{headers:{'cf-access-jwt-assertion':user}}))).json()).data.agents[0].nameInput,'Demo')
 restored.close()
 console.log('Verified backup and recovery of a previous workspace into a separate database.')
}finally{db.close();rmSync(temp,{recursive:true,force:true})}
