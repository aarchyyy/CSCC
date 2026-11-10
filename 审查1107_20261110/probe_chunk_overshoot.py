"""Execute original PrefillGraphBank.generate_encoded body with CPU replay stubs."""
import ast
from contextlib import nullcontext
import json
import os
from pathlib import Path
from types import SimpleNamespace
import time
import sys
source=Path(sys.argv[1])
tree=ast.parse(source.read_text())
cls=next(x for x in tree.body if isinstance(x,ast.ClassDef) and x.name=='PrefillGraphBank')
fn=next(x for x in cls.body if isinstance(x,ast.FunctionDef) and x.name=='generate_encoded')
fn.decorator_list=[]
module=ast.fix_missing_locations(ast.Module(body=[fn],type_ignores=[]))
ns=dict(os=os,time=time,sdpa_kernel=lambda *a:nullcontext(),SDPBackend=SimpleNamespace(MATH='math'))
exec(compile(module,str(source),'exec'),ns)
class Scalar:
 def item(self):return 1
class History:
 def __init__(self):self.values={}
 def __getitem__(self,s):
  return SimpleNamespace(tolist=lambda:[self.values[x] for x in range(s.start,s.stop)])
class Replay:
 def __init__(self,g,pos):self.g,self.pos=g,pos
 def replay(self):
  self.g.calls+=1
  self.g.token_history.values[self.pos]=151645 if self.pos==2 else 2

g=SimpleNamespace(runner=SimpleNamespace(_sync=lambda:None,semantics='standard',tokenizer=SimpleNamespace(eos_token_id=151645,decode=lambda *a,**kw:'stub')),
 device=SimpleNamespace(type='cpu'),token=Scalar(),token_history=History(),calls=0,supports=lambda *a:True)
g.graphs={pos:Replay(g,pos) for pos in range(2,257)}
bank=SimpleNamespace(graph=g,graphs={2:True},_owner=lambda:None,_prefill=lambda encoded:(0.001,time.perf_counter(),2))
out=ns['generate_encoded'](bank,[8,9],256)
print(json.dumps(dict(method='original PrefillGraphBank.generate_encoded AST body',returned_tokens=out['tokens'],
                     decode_replays=g.calls,expected_replays_for_immediate_eos=1,
                     extra_decode_forwards_after_eos=g.calls-1),indent=2))
