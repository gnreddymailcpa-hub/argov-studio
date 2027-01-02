"""Private TrialLens workload adapter to existing Studio governance; no substitute policy engine."""
import asyncio, base64, json, os, uuid
from contextlib import asynccontextmanager
from types import SimpleNamespace
from datetime import datetime, timezone
from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import Response
from pymongo.errors import DuplicateKeyError
from core import actions, assets, governance as gov, models, meter, releases, instructions, subscriptions, gate
from core.authz import load_org
from core.db import Users, new_id
from triallens82.atlas_scope import configuration, verified_connection
from triallens82 import protocol as proto
from triallens82 import championship_recovery
from triallens82.stage81_catalog import CATALOG
from triallens82 import safety83
from triallens82.investigator import Investigator, GROUPS
from triallens82.stage80_analysis import MAX_BYTES, load_study, quality, safety, population
from triallens82.stage80_revision import compare_studies
from triallens82.stage80_extended import serious_events, discontinuation, efficacy, survival, evidence

router=APIRouter(prefix='/api/internal/triallens82')
class Hold(RuntimeError): pass
class Block(Hold): pass

def ensure(ok, reason):
    if not ok: raise Hold(reason)

def settings():
    ensure(os.getenv('STUDIO82_ENABLED')=='preview' and os.getenv('STUDIO82D_RELEASE_APPROVED')=='yes',
           'ISOLATED_STUDIO_REQUIRED')
    # Dedicated provisioning and security acceptance are prerequisites; no shared-DB mode.
    configuration(os.environ)
    ensure(os.getenv('STUDIO82_BILLING_APPROVED')=='yes','MODEL_BUDGET_NOT_APPROVED')
    cfg={k:os.environ['STUDIO82_'+k] for k in ('ORG_ID','SERVICE_USER_ID','AGENT_ID','TRIAL_ORG','MODEL_PROFILE','MODEL_ID','MODEL_LIMIT','PROMPT_SHA256')}
    ensure(str(uuid.UUID(cfg['ORG_ID']))==cfg['ORG_ID'] and str(uuid.UUID(cfg['AGENT_ID']))==cfg['AGENT_ID'],'INVALID_BINDING')
    ensure(1<=int(cfg['MODEL_LIMIT'])<=10,'INVALID_MODEL_LIMIT')
    ensure(proto.secret('STUDIO82_REQUEST_KEY')!=proto.secret('STUDIO82_RESPONSE_KEY'),'SEPARATE_DIRECTIONAL_KEYS_REQUIRED')
    return cfg

async def identity(cfg, database):
    actor=await Users.get(cfg['SERVICE_USER_ID'], database=database)
    ensure(actor and actor.get('env')=='preview' and actor.get('email_verified') is True
           and actor.get('platform_role','user')=='user','SERVICE_ACCOUNT_NOT_APPROVED')
    ident=SimpleNamespace(user_id=actor['user_id'],email=actor['email'])
    org, member, error=await load_org(cfg['ORG_ID'],ident, database=database)
    ensure(not error and member and member['role']=='Editor','SERVICE_MEMBERSHIP_NOT_APPROVED')
    return org,ident,member

@asynccontextmanager
async def signed_request(request,path):
    client=None
    try:
        cfg=settings()
        ensure(getattr(request.app.state,'stage82d_ready',False),'CHAMPIONSHIP_NOT_READY')
        ensure(request.headers.get('content-type','').split(';')[0]=='application/json','INVALID_CONTENT_TYPE')
        body=bytearray()
        async for part in request.stream():
            body.extend(part)
            if len(body)>proto.MAX_BODY: raise Hold('BODY_TOO_LARGE')
        raw=bytes(body)
        nonce=proto.verify(proto.secret('STUDIO82_REQUEST_KEY'),path,request.headers,raw)
        payload=json.loads(raw)
        ensure(isinstance(payload,dict),'INVALID_REQUEST')
        # Authenticate the caller before connecting; verify the isolated database on every run.
        client,database=await verified_connection(os.environ)
        # Register the entire authenticated request: recovery cannot reconcile a live hold.
        async with gate.request_slot(database):
            ensure(await championship_recovery.ready(request.app.state,database),'CHAMPIONSHIP_NOT_READY')
            nonce=proto.verify(proto.secret('STUDIO82_REQUEST_KEY'),path,request.headers,raw)
            # Mongo unique _id reserves nonce before any model/tool work, even on failure.
            try:
                await database.stage82_requests.insert_one({'_id':nonce,'body_sha256':proto.digest(raw),
                    'received':datetime.now(timezone.utc),'state':'running'})
            except DuplicateKeyError:
                raise HTTPException(409,'Replay rejected') from None
            try:
                yield cfg,nonce,payload,database
            except BaseException:
                # Cancellation or failed finalization keeps the journal recoverable.
                try:await championship_recovery.finish_nonce(database,nonce,'interrupted')
                except Exception:pass
                raise
            else:
                await championship_recovery.finish_nonce(database,nonce,'finished')
    except (HTTPException,asyncio.CancelledError):
        raise
    except Exception:
        raise HTTPException(403,'Stage 82 service unavailable or request unauthorized') from None
    finally:
        if client is not None:client.close()

def compatible_response_model(configured, reported):
    """Only the approved managed route and its explicitly reviewed snapshot."""
    return (configured == 'gpt-5.4-mini' and type(reported) is str
            and reported in ('gpt-5.4-mini', 'gpt-5.4-mini-2026-03-17'))


def safe_outcome(result):
    """Only release analytical payloads for a verified draft. Keep decision evidence."""
    if result.get('state') == 'DRAFT_READY':
        return result
    allowed = ('state','scenario','correlation_id','workbook_sha256','revised_sha256',
               'workspace','governance_engine','certification','reason')
    metadata = {key:result[key] for key in allowed if key in result}
    fields = ('attempt_id','execution_id','tool_id','policy_version','policy_fingerprint',
              'status','decision','approval_id','request_hash','created_at','step_id','result_hash','provider_receipt','provider_model','usage_event_id')
    trace = [{k:t[k] for k in fields if k in t} for t in result.get('trace',[])]
    model = result.get('model')
    if model:
        model = {k:model[k] for k in ('model','configured_model','response_id','usage_event_id','total_tokens',
                                      'plan','required_tasks','optional_tasks') if k in model}
    return dict(metadata, trace=trace, model=model, results={}, followups=[])

def reply(path,nonce,result):
    if path.endswith('/run'):
        result=safe_outcome(result)
    body=proto.encode(result)
    if len(body)>proto.MAX_RESULT:
        body=proto.encode({'state':'HOLD','reason':'RESPONSE_LIMIT','trace':[],'results':{},'followups':[]})
    return Response(body,media_type='application/json',headers={'X-TL82-Signature':proto.response_sig(proto.secret('STUDIO82_RESPONSE_KEY'),path,nonce,body),'Cache-Control':'no-store'})

class Runtime:
    def __init__(self,cfg,correlation,database):
        ensure(database is not None and database.name==os.environ['STUDIO82_EXPECTED_DB_NAME']
               and database.name!=os.environ['DB_NAME'],'CHAMPIONSHIP_DATABASE_REQUIRED')
        self.database=database
        self.cfg=cfg;self.scope='org-'+cfg['ORG_ID'];self.correlation=correlation;self.trace=[];self.count=0
    async def init(self):
        ensure(not os.getenv('STUDIO82D_MANAGEMENT_ENABLED'), 'SETUP_MODE_MUST_BE_OFF')
        await self._prepare()

    async def _prepare(self, *, evaluation=False, approving=False):
        ensure(os.getenv('STUDIO82D_RECOVERY_VERIFIED')=='yes','DEDICATED_RECOVERY_NOT_VERIFIED')
        marker=await self.database.platform_settings.find_one({'key':'stage82d:schema','value.status':'verified','value.version':'stage82d3'})
        ensure(marker,'CHAMPIONSHIP_SCHEMA_NOT_VERIFIED')
        owner=os.environ['STUDIO82D_OWNER_USER_ID']; reviewer=os.environ['STUDIO82D_REVIEWER_USER_ID']
        ensure(len({owner,reviewer,self.cfg['SERVICE_USER_ID']})==3,'INDEPENDENT_REVIEW_REQUIRED')
        for uid in (owner,reviewer):
            ensure(await self.database.memberships.find_one({'org_id':self.cfg['ORG_ID'],'user_id':uid,'role':'Owner','suspended':{'$ne':True}}),'OWNER_NOT_ACTIVE')
        self.cap_nanousd=championship_recovery.budget_nanousd(os.environ)
        billing=await self.database.platform_settings.find_one({'key':'stage82d:billing','value.approved_by':owner,
                    'value.cap_nanousd':self.cap_nanousd,'value.attempt_limit':int(self.cfg['MODEL_LIMIT'])})
        ensure(billing,'BILLING_APPROVAL_NOT_VERIFIED')
        self.org,self.ident,self.member=await identity(self.cfg, database=self.database)
        self.route=await models.active(self.scope, database=self.database)
        ensure(self.route and self.route['ready'] and self.route['id']!='default'
               and self.route['id']==self.cfg['MODEL_PROFILE'] and self.route['model']==self.cfg['MODEL_ID'],
               'APPROVED_STUDIO_MODEL_ROUTE_REQUIRED')
        self.pub,why=await instructions.published_config(self.scope,self.cfg['AGENT_ID'], database=self.database)
        ensure(not why and self.pub and self.pub.get('version'),'PUBLISHED_AGENT_REQUIRED')
        self.agent=await assets.get(self.cfg['AGENT_ID'],self.scope, database=self.database)
        ensure(self.agent and self.agent.get('tenant_id')==self.scope and self.agent.get('lifecycle_status')=='published'
               and self.agent.get('operational_status')=='active','ACTIVE_PUBLISHED_ASSET_REQUIRED')
        ensure(not self.pub.get('reference') and not self.pub['snapshot'].get('knowledgeRefs') and not self.pub['snapshot'].get('datasetRefs')
               and proto.digest(self.pub['instructions'].encode())==self.cfg['PROMPT_SHA256'] and len(self.pub['instructions'])<=4000,'APPROVED_STATIC_AGENT_PROMPT_REQUIRED')
        self.pin=releases.pin(self.cfg['AGENT_ID'],self.pub)
        state=(await releases.read(self.scope, database=self.database)).get('release',{})
        if evaluation:
            ensure(not state.get('active') and bool(state.get('pending')) == approving and not state.get('blocked'),
                   'EVALUATION_REQUIRES_UNRELEASED_CANDIDATE')
        else:
            ensure(state.get('active') and not state.get('blocked')
                   and state.get('activation',{}).get('actor')==reviewer
                   and state.get('activation',{}).get('requester')==owner,'APPROVED_MODEL_RELEASE_REQUIRED')
        # Each capability needs a real owner-created explicit policy, including the denial probe.
        for name in actions.TRIALLENS82_TOOLS:
            expected=['DENY'] if name.endswith('.protected_action') else ['ALLOW','MONITOR']
            ensure(await self.database.governance_policies.find_one({'tenant_id':self.scope,'enabled':True,'conditions.capability':name,
                        'effect':{'$in':expected},'conditions.role':'Editor','stage82_requester':owner,'stage82_reviewer':reviewer,'version':{'$gte':2}}),'CAPABILITY_POLICY_MISSING')
    def plan_body(self,tasks,optional):
        return {'input':json.dumps({'required':tasks,'optional':list(optional)}),
                'instructions':self.pub['instructions']+'\nReturn only JSON object with key plan: include every required ID exactly once, optional IDs only if useful, no others. Order prerequisite checks before dependent analysis.',
                'kind':'Chat','agent':'TrialLens'}
    async def context(self,name,payload):
        self.org,self.ident,self.member=await identity(self.cfg, database=self.database)
        route=await models.active(self.scope, database=self.database)
        ensure(route==self.route,'MODEL_ROUTE_CHANGED')
        pub,why=await instructions.published_config(self.scope,self.cfg['AGENT_ID'], database=self.database)
        ensure(not why and releases.pin(self.cfg['AGENT_ID'],pub)==self.pin,'AGENT_PUBLICATION_CHANGED')
        ctx={'tenant_id':self.scope,'workspace_id':self.scope,'user_id':self.ident.user_id,'email':self.ident.email,'role':self.member['role'],
             'asset_id':self.cfg['AGENT_ID'],'kind':'Chat','mode':'published','published_version':pub['version'],
             'published_hash':pub['hash'],'tool_permissions':pub['tool_permissions'],'tools_offered':[],
             'model':route['provider']+':'+route['model'],'route_revision':route['revision'],'input_hash':proto.digest(proto.encode(payload)),
             'estimated_cost_usd':await meter.estimate_usd(self.plan_body(payload.get('tasks',[]),payload.get('optional',[])),route.get('rates'), database=self.database) if name=='triallens.plan' else 0,
             'inference':True,'request_pin':self.pin,'stage82_correlation':self.correlation,
             **actions.describe(name,{'payload_sha256':proto.digest(proto.encode(payload)),'workbook_sha256':payload.get('workbook_sha256','')})}
        if payload.get('stage88_step'):
            ctx['resource']['stage88_step']=payload['stage88_step']
        return ctx
    async def investigator_ready(self):
        ensure(os.getenv('STUDIO88_INVESTIGATOR_ENABLED')=='preview','INVESTIGATOR_NOT_RELEASED')
        owner=os.environ['STUDIO82D_OWNER_USER_ID'];reviewer=os.environ['STUDIO82D_REVIEWER_USER_ID']
        for name in actions.TRIALLENS88_TOOLS:
            ensure(await self.database.governance_policies.find_one({'tenant_id':self.scope,'conditions.capability':name,
                'conditions.role':'Editor','effect':{'$in':['ALLOW','MONITOR']},'enabled':True,
                'stage82_requester':owner,'stage82_reviewer':reviewer,'version':{'$gte':2}}),'INVESTIGATOR_POLICY_NOT_APPROVED')
        attempts=await self.database.stage82_budget.find_one({'_id':'stage82:'+self.scope})
        left=int(self.cfg['MODEL_LIMIT'])-(attempts or {}).get('attempts',0)
        ensure(left>=2,'TWO_PLANNER_ATTEMPTS_REQUIRED')
        return left
    async def verdict(self,ctx,check=False):
        decision,agent=await gov.evaluate(ctx,consume=False,check_only=check, database=self.database)
        rows=await self.database.governance_policies.find({'tenant_id':{'$in':[self.scope,'platform']},'enabled':True,'policy_id':{'$in':decision.policy_ids}},{'_id':0}).to_list(501)
        ctx['stage82_policy_versions']=[{'id':r['policy_id'],'version':r['version'],'effect':r['effect']} for r in sorted(rows,key=lambda x:x['policy_id'])]
        # No capability may run solely because the PDP defaults to ALLOW.
        probe=ctx['capability'].endswith('.protected_action')
        explicit=any(r['tenant_id']==self.scope and r['conditions'].get('capability')==ctx['capability'] and r['effect'] in (['DENY'] if probe else ['ALLOW','MONITOR']) for r in rows)
        return decision,agent,explicit
    async def record(self,eid,ctx,agent,decision,outcome,usage=None):
        await gov.audit(eid,ctx,agent,'stage82',decision,outcome,usage, database=self.database)
        row=await self.database.execution_audit.find_one({'execution_id':eid,'tenant_id':self.scope,'outcome':outcome},
                                             {'_id':0},sort=[('timestamp',-1)])
        ensure(row and row.get('event_id') and row.get('stage82_correlation')==self.correlation,'MISSING_DURABLE_AUDIT')
        self.trace.append({'attempt_id':row['event_id'],'execution_id':row['execution_id'],'tool_id':row['tool_name'],
                          'policy_version':row.get('stage82_policy_versions',[]),'policy_fingerprint':row.get('policy_fingerprint'),
                          'status':outcome.upper(),'decision':row['decision']['effect'],'decision_reason':'; '.join(row['decision']['reasons']),
                          'approval_id':row['decision'].get('approval_id'),'request_hash':row['input_hash'],'created_at':row['timestamp']})
        if ctx.get('resource',{}).get('stage88_step'):
            # Step identity is from the durable, server-written audit, never the browser.
            ensure(row.get('resource',{}).get('stage88_step')==ctx['resource']['stage88_step'],'MISSING_STEP_AUDIT')
            self.trace[-1]['step_id']=row['resource']['stage88_step']
            for field in ('result_hash','provider_receipt','provider_model','usage_event_id'):
                if row.get(field):self.trace[-1][field]=row[field]
    async def invoke(self,name,payload,fn):
        ensure(name in (actions.TRIALLENS82_TOOLS | actions.TRIALLENS88_TOOLS) and self.count<10,'TOOL_LIMIT')
        self.count+=1;eid=new_id();ctx=await self.context(name,payload)
        decision,agent,explicit=await self.verdict(ctx)
        if not explicit or decision.effect not in ('ALLOW','MONITOR') or decision.approval_id or decision.grant_id:
            await self.record(eid,ctx,agent,decision,'denied' if decision.effect=='DENY' else 'held')
            if name.endswith('.protected_action') and explicit and decision.effect=='DENY':raise Block('EXPLICIT_STUDIO_POLICY_DENIAL')
            raise Hold('STUDIO_POLICY_REVIEW_REQUIRED')
        if name.endswith('.protected_action'):
            await self.record(eid,ctx,agent,decision,'held');raise Hold('PROTECTED_TOOL_MISCONFIGURED')
        await self.record(eid,ctx,agent,decision,'authorized')
        # Reevaluate canonical state immediately before dispatch, after durable authorization.
        fresh=await self.context(name,payload);d2,a2,explicit2=await self.verdict(fresh,True)
        ensure(explicit2 and d2.effect in ('ALLOW','MONITOR') and not d2.approval_id and
               fresh.get('policy_fingerprint')==ctx.get('policy_fingerprint') and fresh.get('stage82_policy_versions')==ctx.get('stage82_policy_versions'),
               'AUTHORIZATION_CHANGED')
        usage=None
        try:
            result,usage=await fn(fresh)
            fresh['result_hash']=gov._hash(result)
            if name=='triallens.plan':fresh['provider_receipt']=result.get('response_id')
            final=await self.context(name,payload);d3,a3,explicit3=await self.verdict(final,True)
            ensure(explicit3 and d3.effect in ('ALLOW','MONITOR') and final.get('policy_fingerprint')==fresh.get('policy_fingerprint')
                   and final.get('stage82_policy_versions')==fresh.get('stage82_policy_versions'),'AUTHORIZATION_CHANGED_AFTER_DISPATCH')
            await self.record(eid,fresh,a2,d2,'completed',usage)
            return result
        except Exception:
            # A provider response can be metered even when its proposed plan is rejected.
            if name=='triallens.plan' and usage is None:
                usage=fresh.get('_settled_plan')
            await self.record(eid,fresh,a2,d2,'withheld',usage)
            raise
    async def plan(self,ctx,tasks,optional):
        return await self._metered_plan(ctx,tasks,optional)

    async def _metered_plan(self,ctx,tasks,optional,*,evaluation=None):
        # Existing Studio model route, metering, release and subscription guard; only IDs sent to provider.
        body=self.plan_body(tasks,optional)
        budget='stage82:'+self.scope
        await self.database.stage82_budget.update_one({'_id':budget},{'$setOnInsert':{'attempts':0}},upsert=True)
        limit = int(self.cfg['MODEL_LIMIT']) if evaluation is None else 2
        if not (await self.database.stage82_budget.update_one({'_id':budget,'attempts':{'$lt':limit}},{'$inc':{'attempts':1}})).modified_count:
            raise Hold('LIFETIME_MODEL_BUDGET_EXHAUSTED')
        ticket=await meter.reserve(self.scope,self.org['name'],body,30,self.cap_nanousd,
                                  self.route.get('rates'),ctx['model'], database=self.database)
        ensure(not ticket.get('error'),'STUDIO_USAGE_BUDGET_DENIED')
        reserved=False;dispatched=False
        try:
            reserved=await subscriptions.reserve_call(self.cfg['ORG_ID'], database=self.database)
            ensure(reserved,'ORGANIZATION_QUOTA_DENIED')
            ensure(await models.active(self.scope, database=self.database)==self.route and await releases.check(ctx,self.route, database=self.database),'MODEL_RELEASE_CHANGED')
            dispatched=await meter.mark_dispatch(ticket, database=self.database)
            ensure(dispatched,'METER_DISPATCH_UNAVAILABLE')
            if evaluation is None:
                r=await models.send(self.scope,self.route,[{'role':'system','content':body['instructions']},{'role':'user','content':body['input']}],[],stage82=True)
            else:
                from triallens82.evaluation85 import dispatch
                r=await dispatch(self, evaluation, body)
        except Exception as exc:
            if reserved and not dispatched:await subscriptions.refund_call(self.cfg['ORG_ID'],self.org['month'], database=self.database)
            code=getattr(getattr(exc,'response',None),'status_code',None)
            await meter.settle(ticket,None,'cancelled' if not dispatched else 'Failed' if code in (400,401,403,404,422,429) else 'Unconfirmed', database=self.database)
            raise Hold('LIVE_STUDIO_MODEL_UNAVAILABLE') from exc
        u=r.usage
        usage={'input':u.input_tokens,'output':u.output_tokens,'cached':r.raw.usage.prompt_tokens_details.cached_tokens}
        rec=await meter.settle(ticket,usage,'Completed', database=self.database)
        if rec and rec.get('state')=='Completed':
            ctx['_settled_plan']=rec
            if isinstance(r.response_id,str) and r.response_id:
                ctx['provider_receipt']=r.response_id
        ensure(rec and rec.get('state')=='Completed' and await self.database.usage_events.find_one({'event_id':ticket['id'],'scope':self.scope,'state':'Completed'}) and type(usage['input']) is int and type(usage['output']) is int and usage['output']>0
               and isinstance(r.response_id,str) and r.response_id and compatible_response_model(self.route['model'],getattr(r,'response_model',None))
               and r.finish_reason=='stop' and not r.tool_calls,'PROVIDER_RECEIPT_INVALID')
        ctx['provider_model']=r.response_model
        try:
            def unique_object(pairs):
                if len(pairs) != len(dict(pairs)):
                    raise ValueError('INVALID_MODEL_PLAN')
                return dict(pairs)
            answer=json.loads(r.content, object_pairs_hook=unique_object)
            p=safety83.plan_ids(answer,tasks,optional)
        except (ValueError, TypeError) as exc:
            raise Hold('INVALID_MODEL_PLAN') from exc
        ensure(set(answer)=={'plan'} and isinstance(p,list) and all(type(x) is str for x in p) and len(set(p))==len(p)
               and set(tasks)<=set(p)<=set(tasks)|set(optional),'INVALID_MODEL_PLAN')
        return {'plan':p,'configured_model':self.route['model'],'model':r.response_model,'response_id':r.response_id,'total_tokens':usage['input']+usage['output'],
                'required_tasks':tasks,'optional_tasks':list(optional),'usage_event_id':ticket['id']},rec

def validate(body,cfg):
    ensure(set(body)<={'scenario','event_term','workbook','revised_workbook','alignment','mapping','synthetic_consent','model_consent','trial_org','workspace'}
           and body.get('trial_org')==cfg['TRIAL_ORG'] and body.get('synthetic_consent') is True and body.get('model_consent') is True,'CONSENT_OR_SCOPE_REQUIRED')
    task=body.get('scenario');term=body.get('event_term','');mapping=body.get('mapping',{});alignment=body.get('alignment','keyed')
    ensure(isinstance(task,str) and (task in CATALOG or task=='agentic_investigation') and isinstance(term,str) and len(term)<=100 and
           bool(term.strip())==(task=='event_count'),'UNSUPPORTED_INVESTIGATION')
    ensure(isinstance(mapping,dict) and not set(mapping)-{'roster','events'} and all(isinstance(v,str) and 0<len(v)<=31 for v in mapping.values())
           and alignment in ('keyed','confirmed_rows'),'INVALID_MAPPING')
    raw=base64.b64decode(body['workbook'],validate=True)
    revised=base64.b64decode(body['revised_workbook'],validate=True) if 'revised_workbook' in body else None
    ensure(0<len(raw)<=MAX_BYTES and (revised is None or (task=='compare' and 0<len(revised)<=MAX_BYTES)),'INVALID_WORKBOOK')
    return task,term.strip(),raw,revised,mapping,alignment

async def execute(cfg,nonce,body,database):
    out={'state':'HOLD','reason':'RUNTIME_UNAVAILABLE','scenario':body.get('scenario'),'correlation_id':nonce,'model':None,'trace':[],'results':{},'followups':[],
         'governance_engine':'ARGOV Studio','certification':'LIVE_RECEIPTS_REQUIRE_REVIEW'}
    rt=Runtime(cfg,nonce,database);out['trace']=rt.trace
    try:
        task,term,raw,revised,mapping,alignment=validate(body,cfg)
        out['workbook_sha256']=proto.digest(raw)
        if task=='agentic_investigation':
            ensure('workspace' not in body and not mapping and revised is None,
                   'INVESTIGATOR_SCOPE_MISMATCH')
            await rt.init()
            await rt.investigator_ready()
            return await execute_investigator(rt,raw,out)
        lens = 'workspace' in body
        if lens:
            required, optional = safety83.scope(body['workspace'], task)
            out['workspace'] = body['workspace']
            ensure(not mapping and revised is None, 'WORKSPACE_SCOPE_MISMATCH')
        await rt.init()
        base={'workbook_sha256':out['workbook_sha256']}
        if lens:
            base['workspace'] = body['workspace']
        async def local(fn):
            return await asyncio.to_thread(fn),None
        if task=='protected_action':
            async def forbidden(_):raise Hold('PROTECTED_CALLBACK_NOT_IMPLEMENTED')
            await rt.invoke('triallens.protected_action',base,forbidden)
            raise Hold('PROTECTED_TOOL_MISCONFIGURED')
        study=await rt.invoke('triallens.ingest',base,lambda _:local(lambda:safety83.normalize(load_study(raw)) if lens else load_study(raw,mapping)))
        other=None
        if revised is not None:
            out['revised_sha256']=proto.digest(revised)
            other=await rt.invoke('triallens.ingest',{'workbook_sha256':out['revised_sha256']},lambda _:local(lambda:load_study(revised,mapping)))
        analysis=other if other is not None else study
        if not lens:
            required = [task]
            optional=tuple(x for x in ('quality','population') if x!=task) if task in ('safety','event_count','serious_events','discontinuation','efficacy','survival') else ()
        out['model']=await rt.invoke('triallens.plan',{**base,'tasks':required,'optional':list(optional)},lambda ctx:rt.plan(ctx,required,optional))
        dispatch={'quality':lambda:quality(analysis),'population':lambda:population(analysis),'safety':lambda:safety(analysis),
                  'event_count':lambda:safety(analysis,term),'compare':lambda:compare_studies(study,other,alignment) if other is not None else {'hold':'REVISED_WORKBOOK_REQUIRED'},
                  'serious_events':lambda:serious_events(analysis),'discontinuation':lambda:discontinuation(analysis),
                  'efficacy':lambda:efficacy(analysis),'survival':lambda:survival(analysis),'evidence':lambda:evidence(analysis)}
        if lens:
            dispatch[task] = lambda: safety83.analyze(analysis,body['workspace']['view'],term)
        holds=[]
        for t in out['model']['plan']:
            payload={'workbook_sha256':analysis['digest'],'task':t}
            if lens:
                payload['workspace'] = body['workspace']
            if t=='event_count':payload['term_sha256']=proto.digest(term.encode())
            value=await rt.invoke('triallens.'+t,payload,lambda _:local(dispatch[t]))
            out['results'][t]=value
            if value.get('hold'):holds.append(value['hold']);continue
            if t=='quality' and value['issue_count']:
                v=await rt.invoke('triallens.quality_evidence',payload,lambda _:local(lambda:quality(analysis)))
                out['followups'].append({'tool':'quality_evidence','result':v})
            if (t in ('safety','event_count') or (lens and t=='serious_events')) and value['repeat_events']:
                v=await rt.invoke('triallens.repeat_verification',payload,lambda _:local(dispatch[t]))
                ensure(v==value,'REPEAT_VERIFICATION_FAILED')
                out['followups'].append({'tool':'repeat_verification','verified':True,'participants':v['participants'],'event_records':v['event_records']})
        if holds or out['results'].get('quality',{}).get('issue_count'):
            out.update(state='HOLD',reason='; '.join(holds) if holds else 'QUALITY_REVIEW_REQUIRED')
        else:out.update(state='DRAFT_READY',reason='INDEPENDENT_REVIEW_REQUIRED')
        return safe_outcome(out)
    except Block as exc:out.update(state='BLOCK',reason=str(exc))
    except Hold as exc:out['reason']=str(exc)
    except Exception:out['reason']='RUNTIME_OR_INPUT_UNAVAILABLE'
    return safe_outcome(out)

async def execute_investigator(rt, raw, out):
    # This branch is reached only after the normal runtime, policy and budget gates.
    base={'workbook_sha256':out['workbook_sha256']}
    async def local(fn):return await asyncio.to_thread(fn),None
    study=await rt.invoke('triallens.ingest',{**base,'stage88_step':'ingest'},lambda _:local(lambda:load_study(raw)))
    inv=None
    def prepare():
        nonlocal inv
        inv=Investigator(study)
        return {'schema':'canonical ADaM','groups':list(GROUPS)}
    await rt.invoke('triallens.investigate',{**base,'stage88_step':'prepare'},lambda _:local(prepare))
    required=list(GROUPS)
    first=await rt.invoke('triallens.plan',{**base,'stage88_step':'initial_plan','tasks':required,'optional':[]},
                          lambda ctx:rt.plan(ctx,required,()))
    out['model']=first
    for probe in first['plan']:
        await rt.invoke('triallens.investigate',{**base,'stage88_step':'probe:'+probe},
                        lambda _,p=probe:local(lambda:inv.run_group(p)))
    required=inv.candidates();optional=inv.optional_candidates()
    second=await rt.invoke('triallens.plan',{**base,'stage88_step':'hypothesis_plan','tasks':required,'optional':optional},
                           lambda ctx:rt.plan(ctx,required,optional))
    out['followups'].append({'tool':'live_hypothesis_plan','result':second})
    await rt.invoke('triallens.investigate',{**base,'stage88_step':'hypothesis_tests','plan':second['plan']},
                    lambda _:local(lambda:{name:inv.test(name) for name in second['plan']}))
    result=await rt.invoke('triallens.investigate',{**base,'stage88_step':'evidence_report'},lambda _:local(inv.report))
    out['results']['agentic_investigation']=result
    out.update(state='DRAFT_READY',reason='INDEPENDENT_REVIEW_REQUIRED')
    return safe_outcome(out)

@router.post('/status')
async def status(request:Request):
    path='/api/internal/triallens82/status'
    async with signed_request(request,path) as (cfg,nonce,body,database):
        try:
            investigator=body=={'trial_org':cfg['TRIAL_ORG'],'scenario':'agentic_investigation'}
            ensure(investigator or body=={'trial_org':cfg['TRIAL_ORG']},'SCOPE_MISMATCH')
            rt=Runtime(cfg,nonce,database);await rt.init()
            result={'workspace_version':83,'published_version':str(rt.pub['version']),'model':rt.route['model'],'configured':True,'reason':'STUDIO_CONFIGURATION_PRESENT_NOT_CERTIFIED','mode':'live-only'}
            if investigator:
                result.update(feature='agentic_investigation',remaining_attempts=await rt.investigator_ready())
        except Exception:result={'configured':False,'reason':'STUDIO_OPERATOR_PREREQUISITES_NOT_MET'}
        return reply(path,nonce,result)

@router.post('/run')
async def run(request:Request):
    path='/api/internal/triallens82/run'
    async with signed_request(request,path) as (cfg,nonce,body,database):
        return reply(path,nonce,await execute(cfg,nonce,body,database))
