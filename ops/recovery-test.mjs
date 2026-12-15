import assert from 'node:assert/strict'
import {mkdtempSync,rmSync,readFileSync,writeFileSync,existsSync} from 'node:fs'
import {tmpdir} from 'node:os'
import {join} from 'node:path'
import {archive} from './archive.mjs'
import {randomUUID} from 'node:crypto'
import {storage} from './store.mjs'
import {restoreDatabase} from './recovery.mjs'
import {opsKey} from './settings.mjs'
const dir=mkdtempSync(join(tmpdir(),'argov-restore-')),file=join(dir,'argov.sqlite')
const pass=randomUUID()
try{
 const db=storage(file)
 const commercial='platform/commercial-v1',deployment='platform/deployment/1.9.1'
 const write=(key,obj)=>db.put(key,JSON.stringify(obj))
 await write(commercial,{mode:'paid',emails:['demo@example.com'],lastPilot:{},signoff:{time:1}})
 await write(deployment,{approved:1,checks:[1]})
 await write(opsKey,{maintenance:false,email:true,webhook:true})
 await write('platform/support-v1',{agents:['demo@example.com'],email:true})
 await write('demo',{value:1,payload:'x'.repeat(2200000)})
 const src=await db.snapshot(join(dir,'backups'))
 await write('demo',{value:2})
 db.close()
 assert.equal(existsSync(src+'.partial-shm'),false)
 assert.equal(existsSync(src+'.partial-wal'),false)
 const enc=src+'.enc',copy=src+'.verified'
 archive('seal',src,enc,pass)
 assert.throws(()=>archive('open',enc,copy,randomUUID()))
 assert.equal(existsSync(copy),false)
 const broken=readFileSync(enc);broken[32]^=1;writeFileSync(enc+'.bad',broken)
 assert.throws(()=>archive('open',enc+'.bad',copy,pass))
 assert.equal(existsSync(copy),false)
 await assert.rejects(restoreDatabase(enc+'.bad',dir))
 archive('open',enc,copy,pass)
 const previous=await restoreDatabase(copy,dir)
 const live=storage(file),old=storage(previous)
 const value=async(k,d=live)=>await (await d.get(k)).json()
 assert.equal((await value('demo')).value,1)
 assert.equal((await value('demo',old)).value,2)
 const state=await value(commercial)
 assert.equal(state.mode,'paused')
 assert.equal(state.signoff,undefined)
 assert.equal(state.lastPilot,undefined)
 assert.equal((await value(deployment)).approved,null)
 assert.equal((await value(opsKey)).maintenance,true)
 assert.equal((await value(opsKey)).email,false)
 assert.deepEqual((await value('platform/support-v1')).agents,[])
 old.close();live.close()
 console.log('Passed encrypted restore, wrong password, altered archive, prior-data preservation and post-restore access hold.')
}finally{rmSync(dir,{recursive:true,force:true})}
