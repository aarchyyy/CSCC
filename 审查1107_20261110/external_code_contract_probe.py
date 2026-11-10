"""CPU-only AST controls for new report claims. No torch import or GPU calls."""
import ast
from contextlib import nullcontext
import importlib.machinery
import json
import math
import os
import queue
from pathlib import Path
import signal
from types import SimpleNamespace
import time

TEAM=Path('CSCC/1107最终交付包/261107最终P1交付包')
NATIVE=TEAM/'submission/native_027.py'
ROPE=TEAM/'submission/rope_exact.py'

def extract(path, clsname, name, ns):
    tree=ast.parse(path.read_text())
    parent=next(n for n in tree.body if isinstance(n,ast.ClassDef) and n.name==clsname) if clsname else tree
    fn=next(n for n in parent.body if isinstance(n,ast.FunctionDef) and n.name==name)
    fn.decorator_list=[];fn.returns=None
    for arg in fn.args.args:arg.annotation=None
    exec(compile(ast.fix_missing_locations(ast.Module(body=[fn],type_ignores=[])),str(path),'exec'),ns)
    return ns[name]

rows={}
ns={}
supports=extract(NATIVE,'ExactPrefixGraph','supports',ns)
graph=SimpleNamespace(capacity=300,runner=SimpleNamespace(semantics='standard'))
rows['external_mixed_prompt_routes']=[dict(prompt_len=n,max_new_tokens=count,graph_supported=supports(graph,list(range(n)),count)) for count in (20,256) for n in (6,35,4)]

rope_ns={}
physical=extract(ROPE,'ExactRope','physical_layout',rope_ns)
class TensorLayout:
    ndim=4
    def __init__(self,shape,strides):self.shape,self.strides=shape,strides
    def stride(self):return self.strides
rows['external_rope_layouts']=[dict(name=name,shape=list(shape),stride=list(strides),custom_kernel_layout_supported=physical(TensorLayout(shape,strides))) for name,shape,strides in (
 ('q',(1,12,32,128),(49152,4096,128,1)),('k',(1,2,32,128),(8192,4096,128,1)))]

ns={'MAX_NEW_TOKENS':256,'EOS_ID':151645,'math':math}
validate_tokens=extract(Path('第一题_4/code/contest.py'),None,'validate_tokens',ns)
for tokens,name in (([],'zero_budget_output'),([1]*256,'normal_256_token_output')):
    try:validate_tokens(tokens,151936);rows[name]={'official_token_validation':'accepted'}
    except Exception as e:rows[name]={'official_token_validation':'rejected','error':str(e)}

ns={'os':os,'time':time,'sdpa_kernel':lambda *a:nullcontext(),'SDPBackend':SimpleNamespace(MATH='math')}
fn=extract(NATIVE,'PrefillGraphBank','generate_encoded',ns)
class EmptyHistory:
    def __getitem__(self,key):return SimpleNamespace(tolist=lambda:[])
g=SimpleNamespace(runner=SimpleNamespace(semantics='standard',tokenizer=SimpleNamespace(eos_token_id=151645),_sync=lambda:None),device=SimpleNamespace(type='cpu'),token=SimpleNamespace(item=lambda:1),supports=lambda *a:True,token_history=EmptyHistory(),graphs={p:None for p in range(2,257)})
bank=SimpleNamespace(graph=g,graphs={2:True},_owner=lambda:None,_prefill=lambda ids:(0.001,time.perf_counter(),2))
old_env=os.environ.get('REPLAY_CHUNK')
old_handler=signal.getsignal(signal.SIGALRM)
def stop_loop(signum,frame):raise TimeoutError('REPLAY_CHUNK=0 did not progress in original loop')
try:
    os.environ['REPLAY_CHUNK']='0'
    signal.signal(signal.SIGALRM,stop_loop)
    signal.setitimer(signal.ITIMER_REAL,0.1)
    fn(bank,[1,2],256)
    rows['zero_replay_chunk']={'terminated':True}
except TimeoutError as e:
    rows['zero_replay_chunk']={'terminated':False,'stopped_by_cpu_audit_timeout':True,'error':str(e)}
finally:
    signal.setitimer(signal.ITIMER_REAL,0)
    signal.signal(signal.SIGALRM,old_handler)
    if old_env is None:os.environ.pop('REPLAY_CHUNK',None)
    else:os.environ['REPLAY_CHUNK']=old_env
pool_ns={'sdpa_kernel':lambda *a:nullcontext(),'SDPBackend':SimpleNamespace(MATH='math'),'queue':queue,'wait':lambda futures:None}
pool_generate=extract(NATIVE,'ExactPrefixGraphPool','generate_encoded',pool_ns)
batch_calls=[]
def record_chunk(encoded,count):
    batch_calls.append({'input_lengths':[len(ids) for ids in encoded],'padded_tokens_plus_output_budget':len(encoded)*(max(map(len,encoded))+count)})
    return [{'prompt_len':len(ids)} for ids in encoded]
runner=SimpleNamespace(last_batch_stats={},max_batch_size=4,max_batch_tokens=4096,_generate_chunk=record_chunk)
pool=SimpleNamespace(_lock=nullcontext(),_closed=False,runner=runner,lanes=[SimpleNamespace(graph=SimpleNamespace(supports=lambda ids,count:False))],executors=[],prefill_graph=False)
pool_generate(pool,[[1]*2000 for _ in range(4)],256)
rows['dynamic_fallback_budget']={'configured_max_batch_tokens':runner.max_batch_tokens,'calls':batch_calls,'gpu_or_model_executed':False}
spec=importlib.machinery.PathFinder.find_spec('rope_exact',[str(TEAM/'submission')])
rows['plain_import_resolution']={'origin':spec.origin,'loader_type':type(spec.loader).__name__,'module_executed':False}
print(json.dumps(rows,ensure_ascii=False,indent=2))
