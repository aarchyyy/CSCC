"""Run original _generate_chunk AST body with tensor/model protocol stubs.
No real model, torch, GPU, or actual device arithmetic is used; this isolates guard control flow.
"""
import ast
from contextlib import nullcontext
import json
import os
from pathlib import Path
from types import SimpleNamespace
import time
import sys

source = Path(sys.argv[1])
tree = ast.parse(source.read_text())
cls = next(x for x in tree.body if isinstance(x, ast.ClassDef) and x.name == 'BatchedGreedyRunner')
fn = next(x for x in cls.body if isinstance(x, ast.FunctionDef) and x.name == '_generate_chunk')
fn.decorator_list = []
fn.returns = None
for arg in fn.args.args: arg.annotation = None
ns = dict(os=os,time=time,DynamicCache=lambda:object(),sdpa_kernel=lambda *a:nullcontext(),SDPBackend=SimpleNamespace(MATH='math'))

class FakeTensor:
    def __init__(self, value): self.value=value; self.dtype='long'
    @property
    def shape(self):
        v=self.value; dims=[]
        while isinstance(v,list):
            dims.append(len(v));v=v[0] if v else None
        return tuple(dims)
    def cumsum(self,*a): return self
    def __sub__(self,*a): return self
    def __eq__(self,*a): return SimpleNamespace(any=lambda:SimpleNamespace(item=lambda:False))
    def masked_fill_(self,*a): return self
    def unsqueeze(self,*a): return self
    def squeeze(self,*a): return FakeTensor([self.value[0][0]])
    def tolist(self): return self.value
    def add_(self,*a): return self

class InvalidLogits:
    def __init__(self,model,stage): self.model,self.stage=model,stage
    def __getitem__(self,k): return self
    def argmax(self,*a):
        # A torch argmax result is an integer even when an input contains NaN/Inf.
        self.model.unchecked_argmax_stages.append(self.stage)
        return FakeTensor([[0]])

class FakeModel:
    def __init__(self): self.calls=0;self.unchecked_argmax_stages=[]
    def __call__(self,**kwargs):
        self.calls+=1
        return SimpleNamespace(logits=InvalidLogits(self,'prefill' if self.calls==1 else 'decode'),
                               past_key_values=kwargs['past_key_values'])

finite_check_calls=[]
def isfinite(value):
    finite_check_calls.append(type(value).__name__)
    return SimpleNamespace(all=lambda:SimpleNamespace(item=lambda:False))

ns['torch']=SimpleNamespace(tensor=lambda value,**kw:FakeTensor(value),long='long',arange=lambda n,**kw:FakeTensor(list(range(n))),isfinite=isfinite)
exec(compile(ast.fix_missing_locations(ast.Module(body=[fn],type_ignores=[])),str(source),'exec'),ns)
runner=SimpleNamespace(device=SimpleNamespace(type='cpu'),tokenizer=SimpleNamespace(pad_token_id=151645,eos_token_id=151645,decode=lambda *a,**kw:'stub'),
                       batch_replay=False,prefill_chunk_size=1024,semantics='standard',_sync=lambda:None,model=FakeModel())
out=ns['_generate_chunk'](runner,[[1,2]],3)[0]
print(json.dumps(dict(method='original BatchedGreedyRunner._generate_chunk AST body',
                     real_tensor_arithmetic=False,model_calls=runner.model.calls,
                     finite_check_calls=finite_check_calls,
                     unchecked_argmax_stages=runner.model.unchecked_argmax_stages,
                     returned_tokens=out['tokens'],raised=False),indent=2))
