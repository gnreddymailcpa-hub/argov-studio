"""Isolated preview simulator. No credentials or live inference."""
import asyncio,os,json,httpx
from types import SimpleNamespace
from mongomock_motor import AsyncMongoMockClient
from cryptography.fernet import Fernet
url='https://test.preview.emergentagent.com'
os.environ.update(MONGO_URL='mongodb://localhost',DB_NAME='test',TL67_PUBLIC_ORIGIN=url,TL67_EVIDENCE_KEY=Fernet.generate_key().decode(),TL67_ADMIN_EMAIL='admin@test.org',TL67_ADMIN_PASSWORD='synthetic-test-only',TL79_PAID='preview',TL79_ORG='lab',TL79_OPENAI_KEY='fake',TL67_KILL_SWITCH='off')
import server as s,security
ai=s.ai
s.db=security.db=ai.db=AsyncMongoMockClient().test
s.app.dependency_overrides[ai.current_identity]=lambda:SimpleNamespace(role='Analyst',org='lab',email='test@example.invalid')
calls=[]
def provider(req):
    body=json.loads(req.content)
    tasks=json.loads(body['messages'][1]['content'])
    assert tasks==dict(tasks=['quality','safety'],ordered=True)
    calls.append(body)
    plan=tasks['tasks'] if len(calls)!=2 else ['approve']
    return httpx.Response(200,json=dict(usage=dict(total_tokens=80),choices=[dict(finish_reason='stop',message=dict(content=json.dumps(dict(plan=plan))))]))
ai.transport_client=lambda **kw:httpx.AsyncClient(transport=httpx.MockTransport(provider))
async def run():
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=s.app),base_url=url,headers={'origin':url}) as c:
        async def post(**extra):
            return await c.post('/api/triallens/plan79',json=dict(dict(tasks=['quality','safety'],ordered=True,consent=True),**extra))
        for extra in [dict(tasks=['delete']),dict(raw='private'),dict(consent=False)]:
            assert (await post(**extra)).status_code==400
        os.environ['TL67_KILL_SWITCH']='on'
        assert (await post()).status_code==409 and not calls
        os.environ['TL67_KILL_SWITCH']='off'
        assert (await post()).json()['tokens']==80
        assert (await post()).json()['fallback']
        for i in range(8):assert (await post()).status_code==200
        assert (await post()).status_code==429 and len(calls)==10
        print('PASS mock gateway, privacy, scope, consent, kill switch, rejection, cap')
asyncio.run(run())
