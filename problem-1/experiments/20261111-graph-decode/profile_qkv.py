"""Diagnostic profiler run; timings include profiler overhead and are not scores."""
import json,os,sys,time
from pathlib import Path
import torch
from torch.profiler import profile,ProfilerActivity

root=Path(os.environ['OPT_WORKDIR']);code=Path(os.environ['OPT_OFFICIAL_CODE'])
os.environ.update(FUSED_QKV='1',HF_HUB_OFFLINE='1',TRANSFORMERS_OFFLINE='1')
sys.path.insert(0,str(root/'qkv_candidate/submission'))
from submission import create_runner
prompts=[json.loads(line)['prompt'] for line in (code/'data/dataset_B_throughput.jsonl').read_text().splitlines()][:4]
runner=create_runner(os.environ['MODEL_PATH'])
try:
    runner.generate_batch(prompts,max_new_tokens=16)
    torch.cuda.synchronize()
    with profile(activities=[ProfilerActivity.CPU,ProfilerActivity.CUDA]) as p:
        rows=runner.generate_batch(prompts,max_new_tokens=256)
        torch.cuda.synchronize()
    items=[]
    for e in p.key_averages():
        items.append({'name':e.key,'count':e.count,'cpu_total_us':e.cpu_time_total,
                      'self_cpu_us':e.self_cpu_time_total,'device_us':e.self_device_time_total})
    out={'note':'Diagnostic profiler; overhead and Graph/stream attribution limit conclusions. Not a benchmark.',
         'samples':len(rows),'token_counts':[len(x['tokens']) for x in rows],
         'batch_stats':runner.last_batch_stats,'events':sorted(items,key=lambda x:x['device_us'],reverse=True)}
    (root/'qkv_profile.json').write_text(json.dumps(out,indent=2)+'\n')
    print('TOP_DEVICE_EVENTS',json.dumps(out['events'][:20]),flush=True)
    print('TOP_CPU_EVENTS',json.dumps(sorted(items,key=lambda x:x['self_cpu_us'],reverse=True)[:20]),flush=True)
finally:runner.close()
