import asyncio,os,pyotp,httpx,json
from cryptography.fernet import Fernet
from mongomock_motor import AsyncMongoMockClient
from playwright.async_api import async_playwright
url='https://demo.test'
os.environ.update(MONGO_URL='mongodb://localhost',DB_NAME='test',TL67_PUBLIC_ORIGIN=url,TL67_EVIDENCE_KEY=Fernet.generate_key().decode(),TL67_ADMIN_EMAIL='admin@test.org',TL67_ADMIN_PASSWORD='synthetic-test-only',TL67_TOTP_SECRET=pyotp.random_base32(),TL67_CF_ACCOUNT_ID='a'*32,TL67_CF_API_TOKEN='fake',TL67_FREE_ACCOUNT_CONFIRMED='yes',TL67_KILL_SWITCH='off',TL68_VERIFIED_FREE_MODEL='@cf/qwen/qwen3.8-27b',TL67_QWEN_MODELS='@cf/qwen/qwen3.8-27b,qwen/qwen3-32b:free')
import server as s,security
db=s.db=security.db=s.ai.db=AsyncMongoMockClient().test
calls=[]
def intercept(req):
    data=json.loads(req.content)
    calls.append(data)
    assert all(v not in str(data) for v in ('ZZPRIVATE','NewStudy','Headache','North','Patients!'))
    assert req.url.host in ('api.cloudflare.com','openrouter.ai')
    if req.url.host=='openrouter.ai':
        assert data['usage']=={'include':True}
        assert data['model'].endswith(':free') and not data['provider']['allow_fallbacks']
        assert all(v==0 for v in data['provider']['max_price'].values())
    second='Review this proposed' in data['messages'][0]['content']
    answer='["D","E"]' if second else '["D"]'
    return httpx.Response(200,json={'usage':{'cost':0},'choices':[{'message':{'content':answer}}]})
s.ai.transport_client=lambda **kw:httpx.AsyncClient(transport=httpx.MockTransport(intercept),**kw)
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
    assert (await a.get('members')).status_code==403
    # D71-1: activated accounts with legacy expiry timestamps remain active.
    for email, until in [('0@test.org', 1), ('1@test.org', 4102444800)]:
        await s.db.members.update_one({'_id': email}, {'$set': {'until': until}})
    fixture = dict(_id='expired@example.test', org='buyer', role='Analyst',
                   active=True, invite='synthetic', until=1)
    await s.db.members.insert_one(fixture.copy())
    listed = (await admin.get('members')).json()
    assert {x['email']: x['status'] for x in listed} == {
        '0@test.org': 'Active', '1@test.org': 'Active', '2@test.org': 'Active',
        'expired@example.test': 'Expired'}
    assert all('invite' not in x and 'until' not in x for x in listed)
    await s.db.members.delete_one({'_id': fixture['_id']})
    print('D71-1 legacy status and expired invitation passed')
    directory = (await admin.get('members')).json()
    assert len(directory)==3 and all(set(x)=={'email','username','org','role','status'} for x in directory)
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
            if req.url==url+'/study-tools':return await r.fulfill(path='frontend/study-tools.html',content_type='text/html')
            assert req.url.startswith(url+'/api/')
            if req.post_data:assert 'ZZPRIVATE' not in req.post_data
            res=await a.request(req.method,req.url,content=req.post_data,headers={'Content-Type':'application/json'})
            return await r.fulfill(status=res.status_code,body=res.text,content_type='application/json')
        await p.route('**/*',route)
        await p.goto(url+'/study-tools')
        try:
            await p.locator('#consent66').wait_for()
            await p.fill('textarea','Why is survival withheld? ZZPRIVATE')
            async with p.expect_file_chooser() as fc:await p.click('#launch')
            await (await fc.value).set_files('tests/NewStudy.xlsx')
            await p.locator('#localAnswer').wait_for()
            assert len(calls)==2 and 'qwen' in (await p.inner_text('#localAnswer')).lower()
            assert 'Qwen plan · Data quality' in await p.inner_text('#localAnswer')
            await p.locator('#board70').wait_for()
            assert 'Reviewed by Qwen' in await p.inner_text('#timeline70')
            await p.uncheck('#cloud66')
            assert not await p.locator('#board70').count()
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
            assert '4 treatment-emergent' in await p.inner_text('#localAnswer') and len(calls)==2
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
        import io, openpyxl
        w=openpyxl.Workbook()
        events=w.active
        events.title='ADAE'
        events.append(['AETERM','TRTEMFL','USUBJID'])
        people=w.create_sheet('ADSL')
        people.append(['TRT01A','SAFFL','AGE','USUBJID'])
        for i in range(17):
            people.append(['Blue' if i<8 else 'Gold','Y' if i!=16 else 'N',45+i,'S'+str(i)])
        for i in [1,1,3,9,11,14,16]:
            events.append(['Dizziness','Y','S'+str(i)])
        events.append(['Dizziness','N','S4'])
        buf=io.BytesIO()
        w.save(buf)
        await p.reload()
        await p.locator('#consent66').wait_for()
        await p.fill('textarea','How common was dizziness?')
        async with p.expect_file_chooser() as fc:await p.click('#launch')
        await (await fc.value).set_files(dict(name='new.xlsx',mimeType='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',buffer=buf.getvalue()))
        await p.locator('#localAnswer').wait_for()
        text=await p.inner_text('#localAnswer')
        assert '6 treatment-emergent events in 5 of 16' in text and 'Reviewed by Qwen' in await p.inner_text('#timeline70'),text
        assert 'Dizziness' not in str(calls) and len(calls)==4
        print('Generated alternate workbook, reordered columns, repeats and two exclusions passed')
        assert not errors
        os.environ['TL67_KILL_SWITCH']='on'
        panel=await br.new_page()
        panel.set_default_timeout(4000)
        async def admin_route(route):
            req=route.request
            if req.url==url+'/admin':
                return await route.fulfill(path='frontend/index.html',content_type='text/html')
            assert req.url in (url+'/api/triallens/admin',url+'/api/access-mode',url+'/api/me',url+'/api/members',url+'/api/member',url+'/api/audit')
            res=await admin.request(req.method,req.url,content=req.post_data,headers={'Content-Type':'application/json'})
            await route.fulfill(status=res.status_code,body=res.text,content_type='application/json')
        await panel.route('**/*',admin_route)
        await panel.goto(url+'/admin')
        await panel.locator('.account').first.wait_for()
        for width in [390,768,1440]:
            await panel.set_viewport_size(dict(width=width,height=840))
            assert await panel.evaluate('document.documentElement.scrollWidth<=innerWidth')
            if width==768:
                await panel.screenshot(path='/tmp/console71.png')
        await panel.fill('#find','1@test.org')
        assert await panel.locator('.account').count()==1
        await panel.set_viewport_size(dict(width=390,height=844))
        await panel.add_init_script("Object.defineProperty(navigator,'clipboard',{value:{writeText:async t=>{window.copyOK=t===document.querySelector('#credential').value && !!t}}})")
        await panel.reload()
        await panel.locator('.account').first.wait_for()
        await panel.click('#add')
        username=panel.locator('#invite [name=username]')
        assert await username.get_attribute('autocapitalize')=='none'
        for k,vv in dict(org='Test-Org',email='NEW@example.test',username='Bad Name').items():
            await panel.fill('#invite [name='+k+']',vv)
        await panel.click('#apply')
        assert 'without spaces' in await panel.inner_text('#result')
        for width, bad in [(390,'judge@name'),(768,'.judge'),(1440,'ab'),(390,'x'*51)]:
            await panel.set_viewport_size(dict(width=width,height=844))
            await username.fill(bad)
            await panel.click('#apply')
            assert await username.get_attribute('aria-invalid')=='true'
            assert await username.evaluate("e=>e===document.activeElement && !e.validity.patternMismatch")
            error=panel.locator('#result')
            assert '3–50' in await error.inner_text() and 'underscore (_)' in await error.inner_text()
            assert await error.evaluate("e=>getComputedStyle(e).color==='rgb(152, 27, 18)' && e.previousElementSibling.contains(document.activeElement)")
        await username.fill('Judge01.analyst')
        assert not await username.get_attribute('aria-invalid') and not await panel.inner_text('#result')
        print('PASS D71D-1 and D71D-2 inline username errors at 390/768/1440')
        assert await username.input_value()=='judge01.analyst'
        await panel.fill('#invite [name=email]', '0@TEST.ORG')
        await panel.click('#apply')
        assert 'Email already' in await panel.inner_text('#result')
        await panel.fill('#invite [name=email]', 'NEW@example.test')
        panel.on('dialog',lambda d: asyncio.create_task(d.accept()))
        await panel.click('#apply')
        await panel.locator('#secretBox').wait_for()
        assert await panel.evaluate("credential.type==='password' && !!credential.value && !document.body.innerText.includes(credential.value)")
        await panel.click('#toggleSecret')
        assert await panel.evaluate("credential.type==='text'")
        await panel.click('#toggleSecret')
        await panel.click('#copySecret')
        assert await panel.evaluate("window.copyOK && credential.type==='password'")
        await panel.evaluate("() => {navigator.clipboard.writeText=async()=>{throw Error()}}")
        await panel.click('#copySecret')
        assert 'manually' in await panel.inner_text('#copyNote')
        await panel.click('#hideCode')
        await panel.wait_for_function("!document.querySelector('#credential').value")
        await panel.fill('#find','judge01.analyst')
        await panel.locator('.account .pending').wait_for()
        for email,alias,expected in [('NEW@example.test','other','Email'),('other@example.test','Judge01.Analyst','Username')]:
            conflict=await admin.post('member',json=dict(org='other',email=email,username=alias,role='Analyst'))
            assert conflict.status_code==409 and conflict.json()['detail'].startswith(expected)
        await panel.click('#add')
        for k,vv in dict(org='test-org',email='unique@example.test',username='JUDGE01.analyst').items():
            await panel.fill('#invite [name='+k+']',vv)
        await panel.click('#apply')
        assert 'Username already' in await panel.inner_text('#result')
        await panel.click('#closeEditor')
        print('PASS 71D mixed case, validation, duplicate checks, reveal, copy, clipboard denial and clearing')
        await panel.select_option('.account select','Revoke')
        await panel.click('#apply')
        await panel.click('#hideCode')
        await panel.get_by_text('Revoked',exact=True).wait_for()
        await panel.click('[data-view=activity]')
        await panel.locator('#events').get_by_text('membership Revoke',exact=False).wait_for()
        await panel.click('[data-view=settings]')
        await panel.select_option('select[name=model]','qwen/qwen3-32b:free')
        await panel.check('input[name=enabled]')
        await panel.click('#policy button')
        await panel.get_by_text('blocked by the kill switch',exact=False).wait_for()
        assert (await s.ai.load()).revision==1 and len(calls)==4
        print('S68-1 admin refusal visible, no settings change or model request')
        await p.reload()
        await p.locator('#sample').wait_for()
        await p.set_viewport_size(dict(width=1440,height=960))
        await p.screenshot(path=os.path.join(os.getenv('SHOTS','/tmp'),'Workspace70.png'))
        await p.click('#sample')
        await p.locator('#board70').wait_for()
        assert 'no cloud inference' in await p.inner_text('#timeline70') and not await p.locator('#timeline70').get_by_text('Reviewed by Qwen').count()
        assert '6/10' in await p.inner_text('#bars70')
        await p.screenshot(path=os.path.join(os.getenv('SHOTS','/tmp'),'Dashboard70.png'))
        await p.click('#count70')
        await p.locator('#bars70 button').nth(1).click()
        assert 'Violet · 4 of 10' in await p.inner_text('#insight70')
        await p.click('#rate70')
        assert await p.locator('#bars70 button').nth(1).get_attribute('aria-pressed')=='true'
        await p.click('#insight70 button')
        assert 'ADAE!' in await p.inner_text('#inside') and 'ADSL!' in await p.inner_text('#inside')
        await p.click('#close')
        await p.click('#math70')
        assert (await p.inner_text('#inside')).count('How the count was built') == 1
        assert '13' in await p.inner_text('#inside') or '3 repeats' in await p.inner_text('#inside')
        await p.click('#close')
        for width in [1440,1024,768,390,320]:
            await p.set_viewport_size(dict(width=width,height=860))
            await p.evaluate("document.getElementById('answer').scrollIntoView()")
            assert await p.evaluate('document.body.scrollWidth<=innerWidth'),width
            if width in [390,768]:await p.screenshot(path=os.path.join(os.getenv('SHOTS','/tmp'),f'Dashboard70-{width}.png'))
        await p.reload()
        await p.click('#challenge')
        await p.locator('#repair').wait_for()
        assert not await p.locator('#board70').count()
        assert not errors,errors
        os.environ['TL67_KILL_SWITCH']='off'
        print('Stage 70 activity, units, selected arm, trace, layouts and duplicate hold passed')
        await br.close()
        print('Tenant isolation, self-approval refusal, altered digest, replay, independent review and browser export passed')
    os.environ['TL68_OPENROUTER_KEY']='fake'
    os.environ['TL68_VERIFIED_FREE_MODEL']='qwen/qwen3-32b:free'
    v.update(revision=1,model='qwen/qwen3-32b:free',minute=15,daily=15)
    assert (await admin.post('triallens/admin',json=v)).status_code==200
    payload={'concepts':[1,2],'revision':2}
    assert (await a.post('triallens/plan',json=payload)).json()['tools']==['D','E']
    original_transport=s.ai.transport_client
    for field in ('','"usage":null,','"usage":{},','"usage":{"cost":null},','"usage":{"cost":false},','"usage":{"cost":"0"},','"usage":{"cost":1e-500},','"usage":{"cost":0.02},','"usage":{"cost":-1},'):
        def invalid_cost(req):
            return httpx.Response(200,content='{'+field+'"choices":[{"message":{"content":"[]"}}]}')
        s.ai.transport_client=lambda **kw:httpx.AsyncClient(transport=httpx.MockTransport(invalid_cost),**kw)
        try:
            await s.ai.provider(await s.ai.load(),[1])
        except ValueError:
            continue
        raise AssertionError(field)
    s.ai.transport_client=original_transport
    print('S68-2 explicit zero accepted, nine ambiguous or nonzero replies refused')
    assert not s.ai.ready('qwen/qwen3-32b')
    assert (await a.post('triallens/plan',json=dict(payload,concepts=[999]))).status_code==400
    assert (await a.post('triallens/plan',json=dict(payload,revision=1))).status_code==409
    for bad in ('["A","A"]','["upload"]','garbage','["B","C","D"]'):
        async def malformed(*args):
            return bad
        s.ai.provider=malformed
        assert (await a.post('triallens/plan',json=payload)).status_code==503
    async def stop(*args):
        os.environ['TL67_KILL_SWITCH']='on'
        return '["B"]'
    s.ai.provider=stop
    assert (await a.post('triallens/plan',json=payload)).status_code==409
    assert (await a.post('triallens/plan',json=payload)).status_code==409
    os.environ['TL67_KILL_SWITCH']='off'
    v.update(revision=2,daily=1)
    assert (await admin.post('triallens/admin',json=v)).status_code==200
    assert (await a.post('triallens/plan',json=dict(payload,revision=3))).status_code==429
    print('Both intercepted routes, plan review, privacy, invalid outputs, stale policy, kill switch and quota passed')
asyncio.run(main())
