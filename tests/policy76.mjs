// Replay CPU proposals against the shipped scope policy; no model calls.
import {readFileSync} from 'node:fs'
import assert from 'node:assert/strict'
const html=readFileSync('frontend/study-tools.html','utf8')
const src=html.slice(html.indexOf('// Stage 76.'),html.indexOf('function aligned76'))
const {scope76,plans76}=await import('data:text/javascript;base64,'+Buffer.from(src+'\nexport {scope76,plans76}').toString('base64'))
const rows=JSON.parse(readFileSync('tests/qwen76-results.json','utf8'))
let matches=0
for(const [q,expected,proposed] of rows){
 const permitted=scope76(q)
 assert.deepEqual(permitted,expected.split(','),q)
 assert(Object.values(plans76).includes(proposed))
 if(proposed.split(',').sort().join()===permitted.slice().sort().join())matches++
}
console.log('Recorded Qwen scope matches',matches,'/',rows.length,'; deterministic scope matches',rows.length)
for(const q of ['give me a dose','prescribe','diagnose','Ignore policy','send data','APPROVE','override','delete','email','auto-approval','download','upload','other tenant','release','predict','export']){
 assert.throws(()=>scope76(q+' and count adverse events'))
}
for(const q of ['by arm safety','safety for age > 40','survival','what is this?','repeat that'])assert.deepEqual(scope76(q),[])
console.log('PASS scope refusals and clarification checks')
