import importlib.util,json,sys
from types import SimpleNamespace
import torch
spec=importlib.util.spec_from_file_location('candidate',sys.argv[1]);m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
class Tokenizer:
    eos_token_id=7;pad_token_id=0
    def decode(self,tokens,**kw):return str(tokens)
class FakeModel:
    def __init__(self,at,value):self.calls=0;self.at=at;self.value=value
    def __call__(self,**kw):
        self.calls+=1;logits=torch.zeros((1,1,8));logits[...,1]=1
        if self.calls==self.at:logits[...,0]=self.value
        return SimpleNamespace(logits=logits,past_key_values=kw['past_key_values'])
results=[]
for label,call in [('first_intermediate',1),('second_intermediate',2),('last_prefill',3),('decode',4)]:
    for special in [float('nan'),float('inf'),-float('inf')]:
        r=m.BatchedGreedyRunner.__new__(m.BatchedGreedyRunner);r.device=torch.device('cpu');r.tokenizer=Tokenizer()
        r.model=FakeModel(call,special);r._sync=lambda:None;r.batch_replay=False;r.prefill_chunk_size=2;r.semantics='standard'
        try:r._generate_chunk([[1,2,3,4,5]],4)
        except FloatingPointError:results.append(dict(stage=label,value=str(special),raised=True,calls=r.model.calls))
        else:raise AssertionError((label,special))
print(json.dumps({'results':results},indent=2))
