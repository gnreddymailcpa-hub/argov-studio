import {createServer} from 'node:http'
import app from './dist/server/index.js'
createServer(async(req,res)=>{
let request=new Request('http://'+req.headers.host+req.url,{headers:req.headers,method:req.method,body:req.method==='POST'?req:undefined,duplex:'half'})
let response=await app.fetch(request,{})
res.writeHead(response.status,Object.fromEntries(response.headers))
res.end(await response.text())
}).listen(Number(process.env.PORT||process.argv[process.argv.indexOf('--port')+1])||5173,'127.0.0.1')
