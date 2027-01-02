"""Local test ONLY. No deployed service, owner, policy or provider is represented.
Run from a temporary lab with both branches. Route fixtures never go to a network.
"""
import openpyxl
import sys, json, os, base64, secrets, asyncio, subprocess, uuid
from types import SimpleNamespace as NS
from pathlib import Path
from unittest.mock import MagicMock,patch
from playwright.async_api import async_playwright
from importlib.util import spec_from_file_location,module_from_spec

studio,trial,original,revised,other=map(Path,sys.argv[1:6])
sys.path.insert(0,str(studio/'backend'))
sys.path.insert(1,str(trial/'backend'))
def module(name,path):
    spec=spec_from_file_location(name,path)
    mod=module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod
# Imports for identity, metering and audit are inert in this isolated adapter.
# No credentials are read. Real worksheet processing, plan scope and both request
# protocols run; governance decisions, receipts and HTTP are test doubles.
with patch.dict(sys.modules,{k:MagicMock() for k in ('core','core.authz','core.db','triallens82.atlas_scope','triallens82.championship_recovery','security','triallens66')}):
    import triallens82
    triallens82.championship_recovery=MagicMock()
    service=module('service',studio/'backend/routes/stage82_service.py')
    gateway=module('gateway',trial/'backend/stage82_remote.py')
from triallens82.safety83 import plan_ids

from cryptography.fernet import Fernet
with patch.dict(sys.modules, {'security': NS(env={'TL67_EVIDENCE_KEY':Fernet.generate_key()})}):
    handoff=module('handoff',trial/'backend/review83.py')
lab=None
if len(sys.argv)>6:
    lab=subprocess.Popen(['node',sys.argv[6],sys.argv[7]],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True)
posted=[]
calls=[]
class Fixture:
    def __init__(self,cfg,nonce,db): self.trace=[]
    async def init(self):pass
    async def invoke(self,name,payload,fn):
        blocked=name=='triallens.protected_action'
        self.trace.append(dict(attempt_id='test-only',tool_id=name,status='DENIED' if blocked else 'COMPLETED',
                         decision='DENY' if blocked else 'ALLOW',policy_version=[dict(id='fixture',effect='DENY' if blocked else 'ALLOW')]))
        if blocked:raise service.Block('TEST_POLICY_DENIAL')
        result,_=await fn({})
        return result
    async def plan(self,ctx,required,optional):
        calls.append((required,optional))
        if lab:
            lab.stdin.write(json.dumps(dict(required=required,optional=optional))+'\n')
            lab.stdin.flush()
            reply=json.loads(lab.stdout.readline())
            print('LOCAL QWEN',reply,flush=True)
        else:reply={'plan':required}
        p=plan_ids(reply,required,optional)
        return dict(plan=p,model=reported,configured_model='gpt-5.4-mini',response_id='test-only',usage_event_id='test-only',total_tokens=1),None
service.Runtime=Fixture
reqkey,respkey=secrets.token_bytes(32),secrets.token_bytes(32)
gateway.config=lambda:('https://studio.invalid',reqkey,respkey)
class Transport:
    def __init__(self,*a,**kw):pass
    def stream(self,method,url,headers,content):
        self.path=url.split('.invalid')[1]
        self.nonce=service.proto.verify(reqkey,self.path,headers,content)
        self.req=json.loads(content)
        return self
    async def __aenter__(self):return self
    async def __aexit__(self,*a):pass
    status_code=200
    headers={}
    async def aiter_bytes(self):
        x=await service.execute({'TRIAL_ORG':'test'},self.nonce,self.req,object())
        raw=service.proto.encode(x)
        self.headers={'X-TL82-Signature':service.proto.response_sig(respkey,self.path,self.nonce,raw)}
        yield raw
gateway.httpx=NS(AsyncClient=Transport,Timeout=lambda *a,**k:None)
async def main():
    global bad_receipt,reported
    reported="gpt-5.4-mini"
    bad_receipt=False
    async with async_playwright() as p:
        b=await p.chromium.launch(executable_path=os.getenv('CHROMIUM','/usr/bin/chromium'),args=['--no-sandbox','--disable-gpu'])
        page=await b.new_page(viewport={'width':1440,'height':960})
        errors=[]
        page.on('pageerror',lambda e:errors.append(str(e)))
        page.set_default_timeout(18000)
        async def handler(route):
            req=route.request
            if req.url=='https://trial.invalid/workspace':
                return await route.fulfill(content_type='text/html',body=(trial/'frontend/build/workspace.html').read_text())
            if req.url=='https://trial.invalid/api/me':
                return await route.fulfill(json={'org':'test','role':'Analyst','email':'test@example.invalid'})
            if req.url=='https://trial.invalid/api/triallens/stage82/status':
                return await route.fulfill(json={'configured':True,'workspace_version':83,'published_version':'TEST','model':'gpt-5.4-mini'})
            if req.url=='https://trial.invalid/api/triallens/stage82/run':
                a=req.post_data_json
                assert a['synthetic_consent'] and a['model_consent'] and 'question' not in a
                posted.append(a['scenario'])
                x=await gateway.call('run',dict(a,trial_org='test'))
                if bad_receipt:x['model']=None
                if x['state']=='DRAFT_READY' and not bad_receipt:
                    x['review_ticket']=handoff.seal(x,NS(email='analyst@test.invalid',org='test'),a['event_term'])
                return await route.fulfill(json=x)
            if req.url=='https://trial.invalid/api/triallens/stage82/review':
                assert set(req.post_data_json)=={'ticket'}
                rid=json.loads(handoff.vault().decrypt(req.post_data_json['ticket'].encode()))['correlation']
                return await route.fulfill(json={'id':'studio-'+rid,'state':'Pending'})
            errors.append('unexpected network request')
            await route.abort()
        await page.route('**/*',handler)
        await page.goto('https://trial.invalid/workspace')
        await page.get_by_text('Studio connected',exact=False).first.wait_for()
        async def click(s):await page.locator(s).first.click()
        async def run(expected):
            await click('#go')
            assert await page.is_disabled('#confirm')
            await click('#consent')
            assert await page.is_disabled('#confirm')
            await click('#cost')
            await click('#confirm')
            await page.wait_for_selector('#go:enabled')
            result=await page.evaluate('current')
            if expected:
                assert result and result['state']==expected,(expected,result,await page.inner_text('#result'))
            return result
        await page.set_input_files('#file',original)
        assert not posted
        assert 'Investigation Settings' in await page.inner_text('#buildBtn')
        assert 'Agent Builder' not in await page.inner_text('body')
        await click('#agentDetails')
        assert 'Version TEST' in await page.inner_text('#body') and 'No current investigation receipt' in await page.inner_text('#body')
        assert not await page.locator('#body input,#body select,#body a').count()
        await page.keyboard.press('Escape')
        await click('#buildBtn')
        await page.select_option('#context','focused')
        await page.get_by_text('Cancel',exact=True).click()
        assert await page.evaluate("context==='guided'")
        await click('#buildBtn')
        await click('#check-verify');await click('#save')
        assert await page.is_disabled('#go') and not posted and 'HOLD' in await page.inner_text('#gov')
        await click('#buildBtn');await click('#check-verify');await click('#save')
        x=await run('DRAFT_READY')
        assert x['results']['safety']['participants']==42 and '73.7%' in await page.inner_text('#result')
        nposted=len(posted)
        for w in (1440,1024,820,768,390,320):
            await page.set_viewport_size({'width':w,'height':960})
            await page.wait_for_timeout(80)
            assert await page.evaluate('document.body.scrollWidth<=innerWidth'),w
            await page.screenshot(path=f'lab-{w}.png',full_page=True)
            for selector,title in [('#agentDetails','Agent Details'),('#buildBtn','Investigation Settings')]:
                await click(selector)
                assert await page.inner_text('#dialogtitle')==title
                assert await page.evaluate("el('sheet').scrollWidth<=el('sheet').clientWidth"),(w,title)
                if selector=='#agentDetails':
                    assert 'Received' in await page.inner_text('#body') and 'gpt-5.4-mini' in await page.inner_text('#body')
                await page.screenshot(path=f'lab-{w}-{title.split()[0]}.png')
                await page.keyboard.press('Escape')
        await click('#buildBtn')
        await click('#save')
        assert len(posted)==nposted and await page.evaluate("current.state==='DRAFT_READY'")
        await page.set_viewport_size({'width':1440,'height':960})
        before=len(calls)
        await page.get_by_text('Submit for Independent Review',exact=True).first.click()
        await click('#sendReview')
        await page.get_by_text('Submitted · Pending independent review').wait_for()
        assert len(calls)==before
        assert 'View review status' in await page.inner_text('#gov')
        await page.keyboard.press('Escape')
        for i in range(6):
            await page.locator('.step').nth(i).click()
            assert await page.is_visible('dialog')
            await page.keyboard.press('Escape')
        await click('#result .ghost')
        assert 'ADAE' in await page.inner_text('#body')
        await page.keyboard.press('Escape')
        for i,expected in [(1,42),(2,21),(3,21),(4,26)]:
            await page.locator('#shortcuts button').nth(i).click()
            assert '73.7%' not in await page.inner_text('#result')
            x=await run('DRAFT_READY')
            assert x['results'][x['scenario']]['participants']==expected
        await page.set_input_files('#file',revised)
        await page.fill('#question','How many participants reported nausea?')
        x=await run('DRAFT_READY')
        assert x['results']['event_count']['participants']==15
        await click('#buildBtn')
        await page.select_option('#context','review')
        await click('#save')
        x=await run('HOLD')
        assert x['results']=={} and x['followups']==[] and 'review_ticket' not in x
        assert x['reason']=='QUALITY_REVIEW_REQUIRED' and '15 of' not in await page.inner_text('#result')
        await click('#agentDetails')
        assert 'HOLD' in await page.inner_text('#body')
        await page.keyboard.press('Escape')
        await page.fill('#question','Recommend a treatment')
        count=len(posted)
        await click('#go')
        assert len(posted)==count
        await click('#agentDetails')
        assert 'No current investigation receipt' in await page.inner_text('#body')
        await page.keyboard.press('Escape')
        await page.get_by_text('Test Governance',exact=True).click()
        assert 'No model call' in await page.inner_text('#body')
        await page.keyboard.press('Escape')
        count=len(calls)
        x=await run('BLOCK')
        assert not x['results'] and not x['model'] and count==len(calls)
        await click('#agentDetails')
        assert 'BLOCK' in await page.inner_text('#body') and 'No receipt' in await page.inner_text('#body')
        await page.keyboard.press('Escape')
        await page.set_input_files('#file',other)
        await click('#buildBtn');await page.select_option('#context','guided');await click('#save')
        await page.fill('#question','How many participants reported headache?')
        x=await run('DRAFT_READY')
        assert x['results']['event_count']['participants']==3
        reported='gpt-5.4-mini-2026-03-17'
        await run('DRAFT_READY')
        await click('#agentDetails')
        details=await page.inner_text('#body')
        assert 'Configured model' in details and 'Reported model' in details and reported in details
        await page.keyboard.press('Escape')
        assert await page.evaluate("""() => {
            const a='gpt-5.4-mini', s=a+'-2026-03-17'
            return compatibleReceipt(a,{model:a}) && !compatibleReceipt(a,{model:s}) &&
                !compatibleReceipt(a,{model:s,configured_model:'other'}) &&
                !compatibleReceipt('other',{model:a,configured_model:a})
        }""")
        for reported in ('gpt-5.4-mini-2026-03-18','gpt-5.4-nano','gpt-5.4-mini '):
            assert not await run(None)
            assert 'No verified result' in await page.inner_text('#result')
        bad_receipt=True
        assert not await run(None)
        assert 'No verified result' in await page.inner_text('#result')
        await click('#clear')
        assert await page.evaluate('!current && !file && !runs.length')
        assert not errors,errors
        print('PASS local browser integration, 6 widths,',len(posted),'requests,',len(calls),'planner calls, policy and provider receipts simulated')
        await b.close()
try: asyncio.run(main())
finally:
    if lab:lab.terminate()
