import sys,runpy
sys.argv=['x']
m=runpy.run_path('/tmp/s83b/studio/tests/stage83.py',run_name='h')
from pathlib import Path
from triallens82.safety83 import analyze,normalize
from triallens82.stage80_analysis import load_study
raw=Path('/tmp/s83b/trial/tests/NewStudy.xlsx').read_bytes()
n=m['run'](raw)
r=analyze(normalize(load_study(raw)),'event','headache')
print('NewStudy headache',r.get('participants'),'of',r.get('denominator'),'reports',r.get('event_records'),'verified',r.get('verified'))
for f in ['Stage68_ADAE_ADSL.xlsx','UnseenStudy.xlsx','Stage70_Unseen.xlsx','UnseenStudy_malformed.xlsx','Age_small_group.xlsx']:
    s=analyze(normalize(load_study(Path('/tmp/s83b/trial/tests/'+f).read_bytes())),'overview')
    print(f, 'verified' if s.get('verified') else 'HOLD '+str(s.get('hold')), s.get('participants'), s.get('denominator'))
