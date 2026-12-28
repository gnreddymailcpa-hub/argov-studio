import asyncio,os,pyotp,httpx,json
from cryptography.fernet import Fernet
from mongomock_motor import AsyncMongoMockClient
from playwright.async_api import async_playwright
url='https://demo.test'
os.environ.update(MONGO_URL='mongodb://localhost',DB_NAME='test',TL67_PUBLIC_ORIGIN=url,TL67_EVIDENCE_KEY=Fernet.generate_key().decode(),TL67_ADMIN_EMAIL='admin@test.org',TL67_ADMIN_PASSWORD='synthetic-test-only',TL67_TOTP_SECRET=pyotp.random_base32(),TL67_CF_ACCOUNT_ID='a'*32,TL67_CF_API_TOKEN='fake',TL67_FREE_ACCOUNT_CONFIRMED='yes')
import server as s,security
db=s.db=security.db=s.ai.db=AsyncMongoMockClient().test
calls=[]
async def fake(settings,ids):
    calls.append(ids)
    return json.dumps([next(iter(s.ai.TOOLS))])
s.ai.provider=fake
def client():
    return httpx.AsyncClient(transport=httpx.ASGITransport(app=s.app),base_url=url+'/api/',headers={'origin':url})
async def login(c,email,code):
    r=await c.post('login',json=dict(email=email,code=code,password='synthetic-test-only'))
    assert r.status_code==200,r.text
async def main():
 async with s.lifespan(s.app):
    admin=client()
    await login(admin,'admin@test.org',pyotp.TOTP(os.environ['TL67_TOTP_SECRET']).now())
    v=(await admin.get('triallens/admin')).json()['settings']
    v['enabled']=True
    assert (await admin.post('triallens/admin',json=v)).status_code==200
    a,b,c=client(),client(),client()
    for i,user in enumerate([a,b,c]):
        email=str(i)+'@test.org'
        r=await admin.post('member',json=dict(org='buyer' if i==2 else 'championship',email=email,role='Owner' if i==0 else 'Reviewer'))
        await login(user,email,r.json()['code'])
    assert (await a.get('triallens/admin')).status_code==403
    assert (await a.post('triallens/plan',json={'question':'private'})).status_code==400
    print('Admin MFA, invitations, role guards, raw question refusal passed',flush=True)
    async with async_playwright() as pw:
        br=await pw.chromium.launch(executable_path='/usr/bin/chromium',args=['--disable-dev-shm-usage','--disk-cache-size=1'])
        p=await br.new_page(viewport={'width':390,'height':844})
        p.set_default_timeout(4000)
        errors=[]
        p.on('pageerror',lambda e:errors.append(str(e)))
        async def route(r):
            req=r.request
            if req.url==url+'/workspace':return await r.fulfill(path='frontend/workspace.html',content_type='text/html')
            assert req.url.startswith(url+'/api/')
            if req.post_data:assert 'ZZPRIVATE' not in req.post_data
            res=await a.request(req.method,req.url,content=req.post_data,headers={'Content-Type':'application/json'})
            return await r.fulfill(status=res.status_code,body=res.text,content_type='application/json')
        await p.route('**/*',route)
        await p.goto(url+'/workspace')
        try:
            await p.locator('#consent66').wait_for()
            await p.fill('textarea','Why is survival withheld? ZZPRIVATE')
            async with p.expect_file_chooser() as fc:await p.click('#launch')
            await (await fc.value).set_files('tests/NewStudy.xlsx')
            await p.locator('#localAnswer').wait_for()
            assert len(calls)==1 and 'qwen' in (await p.inner_text('#localAnswer')).lower()
            await p.uncheck('#cloud66')
            await p.fill('#goal','Average age by arm')
            await p.click('#run')
            age=await p.inner_text('#localAnswer')
            assert 'North · mean 32.5' in age and 'South · mean 38.5' in age,age
            assert 'qualifying events' not in age and age.count('6 included')==2
            cases=await p.evaluate("""() => {
              const a={head:['id','safety','arm','age'],rows:Array.from({length:12},(_,i)=>({v:[String(i),'Y',i<6?'X':'Y',String(i+20)]}))}
              const check=j=>evidenceTool('A',[a,null,[0,1,j]],null,null,true).text
              const missing=check(-1)
              a.rows[0].v[3]=''
              const five=check(2)
              a.rows[1].v[3]=''
              return [missing,five,check(2)]
            }""")
            assert 'unavailable' in cases[0] and '5 included, 1 missing' in cases[1]
            assert 'withheld' in cases[2] and 'mean' not in cases[2]
            print('D9 age by arm, missing mapping, missing ages and small-group hold passed')
            await p.fill('#goal','How common was headache?')
            await p.click('#run')
            assert '4 treatment-emergent' in await p.inner_text('#localAnswer') and len(calls)==1
            assert await p.evaluate('document.body.scrollWidth<=innerWidth')
            await p.click('#questions')
            assert await p.evaluate("document.querySelector('details#queue').open && document.querySelectorAll('#queue').length===1")
            for width in [761,768,850,930,931,1440,390]:
                await p.set_viewport_size(dict(width=width,height=844))
                assert await p.is_visible('#reset') and await p.evaluate("document.getElementById('reset').getBoundingClientRect().right<=innerWidth && document.body.scrollWidth<=innerWidth"),width
            for query in ['How common was migraine?', 'How common was migraine by arm?', 'How many participants experienced insomnia?']:
                await p.fill('#goal',query)
                await p.click('#run')
                await p.get_by_text('No matching event term',exact=False).wait_for()
                assert not await p.locator('#localAnswer').count()
            await p.fill('#goal','How common was headache?')
            await p.click('#run')
            await p.click('#pack')
            print('D2 D3 D4 passed')
            await p.click('#submitDraft')
            await p.locator('[data-id]').wait_for()
            print('Mobile Excel, simulated planning, local follow-up, evidence submission passed')
        finally:
            print(errors, (await p.inner_text('body'))[:130],flush=True)
        x=(await a.get('reports')).json()[0]
        path='reports/'+x['_id']
        m=dict(state='Approved',sha=x['sha'])
        assert (await a.post(path,json=m)).status_code==409
        assert (await c.get(path)).status_code==403
        assert (await c.get('reports')).json()==[]
        assert (await a.get(path+'?download=true')).status_code==403
        assert (await b.post(path,json=dict(m,sha='wrong'))).status_code==409
        lookup={'_id':x['_id']}
        original=(await db.reports.find_one(lookup))['body']
        for bad in (b'damaged',s.vault.encrypt(b'altered')):
            await db.reports.update_one(lookup,{'$set':{'body':bad}})
            assert (await b.get(path)).status_code==409
            assert (await b.post(path,json=m)).status_code==409
        await db.reports.update_one(lookup,{'$set':{'body':original}})
        assert (await b.post(path,json=m)).status_code==200
        await db.reports.update_one(lookup,{'$set':{'body':b'damaged'}})
        assert (await a.get(path+'?download=true')).status_code==409
        await db.reports.update_one(lookup,{'$set':{'body':original}})
        print('D1 passed')
        assert (await b.post(path,json=m)).status_code==409
        await p.click('[data-id]')
        async with p.expect_download() as dl:await p.click('#exportFile')
        assert s.digest((await (await dl.value).path()).read_text())==x['sha']
        assert not errors
        await br.close()
        print('Tenant isolation, self-approval refusal, altered digest, replay, independent review and browser export passed')
asyncio.run(main())
