import assert from 'node:assert/strict'
import {mkdtempSync,readdirSync,rmSync,writeFileSync,utimesSync} from 'node:fs'
import {tmpdir} from 'node:os'
import {join} from 'node:path'
import {storage} from './store.mjs'
import {monitor} from './monitor.mjs'
import {opsKey,opsDefaults} from './settings.mjs'
const dir=mkdtempSync(join(tmpdir(),'argov-ops-'))
const db=storage(join(dir,'test.sqlite'))
let latest=null,healthy=true,notices=0
const local={async snapshot(){latest=(await db.snapshot(dir)).split('/').at(-1)},status:()=>({latest,freeGiB:10,rss:100})}
const fake=async(url,opts)=>{
 if(url.startsWith('http://127.'))return new Response(healthy?'ready':'unavailable')
 assert.ok(['https://api.resend.com/emails','https://alerts.example.com'].includes(url))
 assert.equal(opts.redirect,'error')
 assert.ok(!opts.body.includes('dummy-secret'))
 notices++
 return new Response('',{status:url.includes('resend')?202:503})
}
const setup=()=>monitor(db,local,{ALERT_WEBHOOK:'https://alerts.example.com',RESEND_API_KEY:'dummy-secret',ALERT_FROM:'a@example.com',ALERT_TO:'b@example.com'},fake,dir,dir)
try{
 const m=setup()
 await m.tick()
 assert.ok(latest)
 await m.drill()
 assert.equal(m.status().recovery.ok,true)
 assert.equal(readdirSync(dir).some(n=>n.startsWith('drill-')),false)
 const first=latest
 await setup().tick()
 assert.equal(latest,first)
 await db.put(opsKey,JSON.stringify({...opsDefaults,email:true,webhook:true,hours:1}))
 utimesSync(join(dir,first),new Date(0),new Date(0))
 healthy=false
 await m.tick()
 assert.notEqual(latest,first)
 await m.tick()
 assert.equal(notices,2)
 assert.equal(m.status().delivery.webhook.ok,false)
 assert.equal(m.status().delivery.email.ok,true)
 assert.equal((await (await db.get(opsKey)).json()).incidents[0].status,'Open')
 healthy=true
 await m.tick()
 assert.equal(notices,4)
 assert.equal((await (await db.get(opsKey)).json()).incidents[0].status,'Resolved')
 writeFileSync(join(dir,latest),'invalid database')
 await assert.rejects(m.drill())
 assert.equal(setup().status().recovery.ok,false)
 assert.ok(db.ready())
 console.log('Passed restart-safe scheduling, incident transitions, mock delivery, copy recovery and corrupt backup checks.')
}finally{db.close();rmSync(dir,{recursive:true,force:true})}
