"""Offline CPU planner. No HTTP listener, downloads, or hosted model clients."""
import hashlib,itertools,json
from pathlib import Path

WEIGHTS='6a1a2eb6d15622bf3c96857206351ba97e1af16c30d7a74ee38970e434e9407e'
PLANS=[",".join(p) for n in (1,2,3) for p in itertools.permutations(("changes","quality","safety"),n)]
class Planner:
    def __init__(self,path):
        from llama_cpp import Llama,LlamaGrammar
        with Path(path).open('rb') as f:
            if hashlib.file_digest(f,'sha256').hexdigest()!=WEIGHTS:
                raise ValueError('Unrecognised model digest')
        self.model=Llama(model_path=str(path),n_ctx=1024,n_threads=2,verbose=False)
        self.grammars={n:LlamaGrammar.from_string('root ::= '+' | '.join(json.dumps(x) for x in PLANS if not n or x.count(',')+1==n),verbose=False) for n in (0,1,2,3)}
        self.calls=0
    def __call__(self,prompt,n):
        if not isinstance(prompt,str) or len(prompt)>1600 or not prompt.startswith('Plan read-only'):
            raise ValueError('Invalid planning envelope')
        self.calls+=1
        out=self.model.create_chat_completion(messages=[dict(role='user',content=prompt)],temperature=0,max_tokens=20,grammar=self.grammars[n])
        return out['choices'][0]['message']['content'].strip()
