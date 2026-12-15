import {DatabaseSync,backup} from 'node:sqlite'
import {randomUUID} from 'node:crypto'
import {mkdirSync,renameSync,readdirSync,unlinkSync,chmodSync} from 'node:fs'
import {join} from 'node:path'

export function storage(path){
 const db=new DatabaseSync(path)
 db.exec('PRAGMA journal_mode=WAL; PRAGMA synchronous=FULL; PRAGMA busy_timeout=5000; CREATE TABLE IF NOT EXISTS objects (key TEXT PRIMARY KEY, value TEXT NOT NULL, etag TEXT NOT NULL, metadata TEXT NOT NULL)')
 const read=db.prepare('SELECT value,etag FROM objects WHERE key=?')
 const create=db.prepare('INSERT INTO objects VALUES (?,?,?,?) ON CONFLICT(key) DO NOTHING')
 const change=db.prepare('UPDATE objects SET value=?,etag=?,metadata=? WHERE key=? AND etag=?')
 const replace=db.prepare('INSERT OR REPLACE INTO objects VALUES (?,?,?,?)')
 const remove=db.prepare('DELETE FROM objects WHERE key=?')
 const page=db.prepare('SELECT key,metadata FROM objects WHERE key>=? AND key<? AND key>? ORDER BY key LIMIT ?')
 const health=db.prepare('SELECT 1 AS ready')
 let copying=false
 return {
  ready:()=>health.get().ready===1,
  close:()=>db.close(),
  async get(key){
   const row=read.get(key)
   return row?{etag:row.etag,json:async()=>JSON.parse(row.value)}:null
  },
  async put(key,value,{onlyIf,customMetadata={}}={}){
   const etag=randomUUID(),meta=JSON.stringify(customMetadata)
   let result
   if(!onlyIf)result=replace.run(key,value,etag,meta)
   else if(onlyIf.etagDoesNotMatch==='*')result=create.run(key,value,etag,meta)
   else if(onlyIf.etagMatches)result=change.run(value,etag,meta,key,onlyIf.etagMatches)
   else throw Error('Unsupported write condition')
   return result.changes===1?{etag}:null
  },
  async delete(key){remove.run(key)},
  async list({prefix='',limit=1000,cursor=''}={}){
   const rows=page.all(prefix,prefix+'\u{10ffff}',cursor,limit+1)
   const objects=rows.slice(0,limit).map(r=>({key:r.key,customMetadata:JSON.parse(r.metadata)}))
   return {objects,truncated:rows.length>limit,cursor:rows.length>limit?objects.at(-1).key:undefined}
  },
  async snapshot(dir){
   if(copying)throw Error('Backup in progress')
   copying=true
   try{
    mkdirSync(dir,{recursive:true,mode:0o700})
    const stamp=new Date().toISOString().replaceAll(':','-')
    const dest=join(dir,'argov-'+stamp+'.sqlite')
    await backup(db,dest+'.partial')
    chmodSync(dest+'.partial',0o600)
    const snapshot=new DatabaseSync(dest+'.partial')
    try{snapshot.exec('PRAGMA journal_mode=DELETE')}finally{snapshot.close()}
    verifyFile(dest+'.partial')
    renameSync(dest+'.partial',dest)
    return dest
   }finally{copying=false}
  }
 }
}
export function verifyFile(path){
 const db=new DatabaseSync(path,{readOnly:true})
 try{
 if(db.prepare('PRAGMA integrity_check').get().integrity_check!=='ok')throw Error('SQLite validation failed')
 db.prepare('SELECT key,etag,value,metadata FROM objects LIMIT 1').get()
 }finally{db.close()}
}
export function prune(dir){
 const files=readdirSync(dir).filter(s=>/^argov-\d{4}-\d\d-\d\dT[0-9.-]+Z\.sqlite$/.test(s)).sort()
 for(const f of files.slice(0,-14))unlinkSync(join(dir,f))
}
