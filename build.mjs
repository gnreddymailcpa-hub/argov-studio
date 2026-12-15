fs.mkdirSync('dist/server',{recursive:true})
import fs from 'node:fs'
import {createHash} from 'node:crypto'
let html=fs.readFileSync('index.html','utf8').replace('/*brand*/',()=>fs.readFileSync('brand.css','utf8')).replace('<!--APP-->',()=>[ 'studio.js','extensions.js','tools.js','teams.js','cloud.js','external.js','flows.js','organizations.js','enterprise.js','admin.js','launch.js','activation.js','catalog.js','provider-ui.js','costs.js','billing.js','market-schema.js','marketplace.js','privacy.js','legal.js' ].map(f=>fs.readFileSync(f,'utf8')).join('\n')+';boot()')
new Function(html.split('<script>')[1].split('</script>')[0])
const hash=createHash('sha256').update(html.split('<script>')[1].split('</script>')[0]).digest('base64')
const zip='release/argov-studio.zip'
const data=fs.existsSync(zip)?fs.readFileSync(zip):null
const bundle=data?{baseline:JSON.parse(fs.readFileSync('ops/baseline.json','utf8')),base64:data.toString('base64'),digest:createHash('sha256').update(data).digest('hex'),guide:fs.readFileSync('START-HERE.md','utf8')}:null
const welcome=fs.readFileSync('welcome.html','utf8').replace('/*SUPPORT*/',()=>fs.readFileSync('support.js','utf8'))
const script=welcome.split('<script>')[1].split('</script>')[0]
new Function(script)
const welcomeHash=createHash('sha256').update(script).digest('base64')
fs.writeFileSync('dist/server/index.js','const manuals='+JSON.stringify({audit:fs.readFileSync('AUDIT.md','utf8'),admin:fs.readFileSync('ADMIN.md','utf8'),customer:fs.readFileSync('CUSTOMER.md','utf8')})+';const WELCOME='+JSON.stringify(welcome)+',WELCOME_HASH='+JSON.stringify(welcomeHash)+';const RELEASE='+JSON.stringify(bundle)+';const SCRIPT_HASH='+JSON.stringify(hash)+';const HTML='+JSON.stringify(html)+';\n'+fs.readFileSync('catalog.js','utf8')+'\n'+fs.readFileSync('provider-api.mjs','utf8')+'\n'+fs.readFileSync('launch.mjs','utf8')+'\n'+fs.readFileSync('activation.mjs','utf8')+'\n'+fs.readFileSync('admin.mjs','utf8')+'\n'+fs.readFileSync('enterprise.mjs','utf8')+'\n'+fs.readFileSync('tenant.mjs','utf8')+'\n'+fs.readFileSync('meter.mjs','utf8')+'\n'+fs.readFileSync('billing.mjs','utf8')+'\n'+fs.readFileSync('market-schema.js','utf8')+'\n'+fs.readFileSync('market-api.mjs','utf8')+'\n'+fs.readFileSync('ops/settings.mjs','utf8').replaceAll('export ','')+'\n'+fs.readFileSync('support.mjs','utf8')+'\n'+fs.readFileSync('welcome.mjs','utf8')+'\n'+fs.readFileSync('legal.mjs','utf8')+'\n'+fs.readFileSync('security.mjs','utf8')+'\n'+fs.readFileSync('worker.mjs','utf8'))
