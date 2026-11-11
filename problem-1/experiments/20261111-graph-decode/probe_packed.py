"""Small finite-injection and batching checks for the repaired candidate on BW."""
import importlib.util, json, sys, threading, time
from types import SimpleNamespace
import torch

path=sys.argv[1]
spec=importlib.util.spec_from_file_location('repair_native', path)
native=importlib.util.module_from_spec(spec); spec.loader.exec_module(native)

class Tokenizer:
    eos_token_id=7; pad_token_id=0
    def decode(self, tokens, **kwargs): return str(tokens)
class Cache:
    def prepare(self, *args): pass
    def reset(self, **kwargs): pass
class Model:
    def __init__(self, mode): self.mode=mode
    def __call__(self, **kw):
        # Model output depends on a live device flag; capture does not bake in a NaN.
        bad = (self.mode == 1) if kw['input_ids'].shape[1] > 1 else ((self.mode == 2) | ((self.mode == 3) & (kw['cache_position'][0] == 3)))
        v=torch.ones((1, 1, 8),device=self.mode.device)
        v[..., 0]=torch.where(bad, torch.full_like(self.mode,float('nan')), torch.zeros_like(self.mode))
        v[..., 0]=torch.where((self.mode == 4) & (kw['input_ids'].shape[1] == 1), torch.full_like(self.mode, float('inf')), v[..., 0])
        v[..., 1]=2
        v[..., 7]=torch.where((self.mode == 3) & (kw['cache_position'][0] == 2), torch.full_like(self.mode,5), torch.zeros_like(self.mode))
        return SimpleNamespace(logits=v, past_key_values=kw.get('past_key_values'))

# CPU simulation of graph-pool dynamic dispatch; an oversized singleton is allowed.
r=SimpleNamespace(max_batch_size=4,max_batch_tokens=4096,semantics='standard',last_batch_stats={})
batches=[]
def generate(chunk, count):
    batches.append([len(x) for x in chunk]); return [{'length':len(x)} for x in chunk]
r._generate_chunk=generate
pool=native.ExactPrefixGraphPool.__new__(native.ExactPrefixGraphPool)
pool._lock=threading.Lock();pool._closed=False;pool.lanes=[SimpleNamespace(graph=SimpleNamespace(supports=lambda ids,count:False))]
pool.runner=r;pool.prefill_graph=False
out=pool.generate_encoded([[0]*2000,[0]*10,[0]*2000,[0]*5000],256)
assert batches == [[10],[2000],[2000],[5000]],batches
assert [x['length'] for x in out]==[2000,10,2000,5000]
results={'dynamic_batch_sizes':batches,'batch_order_preserved':True}

# Capture and replay the candidate's real graph-step code on a DCU with injected logits.
device=torch.device('cuda'); mode=torch.zeros((),device=device)
model=Model(mode); runner=SimpleNamespace(semantics='standard',tokenizer=Tokenizer(),_sync=lambda:torch.cuda.synchronize(),device=device)
g=native.ExactPrefixGraph.__new__(native.ExactPrefixGraph)
g.runner=runner;g.model=model;g.device=device;g.capacity=8;g.clear_kv=False;g.cache=Cache()
g.token=torch.zeros((1,1),dtype=torch.long,device=device);g.position=torch.zeros(1,dtype=torch.long,device=device)
g.token_history=torch.zeros(8,dtype=torch.long,device=device);g.finite_history=torch.ones(8,dtype=torch.bool,device=device)
g.prefill_finite=torch.ones((),dtype=torch.bool,device=device);g.host_first_token=torch.zeros(1,dtype=torch.long,pin_memory=True);g.graphs={}
stream=torch.cuda.Stream();stream.wait_stream(torch.cuda.current_stream())
with torch.cuda.stream(stream):
    for pos in (2,3,4):
        for _ in range(3):g._step(pos)
        stream.synchronize(); graph=torch.cuda.CUDAGraph()
        with torch.cuda.graph(graph,stream=stream):g._step(pos)
        g.graphs[pos]=graph
stream.synchronize()
for label,value in [('normal',0),('prefill_nan',1),('decode_nan',2),('eos_overshoot_nan',3),('decode_inf',4)]:
    mode.fill_(value)
    try:
        row=g.generate_encoded([2,3],3)
        results[label]={'raised':False,'tokens':row['tokens']}
    except FloatingPointError as exc:results[label]={'raised':True,'type':type(exc).__name__,'message':str(exc)}
assert not results['normal']['raised'] and results['prefill_nan']['raised'] and results['decode_nan']['raised'] and results['eos_overshoot_nan']['raised'] and results['decode_inf']['raised'],results

# The captured prefill kernel records non-finite status in its persistent flag.
bank=native.PrefillGraphBank.__new__(native.PrefillGraphBank);bank.graph=g
bank.inputs={2:torch.tensor([[2,3]],device=device)};bank.positions={2:torch.arange(2,device=device)}
mode.zero_()
with torch.cuda.stream(stream):
    for _ in range(3):bank._step(2)
    stream.synchronize();pg=torch.cuda.CUDAGraph()
    with torch.cuda.graph(pg,stream=stream):bank._step(2)
stream.synchronize()
mode.fill_(1);pg.replay();torch.cuda.synchronize()
results['captured_prefill_flag_on_nan']=bool(g.prefill_finite.item())
assert results['captured_prefill_flag_on_nan'] is False
# Exercise the real prefill-bank replay path, including the host-side exception.
bank.owner_thread_id=threading.get_ident();bank.host_inputs={2:torch.zeros((1,2),dtype=torch.long,pin_memory=True)}
bank.host_first_token=torch.zeros(1,dtype=torch.long,pin_memory=True);bank.graphs={2:pg};bank.original_generate=g.generate_encoded
mode.fill_(1)
try: bank.generate_encoded([2,3],3)
except FloatingPointError: results['captured_prefill_replay_raises']=True
else: raise AssertionError('captured prefill did not raise')
print(json.dumps(results,indent=2))
