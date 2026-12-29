"""Disposable Stage 71A tests. No real DB, identities, credentials or AI calls."""
import os
import secrets
import asyncio
import httpx
import pyotp
from cryptography.fernet import Fernet
from mongomock_motor import AsyncMongoMockClient
from playwright.async_api import async_playwright

url = "https://cpvia-test.preview.emergentagent.com"
admin_email = "traillens.admin@argov.ai"
env = os.environ
env.update(TL_ENVIRONMENT="preproduction", TL71_EAT_ORIGIN=url,
           TL_ADMIN_MFA_REQUIRED="false", TL_TESTER_MFA_REQUIRED="false",
           TL71_SYNTHETIC_ONLY="yes", TL67_KILL_SWITCH="on",
           TL67_ADMIN_EMAIL=admin_email, TL67_PUBLIC_ORIGIN=url,
           TL67_ADMIN_PASSWORD=secrets.token_urlsafe(24),
           TL67_TOTP_SECRET=pyotp.random_base32(),
           TL67_EVIDENCE_KEY=Fernet.generate_key().decode(),
           DB_NAME="cpvia_eat_test", MONGO_URL="mongodb://localhost")

async def main(shared=False, preview=False):
    import server as s
    import security
    if shared:
        env.update(TL_ENVIRONMENT='shared', DB_NAME='existing', TL71_TEMP_PASSWORD_LOGIN='on')
    if preview:
        env.update(TL71_SHARED_CPVIA_EAT="on", TL67_TOTP_SECRET="invalid")
    db = s.db = security.db = s.ai.db = AsyncMongoMockClient().test
    def client():
        return httpx.AsyncClient(transport=httpx.ASGITransport(app=s.app),
                                 base_url=url+'/api/', headers={'origin':url})
    async with s.lifespan(s.app), client() as admin, client() as tester, client() as prod:
        account = dict(email=admin_email, password=env['TL67_ADMIN_PASSWORD'])
        if preview:
            assert (await admin.get('access-mode')).json()==dict(eat=False,passwordOnlyAdmin=True,temporaryLogin=True)
        elif shared:
            assert (await admin.get('access-mode')).json()==dict(eat=False,passwordOnlyAdmin=False,temporaryLogin=True)
            assert (await admin.post('login',json=account)).status_code==403
            account['code']=pyotp.TOTP(env['TL67_TOTP_SECRET']).now()
        assert (await admin.post('login',json=account)).json()['path']=='/admin'
        if shared and not preview:
            assert (await prod.post('login',json=account)).status_code==403
        async def action(role):
            res = await admin.post('member',json=dict(email='t01@example.test',org='cpvia-eat',
                                                      role=role,username='T01'))
            assert res.status_code == 200
            return res.json()['code']
        code = await action('Analyst')
        pwd = secrets.token_urlsafe(24)
        async def login(password, code=None):
            return await tester.post('login',json=dict(email='t01',password=password,code=code))
        assert (await login(secrets.token_urlsafe())).status_code==403
        assert (await login(code)).json()=={'changeRequired':True}
        assert (await tester.get('me')).status_code==401
        assert (await login(code,code)).status_code==403
        async with async_playwright() as pw:
            browser=await pw.chromium.launch(executable_path='/usr/bin/chromium')
            page=await browser.new_page(viewport={'width':390,'height':844})
            page.set_default_timeout(4000)
            async def route(r):
                req=r.request
                if req.url in [url+'/',url+'/admin']:
                    return await r.fulfill(path='frontend/index.html',content_type='text/html')
                if req.url==url+'/workspace':
                    return await r.fulfill(path='frontend/workspace.html',content_type='text/html')
                if not req.url.startswith(url+'/api/'):
                    return await r.abort()
                res=await tester.request(req.method,req.url,content=req.post_data,headers={'content-type':'application/json'})
                await r.fulfill(status=res.status_code,body=res.text,content_type='application/json')
            await page.route('**/*',route)
            await page.goto(url+'/')
            await page.wait_for_selector('#switchMode',state='hidden')
            assert await page.is_visible('#eatBadge') == (not shared)
            assert await page.is_visible('#adminMode') == (shared and not preview)
            if shared and not preview:
                await page.click('#adminMode')
                assert await page.is_visible('#codeBox')
                await page.click('#switchMode')
                assert not await page.is_visible('#codeBox')
            assert await page.evaluate('document.body.scrollWidth<=innerWidth')
            await page.fill('#login [name=email]','T01')
            await page.fill('#password',code)
            await page.click('#submit')
            await page.get_by_text('Set your password',exact=True).wait_for()
            assert not await page.is_visible('#codeBox')
            await page.fill('#password',pwd)
            await page.click('#submit')
            await page.wait_for_url(url+'/workspace')
            await browser.close()
        assert (await tester.get('me')).json()['role']=='Analyst'
        assert (await tester.post('member',json={})).status_code==403
        assert (await login(pwd,code)).status_code==200
        assert (await login(code)).status_code==403
        await action('End sessions')
        assert (await tester.get('me')).status_code==401
        assert (await tester.post('login',json=dict(email='t01@example.test',password=pwd))).status_code==200
        reset=await action('Reset')
        assert (await tester.get('me')).status_code==401
        assert (await login(pwd)).status_code==403
        assert (await login(secrets.token_urlsafe(),reset)).status_code==200
        assert (await login(pwd)).status_code==429
        await db.limits.delete_many({})  # fresh rate window in disposable mock
        await action('Revoke')
        assert (await tester.get('me')).status_code==401
        assert (await login(pwd)).status_code==403
        assert (await login(secrets.token_urlsafe(),await action('Reactivate'))).status_code==200
        assert (await admin.get('audit')).status_code==200
        if preview:
            for name,bad in [('TL71_SHARED_CPVIA_EAT','off'),('TL_ENVIRONMENT','production'),
                             ('TL_ENVIRONMENT',''),('TL71_TEMP_PASSWORD_LOGIN','off'),
                             ('TL_ADMIN_MFA_REQUIRED','true'),('TL71_SYNTHETIC_ONLY','no'),
                             ('TL67_KILL_SWITCH','off'),('TL71_EAT_ORIGIN','https://other.test')]:
                old=env[name]
                env[name]=bad
                assert not security.password_only()
                env[name]=old
            env['TL_ENVIRONMENT']='production'
            assert (await admin.get('me')).status_code==401
            from fastapi import HTTPException
            try:
                async with s.lifespan(s.app):
                    raise AssertionError('Invalid production secret accepted')
            except HTTPException:
                pass
            env['TL67_TOTP_SECRET']=pyotp.random_base32()
            async with s.lifespan(s.app):
                assert (await prod.post('login',json=account)).status_code==403
                account['code']=pyotp.TOTP(env['TL67_TOTP_SECRET']).now()
                assert (await prod.post('login',json=account)).status_code==200
            print('PASS shared CPVIA password login, session invalidation and production MFA')
            return
        if shared:
            env.pop('TL71_TEMP_PASSWORD_LOGIN')
            assert not (await tester.get('access-mode')).json()['temporaryLogin']
            print('PASS shared DB, mandatory admin MFA, workspace temporary password, lifecycle, feature off')
            return
        for k,bad in [('TL67_KILL_SWITCH','off'),('TL71_SYNTHETIC_ONLY','no'),('TL71_EAT_ORIGIN',''),
                      ('TL_ADMIN_MFA_REQUIRED','invalid'),('DB_NAME','live'),('TL_ENVIRONMENT','')]:
            old=env[k]
            env[k]=bad
            assert not security.password_only()
            assert (await admin.get('me')).status_code==401
            env[k]=old
        env['TL_ENVIRONMENT']='production'
        assert (await admin.get('me')).status_code==401
        assert (await prod.post('login',json=account)).status_code==403
        account['code']=pyotp.TOTP(env['TL67_TOTP_SECRET']).now()
        assert (await prod.post('login',json=account)).status_code==200
        assert (await prod.post('login',json=account)).status_code==403
        print('PASS isolated admin, mobile activation, username and email, rate limits, reset, revoke, reactivation, policy changes, mandatory production admin MFA and replay denial')
asyncio.run(main())
asyncio.run(main(shared=True))
asyncio.run(main(shared=True, preview=True))
