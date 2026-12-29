"""Validate a redacted preview evidence file. No network, secrets or database access."""
from datetime import datetime
from collections import Counter
import json,sys,math
from pathlib import Path

def check(record):
    pending=[]
    def need(condition,label):
        if not condition:
            pending.append(label)
    def nonnegative(v):
        return type(v) is int and v>=0
    def evidence(v):
        return isinstance(v,str) and v.strip().lower() not in ('','unknown','pending','tbd','n/a')
    need(record.get('environment')=='preview','Preview only')
    failures=record.get('failures',[])
    need(Counter(x.get('suite') for x in failures)=={'cpvia':2,'synthetic':7,'numeric':2},'O75-4 original failure counts')
    need(len({x.get('id') for x in failures})==11,'O75-4 unique check IDs')
    for i,x in enumerate(failures):
        need(all(evidence(x.get(k)) for k in ('id','expected','observed','cause','evidence')) and
             x.get('rerun')=='PASS',f'O75-4 evidence and rerun for row {i+1}')
    suite=record.get('independent',{})
    need(suite.get('original_pass')==62 and suite.get('original_fail')==2 and
         suite.get('corrected_pass')==65 and suite.get('corrected_fail')==0 and
         evidence(suite.get('reviewed_diff')) and evidence(suite.get('extra_case')),
         'O75-5 original and corrected scripts, reviewed diff and additional case')
    times=record.get('seconds',{})
    for k in ('load','profile','distribution','group','link','compare','governance','review','large'):
        x=times.get(k)
        need(type(x) in (float,int) and math.isfinite(x) and x>0,'O75-6 timing '+k)
    need(evidence(record.get('network_evidence')) and record.get('study_transfers')==0 and
         record.get('model_requests')==0,'O75-6 redacted network review')
    before,after=[record.get(k,{}) for k in ('before','after')]
    for name,s in [('before',before),('after',after)]:
        need(s.get('kill_switch')=='on' and s.get('active') is False and s.get('cloud') is False
             and nonnegative(s.get('attempts')),'O75-7 '+name)
    need(before.get('attempts')==after.get('attempts'),'O75-7 attempt delta')
    try:
        a,b=[datetime.fromisoformat(x['utc'].replace('Z','+00:00')) for x in (before,after)]
        valid=a.utcoffset().total_seconds()==b.utcoffset().total_seconds()==0 and a<b and a.date()==b.date()
    except (AttributeError,KeyError,ValueError,TypeError):
        valid=False
    need(valid,'O75-7 timestamps in same UTC counter day')
    return pending

if __name__=='__main__':
    issues=check(json.loads(Path(sys.argv[1]).read_text()))
    print('\n'.join(issues) if issues else 'Evidence fields complete. Verify the underlying artifacts separately.')
    sys.exit(int(bool(issues)))
