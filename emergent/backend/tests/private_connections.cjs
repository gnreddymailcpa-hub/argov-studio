// Exercise the connection cards without opening a browser or contacting a provider.
const fs=require('node:fs'),assert=require('node:assert/strict'),vm=require('node:vm')
const script=fs.readFileSync(__dirname+'/../studio_ui/external.js','utf8')
const library=script.slice(script.indexOf('async function connectionLibrary('))
async function render(data) {
 const labels=[],buttons=[]
 const ctx={page:{}, scopedPath:path=>path, fetch:async()=>({ok:true,json:async()=>data}),
  el:(_,tag,label)=>{if(label)labels.push(label);return {style:{}}},action:(_,label)=>buttons.push(label)}
 await vm.runInNewContext(library+';connectionLibrary({agentId:"a",nameInput:"Analyst"})',ctx)
 return {labels:labels.join(' '),buttons}
}
;(async()=>{
 const source={label:'Safety',provider:'postgres',url:'Read-only approved views',operation:'By arm',agents:[],connected:true,
  private:{region:'pilot-one',generation:7},version:1,cutoff:'synthetic'}
 const ok=await render({privateOnly:true,connections:[source]})
 assert.match(ok.labels,/Private connectors only/)
 assert.match(ok.labels,/Declared region · pilot-one.*Credential generation · 7/)
 assert(ok.buttons.includes('Grant access to Analyst'))
 const blocked=await render({privateOnly:true,connections:[{...source,private:{blocked:true}}]})
 assert.match(blocked.labels,/Access blocked/)
 assert.equal(blocked.buttons.length,0)
 assert.match((await render({privateOnly:true,connections:[]})).labels,/No private route is available/)
 assert.match((await render({connections:[]})).labels,/No providers configured/)
 console.log('Private, blocked, unavailable and standard connection cards PASS')
})().catch(error=>{console.error(error);process.exitCode=1})
