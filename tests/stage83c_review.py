"""Offline TrialLens. Use the real queue routes, disposable Mongo mock and fixture identities."""
import asyncio, base64, hashlib, os, sys, uuid
from pathlib import Path
from types import SimpleNamespace as NS
from unittest.mock import patch
from cryptography.fernet import Fernet
import httpx
from mongomock_motor import AsyncMongoMockClient

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'backend'))
ORIGIN='https://trial.invalid'
os.environ.update(MONGO_URL='mongodb://localhost', DB_NAME='fake', TL82_ORG='lab',
                  TL67_PUBLIC_ORIGIN=ORIGIN, TL67_EVIDENCE_KEY=Fernet.generate_key().decode(),
                  TL67_REPORT_DAYS='7', TL67_KILL_SWITCH='on')
import server, security, review83, stage82_remote as gateway
db=security.db=server.db=server.ai.db=AsyncMongoMockClient().test
actor=NS(org='lab',role='Analyst',email='analyst@example.invalid')
server.app.dependency_overrides[security.current_identity]=lambda: actor
async def current(req):return actor
gateway.current_identity=current
gateway.config=lambda:None
raw=b'synthetic fixture only'
request=dict(workbook=base64.b64encode(raw).decode(),scenario='safety',event_term='',
             synthetic_consent=True,model_consent=True,workspace=dict(view='overview',context='guided'))
state='DRAFT_READY'
async def studio(action,payload):
    assert action=='run' and payload['trial_org']=='lab'
    return dict(state=state,scenario='safety',workspace=request['workspace'],correlation_id=str(uuid.uuid4()),
                workbook_sha256=hashlib.sha256(raw).hexdigest(),
                model=dict(model='test',response_id='fixture',usage_event_id='meter',total_tokens=3,plan=['safety']),
                results={'safety':dict(view='overview',verified=True,participants=3,denominator=12,repeat_events=1)},
                followups=[dict(tool='repeat_verification',verified=True)],
                trace=[dict(tool_id='triallens.'+name,status='COMPLETED',decision='ALLOW',attempt_id='fake',
                            policy_version=[dict(id='test',version=1)]) for name in ('ingest','plan','safety','repeat_verification')])
gateway.call=studio

async def test():
    global state
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=server.app),base_url=ORIGIN+'/api/',
                                 headers={'origin':ORIGIN}) as c:
        async def run():
            r=await c.post('triallens/stage82/run',json=request)
            assert r.status_code==200,r.status_code
            return r.json()
        async def submit(data):
            return await c.post('triallens/stage82/review',json=data)
        for state in ('HOLD','BLOCK'):
            r=await run()
            assert 'review_ticket' not in r and not r['results'] and not r['followups']
        state='DRAFT_READY'
        for outcome in ('Approved','Rejected'):
            actor.role='Analyst'
            actor.email='analyst@example.invalid'
            r=await run()
            token=r['review_ticket']
            data={'ticket':token}
            assert (await submit(dict(data,text='changed'))).status_code==403
            assert (await submit({'ticket':'bad'+token})).status_code==409
            with patch.object(review83,'TTL',-1):
                assert (await submit(data)).status_code==409
            actor.email='other@example.invalid'
            assert (await submit(data)).status_code==409
            actor.email='analyst@example.invalid'
            actor.org='other'
            assert (await submit(data)).status_code==403
            actor.org='lab'
            sent=await submit(data)
            assert sent.status_code==200 and sent.json()['state']=='Pending'
            assert (await submit(data)).status_code==409
            key='studio-'+r['correlation_id']
            path='reports/'+key
            assert sent.json()['id']==key
            decision=dict(sha=sent.json()['sha'],state=outcome)
            assert (await c.post(path,json=decision)).status_code==403
            actor.role='Owner'
            assert (await c.post(path,json=decision)).status_code==409
            actor.role='Reviewer'
            actor.email='reviewer@example.invalid'
            actor.org='other'
            assert (await c.get(path)).status_code==403
            assert (await c.post(path,json=decision)).status_code==409
            actor.org='lab'
            entry=(await c.get(path)).json()
            assert r['correlation_id'] in entry['text'] and token not in entry['text']
            assert (await c.get(path+'?download=true')).status_code==403
            assert (await c.post(path,json=dict(decision,sha='altered'))).status_code==409
            assert (await c.post(path,json=decision)).status_code==200
            assert (await c.post(path,json=decision)).status_code==409
            saved=(await c.get(path)).json()
            assert saved['state']==outcome and saved['reviewer']==actor.email and saved['decided']
            assert (await c.get(path+'?download=true')).status_code==(200 if outcome=='Approved' else 403)
            assert await db.audit.count_documents({'event':outcome,'detail':key+' '+entry['sha']})==1
        assert await db.reports.count_documents({})==2
        print('PASS encrypted draft handoff, expiry, identity, tenant, duplicate, altered digest, self-review, finality, audit and export gates')
asyncio.run(test())
