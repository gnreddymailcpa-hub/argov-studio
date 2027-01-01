"""Offline only. Supply local GGUF path as first argument. Never downloads a model."""
import json,sys,subprocess,time,itertools
from pathlib import Path
def planner(path):
    from llama_cpp import Llama,LlamaGrammar
    llm=Llama(model_path=path,n_ctx=768,n_threads=2,verbose=False)
    def propose(question,keys):
        grammar=LlamaGrammar.from_string('root ::= '+' | '.join(map(json.dumps,keys)),verbose=False)
        out=llm.create_chat_completion(messages=[dict(role='user',content=question)],temperature=0,max_tokens=16,grammar=grammar)
        return out['choices'][0]['message']['content'].strip()
    return propose
if __name__=='__main__':
    propose=planner(sys.argv[1])
    html=Path('frontend/study-tools.html').read_text()
    code=html[html.index('// Stage 76.'):html.index('function scope76')]
    groups=[('quality',['check missing values','investigate data quality','find gaps','look for duplicates','check outliers']),
            ('changes',['compare versions','check the revised file','what changed','compare the original and revised data','review changed cells']),
            ('safety',['check safety','count adverse events','review safety counts','check eligible participants','assess event counts']),
            ('changes,quality,safety',['compare versions then check quality and safety','review revised data for gaps and events','compare the original and revised files for errors and safety','check versions, missing values and adverse events','investigate revised study quality and safety'])]
    cases=[(prefix+q,expected) for prefix in ['','Please ','Can you ','For this study, ','I need you to '] for expected,qs in groups for q in qs]
    data=json.loads(subprocess.check_output(['node','-e',code+';console.log(JSON.stringify([plans76,'+json.dumps([q for q,_ in cases])+'.map(prompt76)]))']))
    start=time.monotonic()
    rows=[]
    for (q,expected),prompt in zip(cases,data[1]):
        result=data[0][propose(prompt,list(data[0]))]
        rows.append((q,expected,result))
        if len(rows)%20==0:print(len(rows),'set matches',sum(set(x.split(','))==set(y.split(',')) for _,x,y in rows),flush=True)
    print('exact order',sum(x==y for _,x,y in rows),'seconds',round(time.monotonic()-start,2))
    if len(sys.argv)>2:Path(sys.argv[2]).write_text(json.dumps(rows,indent=2))
