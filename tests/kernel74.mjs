// Extract the exact embedded policy runner for reuse without the clinical UI.
import {readFileSync,writeFileSync} from 'node:fs'
import assert from 'node:assert/strict'
const html=readFileSync(new URL('../frontend/study-tools.html',import.meta.url),'utf8')
const core=html.slice(html.indexOf('function argovKernel74('),html.indexOf('function reconcile74('))
assert.ok(core.startsWith('function argovKernel74('))
const source=core+'\nexport {argovKernel74,result74}\n'
const {argovKernel74,result74}=await import('data:text/javascript;base64,'+Buffer.from(source).toString('base64'))
// Independent nonclinical use case. A bid may be scored but never submitted.
let calls=0
const registry={score:{guard:x=>Number.isFinite(x)?null:'Input required',run:x=>{calls++;return result74(x,'Review pricing',x<0)}}}
const agent=argovKernel74(registry,4)
agent.call('score',4)
agent.call('score',-1)
assert.throws(()=>agent.call('submit'),/permissions/)
assert.throws(()=>agent.call('score',NaN),/Input required/)
assert.throws(()=>agent.call('score',1),/budget/)
assert.deepEqual(agent.trail.map(x=>x.decision),['ALLOW','HOLD','BLOCK','BLOCK','BLOCK'])
assert.equal(calls,2)
if(process.argv[2])writeFileSync(process.argv[2],source,{flag:'wx'})
console.log('PASS portable kernel, permissions, preconditions, step limit and independent bid example')
// Use the same source as the UI on unrelated synthetic schemas.
const engine=html.slice(html.indexOf('function argovKernel74('),html.indexOf('// END ARGOV74'))
const rules=html.slice(html.indexOf('function rule73('),html.indexOf('function parse73('))
const mod='const norm=x=>x.toLowerCase().replace(/[^a-z0-9]/g,"");'+rules+engine+'\nexport {studyAgent74}'
const {studyAgent74}=await import('data:text/javascript;base64,'+Buffer.from(mod).toString('base64'))
const sheet=(name,head,rows)=>({name,head,rows:rows.map((v,i)=>({v,n:i+2}))})
const cases=[
 [sheet('Labs',['AVAL','Unit'],[['4','mg'],['?','mg'],['','mg']])],
 [sheet('Vital signs',['Reading'],[['-3.5'],['-1'],['0'],['3']])],
 [sheet('Schedule',['Visit date'],[['2026-01-01'],['2026-02-30']])],
 [sheet('Roster',['Subject ID','Site'],[['1','East'],['2','West']]),sheet('Exposure',['Subject ID','Drug'],[['1','A'],['1','A']])],
 [sheet('Observations',['Empty field','Cohort'],[['','A'],['','B']])]
].map(ts=>studyAgent74(ts))
assert.deepEqual(cases.map(v=>v.held),[true,false,false,true,true])
assert.equal(cases[0].facts[0].invalid,1)
assert.equal(cases[0].facts[0].missing,1)
assert.match(cases[1].facts[0].summary,/Median -0.5/)
assert.equal(cases[2].facts[0].type,'Text')
assert.equal(cases[3].repeats.length,1)
assert.equal(cases[4].facts[0].missing,2)
console.log('PASS five independent schemas including multi-sheet and empty columns')
