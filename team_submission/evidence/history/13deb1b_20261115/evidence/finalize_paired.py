"""Offline-only recovery after all eight measurements completed; no GPU rerun."""
import hashlib,json,statistics,sys
from pathlib import Path
R=Path(sys.argv[1]).resolve() if len(sys.argv)>1 else Path(__file__).resolve().parent
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
P=R/'paired_qkv.json';raw=P.read_bytes();p=json.loads(raw)
assert p['status']=='FAIL' and len(p['runs'])==8
assert p['error']['type']=='FileNotFoundError' and p['error']['message'].endswith("/admission_rule.json'")
assert p['error']['stage']=='paired_B'
assert p['order']==[x['label'] for x in p['runs']]
assert p['observations_per_label']=={'control':4,'candidate':4}
assert p['full3_status']=='PASS' and p['full3_sha256']==sha(R/'qkv_full3.json')
for x in p['runs']:
 assert x['seq_matches_first_control'] and x['batch_matches_first_control'] and x['seq_matches_batch']
 for d in x['seq_dispatch']+[x['batch_dispatch']]:assert d['graph_requests']==d['requests'] and d['prefill_graph_requests']==d['requests'] and d['dynamic_single_requests']==0
median={k:{label:statistics.median(x[k] for x in p['runs'] if x['label']==label) for label in ('control','candidate')} for k in p['median']}
assert p['median']==median
for label in ('candidate','control'):
 for n,h in p['binding']['sources'][label].items():assert sha(R/label/'submission'/n)==h,(label,n)
p['sources_after']={label:{n:sha(R/label/'submission'/n) for n in p['binding']['sources'][label]} for label in ('candidate','control')}
assert p['binding']['script_sha256']==sha(R/'qkv_full_gate.py')
rule=json.loads((R/'admission_rule.json').read_text());assert rule['ttft_reduction_must_exceed']==0.01 and rule['max_tpot_increase']==rule['max_decode_reduction']==0.02
changes={'decode_gain':median['decode_tokens_per_sec']['candidate']/median['decode_tokens_per_sec']['control']-1,'tpot_reduction':1-median['tpot_ms']['candidate']/median['tpot_ms']['control'],'ttft_reduction':1-median['ttft_ms']['candidate']/median['ttft_ms']['control']}
assert changes==p['relative_changes']
p['admission_passed']=changes['ttft_reduction']>0.01 and changes['tpot_reduction']>=-0.02 and changes['decode_gain']>=-0.02
p['admission_rule']=rule;p['output_identity_passed']=True;p['status']='PASS'
p['decision']='ELIGIBLE_FOR_REVIEWED_INTEGRATION' if p['admission_passed'] else 'KEEP_EXPERIMENT_ONLY_INSUFFICIENT_PAIRED_GAIN'
p['postprocessing_recovery']={'cause':p.pop('error'),'raw_failed_record_sha256':hashlib.sha256(raw).hexdigest(),'recovery_script_sha256':sha(Path(__file__)),'predeclared_rule_commit':'29e2973','rule_sha256':sha(R/'admission_rule.json'),'no_samples_edited_or_remeasured':True,'sources_unchanged_after_eight_samples':True}
(R/'paired_qkv_raw_finalizer_failure.json').write_bytes(raw)
P.write_text(json.dumps(p,indent=2,ensure_ascii=False,allow_nan=False)+'\n')
print(json.dumps({'status':p['status'],'admission':p['admission_passed'],'median':median,'changes':changes},indent=2))
