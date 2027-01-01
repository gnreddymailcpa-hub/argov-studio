import sys,runpy
sys.argv=['stage83.py']
sys.path.insert(0,'/tmp/s83b/studio/tests')
m=runpy.run_path('/tmp/s83b/studio/tests/stage83.py',run_name='h')
run,generate=m['run'],m['generate']
from triallens82.safety83 import analyze,normalize,scope,plan_ids
from triallens82.stage80_analysis import load_study
n=sum(run(generate(i)) for i in range(5))
d=normalize(load_study(generate(0)))
assert not analyze(d,'overview')['source_rows']
d['tables']['Subjects']['rows'][0]['v']['SAFFL']='?'
assert analyze(d,'overview')['hold']
bad=0
for p in [[],['quality'],['safety','safety'],['safety','protected_action'],['safety',1]]:
    try: plan_ids({'plan':p},['safety'],['population'])
    except ValueError: bad+=1
for view in ['overview','serious','event']:
    try: scope({'view':view,'context':'guided'},'protected_action')
    except ValueError: bad+=1
assert bad==8
# scope contexts
assert scope({'view':'overview','context':'focused'},'safety')==(['safety'],[])
assert scope({'view':'overview','context':'review'},'safety')==(['quality','safety'],['population'])
assert analyze(normalize(load_study(generate(1))),'challenge').get('hold')=='UNSUPPORTED_VIEW'
print(n,'generated workbook cases PASS; 8/8 invalid plan/scope rejections; context scoping and challenge-view HOLD PASS')
