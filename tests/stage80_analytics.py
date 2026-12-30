"""Independent file construction and expected results; no mocked analytical functions."""
import sys,io,random
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'backend'))
from openpyxl import Workbook
from stage80_analysis import load_study,safety,quality,population
def file(seed,n,broken=False):
    r=random.Random(seed);w=Workbook();a=w.active;a.title='ADSL';a.append(['STUDYID','USUBJID','TRT01A','SAFFL','ITTFL','EFFFL'])
    eligible=set()
    for i in range(n):
        flag='N' if i%7==0 else 'Y'
        a.append(['T',f'P{i}',f'Group {i%3}',flag,'Y','Y'])
        if flag=='Y':eligible.add(f'P{i}')
    e=w.create_sheet('ADAE');e.append(['STUDYID','USUBJID','AEDECOD','TRTEMFL'])
    selected=[]
    for j in range(n*3):
        k=f'P{r.randrange(n)}';term=r.choice(['DIZZINESS','NAUSEA']);flag=r.choice(['Y','N'])
        e.append(['T',k,term,flag])
        if flag=='Y' and k in eligible:selected.append(k)
    if broken:e.append(['T','MISSING','NAUSEA','Y'])
    t=w.create_sheet('ADTTE');t.append(['STUDYID','USUBJID','CNSR']);t.append(['T','P0','COMPLETED' if broken else 1])
    b=io.BytesIO();w.save(b);return b.getvalue(),len(eligible),len(set(selected)),len(selected)
for seed in range(30):
    raw,den,num,events=file(seed,12+seed)
    d=load_study(raw);s=safety(d)
    assert (s['denominator'],s['participants'],s['event_records'])==(den,num,events)
    assert s['repeat_events']==events-num and s['verified']
    assert population(d)['participants']==12+seed
    assert quality(d)['issue_count']==0
    raw,*_=file(seed,12+seed,True);d=load_study(raw)
    assert safety(d)['hold']=='REVIEW_REQUIRED'
    assert quality(d)['by_rule']=={'INVALID_OR_MISSING_CENSOR':1,'MISSING_PARTICIPANT_LINK':1}
print('PASS: 30 independently generated workbooks + 30 missing-link/censor variants, actual calculations and expected-result assertions.')
if len(sys.argv)>1:
    d=load_study(Path(sys.argv[1]).read_bytes());s=safety(d);q=quality(d)
    assert (s['participants'],s['denominator'],s['event_records'])==(42,57,90)
    assert q['by_rule']['INVALID_NUMERIC']==8 and q['by_rule']['INVALID_OR_MISSING_CENSOR']==8
    print('PASS: CPVIA reference, actual 42/57/90; 8 numeric and 8 censoring issues.')
