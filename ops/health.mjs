const r=await fetch('http://127.0.0.1:8080/readyz',{signal:AbortSignal.timeout(4000)})
if(!r.ok||await r.text()!=='ready')process.exit(1)
