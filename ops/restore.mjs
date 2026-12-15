import {restoreDatabase} from './recovery.mjs'
import {basename} from 'node:path'
process.umask(0o077)
const file=process.argv[2]
if(!file||basename(file)!==file||!file.endsWith('.sqlite')||process.env.RESTORE_CONFIRM!=='RESTORE')throw Error('Stop Studio and follow START-HERE.md.')
const previous=await restoreDatabase('/backups/'+file,'/data')
console.log('Restored in maintenance mode. Previous database, if present, saved under '+previous)
