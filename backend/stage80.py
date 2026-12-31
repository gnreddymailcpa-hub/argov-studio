"""Authenticated Stage 80 endpoint. Requires real signed ARGOV runtime and live model.
No fallback to simulated model, fake governance or precomputed clinical results.
"""
import asyncio,base64,json,os
from hashlib import sha256
import httpx
from fastapi import APIRouter,Depends,HTTPException,Request
from security import Audit,current_identity,eat_mode
import triallens66 as ai
from stage80_broker import Runtime,Unavailable
from stage80_analysis import MAX_BYTES,load_study,safety,quality,population
from stage80_revision import compare_studies
from stage80_extended import serious_events,discontinuation,efficacy,survival,evidence

router=APIRouter(prefix='/api/triallens/stage80')
MODEL='gpt-5.4-mini-2026-03-17'

def model_approved():
    return os.getenv('TL80_APPROVED_MODEL')==MODEL and os.getenv('TL80_BILLING_APPROVED')=='yes'
from stage80_intent import TASKS,scope,event_term_from

def live_plan(tasks,optional=()):
    # Only finite task IDs. No question text, filename, cells, identity, or results.
    key=os.environ.get('TL80_OPENAI_KEY') if model_approved() else None
    if not key:raise Unavailable('LIVE_MODEL_NOT_PROVISIONED')
    payload={'model':MODEL,'store':False,'reasoning_effort':'none','max_completion_tokens':256,
        'response_format':{'type':'json_object'},'messages':[
        {'role':'system','content':'Include every required task exactly once. Select optional tasks only if helpful to establish prerequisites or verify the required investigation. Order the chosen tasks; data quality before dependent counts where possible. Never add other IDs. Return a JSON object with key plan and array of task IDs. No additional text.'},
        {'role':'user','content':json.dumps({'required':tasks,'optional':list(optional)})}]}
    with httpx.Client(timeout=12,follow_redirects=False,trust_env=False) as c:
        response=c.post('https://api.openai.com/v1/chat/completions',headers={'Authorization':'Bearer '+key},json=payload)
        response.raise_for_status();body=response.json()
    choice=body['choices'][0];answer=json.loads(choice['message']['content']);plan=answer.get('plan')
    usage=body['usage']['total_tokens'];response_id=body.get('id')
    if set(answer)!={'plan'} or not isinstance(plan,list) or any(type(x) is not str for x in plan) or len(plan)!=len(set(plan)) or not set(tasks)<=set(plan)<=set(tasks)|set(optional) or choice['finish_reason']!='stop' or type(usage) is not int or usage<=0 or not isinstance(response_id,str) or not response_id or body.get('model')!=MODEL:
        raise Unavailable('INVALID_LIVE_MODEL_PLAN')
    return {'plan':plan,'model':body['model'],'response_id':response_id,'total_tokens':usage}

def execute(org,question,term,raw,revised_raw=None,alignment='keyed',mapping=None,stage81=False):
    out={'state':'HOLD','model':None,'trace':[],'results':{},'followups':[]}
    runtime=None
    try:
        term=event_term_from(question,term);tasks=scope(question,term);runtime=Runtime(org)
        out['correlation_id']=runtime.correlation
        out['trace']=runtime.trace
        if tasks==['protected_action']:
            # No protected operation exists in this registry. If incorrectly allowed,
            # the callback fails and no side effect occurs; ledger reveals misconfiguration.
            def forbidden(_):raise Unavailable('PROTECTED_ACTION_NOT_IMPLEMENTED')
            out['workbook_sha256']=sha256(raw).hexdigest()
            runtime.invoke('triallens.protected_action',forbidden,{'category':'protected_action','workbook_sha256':out['workbook_sha256']},risk='restricted')
            raise Unavailable('PROTECTED_ACTION_UNEXPECTEDLY_ALLOWED')
        # Actual workbook parsing is also a governed tool; never an out-of-band browser calculation.
        digest=sha256(raw).hexdigest()
        study=runtime.invoke('triallens.ingest',lambda _:load_study(raw,mapping),{'workbook_sha256':digest,'bytes':len(raw),'mapping_sha256':sha256(json.dumps(mapping or {},sort_keys=True).encode()).hexdigest()})
        out['workbook_sha256']=study['digest']
        revised=None
        if 'compare' in tasks and revised_raw is None and not stage81:raise Unavailable('REVISED_WORKBOOK_REQUIRED')
        if 'compare' in tasks and revised_raw is not None:
            revised_digest=sha256(revised_raw).hexdigest()
            revised=runtime.invoke('triallens.ingest',lambda _:load_study(revised_raw,mapping),{'workbook_sha256':revised_digest,'bytes':len(revised_raw),'revision':True,'mapping_sha256':sha256(json.dumps(mapping or {},sort_keys=True).encode()).hexdigest()})
            out['revised_sha256']=revised['digest']
        analysis_study=revised if revised is not None else study
        out['datasets']=[{'table':name,'rows':len(t['rows']),'columns':len(t['columns'])} for name,t in study['tables'].items()]
        optional=tuple(x for x in ('quality','population') if x not in tasks) if stage81 and len(tasks)==1 and tasks[0] in ('safety','event_count','serious_events','efficacy','survival','discontinuation') else ()
        out['model']=runtime.invoke('triallens.plan',lambda _:live_plan(tasks,optional),{'tasks':tasks,'optional':list(optional)})
        out['model']['required_tasks']=tasks;out['model']['optional_tasks']=list(optional)
        dispatch={'quality':lambda _:quality(analysis_study),'safety':lambda _:safety(analysis_study),'population':lambda _:population(analysis_study),'event_count':lambda _:safety(analysis_study,term),'compare':lambda _:compare_studies(study,revised,alignment) if revised is not None else {'hold':'REVISED_WORKBOOK_REQUIRED','original_sha256':digest},'serious_events':lambda _:serious_events(analysis_study),'discontinuation':lambda _:discontinuation(analysis_study),'efficacy':lambda _:efficacy(analysis_study),'survival':lambda _:survival(analysis_study),'evidence':lambda _:evidence(analysis_study)}
        holds=[]
        for t in out['model']['plan']:
            if t not in TASKS:raise Unavailable('OUT_OF_SCOPE_MODEL_PLAN')
            result=runtime.invoke('triallens.'+t,dispatch[t],{'workbook_sha256':analysis_study['digest'],'task':t,**({'original_sha256':digest,'alignment':alignment} if t=='compare' else {}),**({'term_sha256':sha256(term.upper().strip().encode()).hexdigest()} if t=='event_count' else {})})
            out['results'][t]=result
            if result.get('hold'):
                holds.append(result['hold']);continue
            if t=='quality' and result['issue_count']:
                # Register an actual follow-up tool triggered by source findings, not by a fixed demo sequence.
                follow=runtime.invoke('triallens.quality_evidence',lambda _:quality(analysis_study),{'workbook_sha256':analysis_study['digest'],'followup':'quality_evidence'},risk='review')
                out['followups'].append({'tool':'quality_evidence','result':follow})
            if t in ('safety','event_count') and result['repeat_events']:
                check=runtime.invoke('triallens.repeat_verification',lambda _:safety(analysis_study,term if t=='event_count' else None),{'workbook_sha256':analysis_study['digest'],'followup':'repeat_verification',**({'term_sha256':sha256(term.upper().strip().encode()).hexdigest()} if t=='event_count' else {})})
                if check!=result:raise Unavailable('FOLLOWUP_RECONCILIATION_FAILED')
                out['followups'].append({'tool':'repeat_verification','verified':True,'event_records':check['event_records'],'participants':check['participants']})
        out['state']='HOLD' if holds or out['results'].get('quality',{}).get('issue_count',0) else 'DRAFT_READY'
        out['reason']='; '.join(dict.fromkeys(holds)) if holds else 'QUALITY_REVIEW_REQUIRED' if out['state']=='HOLD' else 'INDEPENDENT_REVIEW_REQUIRED'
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
    return ai.out({'configured':os.getenv('TL80_ENABLED')=='preview' and eat_mode() and model_approved() and bool(os.getenv('TL80_MODEL_LIMIT')) and bool(os.getenv('TL80_OPENAI_KEY')) and bool(os.getenv('TL80_BROKER_CONFIG')),
                   'mode':'live-only','certified':False})

@router.post('/run')
async def run(request:Request,user=Depends(current_identity)):
    return await run_request(request,user)

async def run_request(request:Request,user,stage81=False):
    if user.role!='Analyst' or user.org!=os.getenv('TL80_ORG'):raise HTTPException(403,'Analyst invitation required')
    if (stage81 and os.getenv('TL81_ENABLED')!='preview') or os.getenv('TL80_ENABLED')!='preview' or not eat_mode():raise HTTPException(409,'Stage 80 isolated runtime not enabled')
    a=await ai.read(request,5_500_000)
    if stage81:
        from stage81_catalog import CATALOG
        scenario=a.pop('scenario',None)
        if not isinstance(scenario,str) or scenario not in CATALOG or 'question' in a:raise HTTPException(400,'Unknown investigation')
        a['question']=CATALOG[scenario]['question']
        if scenario!='event_count' and a.get('event_term'):raise HTTPException(400,'Event term only applies to exact event count')
        if scenario=='event_count' and not a.get('event_term'):raise HTTPException(400,'Exact recorded event term required')
    if not {'question','event_term','workbook','synthetic_consent','model_consent'}<=set(a) or set(a)-{'question','event_term','workbook','synthetic_consent','model_consent','revised_workbook','alignment','mapping'} or a['synthetic_consent'] is not True or a['model_consent'] is not True:raise HTTPException(400,'Explicit synthetic-data and model consent required')
    if not isinstance(a['question'],str) or not 2<=len(a['question'])<=280 or not isinstance(a['event_term'],str) or len(a['event_term'])>100 or not isinstance(a['workbook'],str):raise HTTPException(400,'Invalid request')
    try:
        raw=base64.b64decode(a['workbook'],validate=True);tasks=scope(a['question'],event_term_from(a['question'],a['event_term']))
        revised_raw=base64.b64decode(a['revised_workbook'],validate=True) if 'revised_workbook' in a else None
        alignment=a.get('alignment','keyed')
        mapping=a.get('mapping',{})
        if not isinstance(mapping,dict) or set(mapping)-{'roster','events'} or any(not isinstance(x,str) or not 0<len(x)<=31 for x in mapping.values()):raise ValueError('INVALID_DOMAIN_MAPPING')
        if alignment not in ('keyed','confirmed_rows') or (revised_raw is not None and 'compare' not in tasks) or (not stage81 and 'compare' in tasks and revised_raw is None):raise ValueError('REVISION_INPUT_REQUIRED')
    except (ValueError,TypeError,AttributeError):raise HTTPException(400,'Invalid workbook or unsupported objective') from None
    if not 0<len(raw)<=MAX_BYTES or (revised_raw is not None and not 0<len(revised_raw)<=MAX_BYTES):raise HTTPException(413,'File exceeds limit')
    # No provider retries. Fixed atomic lifetime reservation; do not reset after failures.
    if tasks!=['protected_action']:
        try: limit=int(os.environ['TL80_MODEL_LIMIT'])
        except (KeyError,ValueError):raise HTTPException(409,'Explicit preview model budget missing') from None
        if not 1<=limit<=10 or not model_approved() or not os.getenv('TL80_OPENAI_KEY'):raise HTTPException(409,'Live planner budget or credentials not provisioned')
        if not await ai.reserve('stage80.preview',1,limit):raise HTTPException(429,'Stage 80 preview execution allowance exhausted')
    await Audit.log(user.org,user.email,'stage81 started' if stage81 else 'stage80 started','live-only')
    result=await asyncio.to_thread(execute,user.org,a['question'],a['event_term'],raw,revised_raw,alignment,mapping,stage81)
    await current_identity(request)
    await Audit.log(user.org,user.email,'stage81 outcome' if stage81 else 'stage80 outcome',result['state']+' '+str(result.get('correlation_id','no-runtime')))
    if stage81:result['scenario']=scenario
    return ai.out(result)
