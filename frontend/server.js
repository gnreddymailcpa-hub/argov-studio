const fs=require('fs'),http=require('http')
// Set only on the preview frontend process. Never infer this from request headers.
const judgesPreview=process.env.TL_JUDGES_PREVIEW==='on'
http.createServer((req,res)=>{
 const path=req.url.split('?')[0].replace(/\/$/,'')
 const redirect=path==='/demo'
 const judges=path==='/judges'||(judgesPreview&&(path===''||path==='/welcome'))
 const welcome=!judgesPreview && process.env.TL_CPVIA_WELCOME==='on' &&
   (path==='/welcome'||(path===''&&req.headers['sec-fetch-dest']==='iframe'))
 const policy=judges
   ? "default-src 'none'; connect-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; frame-ancestors "+(judgesPreview?"https://app.emergent.sh":"'none'")+"; base-uri 'none'; form-action 'none'"
   : welcome
   ? "default-src 'none'; style-src 'unsafe-inline'; frame-ancestors https://app.emergent.sh; base-uri 'none'; form-action 'none'"
   : "default-src 'none'; connect-src 'self'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'"
 res.writeHead((welcome||judges)?200:redirect?302:['','/login','/workspace','/study-tools','/advanced','/trust','/admin'].includes(path)?200:404,{
 ...(redirect?{Location:'/workspace'}:{}),
 'Content-Type':'text/html; charset=utf-8','Cache-Control':'no-store','X-Content-Type-Options':'nosniff','Referrer-Policy':'no-referrer','Strict-Transport-Security':'max-age=31536000','Permissions-Policy':'camera=(), microphone=(), geolocation=()', 'Vary':'Sec-Fetch-Dest','Content-Security-Policy':policy})
 if(redirect)return res.end()
 res.end(fs.readFileSync(__dirname+(judges?'/judges.html':welcome?'/welcome.html':path==='/workspace'?'/workspace.html':path==='/advanced'?'/advanced83.html':path==='/study-tools'?'/study-tools.html':path===''?'/landing81.html':'/index.html')))
}).listen(process.env.PORT||3000,'0.0.0.0')
