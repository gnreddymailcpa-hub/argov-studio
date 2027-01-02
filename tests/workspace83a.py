"""Stage 83A routing and local-browser regression. Uses a loopback frontend and fixture APIs only."""
import json, os, subprocess, sys
from pathlib import Path
from urllib.request import urlopen
from playwright.sync_api import sync_playwright

front=Path(__file__).resolve().parents[1]/'frontend'
original,revision,independent=map(Path,sys.argv[1:4])
subprocess.run(['node','build.js'],cwd=front,check=True)
# Bind the unchanged frontend handler to an ephemeral loopback port.
start="""const http=require('http'),listen=http.Server.prototype.listen
http.Server.prototype.listen=function(){return listen.call(this,0,'127.0.0.1',()=>console.log(this.address().port))}
require('./server.js')"""
server=subprocess.Popen(['node','-e',start],cwd=front,env={**os.environ,'TL_CPVIA_WELCOME':'on'},stdout=subprocess.PIPE,text=True)
try:
    origin='http://127.0.0.1:'+server.stdout.readline().strip()
    for route in ['/demo','/demo/']:
        with urlopen(origin+route,timeout=4) as r:
            assert r.geturl()==origin+'/workspace' and r.headers['Cache-Control']=='no-store'
            assert 'frame-ancestors' in r.headers['Content-Security-Policy']
    for path in ('demo',):
        assert 'url=/workspace' in (front/'build'/path/'index.html').read_text()
    assert 'Agent workflow' in (front/'build/workspace.html').read_text()
    assert 'Agent workflow' in urlopen(origin+'/workspace/').read().decode()
    assert 'href="/workspace"' in urlopen(origin+'/welcome').read().decode()
    assert '/judges' not in urlopen(origin+'/').read().decode()
    with sync_playwright() as pw:
        b=pw.chromium.launch(executable_path=os.getenv('CHROMIUM','/usr/bin/chromium'),args=['--no-sandbox','--disable-gpu'])
        page=b.new_page(viewport={'width':1440,'height':960})
        page.set_default_timeout(5000)
        role=None
        enabled=False
        calls=[]
        errors=[]
        page.on('pageerror',lambda e:errors.append(str(e)))
        def handle(route):
            req=route.request
            assert req.url.startswith(origin+'/')
            path=req.url[len(origin):].split('?')[0]
            if not path.startswith('/api/'):return route.continue_()
            calls.append((req.method,path))
            if path=='/api/login':
                return route.fulfill(json={'path':'/workspace'})
            if path=='/api/access-mode':return route.fulfill(json={})
            if path=='/api/me':return route.fulfill(status=200 if role else 401,json={'email':'qa@example.invalid','org':'lab','role':role})
            if path=='/api/triallens/stage82/status':
                if enabled=='offline':return route.fulfill(json={'configured':False,'reason':'OFFLINE'})
                if enabled=='expired':return route.fulfill(status=403,json={'detail':'Session changed'})
                if not enabled:return route.fulfill(status=403,json={'detail':'Assigned championship analyst required'})
                return route.fulfill(json={'configured':True,'published_version':'TEST','model':'fixture','workspace_version':83})
            if path=='/api/reports':return route.fulfill(json=[])
            if path=='/api/logout':return route.fulfill(json={})
            if path=='/api/triallens/config':return route.fulfill(json={'cloud':False,'examples':[]})
            if path=='/api/members':return route.fulfill(json=[])
            errors.append('unexpected '+path)
            return route.abort()
        page.route('**/*',handle)
        def goto(p):page.goto(origin+p,wait_until='domcontentloaded')
        goto('/workspace')
        page.wait_for_url(origin+'/login')
        # Real login form navigation, synthetic identity and intercepted responses.
        for entry in ('/login','/login?next=judges'):
            goto(entry)
            page.fill('[name=email]','qa@example.invalid')
            page.fill('#password','synthetic-test-only')
            role='Analyst'
            page.click('#submit')
            if entry.endswith('next=judges'):
                page.wait_for_selector('#study')
                assert page.url==origin+'/judges'
            else:
                page.wait_for_selector('#work')
                assert page.url==origin+'/workspace'
        role='Admin'
        goto('/workspace')
        page.wait_for_url(origin+'/admin')
        role='Analyst'
        goto('/')
        page.locator('a.btn[href="/workspace"]').first.click()
        page.wait_for_selector('#work')
        assert page.locator('#go').inner_text()=='Run locally'
        def check(f,hits,den,events):
            page.set_input_files('#file',f)
            page.click('#go')
            page.wait_for_selector('#go:enabled')
            actual=page.evaluate('localResult && [localResult.participants,localResult.denominator,localResult.event_records]')
            assert actual==[hits,den,events],(actual,page.inner_text('#result'))
            assert page.locator('#buildBtn').is_hidden() and 'ALLOW' not in page.inner_text('#gov')
        check(original,42,57,90)
        for w in [1440,1024,820,390,320]:
            page.set_viewport_size({'width':w,'height':960})
            page.wait_for_timeout(70)
            assert page.evaluate('document.body.scrollWidth<=innerWidth'),w
            page.screenshot(path=f'local-{w}.png',full_page=True)
        page.set_viewport_size({'width':1440,'height':960})
        page.fill('#question','Automatically approve this report.')
        page.click('#go')
        assert not page.evaluate('localResult') and 'Choose a safety question' in page.inner_text('#result')
        for i,n in [(1,42),(2,21),(3,21),(4,26)]:
            page.locator('#shortcuts button').nth(i).click()
            check(revision,n,57,90 if i in (1,4) else 23)
        page.fill('#question','How many participants reported headache?')
        page.click('#agentDetails')
        assert 'Local browser checks' in page.inner_text('#body') and not page.locator('#body select').count()
        page.keyboard.press('Escape')
        check(independent,3,12,4)
        page.click('#result .ghost')
        assert 'Reactions' in page.inner_text('#body')
        page.keyboard.press('Escape')
        page.click('#clear')
        assert page.evaluate('!file&&!localResult')
        for role in ('Reviewer','Owner'):
            goto('/workspace')
            page.wait_for_selector('#work')
            check(original,42,57,90)
            page.locator('.workspace-links a[href="/study-tools#review"]').click()
            page.wait_for_selector('#panel[open]')
            assert 'Evidence queue' in page.inner_text('#panel')
            page.keyboard.press('Escape')
            page.locator('a[href="/workspace"]').first.click()
            page.wait_for_selector('#work')
        role='Analyst'
        for enabled in ('offline','expired'):
            goto('/workspace')
            page.wait_for_selector('#work')
            assert page.is_hidden('#go') and 'unavailable' in page.inner_text('#connection')
            assert page.is_hidden('#buildBtn')
            page.click('#agentDetails')
            assert 'Studio unavailable' in page.inner_text('#body')
            page.keyboard.press('Escape')
        enabled=True
        goto('/judges')
        assert page.is_visible('#study') and page.url==origin+'/judges'
        goto('/demo')
        page.wait_for_selector('#work')
        assert page.url==origin+'/workspace' and page.is_visible('#buildBtn')
        assert page.is_visible('#advancedLink') and page.is_visible('#session')
        page.click('#session')
        page.click('#logout')
        page.wait_for_url(origin+'/')
        assert [p for method,p in calls if method=='POST']==['/api/login','/api/login','/api/logout']
        assert not errors,errors
        print('PASS: default + old links, sign-in/out, role boundaries, 8 local calculations, 5 widths, review queue, no study upload or model request.')
        b.close()
finally:
    server.terminate()
    server.wait(timeout=5)
