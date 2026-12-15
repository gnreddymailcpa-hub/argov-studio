import {config} from './access.mjs'
import {accessSync,constants,statfsSync,existsSync,statSync} from 'node:fs'
const cfg=config(process.env)
for(const dir of ['/data','/backups'])accessSync(dir,constants.W_OK)
const size=path=>existsSync(path)?statSync(path).size:0
const database=size('/data/argov.sqlite')+size('/data/argov.sqlite-wal')
for(const dir of ['/data','/backups']){
 const disk=statfsSync(dir)
 if(disk.bavail*disk.bsize<Math.max(128*1024*1024,3*database))throw Error('Insufficient working space on '+dir+' for backup and restore. Free disk space and retry.')
}
const response=await fetch(cfg.issuer+'/cdn-cgi/access/certs',{signal:AbortSignal.timeout(10000),redirect:'error'})
if(!response.ok||!(await response.json()).keys?.length)throw Error('Check Access team slug and network connectivity.')
console.log('Configuration, volume permissions and identity key service checked.')
