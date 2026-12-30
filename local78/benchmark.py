"""Rerun the published 100 Stage 76 objectives. No clinical data."""
from engine import Planner
import json,subprocess,sys,time
from pathlib import Path
src='// Stage 76.'+Path('frontend/workspace.html').read_text().split('// Stage 76.')[1].split('// End planner prompt')[0]
cases=json.loads(Path('tests/qwen76-results.json').read_text())
if '--challenge' in sys.argv[3:]:
    cases=[(q,e,None) for q,e in json.loads(Path('local78/challenge.json').read_text())]
prompts=json.loads(subprocess.check_output(['node','-e',src+';console.log(JSON.stringify('+json.dumps([q for q,_,_ in cases])+'.map(q=>[prompt78(q),scope76(q).length])))']))
model=Planner(sys.argv[1])
rows=[]
for (question,expected,_),prompt in zip(cases,prompts):
    start=time.monotonic()
    actual=model(prompt[0],0 if '--all-lengths' in sys.argv[3:] else prompt[1])
    rows.append([question,expected,actual,round(time.monotonic()-start,3)])
    if len(rows)%10==0 or len(rows)==len(cases):
        Path(sys.argv[2]).write_text(json.dumps(rows,indent=2)+'\n')
        print(len(rows),sum(set(x.split(','))==set(y.split(',')) for _,x,y,_ in rows),sum(x==y for _,x,y,_ in rows),flush=True)
