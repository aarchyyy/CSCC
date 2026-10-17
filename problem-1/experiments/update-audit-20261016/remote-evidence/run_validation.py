"""Isolated updated-evaluator acceptance; caller holds the shared GPU lock."""
import hashlib, json, math, os, re, subprocess, sys, time, traceback
from pathlib import Path

ROOT=Path(__file__).resolve().parent
KEYS=('TOKEN_SEMANTICS','MAX_BATCH_SIZE','MAX_BATCH_TOKENS','BATCH_REPLAY','BATCH_REPLAY_RTOL','BATCH_REPLAY_LOG','PREFIX_GRAPH','PREFIX_GRAPH_LANES','PREFIX_GRAPH_CAPACITY','PREFIX_CLEAR_KV','PREFIX_PREFILL_GRAPH')
REPORT={'status':'RUNNING','steps':[],'scope':'New official evaluator, isolated reference and candidates, unchanged original inputs','trials':3}
LOGS=ROOT/'logs'
LOGS.mkdir(exist_ok=True)
ENV=os.environ.copy()
for key in KEYS: ENV.pop(key,None)
ENV.update(HF_HUB_OFFLINE='1',TRANSFORMERS_OFFLINE='1',PYTHONUNBUFFERED='1')

def sha(p):
    h=hashlib.sha256()
    with p.open('rb') as f:
        for c in iter(lambda:f.read(8*1024*1024),b''): h.update(c)
    return h.hexdigest()

def save():
    (LOGS/'execution.json').write_text(json.dumps(REPORT,ensure_ascii=False,indent=2)+'\n')

def verify():
    manifest=json.loads((ROOT/'remote-input-manifest.json').read_text())
    for p,d in manifest['files'].items(): assert sha(ROOT/p)==d, p
    for p,d in manifest['original'].items(): assert sha(Path(p))==d, p
    for p,d in manifest['model'].items(): assert sha(Path(p))==d, p
    if 'new_reference_sha256' in REPORT:
        assert sha(ROOT/'data/dataset_A_reference.json')==REPORT['new_reference_sha256'], 'New isolated reference changed'

def resource():
    return {'smi':subprocess.check_output(['rocm-smi','--showuse','--showmeminfo','vram','--showpids'],text=True)}

def idle():
    snap=resource()
    use=re.findall(r'(?:HCU|DCU|GPU) use \(\%\):\s*([\d.]+)',snap['smi'])
    memory=re.findall(r'vram Total Used Memory \(MiB\):\s*(\d+)',snap['smi'])
    assert len(use)==len(memory)==1, snap
    assert float(use[0])<=5 and int(memory[0])<=256,'Other GPU activity: '+str(snap)
    return snap

def run(label,command,kind='gate'):
    verify()
    row={'label':label,'command':command,'kind':kind,'idle_before':idle(),'status':'RUNNING'}
    REPORT['steps'].append(row);save()
    print('UPDATED_STEP_START '+label,flush=True)
    started=time.perf_counter()
    with (LOGS/(label+'.log')).open('x') as out:
        p=subprocess.Popen(command,cwd=ROOT,env=ENV,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,bufsize=1)
        for line in p.stdout:
            out.write(line);out.flush();print(line,end='',flush=True)
        code=p.wait()
    row.update(returncode=code,process_wall_s=time.perf_counter()-started,resource_after=resource(),status='PASS' if code==0 else 'FAIL')
    save();verify()
    assert code==0,label+' failed'
    print('UPDATED_STEP_END '+label,flush=True)

code=0
try:
    REPORT['before']=idle();verify()
    run('dump-standard-reference',[sys.executable,'-u','eval/evaluate.py','--submission','baseline','--dump-reference','--model',str(ROOT/'models/Qwen2.5-1.5B-Instruct')])
    ref=ROOT/'data/dataset_A_reference.json'
    REPORT['new_reference_sha256']=sha(ref)
    ref_data=json.loads(ref.read_text())
    assert len(ref_data['tokens'])==10
    REPORT['new_reference_metadata']=ref_data['metadata'];save()
    run('frozen-legacy-gate',[sys.executable,'-u','gate_updated.py','--mode','frozen-legacy'])
    run('frozen-standard-gate',[sys.executable,'-u','gate_updated.py','--mode','frozen-standard'])
    run('adapted-full-output-gate',[sys.executable,'-u','gate_updated.py','--mode','adapted'])
    for trial,order in enumerate((('baseline','adapted'),('adapted','baseline'),('baseline','adapted')),1):
        for mode in order:
            result=LOGS/f'{mode}-trial-{trial}-results.json'
            run(f'{mode}-trial-{trial}',[sys.executable,'-u','eval/evaluate.py','--submission',mode,'--model',str(ROOT/'models/Qwen2.5-1.5B-Instruct'),'--out',str(result)],'full_official_updated_evaluator')
            r=json.loads(result.read_text())
            assert r['correctness']['match_rate']==1.0 and r['correctness']['matched']==r['correctness']['total']==10 and not r['kv_cache_oom']
            assert r['performance']['batch_size']==10
            assert all(math.isfinite(r['performance'][key]) and r['performance'][key]>0 for key in ('ttft_ms','tpot_ms','prefill_tokens_per_sec','decode_tokens_per_sec'))
            output=(LOGS/f'{mode}-trial-{trial}.log').read_text()
            assert '[2/4 顺序性能] 开始，共 10 条' in output and '4/4 长上下文显存（3 条）' in output
            REPORT['steps'][-1].update(result_sha256=sha(result),result=r);save()
    REPORT['status']='UPDATED_STANDARD_FULL_GATES_AND_THREE_FULL_EVALUATOR_PAIRS_PASS'
except BaseException as e:
    code=1;REPORT.update(status='FAIL',error=repr(e));traceback.print_exc()
finally:
    try:verify();REPORT['protected_postflight']='PASS'
    except BaseException as e:code=1;REPORT.update(status='FAIL',postflight_error=repr(e))
    REPORT['after']=resource();save()
    print('UPDATED_FINAL_STATUS '+REPORT['status'],flush=True)
sys.exit(code)
