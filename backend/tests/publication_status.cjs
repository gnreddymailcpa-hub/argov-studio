const assert = require('node:assert/strict')
const fs = require('node:fs')
const vm = require('node:vm')
const src = fs.readFileSync(__dirname+'/../studio_ui/studio.js','utf8')
const card = src.slice(src.indexOf('function publicationLabel('),src.indexOf("if(!agents.length)action"))+'}'
const labels=[]
const agent={agentId:'a',published:{},goal:'test'}
const ctx={ownerPublicationOnly:()=>false,agents:[agent],cloud:{publishStatus:{a:'pending'}},page:{},el:(_,tag,value)=>{if(tag==='span')labels.push(value);return {}},action:()=>({})}
const run=()=>{vm.runInNewContext(card+';library(false)',ctx);return labels.pop()}
assert.equal(run(),'Published · new version awaiting approval')
ctx.cloud.publishStatus.a='rejected'
assert.equal(run(),'Published · new version rejected')
delete agent.published
assert.equal(run(),'Draft · publish request rejected')
ctx.cloud.publishStatus={}
assert.equal(run(),'Draft')
console.log('4 card checks passed')
