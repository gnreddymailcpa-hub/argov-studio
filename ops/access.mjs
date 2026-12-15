import {createPublicKey,verify} from 'node:crypto'
export function config(env){
 const host=env.ARGOV_HOST?.toLowerCase(),team=env.ACCESS_TEAM?.toLowerCase(),aud=env.ACCESS_AUD,owner=env.ARGOV_ADMIN_EMAIL?.toLowerCase()
 if(!/^[a-z0-9-]+(?:\.[a-z0-9-]+)+$/.test(host||'')||!team||!/^[a-z0-9-]{1,63}$/.test(team)||!/^[a-f0-9]{64}$/i.test(aud||'')||!/^[-a-z0-9+._]+@[-a-z0-9.]+\.[a-z]+$/.test(owner||''))throw Error('Invalid domain, Access team, audience or owner email. Check .env.')
 return {origin:'https://'+host,issuer:'https://'+team+'.cloudflareaccess.com',aud,owner}
}
export function accessVerifier(cfg,load=fetch){
 let keys=[],expires=0,pending
 async function refresh(){
 const r=await load(cfg.issuer+'/cdn-cgi/access/certs',{redirect:'error',signal:AbortSignal.timeout(5000)})
 if(!r.ok)throw Error('Identity service unavailable')
 const data=await r.json()
 keys=data.keys.filter(k=>k.kty==='RSA').map(k=>({kid:k.kid,key:createPublicKey({key:k,format:'jwk'})}))
 expires=Date.now()+300000
 }
 return async token=>{
 if(typeof token!=='string'||token.length>16000)return null
 const parts=token.split('.')
 if(parts.length!==3)return null
 const decode=s=>JSON.parse(Buffer.from(s,'base64url').toString())
 let h,c
 try{h=decode(parts[0]);c=decode(parts[1])}catch{return null}
 const now=Date.now()/1000
 if(h?.alg!=='RS256'||!h.kid||c?.iss!==cfg.issuer||![c.aud].flat().includes(cfg.aud)||!Number.isFinite(c.exp)||c.exp<=now||c.nbf>now+30||typeof c.sub!=='string'||!c.sub||typeof c.email!=='string'||!c.email.includes('@'))return null
 if(Date.now()>=expires){
 pending??=refresh().finally(()=>pending=null)
 await pending
 }
 const key=keys.find(k=>k.kid===h.kid)?.key
 if(!key||!verify('RSA-SHA256',Buffer.from(parts[0]+'.'+parts[1]),key,Buffer.from(parts[2],'base64url')))return null
 return {id:c.sub,email:c.email.trim().toLowerCase()}
 }
}
