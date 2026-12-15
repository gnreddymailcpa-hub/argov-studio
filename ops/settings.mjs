export const opsKey='platform/operations-v1'
export const opsDefaults={hours:24,minDisk:2,maxMemory:768,maxLatency:250,email:false,webhook:false,maintenance:false,incidents:[],events:[]}
export function opsEvent(state,event){
 state.events=[{event,time:Date.now()},...state.events].slice(0,40)
}
export function opsOpen(state,title,automatic=false){
 const item={title,automatic,id:crypto.randomUUID(),opened:Date.now(),status:'Open'}
 state.incidents=[item,...state.incidents.filter(i=>i.status!=='Resolved'),...state.incidents.filter(i=>i.status==='Resolved').slice(0,29)]
 opsEvent(state,'Opened · '+title)
 return item
}
