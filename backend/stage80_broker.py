"""Adapter to the actual pinned ARGOV signed broker, never a substitute evaluator.

Load only in an operator-provisioned isolated staging workload. No signing or
canonical policy provisioning is performed by TrialLens.
"""
import base64,json,os,subprocess
from pathlib import Path
from datetime import datetime,timezone
from uuid import uuid4

ARGOV_COMMIT='03bb71eab600b2628b8293286bbc33adcd0b8bc9'

class Unavailable(RuntimeError): pass

def load_binding():
    if not (os.getenv('TL80_ENABLED')=='preview' and os.getenv('ARGOV_GOVERNED_RUNTIME_ENABLED')=='true'
            and os.getenv('ARGOV_DEPLOYMENT_PROFILE')=='staging'
            and os.getenv('APP_ENV') in ('STAGING','PREPROD')
            and os.getenv('TL67_KILL_SWITCH')=='on'):
        raise Unavailable('STAGE80_RUNTIME_NOT_ENABLED')
    try:
        root=Path(os.environ['TL80_ARGOV_CHECKOUT']).resolve(strict=True)
        commit=subprocess.check_output(['git','-C',str(root),'rev-parse','HEAD'],timeout=3,text=True).strip()
        if commit!=ARGOV_COMMIT or subprocess.check_output(['git','-C',str(root),'status','--porcelain','--untracked-files=no'],timeout=3,text=True).strip():
            raise Unavailable('ARGOV_RELEASE_NOT_PINNED')
        cfg=json.loads(Path(os.environ['TL80_BROKER_CONFIG']).read_text())
        required={'triallens_org','tenant_id','asset_id','policy_key','policy_version','signed_deployment','operator_trust_keys','expected_workload'}
        if set(cfg)!=required or any(not isinstance(cfg[k],str) or not cfg[k] for k in ('triallens_org','tenant_id','asset_id','policy_key','policy_version')):
            raise Unavailable('INVALID_BROKER_BINDING')
        if not os.environ['DATABASE_URL'].startswith(('postgresql://','postgresql+psycopg://','postgresql+psycopg2://')):
            raise Unavailable('GOVERNANCE_POSTGRES_REQUIRED')
        hmac=base64.b64decode(os.environ['TL80_PULSE_HMAC'],validate=True)
        if len(hmac)<32:raise Unavailable('PULSE_SECRET_REQUIRED')
        keys={k:base64.b64decode(v,validate=True) for k,v in cfg['operator_trust_keys'].items()}
        # The deployment must import the trusted installed backend via PYTHONPATH;
        # verify locations instead of importing arbitrary files selected by clients.
        import core.signed_broker_dispatch as broker
        import core.signed_broker_authority as authority
        import core.database as db
        import core.governed_tool_dispatcher as dispatcher
        from core.agent_pulse_models import AgentExecutionAttempt
        from sqlalchemy import select
        for module in (broker,authority,db,dispatcher):
            if not Path(module.__file__).resolve().is_relative_to(root/'backend'):
                raise Unavailable('ARGOV_MODULE_ORIGIN_MISMATCH')
        authority.verify_broker_statement(cfg['signed_deployment'],keys,cfg['expected_workload'],datetime.now(timezone.utc))
        return cfg,hmac,keys,broker,db,dispatcher,AgentExecutionAttempt,select
    except Unavailable:raise
    except Exception as exc:raise Unavailable('ARGOV_BROKER_CONFIGURATION_UNAVAILABLE') from exc

class Runtime:
    def __init__(self,org):
        self.cfg,self.hmac,self.keys,self.broker,self.db,self.dispatcher,self.model,self.select=load_binding()
        if org!=self.cfg['triallens_org']:raise Unavailable('ORGANISATION_NOT_BOUND')
        self.correlation=str(uuid4())
        self.trace=[]
        self.index=0

    def invoke(self,tool,operation,payload,risk='normal'):
        """Call only the real signed broker. No browser or LLM-provided tenant, policy or registry."""
        self.index+=1
        if self.index>10:raise Unavailable('ACTION_LIMIT')
        cfg=self.cfg;idem=f'{self.correlation}:{self.index}'
        ctx=self.dispatcher.TrustedToolContext(tenant_id=cfg['tenant_id'],agent_id=cfg['asset_id'],tool_id=tool,
            policy_key=cfg['policy_key'],policy_version=cfg['policy_version'],
            attributes={'request.tool_id':tool,'request.data_classification':'synthetic','agent.risk_level':risk})
        result=None;failed=False
        try:
            result=self.broker.signed_broker_tool_call(signed_deployment=cfg['signed_deployment'],operator_trust_keys=self.keys,
                expected_workload=cfg['expected_workload'],session_factory=self.db.SessionLocal,
                trusted_context_loader=lambda:ctx,tool_registry={tool:operation},hmac_secret=self.hmac,
                correlation_id=self.correlation,idempotency_key=idem,payload=payload,now=datetime.now(timezone.utc))
        except Exception:
            failed=True
        # Read durable ARGOV attempt record. No generated decision IDs or local policy lookalikes.
        try:
            with self.db.SessionLocal() as db:
                row=db.execute(self.select(self.model).where(self.model.tenant_id==cfg['tenant_id'],
                    self.model.asset_id==cfg['asset_id'],self.model.correlation_id==self.correlation,
                    self.model.idempotency_key==idem)).scalar_one_or_none()
                if row is None:raise Unavailable('NO_DURABLE_ARGOV_DECISION')
                self.trace.append({'attempt_id':row.id,'tool_id':row.tool_id,'policy_version':row.policy_version,
                    'status':row.status,'decision_reason':row.decision_reason,'outcome_code':row.outcome_code,
                    'request_hmac':row.request_sha256,'created_at':str(row.created_at)})
                if failed or row.status!='SUCCEEDED':raise Unavailable('ARGOV_DISPATCH_NOT_COMPLETED')
        except Unavailable:raise
        except Exception as exc:raise Unavailable('ARGOV_AUDIT_UNAVAILABLE') from exc
        return result
