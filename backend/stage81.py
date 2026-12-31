"""Same-origin unified Judges API, disabled unless the operator enables Preview."""
import os,asyncio
from fastapi import APIRouter,Depends,HTTPException,Request
from security import current_identity,eat_mode
from stage80_broker import load_binding,Unavailable
from stage80 import run_request
from stage81_catalog import CATALOG
import triallens66 as ai
router=APIRouter(prefix='/api/triallens/stage81')

def role(user):
    if user.role!='Analyst' or user.org!=os.getenv('TL80_ORG'):raise HTTPException(403,'Assigned analyst access required')

@router.get('/status')
async def status(user=Depends(current_identity)):
    role(user)
    configured=(os.getenv('TL81_ENABLED')=='preview' and os.getenv('TL80_ENABLED')=='preview' and eat_mode() and os.getenv('TL80_BILLING_APPROVED')=='yes' and bool(os.getenv('TL80_MODEL_LIMIT')) and bool(os.getenv('TL80_OPENAI_KEY')))
    reason='RUNTIME_NOT_PROVISIONED'
    if configured:
        try:
            limit=int(os.environ['TL80_MODEL_LIMIT'])
            if not 1<=limit<=10:raise Unavailable('INVALID_MODEL_BUDGET')
            cfg,*_=await asyncio.to_thread(load_binding)
            if cfg['triallens_org']!=user.org:raise Unavailable('ORGANISATION_NOT_BOUND')
            reason='SIGNED_CONFIGURATION_PRESENT_NOT_CERTIFIED'
        except Exception:
            configured=False;reason='SIGNED_RUNTIME_CONFIGURATION_UNAVAILABLE'
    return ai.out({'configured':configured,'reason':reason,'catalog':CATALOG,'certified':False,'mode':'live-only','max_model_attempts':10})

@router.post('/run')
async def run(request:Request,user=Depends(current_identity)):
    role(user)
    return await run_request(request,user,stage81=True)
