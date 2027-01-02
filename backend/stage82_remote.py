"""Same-origin Judges gateway; Studio executes every governed capability remotely."""
import base64, json, os
from urllib.parse import urlsplit
import httpx
from fastapi import APIRouter, Depends, HTTPException, Request
from security import Audit, current_identity, eat_mode
import triallens66 as ai
import stage82_protocol as proto
from stage81_catalog import CATALOG
router=APIRouter(prefix='/api/triallens/stage82')
def role(user):
    if user.role!='Analyst' or not os.getenv('TL82_ORG') or user.org!=os.getenv('TL82_ORG'):
        raise HTTPException(403,'Assigned championship analyst required')

def config():
    if os.getenv('TL82_ENABLED')!='preview' or not eat_mode():raise ValueError('ISOLATED_PREVIEW_REQUIRED')
    origin=os.environ['TL82_STUDIO_ORIGIN']
    u=urlsplit(origin)
    if u.scheme!='https' or not u.hostname or u.username or u.password or u.query or u.fragment or u.path or u.port not in (None,443):
        raise ValueError('APPROVED_STUDIO_HTTPS_ORIGIN_REQUIRED')
    key=proto.secret('TL82_REQUEST_KEY');reply=proto.secret('TL82_RESPONSE_KEY')
    if key==reply:raise ValueError('SEPARATE_DIRECTIONAL_KEYS_REQUIRED')
    return origin,key,reply

async def call(action,payload):
    origin,key,reply=config()
    path='/api/internal/triallens82/'+action
    body=proto.encode(payload)
    if len(body)>proto.MAX_BODY:raise ValueError('REQUEST_LIMIT')
    h=proto.headers(key,path,body);nonce=h['X-TL82-Nonce']
    async with httpx.AsyncClient(timeout=httpx.Timeout(95,connect=10),follow_redirects=False,trust_env=False) as client:
        async with client.stream('POST',origin+path,headers=h,content=body) as response:
            if response.status_code!=200:raise ValueError('STUDIO_REQUEST_REFUSED')
            rb=bytearray()
            async for chunk in response.aiter_bytes():
                rb.extend(chunk)
                if len(rb)>proto.MAX_RESULT:raise ValueError('RESPONSE_LIMIT')
            import hmac
            if not hmac.compare_digest(response.headers.get('X-TL82-Signature',''),proto.response_sig(reply,path,nonce,bytes(rb))):
                raise ValueError('INVALID_STUDIO_RECEIPT')
    result=json.loads(rb)
    if not isinstance(result,dict):raise ValueError('INVALID_STUDIO_RESPONSE')
    if action=='run':
        if result.get('correlation_id')!=nonce or result.get('scenario')!=payload['scenario'] or result.get('workbook_sha256')!=proto.digest(base64.b64decode(payload['workbook'],validate=True)):
            raise ValueError('STUDIO_CORRELATION_MISMATCH')
        if 'workspace' in payload and result.get('workspace') != payload['workspace']:
            raise ValueError('WORKSPACE_RECEIPT_MISMATCH')
        if result.get('state') not in ('BLOCK','HOLD','DRAFT_READY'):raise ValueError('INVALID_STUDIO_OUTCOME')
        if result['state']=='BLOCK' and not any(x.get('tool_id')=='triallens.protected_action' and x.get('status')=='DENIED' and x.get('decision')=='DENY' and any(p.get('effect')=='DENY' for p in x.get('policy_version',[])) for x in result.get('trace',[])):
            raise ValueError('NO_RECORDED_POLICY_DENIAL')
        if result.get('results') and not result.get('model',{}).get('response_id'):raise ValueError('NO_LIVE_MODEL_RECEIPT')
    if action=='run' and payload.get('scenario')=='agentic_investigation' and result['state']=='DRAFT_READY':
        from stage88_receipt import verify
        verify(result)
    return result

@router.get('/investigator/status')
async def investigator_status(user=Depends(current_identity)):
    role(user)
    try:
        if os.getenv('TL88_INVESTIGATOR_ENABLED')!='preview':
            raise ValueError('NOT_ENABLED')
        r=await call('status',{'trial_org':user.org,'scenario':'agentic_investigation'})
        configured=(r.get('configured') is True and r.get('feature')=='agentic_investigation'
                    and type(r.get('remaining_attempts')) is int and r['remaining_attempts']>=2
                    and r.get('model')=='gpt-5.4-mini')
        reason=r.get('reason','STUDIO_UNAVAILABLE') if not configured else 'STUDIO_READY_NOT_CERTIFIED'
    except Exception:
        configured=False;reason='INVESTIGATOR_REMOTE_CONFIGURATION_UNAVAILABLE';r={}
    return ai.out({'configured':configured,'feature':'agentic_investigation','reason':reason,
                   'model':r.get('model') if configured else None,
                   'published_version':r.get('published_version') if configured else None,
                   'remaining_attempts':r.get('remaining_attempts') if configured else None,
                   'mode':'live-only','certified':False,'governance_engine':'ARGOV Studio'})

@router.get('/status')
async def status(user=Depends(current_identity)):
    role(user)
    try:
        r=await call('status',{'trial_org':user.org})
        configured=r.get('configured') is True;reason=r.get('reason','STUDIO_UNAVAILABLE')
    except Exception:configured=False;reason='STUDIO_REMOTE_CONFIGURATION_UNAVAILABLE'
    return ai.out({'configured':configured,'workspace_version':r.get('workspace_version') if configured else None,
                   'published_version':r.get('published_version') if configured else None,
                   'model':r.get('model') if configured else None,'reason':reason,'mode':'live-only','certified':False,'catalog':CATALOG,'governance_engine':'ARGOV Studio'})

@router.post('/run')
async def run(request:Request,user=Depends(current_identity)):
    role(user)
    try:config()
    except Exception:raise HTTPException(409,'Stage 82 isolated runtime not enabled') from None
    a=await ai.read(request,proto.MAX_BODY)
    if (not isinstance(a,dict) or not {'scenario','event_term','workbook','synthetic_consent','model_consent'}<=set(a)
            or set(a)-{'scenario','event_term','workbook','synthetic_consent','model_consent','mapping','alignment','revised_workbook','workspace'}
            or not isinstance(a['scenario'],str) or (a['scenario'] not in CATALOG and a['scenario']!='agentic_investigation') or a['synthetic_consent'] is not True or a['model_consent'] is not True):
        raise HTTPException(400,'Explicit authorization and registered investigation required')
    if a['scenario']=='agentic_investigation':
        if os.getenv('TL88_INVESTIGATOR_ENABLED')!='preview':
            raise HTTPException(409,'Agentic investigation is not released')
        if set(a)!={'scenario','event_term','workbook','synthetic_consent','model_consent'} or a['event_term']!='':
            raise HTTPException(400,'Unsupported investigator scope')
    try:
        raw=base64.b64decode(a['workbook'],validate=True)
        if not 0<len(raw)<=2_000_000:raise ValueError()
        if 'revised_workbook' in a:
            if a['scenario']!='compare' or not 0<len(base64.b64decode(a['revised_workbook'],validate=True))<=2_000_000:raise ValueError()
    except (ValueError,TypeError):raise HTTPException(400,'Invalid workbook') from None
    await Audit.log(user.org,user.email,'stage82 started','live-studio')
    try:r=await call('run',{**a,'trial_org':user.org})
    except Exception:
        raise HTTPException(503,'Actual Studio outcome unavailable; no results released. Do not retry automatically.') from None
    # Verify active identity again before releasing results.
    latest=await current_identity(request)
    if latest.email!=user.email or latest.org!=user.org or latest.role!='Analyst':raise HTTPException(403,'Session changed')
    await Audit.log(user.org,user.email,'stage82 outcome',r['state']+' '+r['correlation_id'])
    if r['state']!='DRAFT_READY':
        # Defence in depth during a rolling upgrade from Studio 83.
        r['results']={}
        r['followups']=[]
        r.pop('review_ticket',None)
    if 'workspace' in a and r['state']=='DRAFT_READY':
        import review83
        try:
            r['review_ticket']=review83.seal(r,latest,a['event_term'])
        except (KeyError,ValueError,TypeError,AttributeError):
            raise HTTPException(503,'Incomplete Studio draft. Findings withheld.') from None
    return ai.out(r)


@router.post('/review')
async def handoff(request:Request,user=Depends(current_identity)):
    import review83
    role(user)
    try: config()
    except Exception: raise HTTPException(409,'Preview integration unavailable') from None
    return ai.out(await review83.submit(await ai.read(request,300000),user))
