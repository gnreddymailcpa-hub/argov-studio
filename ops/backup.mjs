import {storage,prune} from './store.mjs'
process.umask(0o077)
const db=storage('/data/argov.sqlite')
try{console.log(await db.snapshot('/backups'));prune('/backups')}finally{db.close()}
