"""Run from triallens/ with Chromium. All browser traffic is local or intercepted."""
import os
import socket
import subprocess
import time
from urllib.request import Request, urlopen
from playwright.sync_api import sync_playwright

with socket.socket() as sock:
    sock.bind(('127.0.0.1',0))
    port=sock.getsockname()[1]
base=f'http://127.0.0.1:{port}'
proc=subprocess.Popen(['node','frontend/server.js'],env=dict(os.environ,PORT=str(port),TL_CPVIA_WELCOME='on'))
try:
    for _ in range(60):
        try:
            urlopen(base,timeout=1).close()
            break
        except OSError:
            time.sleep(.05)
    for path in ['/','/workspace','/admin','/trust','/demo','/judges','/advanced','/study-tools']:
        for dest in ['iframe','document']:
            with urlopen(Request(base+path,headers={'Sec-Fetch-Dest':dest})) as r:
                csp=r.headers['Content-Security-Policy']
                if path=='/' and dest=='iframe':
                    assert 'frame-ancestors https://app.emergent.sh;' in csp
                    assert 'script-src' not in csp
                else:
                    assert "frame-ancestors 'none'" in csp
    with sync_playwright() as pw:
        br=pw.chromium.launch(executable_path='/usr/bin/chromium')
        page=br.new_page()
        preview='https://preview.test'
        def route(r):
            if r.request.url==preview+'/api/me':
                return r.fulfill(status=401,json={})
            if r.request.url==preview+'/api/access-mode':
                return r.fulfill(json={})
            if r.request.url.startswith(preview+'/'):
                dest='iframe' if r.request.url.endswith('?embedded') else 'document'
                with urlopen(Request(r.request.url.replace(preview,base),headers={'Sec-Fetch-Dest':dest})) as response:
                    return r.fulfill(body=response.read(),content_type='text/html',
                                     headers={'Content-Security-Policy':response.headers['Content-Security-Policy']})
            return r.fulfill(content_type='text/html',body=f'<body style="margin:0"><iframe style="border:none;width:100%;height:100vh" src="{preview}/?embedded"></iframe></body>')
        page.context.route('**/*',route)
        page.goto('https://app.emergent.sh/chat')
        frame=page.frame_locator('iframe')
        link=frame.get_by_text('Open TrialLens')
        link.wait_for(timeout=4000)
        for w,h in [(390,844),(768,820),(1152,908)]:
            page.set_viewport_size(dict(width=w,height=h))
            frame.locator("body").evaluate("(_,w)=>new Promise(resolve=>{function ready(){if(innerWidth===w)resolve(true);else requestAnimationFrame(ready)}ready()})",w)
            assert frame.locator('body').evaluate('e=>e.scrollWidth<=innerWidth')
            if os.getenv('TL_SCREENSHOT') and w==1152:
                page.screenshot(path=os.environ['TL_SCREENSHOT'])
        assert link.get_attribute('href')=='/workspace'
        with page.expect_popup() as pop:
            link.click()
        pop.value.locator('#login').wait_for(timeout=4000)
        assert pop.value.url==preview+'/login'
        page.goto('https://untrusted.test/')
        assert frame.get_by_text('Open TrialLens').count()==0
        br.close()
    print('PASS embedded welcome, workspace sign-in, protected routes, untrusted parent, 3 widths')
finally:
    proc.terminate()
    proc.wait()
