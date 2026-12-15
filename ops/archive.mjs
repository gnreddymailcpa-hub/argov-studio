import {readFileSync,openSync,closeSync,readSync,writeSync,fsyncSync,fstatSync,unlinkSync,linkSync} from 'node:fs'
import {scryptSync,randomBytes,createCipheriv,createDecipheriv,randomUUID} from 'node:crypto'

// Preserve the existing salt + nonce + ciphertext + authentication tag format.
export function archive(mode,src,dest,pass){
 if(pass.length<14)throw Error('Use at least 14 characters')
 const seal=mode==='seal'
 if(!seal&&mode!=='open')throw Error('Unknown mode')
 const input=openSync(src,'r'),stage=dest+'.part-'+randomUUID()
 let output
 function read(position,length){
  const chunk=Buffer.alloc(length)
  for(let offset=0;offset<length;){
   const n=readSync(input,chunk,offset,length-offset,position+offset)
   if(!n)throw Error('Archive truncated')
   offset+=n
  }
  return chunk
 }
 function write(bytes){
  for(let offset=0;offset<bytes.length;){
   const n=writeSync(output,bytes,offset,bytes.length-offset)
   if(!n)throw Error('Archive write failed')
   offset+=n
  }
 }
 try{
  const size=fstatSync(input).size
  if(!seal&&size<44)throw Error('Archive truncated')
  const header=seal?randomBytes(28):read(0,28)
  const key=scryptSync(pass,header.subarray(0,16),32,{N:65536,r:8,p:1,maxmem:128*1024*1024})
  const cipher=(seal?createCipheriv:createDecipheriv)('aes-256-gcm',key,header.subarray(16))
  output=openSync(stage,'wx',0o600)
  if(seal)write(header)
  else cipher.setAuthTag(read(size-16,16))
  const end=seal?size:size-16
  for(let pos=seal?0:28;pos<end;pos+=1048576)write(cipher.update(read(pos,Math.min(end-pos,1048576))))
  write(cipher.final())
  if(seal)write(cipher.getAuthTag())
  fsyncSync(output)
  linkSync(stage,dest)
 }finally{
  closeSync(input)
  if(output!==undefined){closeSync(output);unlinkSync(stage)}
 }
}
if(import.meta.main)archive(process.argv[2],process.argv[3],process.argv[4],readFileSync(0,'utf8'))
