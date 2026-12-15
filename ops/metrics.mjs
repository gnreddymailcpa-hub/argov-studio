export function percentile(values,q){
 if(!values.length)return null
 return +values.slice().sort((a,b)=>a-b)[Math.ceil(values.length*q)-1].toFixed(3)
}
export function observe(db){
 const groups={get:[],put:[]}
 for(const [name,samples] of Object.entries(groups)){
  const original=db[name].bind(db)
  db[name]=(...args)=>{
   const start=performance.now()
   try{return original(...args)}
   finally{
    if(samples.length>=1000)samples.shift()
    samples.push(performance.now()-start)
   }
  }
 }
 return ()=>Object.fromEntries(Object.entries(groups).map(([key,samples])=>[key,{count:samples.length,p95:percentile(samples,.95)}]))
}
