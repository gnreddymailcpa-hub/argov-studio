"""Offline layout and interaction checks, with the login endpoint intercepted."""
from pathlib import Path
import asyncio,json,os
from playwright.async_api import async_playwright

async def main():
    async with async_playwright() as pw:
        browser=await pw.chromium.launch(executable_path=os.getenv('CHROMIUM','/usr/bin/chromium'),args=['--disable-dev-shm-usage'])
        p=await browser.new_page()
        p.set_default_timeout(3000)
        errors=[]
        p.on('pageerror',lambda e:errors.append(str(e)))
        sent=[]
        destination=None
        async def route(rt):
            req=rt.request
            assert req.url.startswith('https://trial.test/')
            if req.url.endswith('/api/login'):
                sent.append(json.loads(req.post_data))
                if destination:
                    return await rt.fulfill(json={'path':destination})
                return await rt.fulfill(status=403,json={})
            if destination and req.url==('https://trial.test'+destination):
                return await rt.fulfill(content_type='text/html',body='<h1>Signed in</h1>')
            return await rt.fulfill(content_type='text/html',path='frontend/index.html')
        await p.route('**/*',route)
        await p.goto('https://trial.test/')
        out=Path(os.getenv('SHOTS','/tmp'))
        for w,h in [(1440,900),(1168,735),(960,840),(768,1024),(390,844),(320,700)]:
            await p.set_viewport_size({'width':w,'height':h})
            assert await p.evaluate('document.body.scrollWidth<=innerWidth'),w
            if w in [1440,390,768]:await p.screenshot(path=out/f'Login-{w}.png',full_page=True)
            if w==390:assert (await p.locator('#submit').bounding_box())['y']<h
        await p.set_viewport_size({'width':390,'height':844})
        await p.fill('[name=email]','example@trial.test')
        for mode in ['login','invite','admin']:
            if mode=='invite':await p.click('#switchMode')
            if mode=='admin':await p.click('#adminMode')
            assert await p.is_visible('#codeBox')==(mode!='login')
            assert not await p.input_value('#password')
            await p.fill('#password','synthetic-test-only')
            await p.click('#peek')
            assert await p.get_attribute('#password','type')=='text'
            if mode!='login':await p.fill('[name=code]','123456' if mode=='admin' else 'demo-code')
            await p.click('#submit')
            await p.locator('#error').wait_for()
            assert ('code' in sent[-1])==(mode!='login')
            assert await p.get_attribute('#password','type')=='password'
        await p.click('#switchMode')
        await p.click('summary')
        assert await p.is_visible('details p')
        await p.set_viewport_size({'width':1440,'height':900})
        await p.click('#how')
        await p.click('#dismiss')
        await p.click('a[href="/trust"]')
        assert await p.is_visible('#trust') and not await p.is_visible('#entry')
        assert len(sent)==3 and not errors,errors
        for mode in ['login','invite','admin']:
            destination='/admin' if mode=='admin' else '/workspace'
            await p.goto('https://trial.test/')
            if mode!='login':await p.click('#adminMode' if mode=='admin' else '#switchMode')
            await p.fill('[name=email]','example@trial.test')
            await p.fill('#password','synthetic-test-only')
            if mode!='login':await p.fill('[name=code]','654321' if mode=='admin' else 'demo-code')
            await p.click('#submit')
            await p.wait_for_url('https://trial.test'+destination)
            assert sent[-1].get('code')=={'login':None,'invite':'demo-code','admin':'654321'}[mode]
        assert not errors
        print('PASS six widths, three sign-in modes, password visibility, error recovery, sample, guide and Trust Centre')
        await browser.close()
asyncio.run(main())
