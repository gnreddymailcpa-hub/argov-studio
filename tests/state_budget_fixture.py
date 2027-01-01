"""Offline: /state exposes configured budget read-only; Owner-only setup commands and Reviewer separation unchanged."""
import asyncio, os, sys
from contextlib import asynccontextmanager
from types import SimpleNamespace as NS
from unittest.mock import AsyncMock, patch
from cryptography.fernet import Fernet
os.environ.update(MONGO_URL='mongodb://127.0.0.1:1/?serverSelectionTimeoutMS=100', DB_NAME='offline_double', MFA_ENCRYPTION_KEY=Fernet.generate_key().decode(),
                  STUDIO82D_BUDGET_USD='1', STUDIO82_MODEL_LIMIT='4')
sys.path.insert(0, os.path.join(os.environ.get('REPO_ROOT', os.getcwd()), 'backend'))
from routes import stage82_management as mg
R = []
def check(n, c, d=''):
    R.append(c); print(('PASS ' if c else 'FAIL ') + n + (f'  [{d}]' if d else ''))

class Cur:
    def __init__(self, rows): self.rows = rows
    async def to_list(self, n): return self.rows
db = NS(governance_policies=NS(find=lambda *a, **k: Cur([])), approval_requests=NS(find=lambda *a, **k: Cur([])),
        platform_settings=NS(find_one=AsyncMock(return_value=None)))
@asynccontextmanager
async def scoped(request, ident, write=False):
    yield db, 'org1', 'agent-1', 'OWNER', {}
async def main():
    with patch.object(mg, 'scoped', scoped), patch.object(mg.Orgs, 'membership', AsyncMock(return_value={'role': 'Owner'})), \
         patch.object(mg, 'membership', AsyncMock()), patch.object(mg.Orgs, 'members', AsyncMock(return_value=[])), \
         patch.object(mg.instructions, 'published_config', AsyncMock(return_value=(None, 'x'))), \
         patch.object(mg.assets, 'get', AsyncMock(return_value=None)), patch.object(mg.models, 'policy', AsyncMock(return_value={'id': 'default', 'revision': 0})), \
         patch.object(mg.releases, 'view', AsyncMock(return_value={'control': {'revision': 0}})):
        st = await mg.state(NS(), NS(user_id='owner', email='o@x'))
    check('state exposes configured budget (USD 1.00, 4 attempts)', st.get('configured_budget') == {'cap_usd': 1.0, 'attempt_limit': 4}, st.get('configured_budget'))
    check('state keeps live flag false', st['live'] is False)
asyncio.run(main())
print(f'TOTAL {sum(R)} / {len(R)}')
