import {mkdtempSync,rmSync,writeFileSync,renameSync} from 'node:fs'
import {availableParallelism,tmpdir} from 'node:os'
import {join} from 'node:path'
import {storage} from './store.mjs'
import {fixture} from './fixture.mjs'
import {observe,percentile} from './metrics.mjs'

const report={release:'1.9.1',started:new Date().toISOString(),cpuThreads:availableParallelism(),node:process.version,
 workload:'In-process signed sessions, 4 KiB notes, 80% reads and 20% writes. Excludes network, external providers and production data.',
 targets:{p95ms:250,maxErrors:0},rows:[]}
for(const users of [1,10,25,50]){
 const dir=mkdtempSync(join(tmpdir(),'argov-load-'))
 const db=storage(join(dir,'scratch.sqlite'))
 try{
  const metrics=observe(db)
  const {token,request}=fixture(db)
  const sessions=Array.from({length:users},(_,i)=>token('sample'+i))
  const latencies=[]
  let errors=0
  const cpu=process.cpuUsage(),start=performance.now()
  await Promise.all(sessions.map(async(t,i)=>{
   let version=''
   for(let n=0;n<100;n++){
    const begin=performance.now()
    try{
     const write=n%5===0
     const response=await request('/api/workspace',t,write?{version,data:{agents:[{nameInput:String(i),notes:'x'.repeat(4096)}]}}:undefined)
     const body=await response.json()
     if(!response.ok||!body.version||(!write&&(body.version!==version||body.data.agents[0].nameInput!==String(i))))errors++
     else version=body.version
    }catch{errors++}
    latencies.push(performance.now()-begin)
   }
  }))
  const elapsed=performance.now()-start,used=process.cpuUsage(cpu)
  const p95=percentile(latencies,.95)
  report.rows.push({users,requests:latencies.length,errors,elapsedMs:Math.round(elapsed),rps:Math.round(latencies.length*1000/elapsed),
   p50:percentile(latencies,.5),p95,p99:percentile(latencies,.99),db:metrics(),
   cpuPercentOfCore:Math.round((used.user+used.system)/(elapsed*10)),peakMiB:Math.ceil(process.resourceUsage().maxRSS/1024),
   pass:p95<=report.targets.p95ms&&errors<=report.targets.maxErrors})
 }finally{db.close();rmSync(dir,{recursive:true,force:true})}
}
const json=JSON.stringify(report)
if(process.argv[2]==='--record'){
 const file='/data/capacity-1.9.1.json'
 const stage=file+'.'+crypto.randomUUID()
 writeFileSync(stage,json,{flag:'wx',mode:0o600})
 renameSync(stage,file)
}
console.log(json)
if(report.rows.some(row=>!row.pass))process.exitCode=2
