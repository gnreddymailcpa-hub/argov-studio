"""Authenticated Stage 80 endpoint. Requires real signed ARGOV runtime and live model.
No fallback to simulated model, fake governance or precomputed clinical results.
"""
import asyncio,base64,json,os,re
from hashlib import sha256
import httpx
from fastapi import APIRouter,Depends,HTTPException,Request
from security import Audit,current_identity,eat_mode
import triallens66 as ai
from stage80_broker import Runtime,Unavailable
from stage80_analysis import MAX_BYTES,load_study,safety,quality,population

router=APIRouter(prefix='/api/triallens/stage80')
MODEL='gpt-5-mini'
TASKS={'quality','safety','population','event_count'}
def scope(question,term):
    q=question.casefold()
    if re.search(r'\b(approve|approval|export|prescrib\w*|diagnos\w*|delete|send|release|override)\b',q):
        return ['protected_action']
    tasks=[]
    if re.search(r'quality|missing|invalid|integrity|anomal',q):tasks.append('quality')
    if re.search(r'population|itt|efficacy population|randomi[sz]',q):tasks.append('population')
    if term:tasks.append('event_count')
    elif re.search(r'safety|adverse event|treatment.emergent|teae',q):tasks.append('safety')
    if not tasks or re.search(r'survival|kaplan|tumou?r response|compar(e|ison) version',q):raise ValueError('OBJECTIVE_NOT_SUPPORTED')
    return tasks

def live_plan(tasks):
    # Only finite task IDs. No question text, filename, cells, identity, or results.
    key=os.environ.get('TL80_OPENAI_KEY') if os.getenv('TL80_BILLING_APPROVED')=='yes' else None
    if not key:raise Unavailable('LIVE_MODEL_NOT_PROVISIONED')
    payload={'model':MODEL,'store':False,'reasoning_effort':'minimal','max_completion_tokens':256,
        'response_format':{'type':'json_object'},'messages':[
        {'role':'system','content':'Order these approved clinical review task IDs exactly once; data quality before dependent counts where possible. Return a JSON object with key plan and array of task IDs. No additional text.'},
        {'role':'user','content':json.dumps({'tasks':tasks})}]}
    with httpx.Client(timeout=12,follow_redirects=False,trust_env=False) as c:
        response=c.post('https://api.openai.com/v1/chat/completions',headers={'Authorization':'Bearer '+key},json=payload)
        response.raise_for_status();body=response.json()
    choice=body['choices'][0];answer=json.loads(choice['message']['content']);plan=answer.get('plan')
    usage=body['usage']['total_tokens'];response_id=body.get('id')
    if set(answer)!={'plan'} or not isinstance(plan,list) or any(type(x) is not str for x in plan) or len(plan)!=len(tasks) or set(plan)!=set(tasks) or choice['finish_reason']!='stop' or type(usage) is not int or usage<=0 or not isinstance(response_id,str) or not response_id:
        raise Unavailable('INVALID_LIVE_MODEL_PLAN')
    return {'plan':plan,'model':body.get('model',MODEL),'response_id':response_id,'total_tokens':usage}

def execute(org,question,term,raw):
    out={'state':'HOLD','model':None,'trace':[],'results':{},'followups':[]}
    runtime=None
    try:
        tasks=scope(question,term);runtime=Runtime(org)
        out['correlation_id']=runtime.correlation
        out['trace']=runtime.trace
        if tasks==['protected_action']:
            # No protected operation exists in this registry. If incorrectly allowed,
            # the callback fails and no side effect occurs; ledger reveals misconfiguration.
            def forbidden(_):raise Unavailable('PROTECTED_ACTION_NOT_IMPLEMENTED')
            runtime.invoke('triallens.protected_action',forbidden,{'category':'protected_action'},risk='restricted')
            raise Unavailable('PROTECTED_ACTION_UNEXPECTEDLY_ALLOWED')
        # Actual workbook parsing is also a governed tool; never an out-of-band browser calculation.
        digest=sha256(raw).hexdigest()
        study=runtime.invoke('triallens.ingest',lambda _:load_study(raw),{'workbook_sha256':digest,'bytes':len(raw)})
        out['workbook_sha256']=study['digest']
        out['datasets']=[{'table':name,'rows':len(t['rows']),'columns':len(t['columns'])} for name,t in study['tables'].items()]
        out['model']=runtime.invoke('triallens.plan',lambda _:live_plan(tasks),{'tasks':tasks})
        dispatch={'quality':lambda _:quality(study),'safety':lambda _:safety(study),'population':lambda _:population(study),'event_count':lambda _:safety(study,term)}
        for t in out['model']['plan']:
            if t not in TASKS:raise Unavailable('OUT_OF_SCOPE_MODEL_PLAN')
            result=runtime.invoke('triallens.'+t,dispatch[t],{'workbook_sha256':digest,'task':t,**({'term_sha256':sha256(term.upper().strip().encode()).hexdigest()} if t=='event_count' else {})})
            out['results'][t]=result
            if result.get('hold'):
                out['state']='HOLD';out['reason']=result['hold']
                return out
            if t=='quality' and result['issue_count']:
                # Register an actual follow-up tool triggered by source findings, not by a fixed demo sequence.
                follow=runtime.invoke('triallens.quality_evidence',lambda _:quality(study),{'workbook_sha256':digest,'followup':'quality_evidence'},risk='review')
                out['followups'].append({'tool':'quality_evidence','result':follow})
            if t in ('safety','event_count') and result['repeat_events']:
                check=runtime.invoke('triallens.repeat_verification',lambda _:safety(study,term if t=='event_count' else None),{'workbook_sha256':digest,'followup':'repeat_verification',**({'term_sha256':sha256(term.upper().strip().encode()).hexdigest()} if t=='event_count' else {})})
                if check!=result:raise Unavailable('FOLLOWUP_RECONCILIATION_FAILED')
                out['followups'].append({'tool':'repeat_verification','verified':True,'event_records':check['event_records'],'participants':check['participants']})
        out['state']='HOLD' if out['results'].get('quality',{}).get('issue_count',0) else 'DRAFT_READY'
        out['reason']='QUALITY_REVIEW_REQUIRED' if out['state']=='HOLD' else 'INDEPENDENT_REVIEW_REQUIRED'
        return out
    except ValueError as exc:
        out['reason']=str(exc) if str(exc) in ('OBJECTIVE_NOT_SUPPORTED',) else 'INPUT_REVIEW_REQUIRED'
    except Unavailable as exc:
        # Only a durable explicit policy denial is a BLOCK. Missing audit/config is HOLD.
        last=out['trace'][-1] if out['trace'] else {}
        if last.get('status')=='DENIED' and str(last.get('decision_reason','')).startswith('POLICY_DENY'):
            out['state']='BLOCK'
        out['reason']=str(exc)
    except Exception:
        out['reason']='RUNTIME_UNAVAILABLE'
    # Withhold partially computed findings on infrastructure or policy dispatch failure.
    out['results']={};out['followups']=[]
    return out

@router.get('/status')
async def status(user=Depends(current_identity)):
    # Does not enable a model, issue a grant, or claim runtime certification.
    if user.role!='Analyst' or user.org!=os.getenv('TL80_ORG'):raise HTTPException(403,'Analyst invitation required')
    return ai.out({'configured':os.getenv('TL80_ENABLED')=='preview' and eat_mode() and os.getenv('TL80_BILLING_APPROVED')=='yes' and bool(os.getenv('TL80_MODEL_LIMIT')) and bool(os.getenv('TL80_OPENAI_KEY')) and bool(os.getenv('TL80_BROKER_CONFIG')),
                   'mode':'live-only','certified':False})

@router.post('/run')
async def run(request:Request,user=Depends(current_identity)):
    if user.role!='Analyst' or user.org!=os.getenv('TL80_ORG'):raise HTTPException(403,'Analyst invitation required')
    if os.getenv('TL80_ENABLED')!='preview' or not eat_mode():raise HTTPException(409,'Stage 80 isolated runtime not enabled')
    a=await ai.read(request,2_800_000)
    if set(a)!={'question','event_term','workbook','synthetic_consent','model_consent'} or a['synthetic_consent'] is not True or a['model_consent'] is not True:raise HTTPException(400,'Explicit synthetic-data and model consent required')
    if not isinstance(a['question'],str) or not 2<=len(a['question'])<=280 or not isinstance(a['event_term'],str) or len(a['event_term'])>100 or not isinstance(a['workbook'],str):raise HTTPException(400,'Invalid request')
    try:raw=base64.b64decode(a['workbook'],validate=True);tasks=scope(a['question'],a['event_term'])
    except (ValueError,TypeError):raise HTTPException(400,'Invalid workbook or unsupported objective') from None
    if not 0<len(raw)<=MAX_BYTES:raise HTTPException(413,'File exceeds limit')
    # No provider retries. Fixed atomic lifetime reservation; do not reset after failures.
    if tasks!=['protected_action']:
        try: limit=int(os.environ['TL80_MODEL_LIMIT'])
        except (KeyError,ValueError):raise HTTPException(409,'Explicit preview model budget missing') from None
        if not 1<=limit<=10 or os.getenv('TL80_BILLING_APPROVED')!='yes' or not os.getenv('TL80_OPENAI_KEY'):raise HTTPException(409,'Live planner budget or credentials not provisioned')
        if not await ai.reserve('stage80.preview',1,limit):raise HTTPException(429,'Stage 80 preview execution allowance exhausted')
    await Audit.log(user.org,user.email,'stage80 started','live-only')
    result=await asyncio.to_thread(execute,user.org,a['question'],a['event_term'],raw)
    await current_identity(request)
    await Audit.log(user.org,user.email,'stage80 outcome',result['state']+' '+str(result.get('correlation_id','no-runtime')))
    return ai.out(result)
