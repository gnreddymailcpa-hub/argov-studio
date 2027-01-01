"""Offline compatibility test with pinned upstream source files. No service credentials."""
import sys,json,subprocess,hashlib,importlib.util,itertools
from pathlib import Path
import jsonschema

def pin(path,expected):
    raw=Path(path).read_bytes()
    if hashlib.sha1(b'blob %d\0'%len(raw)+raw).hexdigest()!=expected:
        raise ValueError('Unexpected contract revision')
    return raw
pin(sys.argv[1],'c50ee07a0924e03a151038293fb798c4f79310ab')
schema=json.loads(pin(sys.argv[2],'1fd7c65500171d2035687ab839784eb919b15820'))
spec=importlib.util.spec_from_file_location('gov',sys.argv[1])
gov=importlib.util.module_from_spec(spec)
sys.modules['gov']=gov
spec.loader.exec_module(gov)
src=Path('frontend/study-tools.html').read_text().split('const policy78=')[1].split('const sequences78')[0]
cases=[{'request.data_classification':c,'request.tool_id':t,'agent.risk_level':r}
       for c,t,r in itertools.product(['synthetic','sensitive',None],['changes','safety','term','quality','blanks','exceptions','repeats','approve',None],['normal','unaligned',None])]+[{},None]
policy,results=json.loads(subprocess.check_output(['node','-e','const policy78='+src+';console.log(JSON.stringify([policy78,'+json.dumps(cases)+'.map(gate78)]))']))
compiled=gov.compile_policy(policy)
validator=jsonschema.Draft202012Validator(schema,format_checker=jsonschema.FormatChecker())
for i,(attributes,effect) in enumerate(zip(cases,results,strict=True)):
    assert gov.evaluate_policy(compiled,attributes).effect==effect
    # Contract fixtures only. No authority, expiry deliberately in the past.
    fixture=dict(decision_id='test-'+str(i),tenant_id='synthetic',asset_id='triallens-demo',
                 request_hash=hashlib.sha256(json.dumps(attributes).encode()).hexdigest(),
                 policy_version=compiled.version,issuer='offline-fixture',expires_at='2000-01-01T00:00:00Z',
                 decision={'ALLOW':'ALLOW','REVIEW':'APPROVAL_REQUIRED','DENY':'DENY'}[effect],
                 approved_tool_scopes=[attributes['request.tool_id']] if effect=='ALLOW' else [])
    validator.validate(fixture)
    assert not validator.is_valid(dict(fixture,decision='HOLD'))
assert set(results)=={'ALLOW','DENY','REVIEW'}
print('PASS Governance interpreter parity and Factory v1 contract',len(cases),'cases',compiled.sha256)
