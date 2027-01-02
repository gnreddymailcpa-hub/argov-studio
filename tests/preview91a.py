"""Offline only. Run with python tests/preview91a.py and Chromium installed."""
import os
from pathlib import Path
from shutil import copyfile
from subprocess import Popen, PIPE, run
from tempfile import TemporaryDirectory
from urllib.request import Request, urlopen
from playwright.sync_api import sync_playwright

front = Path(__file__).resolve().parents[1] / 'frontend'
expected = (front / 'judges.html').read_bytes()
private = {'/workspace':'workspace.html','/study-tools':'study-tools.html',
           '/advanced':'advanced83.html','/admin':'index.html','/login':'index.html','/trust':'index.html'}
start = """const http=require('http'),listen=http.Server.prototype.listen
http.Server.prototype.listen=function(){return listen.call(this,0,'127.0.0.1',()=>console.log(this.address().port))}
require('./server.js')"""
preview = 'https://triallens.preview.test'
trusted = 'https://app.emergent.sh'
aliases = ['/', '/?embedded', '/welcome', '/welcome/', '/judges','/judges/?from=chat']

def verify_browser(base):
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path='/usr/bin/chromium',args=['--no-sandbox'])
        page = browser.new_page()
        page.set_default_timeout(4500)
        errors, unexpected = [], []
        page.on('pageerror',lambda e:errors.append(str(e)))
        def serve(route):
            url = route.request.url
            if url in [trusted+'/chat','https://other.test/chat']:
                return route.fulfill(content_type='text/html', body=f'<iframe width="98%" height="800" src="{preview}/"></iframe>')
            if url.startswith(preview+'/') and route.request.resource_type=='document':
                dest = 'document' if route.request.frame==page.main_frame else 'iframe'
                with urlopen(Request(base+url[len(preview):],headers={'Sec-Fetch-Dest':dest})) as reply:
                    return route.fulfill(body=reply.read(),content_type='text/html',
                        headers={'Content-Security-Policy':reply.headers['Content-Security-Policy']})
            unexpected.append(url)
            route.abort()
        page.route('**/*',serve)
        for embedded in [False, True]:
            page.goto(trusted+'/chat' if embedded else preview+'/')
            panel=page.frame_locator('iframe') if embedded else page
            for width in [390,1152]:
                page.set_viewport_size({'width':width,'height':850})
                panel.locator('#start').click()
                panel.locator('#sample').click()
                panel.locator('#run').click()
                panel.locator('.metric').wait_for()
                assert panel.locator('.metric').inner_text()=='42 / 57'
                assert panel.locator('#plan .rail li').count()==7
                assert panel.locator('html').evaluate('e=>e.scrollWidth<=innerWidth')
                panel.locator('#deny').click()
                assert 'DENY' in panel.locator('#decision').inner_text()
                panel.locator('.brand').click()
                panel.locator('#start').wait_for()
            page.reload()
            panel.locator('#start').wait_for()
        page.goto('https://other.test/chat')
        assert page.frame_locator('iframe').locator('#start').count()==0
        assert not errors and not unexpected,(errors,unexpected)
        browser.close()

with TemporaryDirectory() as tmp:
    # build.js clears its own output. Run it on a disposable copy.
    for file in [*front.glob('*.html'),front/'build.js']:
        copyfile(file,Path(tmp)/file.name)
    for mode in ('off','on'):
        env=dict(os.environ,TL_JUDGES_PREVIEW=mode,TL_CPVIA_WELCOME='on')
        run(['node','build.js'],cwd=tmp,env=env,check=True)
        out=Path(tmp)/'build'
        for target,normal in [('index.html','landing81.html'),('welcome/index.html','welcome.html'),
                              ('welcome.html','welcome.html'),('judges/index.html','judges.html'),('judges.html','judges.html')]:
            generated=(out/target).read_bytes()
            if mode=='on' or normal=='judges.html':
                assert generated==expected
            else:
                # The original static builder injects CSP and referrer meta elements.
                policy=b"""<meta http-equiv="Content-Security-Policy" content="default-src 'none'; connect-src 'self'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; base-uri 'none'; form-action 'none'"><meta name="referrer" content="no-referrer">"""
                assert policy in generated and generated.replace(policy,b'',1)==(front/normal).read_bytes()
        proc=Popen(['node','-e',start],cwd=front,stdout=PIPE,text=True,env=env)
        try:
            base='http://127.0.0.1:'+proc.stdout.readline().strip()
            for dest in ('iframe','document'):
                for path in aliases+list(private):
                    with urlopen(Request(base+path,headers={'Sec-Fetch-Dest':dest})) as reply:
                        body=reply.read()
                        csp=reply.headers['Content-Security-Policy']
                        if path in private:
                            assert body==(front/private[path]).read_bytes()
                            assert "frame-ancestors 'none'" in csp
                        elif mode=='on':
                            assert body==expected and not reply.headers.get('Set-Cookie')
                            assert 'frame-ancestors https://app.emergent.sh;' in csp and "connect-src 'none'" in csp
                        elif path.startswith('/judges'):
                            assert body==expected and "frame-ancestors 'none'" in csp
                        else:
                            assert body==(front/('welcome.html' if dest=='iframe' or path.startswith('/welcome') else 'landing81.html')).read_bytes()
            assert urlopen(base+'/demo').url==base+'/workspace'
            if mode=='on':
                verify_browser(base)
        finally:
            proc.terminate()
            proc.wait()
print('PASS both frontend modes, static and Node routes, authenticated app boundaries, standalone and embedded CPVIA flow, blocked untrusted parent')
