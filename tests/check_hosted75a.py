"""Self-test only. Generated examples are never hosted evidence."""
from hosted75a import check,Path,json
r=json.loads(Path(__file__).with_name('hosted75a.template.json').read_text())
assert check(r)
for i,x in enumerate(r['failures']):
    x.update(id=str(i),expected='A',observed='B',cause='test',evidence='fixture',rerun='PASS')
r.update(independent=dict(original_pass=62,original_fail=2,corrected_pass=65,corrected_fail=0,reviewed_diff='mock',extra_case='mock'),
         seconds=dict.fromkeys(r['seconds'],1),network_evidence='mock',study_transfers=0,model_requests=0)
for i,key in enumerate(('before','after')):
    r[key].update(utc=f'2026-01-01T00:0{i}:00Z',attempts=2,kill_switch='on',active=False,cloud=False)
assert check(r)==[]
for k,v in [('attempts',3),('active',True),('cloud',True),('utc','2026-01-02T00:01:00Z'),('kill_switch','off')]:
    assert check({**r,'after':{**r['after'],k:v}})
assert check({**r,'failures':r['failures'][:-1]})
assert check({**r,'model_requests':1})
print('PASS evidence validator self-test')
