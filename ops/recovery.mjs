import {storage,verifyFile} from './store.mjs'
import {existsSync,renameSync,copyFileSync,chmodSync,mkdtempSync,rmSync} from 'node:fs'
import {join} from 'node:path'
import {opsDefaults} from './settings.mjs'

// Only call with Studio stopped. Stage and validate before changing the live file.
export async function restoreDatabase(source,data){
 verifyFile(source)
 const stage=mkdtempSync(join(data,'restore-'))
 const candidate=join(stage,'candidate.sqlite'),target=join(data,'argov.sqlite')
 const previous=target+'.previous-'+Date.now()
 try{
  copyFileSync(source,candidate)
  chmodSync(candidate,0o600)
  const db=storage(candidate)
  try{
   const reset=async(key,edit)=>{
    const old=await db.get(key)
    const value=edit(old?await old.json():{})
    await db.put(key,JSON.stringify(value))
   }
   await reset('platform/commercial-v1',s=>({mode:'paused',emails:[],events:[
    {time:Date.now(),actor:'Server restore',mode:'paused',release:'1.9.1',count:0},...(s.events||[])].slice(0,100)}))
   await reset('platform/operations-v1',s=>({...opsDefaults,...s,maintenance:true,email:false,webhook:false}))
   const support=await db.get('platform/support-v1')
   if(support)await reset('platform/support-v1',s=>({...s,email:false,agents:[]}))
   const website=await db.get('platform/website-v1')
   if(website)await reset('platform/website-v1',s=>({...s,approval:null}))
   for(const key of (await db.list({prefix:'platform/deployment/'})).objects.map(x=>x.key)){
    await reset(key,s=>({...s,checks:[],approved:null}))
   }
  }finally{db.close()}
  verifyFile(candidate)
  if(existsSync(target)){
   verifyAndCheckpoint(target)
   copyFileSync(target,previous)
   chmodSync(previous,0o600)
  }
  for(const suffix of ['-wal','-shm','-journal'])if(existsSync(target+suffix))throw Error('Stop all writers before recovery.')
  for(const name of ['monitor.json','capacity-1.9.1.json']){
   const path=join(data,name)
   if(existsSync(path))renameSync(path,previous+'.'+name)
  }
  renameSync(candidate,target)
  return previous
 }finally{rmSync(stage,{recursive:true,force:true})}
}
import {DatabaseSync} from 'node:sqlite'
function verifyAndCheckpoint(path){
 const db=new DatabaseSync(path)
 try{
  if(db.prepare('PRAGMA wal_checkpoint(TRUNCATE)').get().busy)throw Error('Database is busy. Stop Studio first.')
 }finally{db.close()}
}
