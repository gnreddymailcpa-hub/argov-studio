"""Offline response and audit invariants, with no database or provider."""
import asyncio,base64,json,os,sys
from pathlib import Path
from types import SimpleNamespace as NS
from unittest.mock import AsyncMock,MagicMock,patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'backend'))
with patch.dict(sys.modules,{k:MagicMock() for k in ('core.assets','core.actions','core.authz','core.db','core.models','core.meter','core.releases','core.instructions','core.subscriptions','core.gate','triallens82.atlas_scope','triallens82.championship_recovery')}):
    from core import governance as gov
    from routes import stage82_service as service

async def test():
    with patch.dict(os.environ,STUDIO82_RESPONSE_KEY=base64.b64encode(os.urandom(32)).decode()):
        for state in ['HOLD','BLOCK','UNKNOWN','DRAFT_READY']:
            payload=dict(state=state,results={'private':'SENTINEL'},followups=['SENTINEL'],
                         trace=[dict(decision='DENY',payload='SENTINEL')],model=dict(total_tokens=15,raw='SENTINEL'))
            response=service.reply('/api/internal/triallens82/run','nonce',payload)
            out=json.loads(response.body)
            assert (b'SENTINEL' in response.body)==(state=='DRAFT_READY')
            if state!='DRAFT_READY':
                assert not out['results'] and not out['followups'] and out['trace']==[{'decision':'DENY'}]
    db=NS(execution_audit=NS(insert_one=AsyncMock()))
    gov.actions.evidence.return_value={}
    ctx=dict(tenant_id='lab',user_id='u',mode='published',kind='Chat',model='openai:test',
             capability='triallens.plan',input_hash='h',provider_receipt='receipt')
    usage=dict(input=11,output=4,cached=0,cost=4321,charge=4500,state='Completed',event_id='usage')
    for status in ('completed','withheld'):
        await gov.audit('exec',ctx,{},'stage82',gov.Decision(),status,usage,database=db)
        row=db.execution_audit.insert_one.await_args.args[0]
        assert row['model']==ctx['model'] and row['provider_receipt']=='receipt'
        assert row['cost_nanousd']==4321 and row['charge_nanousd']==4500 and row['usage_event_id']=='usage'
    await gov.audit('exec',dict(ctx,capability='triallens.count'),{},'stage82',gov.Decision(),'completed',database=db)
    row=db.execution_audit.insert_one.await_args.args[0]
    assert row['model']=='local:dataset' and not row['cost_nanousd'] and 'usage_event_id' not in row
    rt=object.__new__(service.Runtime)
    rt.count=0
    rt.context=AsyncMock(side_effect=[{},{}])
    rt.verdict=AsyncMock(return_value=(gov.Decision(),{},True))
    rt.record=AsyncMock()
    service.actions.TRIALLENS82_TOOLS={'triallens.plan'}
    async def rejected(context):
        context['_settled_plan']=usage
        raise service.Hold('INVALID_MODEL_PLAN')
    try:
        await rt.invoke('triallens.plan',{},rejected)
        raise AssertionError('invalid plan accepted')
    except service.Hold:
        assert rt.record.await_args.args[-2:]==('withheld',usage)
    print('PASS non-draft suppression, signed responses, local and managed audit, rejected plan settlement')
asyncio.run(test())
