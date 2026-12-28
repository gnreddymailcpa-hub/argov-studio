const fs=require('fs'),http=require('http')
http.createServer((req,res)=>{
 const path=req.url.split('?')[0].replace(/\/$/,'')
 res.writeHead(path==='/demo'?302:['','/workspace','/trust','/admin'].includes(path)?200:404,{
 ...(path==='/demo'?{Location:'/workspace'}:{}),
 'Content-Type':'text/html; charset=utf-8','Cache-Control':'no-store','X-Content-Type-Options':'nosniff','Referrer-Policy':'no-referrer','Strict-Transport-Security':'max-age=31536000','Permissions-Policy':'camera=(), microphone=(), geolocation=()', 'Content-Security-Policy':"default-src 'none'; connect-src 'self'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'"})
 res.end(fs.readFileSync(__dirname+(path==='/workspace'?'/workspace.html':'/index.html')))
}).listen(process.env.PORT||3000,'0.0.0.0')
