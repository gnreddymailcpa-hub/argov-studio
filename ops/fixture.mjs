import {generateKeyPairSync,sign} from 'node:crypto'
import {storage,verifyFile} from './store.mjs'
import {runtime} from './runtime.mjs'
import {config,accessVerifier} from './access.mjs'
export function fixture(db){
const cfg=config({ARGOV_HOST:'studio.example.com',ACCESS_TEAM:'sample',ACCESS_AUD:'a'.repeat(64),ARGOV_ADMIN_EMAIL:'owner@example.com'})
const pair=generateKeyPairSync('rsa',{modulusLength:2048})
const verifier=accessVerifier(cfg,async()=>Response.json({keys:[{...pair.publicKey.export({format:'jwk'}),kid:'demo'}]}))
function token(user,extra={}){
 const encode=x=>Buffer.from(JSON.stringify(x)).toString('base64url')
 const text=encode({alg:'RS256',kid:'demo'})+'.'+encode({sub:user,email:user+'@example.com',aud:[cfg.aud],iss:cfg.issuer,exp:Date.now()/1000+600,...extra})
 return text+'.'+sign('RSA-SHA256',Buffer.from(text),pair.privateKey).toString('base64url')
}
const handle=runtime(cfg,{BUCKET:db,ARGOV_ADMIN_EMAIL:cfg.owner},verifier)
const request=(path,t,body)=>handle(new Request(cfg.origin+path,{headers:{origin:cfg.origin,'content-type':'application/json','cf-access-jwt-assertion':t},method:body?'PUT':'GET',body:body&&JSON.stringify(body)}))
return {token,request,cfg,verifier}
}
