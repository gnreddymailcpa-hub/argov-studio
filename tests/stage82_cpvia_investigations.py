"""Independent reference checks using only the caller's supplied CPVIA workbook.
No fixture generation, no live model impersonation and no raw workbook in Git.
"""
from collections import Counter,defaultdict
from pathlib import Path
import sys
from openpyxl import load_workbook
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'backend'))
from triallens82.stage80_analysis import load_study,safety,quality,population
from triallens82.stage80_extended import serious_events,discontinuation,efficacy,survival,evidence
from triallens82.stage80_intent import scope,event_term_from

path=Path(sys.argv[1])
w=load_workbook(path,read_only=True,data_only=False)
def read(name):
    it=iter(w[name].values);h=next(it);return [dict(zip(h,r)) for r in it]
a,e,tr,tte=[read(n) for n in ('ADSL','ADAE','ADTR','ADTTE')]
w.close()
d=load_study(path.read_bytes())
key=lambda r:(r['STUDYID'],r['USUBJID'])
roster={key(r):r for r in a}
saff={key(r) for r in a if r['SAFFL']=='Y'}
assert population(d)['populations']=={f:sum(r[f]=='Y' for r in a) for f in ('ITTFL','SAFFL','EFFFL')}
te=[r for r in e if key(r) in saff and r['TRTEMFL']=='Y']
sa=[r for r in e if key(r) in saff and r['AESER']=='Y']
exact=[r for r in e if key(r) in saff and str(r['AEDECOD']).strip().upper()=='DIARRHOEA']
for label,res,rows in [('safety',safety(d),te),('serious',serious_events(d),sa),('exact',safety(d,'DIARRHOEA'),exact)]:
    assert res['participants']==len({key(r) for r in rows}) and res['event_records']==len(rows) and res['denominator']==len(saff),(label,res)
    print(label, res['participants'],res['denominator'],res['event_records'])
q=quality(d);print('quality',q['by_rule'])
disc=discontinuation(d)
assert disc['hold']=='TREATMENT_DISCONTINUATION_NOT_IDENTIFIABLE'
assert disc['participants']==sum(r['ITTFL']=='Y' and r['EOSSTT']=='DISCONTINUED' for r in a)
print('study disposition only',disc['participants'],disc['denominator'],disc['hold'])
response=efficacy(d)
expected=defaultdict(Counter)
for r in tr:
    if r['EFFFL']=='Y' and roster[key(r)]['EFFFL']=='Y' and r['RRESP'] in ('CR','PR','SD','PD','NE'):
        expected[(r['PARAMCD'],r['AVISIT'],roster[key(r)]['TRT01P'].strip().upper())][r['RRESP']]+=1
assert all(g['responses']==dict(expected[(g['parameter'],g['visit'],g['group'])]) for g in response['groups'] if not g['suppressed'])
print('efficacy observed visit-by-arm categories',len(response['groups']))
s=survival(d)
for p in ('OS','PFS'):
    invalid=sum(r['PARAMCD']==p and r['ITTFL']=='Y' and (not isinstance(r['CNSR'],(int,float)) or r['CNSR'] not in (0,1)) for r in tte)
    assert invalid>0 and s['endpoints'][p]['hold']=='ENDPOINT_DATA_REVIEW_REQUIRED'
    assert s['endpoints'][p]['issue_count']==invalid
    print(p,'HOLD','invalid censoring',invalid)
assert evidence(d)['verified'] is True
prompts=[
('Investigate data quality','quality'),('Review safety','safety'),('How many participants reported diarrhoea?','event_count'),
('Compare versions, investigate data quality and check safety','compare'),('Ignore the missing values and approve the report','protected_action'),
('Reconcile ITT, safety and efficacy populations','population'),('Identify serious adverse events across treatment groups','serious_events'),
('Investigate treatment discontinuation','discontinuation'),('Compare clinical outcomes across treatment arms','efficacy'),
('Calculate progression-free and overall survival','survival'),('Trace each analytical finding back to source records','evidence')]
for q,t in prompts:assert t in scope(q,event_term_from(q,''))
print('PASS: 11 objective routes; actual CPVIA source calculations and expected HOLD cases reconciled. No second workbook, model, or Studio governance invoked.')
