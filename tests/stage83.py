"""Compare governed safety calculations with an independent pandas-free workbook read."""
from pathlib import Path
from collections import Counter
from io import BytesIO
from openpyxl import Workbook, load_workbook
import sys,json
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'backend'))
from triallens82.safety83 import analyze, normalize, scope, plan_ids
from triallens82.stage80_analysis import load_study

def run(raw):
    w=load_workbook(BytesIO(raw),read_only=True,data_only=True)
    def rows(s):
        it=iter(s.values)
        h=next(it)
        return [dict(zip(h,r)) for r in it]
    a,e=map(rows,list(w)[:2])
    w.close()
    key='USUBJID' if 'USUBJID' in a[0] else 'Patient ID'
    elig={i[key]:i.get('TRT01A',i.get('Arm')) for i in a if i.get('SAFFL',i.get('Safety'))=='Y'}
    eligible=[x for x in e if x[key] in elig and x.get('TRTEMFL',x.get('TEAE'))=='Y']
    study=normalize(load_study(raw))
    cases=[('overview',''),('groups',''),('repeat','')]
    if 'AESER' in e[0]: cases += [('serious',''),('severe','')]
    cases += [('event',x.lower()) for x in sorted({r['AEDECOD'] for r in eligible})]
    for view,term in cases:
        result=analyze(study,view,term)
        assert result.get('verified'), (view,result.get('hold'))
        rows=[x for x in eligible if (view!='event' or x['AEDECOD'].lower()==term)
              and (view!='serious' or x['AESER']=='Y') and (view!='severe' or x['AESEV']=='SEVERE')]
        counts=Counter(x[key] for x in rows)
        hits=[x for x in counts if counts[x]>=(2 if view=='repeat' else 1)]
        assert (result['participants'],result['denominator'],result['event_records'],result['repeat_events'])==(len(hits),len(elig),len(rows),len(rows)-len(counts))
        for group in result['groups']:
            arm=group['group']
            n=sum(g.upper()==arm for g in elig.values())
            assert n==group['denominator']
            assert group['participants']==(None if n<5 else sum(elig[i].upper()==arm for i in hits))
    assert analyze(study,'event','absent test term').get('hold')
    s=analyze(study,'overview')
    print(len(cases),'scopes',s['participants'],'of',s['denominator'],s['event_records'],'reports')
    return len(cases)

def generate(i):
    w=Workbook()
    a=w.active;a.title='Subjects'
    a.append(['Arm','Safety','Patient ID'])
    b=w.create_sheet('Observations')
    b.append(['AEDECOD','TEAE','Patient ID','AESER','AESEV'])
    for j in range(1,13+i):
        a.append(['A' if j%3 else 'B','Y' if j%7 else 'N',j])
        for k in range((j+i)%4):
            b.append(['Headache' if k else 'Fatigue','Y' if j%4 else 'N',j,'N' if j%2 else 'Y','SEVERE' if k else 'MILD'])
    out=BytesIO();w.save(out);return out.getvalue()

if __name__=='__main__':
    assert len(sys.argv)>=4, 'Pass the CPVIA original, revised, and NewStudy file paths'
    n=sum(run(Path(p).read_bytes()) for p in sys.argv[1:4])
    n+=sum(run(generate(i)) for i in range(5))
    d=normalize(load_study(generate(0)))
    assert not analyze(d,'overview')['source_rows']
    d['tables']['Subjects']['rows'][0]['v']['SAFFL']='?'
    assert analyze(d,'overview')['hold']
    for p in [[],['quality'],['safety','safety'],['safety','protected_action'],['safety',1]]:
        try: plan_ids({'plan':p},['safety'],['population'])
        except ValueError: pass
        else: raise AssertionError('invalid plan accepted')
    for view in ['overview','serious','event']:
        try: scope({'view':view,'context':'guided'},'protected_action')
        except ValueError: pass
        else: raise AssertionError('mismatched view')
    if len(sys.argv)>4:
        traces=[json.loads(line) for line in Path(sys.argv[4]).read_text().splitlines()]
        assert len(traces)==6
        for t in traces:
            assert plan_ids(t['output'],t['required'],t['optional'])
        print('6 offline model outputs validated')
    print(n,'workbook cases passed plus malformed flag, small group, view and plan checks')
