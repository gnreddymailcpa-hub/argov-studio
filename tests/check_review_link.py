"""Run in a disposable TrialLens checkout using Playwright and local Chromium. All HTTP is intercepted."""
import os,sys
from pathlib import Path
from playwright.sync_api import sync_playwright, TimeoutError
baseline='--before' in sys.argv
file=Path('frontend/study-tools.html')
origin='https://review.invalid'
site=origin+'/study-tools'+('?from=study' if '--query' in sys.argv else '')
with sync_playwright() as pw:
    browser=pw.chromium.launch(executable_path=os.getenv('CHROMIUM','/usr/bin/chromium'),args=['--no-sandbox','--disable-gpu'])
    page=browser.new_page()
    page.set_default_timeout(4000)
    errors=[]
    page.on('pageerror',lambda e:errors.append(str(e)))
    calls=[]
    def route(r):
        req=r.request
        path=req.url.removeprefix(origin).split('?')[0]
        calls.append((req.method,path))
        if req.method=='GET':
            if path=='/study-tools':return r.fulfill(content_type='text/html',path=file)
            if path=='/api/me':return r.fulfill(json={'email':'review@example.invalid','org':'synthetic','role':role})
            if path=='/api/reports':return r.fulfill(json=[])
            if path=='/api/triallens/config':return r.fulfill(json={'cloud':False,'examples':[]})
        errors.append('Unexpected route '+path)
        return r.abort()
    page.route('**/*',route)
    def check():
        page.wait_for_selector('#panel[open]',timeout=1600)
        assert 'Evidence queue' in page.inner_text('#panel')
    def close():
        page.keyboard.press('Escape')
        page.wait_for_selector('#panel[open]',state='detached')
        if not baseline: page.wait_for_url(site)
    for role,width in [('Analyst',1440),('Owner',820),('Reviewer',390)]:
        page.set_viewport_size({'width':width,'height':960})
        calls.clear()
        page.goto(site+'#review')
        check()
        print(role, 'fresh #review opens')
        page.reload()
        check()
        close()
        page.goto('about:blank')
        page.goto(site)
        page.wait_for_selector('#orgName')
        assert not page.is_visible('#panel')
        me=calls.count(('GET','/api/me'))
        n=calls.count(('GET','/api/reports'))
        page.goto(site+'#review')
        if baseline:
            try:check()
            except TimeoutError:
                assert calls.count(('GET','/api/reports'))==n
                print('Reproduced on original: same-page #review does not open, no reports request')
                break
            raise AssertionError('Original issue did not reproduce')
        check()
        close()
        assert page.url==site
        page.goto(site+'#review')
        check()
        page.go_back()
        page.wait_for_selector('#panel[open]',state='detached')
        page.go_forward()
        check()
        close()
        page.goto(site+'#different')
        page.wait_for_timeout(80)
        assert calls.count(('GET','/api/reports'))==n+3,calls
        assert calls.count(('GET','/api/me'))==me
        assert not page.is_visible('#panel')
        print(role,width,'PASS direct, reload, open tab, Escape, reopen, Back, Forward, other fragment')
    assert not errors,errors
    browser.close()
