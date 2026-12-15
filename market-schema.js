function marketText(s,max=250){
 if(typeof s!=='string'||!s.trim()||s.length>max)throw Error('Use nonempty text up to '+max+' characters.')
 return s.trim()
}
function marketPackage(type,source){
 if(type==='Agent'){
 if(!Array.isArray(source.steps)||!source.steps.length||source.steps.length>30)throw Error('Use 1–30 agent steps.')
 return {goal:marketText(source.goal,4000),steps:source.steps.map(s=>marketText(s,1000)),tone:marketText(source.tone,80)}
 }
 if(type==='Skill')return {body:marketText(source.body,8000)}
 if(type==='Workflow'){
 let count=0
 function lane(nodes,depth){
 if(!Array.isArray(nodes)||depth>3)throw Error('Check branch depth.')
 return nodes.map(n=>{
 if(++count>40||!['ai','text','branch','approval'].includes(n.type))throw Error('Share up to 40 text, AI, approval or condition steps. Remove tools and teams first.')
 const clean={type:n.type,value:n.value===''&&n.type!=='branch'?'':marketText(n.value,2500)}
 if(n.type==='branch'){clean.yes=lane(n.yes,depth+1);clean.no=lane(n.no,depth+1)}
 return clean
 })
 }
 let nodes=lane(source.nodes,0)
 if(!nodes.length)throw Error('Add a workflow step.')
 return {nodes}
 }
 throw Error('Select an agent, skill or workflow.')
}
