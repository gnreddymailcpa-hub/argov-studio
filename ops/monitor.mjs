import {opsKey,opsDefaults,opsOpen,opsEvent} from './settings.mjs'
import {verifyFile} from './store.mjs'
import {copyFile,mkdtemp,rm} from 'node:fs/promises'
import {readFileSync,writeFileSync,renameSync,statSync} from 'node:fs'
import {join} from 'node:path'

export function monitor(db,local,config,send=fetch,data='/data',backups='/backups'){
 const file=join(data,'monitor.json')
 const channels={email:!!(config.RESEND_API_KEY&&config.ALERT_FROM&&config.ALERT_TO),webhook:false}
 try{const url=new URL(config.ALERT_WEBHOOK);channels.webhook=url.protocol==='https:'&&!url.username&&!url.password}catch{}
 let record={samples:[],delivery:{},recovery:null}
 try{record=JSON.parse(readFileSync(file,'utf8'))}catch(e){if(e.code!=='ENOENT')console.error('Monitor history unreadable')}
 let running=false,checking=false
 function persist(){
  try{
   writeFileSync(file+'.tmp',JSON.stringify(record),{mode:0o600})
   renameSync(file+'.tmp',file)
  }catch{console.error('Cannot persist monitor history. Check data volume.') }
 }
 function status(){
  const samples=record.samples.filter(x=>x.time>Date.now()-86400000)
  const last=samples.at(-1)
  return {last,count:samples.length,failed:samples.filter(x=>!x.ok).length,
   gaps:samples.reduce((n,x,i)=>n+(i?Math.max(0,Math.round((x.time-samples[i-1].time)/60000)-1):0),0),
   stale:!last||Date.now()-last.time>150000,delivery:record.delivery,recovery:record.recovery,next:record.next}
 }
 async function drill(){
  if(checking)throw Error('Verification in progress')
  checking=true
  let dir
  try{
   const latest=local.status().latest
   if(!latest)throw Error('Create a snapshot first')
   dir=await mkdtemp(join(data,'drill-'))
   const target=join(dir,'restore.sqlite')
   await copyFile(join(backups,latest),target)
   verifyFile(target)
   record.recovery={time:Date.now(),ok:true,latest}
  }catch(e){record.recovery={time:Date.now(),ok:false};throw e}
  finally{
   checking=false
   if(dir)await rm(dir,{recursive:true,force:true})
   persist()
  }
 }
 async function notify(channel,message){
  const email=channel==='email'
  const headers={'content-type':'application/json'}
  if(email)headers.authorization='Bearer '+config.RESEND_API_KEY
  const payload=email?{from:config.ALERT_FROM,to:[config.ALERT_TO],subject:'Argov Studio operations',text:message}:{text:message}
  let ok=false
  try{
   const res=await send(email?'https://api.resend.com/emails':config.ALERT_WEBHOOK,{method:'POST',headers,body:JSON.stringify(payload),redirect:'error',signal:AbortSignal.timeout(5000)})
   ok=res.ok
   await res.body?.cancel()
  }catch{}
  record.delivery[channel]={ok,time:Date.now()}
  persist()
 }
 async function tick(){
  if(running)return
  running=true
  try{
   const start=Date.now()
   let ok=false
   try{
    const res=await send('http://127.0.0.1:8080/readyz',{signal:AbortSignal.timeout(5000),redirect:'error'})
    ok=res.ok&&await res.text()==='ready'
   }catch{}
   const ms=Date.now()-start
   record.samples=[...record.samples.filter(x=>x.time>start-86400000),{time:start,ok,ms}].slice(-1440)
   persist()
   const obj=await db.get(opsKey)
   const s=obj?await obj.json():{...opsDefaults}
   const alerts=[]
   if(!ok)alerts.push('Readiness failed')
   if(ms>s.maxLatency)alerts.push('Readiness probe slow')
   if(record.recovery&&!record.recovery.ok)alerts.push('Recovery verification failed')
   try{
    const live=local.status()
    if(live.freeGiB<s.minDisk)alerts.push('Low disk space')
    if(live.rss>s.maxMemory)alerts.push('Memory threshold exceeded')
    const latest=live.latest?statSync(join(backups,live.latest)).mtimeMs:0
    record.next=latest+s.hours*3600000
    if(record.next<=start){
     if(!record.retry||record.retry<=start){
      record.retry=start+900000
      await local.snapshot()
      record.retry=0
      record.next=Date.now()+s.hours*3600000
     }else alerts.push('Backup overdue')
    }
   }catch{alerts.push('Backup overdue')}
   persist()
   const changes=[]
   for(const i of s.incidents){
    if(i.automatic&&i.status!=='Resolved'&&!alerts.includes(i.title)){
     i.status='Resolved';i.updated=Date.now()
     changes.push('Resolved · '+i.title)
     opsEvent(s,changes.at(-1))
    }
   }
   for(const title of alerts){
    if(s.incidents.some(i=>i.automatic&&i.status!=='Resolved'&&i.title===title))continue
    opsOpen(s,title,true)
    changes.push('Alert · '+title)
   }
   if(!changes.length)return
   const saved=await db.put(opsKey,JSON.stringify(s),{onlyIf:obj?{etagMatches:obj.etag}:{etagDoesNotMatch:'*'}})
   if(!saved)return
   console.log(changes.join(', '))
   for(const channel of ['email','webhook'])if(channels[channel]&&s[channel])await notify(channel,changes.join('\n'))
  }finally{running=false}
 }
 return {tick,drill,channels,status}
}
