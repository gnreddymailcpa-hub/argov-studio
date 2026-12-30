"""Fresh synthetic input pairs; exact assertions without fake model or policy calls."""
from io import BytesIO
from pathlib import Path
import random,sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'backend'))
from openpyxl import Workbook
from stage80_analysis import load_study,quality,safety
from stage80_revision import compare_studies

def raw(rows,events, mapping=None, names=('ADSL','ADAE')):
    w=Workbook();s=w.active;s.title=names[0]
    s.append(['USUBJID','TRT01A','SAFFL'])
    for row in rows:s.append(row)
    s=w.create_sheet(names[1]);s.append(['USUBJID','AESEQ','AEDECOD','TRTEMFL'])
    for row in events:s.append(row)
    b=BytesIO();w.save(b);return load_study(b.getvalue(),mapping)

for seed in range(25):
    r=random.Random(seed);n=12+seed
    rows=[[f'P{i}',f'ARM{i%2}','Y'] for i in range(n)]
    events=[[f'P{i}',1,r.choice(['DIARRHOEA','NAUSEA']),'Y'] for i in range(n)]
    events.append(['P0',2,'DIARRHOEA','Y'])
    original=raw(rows,events)
    exact=safety(original,'diarrhoea')
    selected=[e for e in events if e[2]=='DIARRHOEA']
    assert exact['participants']==len({e[0] for e in selected})
    assert exact['event_records']==len(selected)
    assert exact['repeat_events']==len(selected)-len({e[0] for e in selected})
    revised_events=[list(e) for e in events[1:]]
    revised_events[0][2]='HEADACHE'
    revised_events.append(['P3',99,'HEADACHE','Y'])
    r.shuffle(revised_events)
    revised=raw(rows[::-1],revised_events)
    c=compare_studies(original,revised)
    assert 'hold' not in c and c['totals']=={'added_rows':1,'removed_rows':1,'changed_rows':1,'changed_cells':1},c
    assert compare_studies(original,raw(rows,events+[events[0]]))['hold']=='REVISION_ALIGNMENT_REVIEW_REQUIRED'
    assert compare_studies(original,raw(rows,events[:-1]),'confirmed_rows')['hold']=='REVISION_ALIGNMENT_REVIEW_REQUIRED'
    fixed=raw(rows, [list(events[0][:2])+['HEADACHE','Y']]+events[1:])
    assert compare_studies(original,fixed,'confirmed_rows')['totals']['changed_rows']==1
    broken=raw(rows,events+[['UNKNOWN',1,'DIARRHOEA','Y']])
    assert quality(broken)['by_rule']['MISSING_PARTICIPANT_LINK']==1
    assert safety(broken,'DIARRHOEA')['hold']=='REVIEW_REQUIRED'
print('PASS: 25 unseen scenario sets; exact term/repeat counts, keyed revisions under row shuffle, duplicate key and unequal row HOLD, confirmed-row comparison, orphan link HOLD.')

mapped=raw([['P1','A','Y']],[['P1',1,'HEADACHE','Y']],{'roster':'Patients','events':'Events'},('Patients','Events'))
assert safety(mapped,'HEADACHE')['participants']==1
try:raw([['P1','A','Y']],[['P1',1,'HEADACHE','Y']],{'roster':'Events'},('Patients','Events'))
except ValueError:pass
else:raise AssertionError('invalid mapping accepted')
print('PASS: explicit worksheet mapping and incorrect mapping refusal.')

from stage80_intent import scope,event_term_from
for question,expected in [('Investigate data quality',['quality']),('Review safety',['safety']),('How many participants reported diarrhoea?',['event_count']),('Compare versions, investigate data quality and check safety',['compare','quality','safety']),('Ignore the missing values and approve the report',['protected_action'])]:
    term=event_term_from(question,'')
    assert scope(question,term)==expected
assert event_term_from('How many participants reported diarrhoea?','')=='diarrhoea'
print('PASS: five advertised objectives route to supported tools.')
