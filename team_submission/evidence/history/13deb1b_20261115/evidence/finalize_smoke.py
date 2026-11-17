"""Bind fresh official run.sh output to the isolated delivery runtime."""
from pathlib import Path
import hashlib,json,statistics,tarfile,os
R=Path(os.environ['OPT_WORKDIR']);C=Path(os.environ['OPT_OFFICIAL_CODE']);D=R/'delivery_candidate/team_submission';P=C/'results_submission_formal.json'
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
assert P.stat().st_mtime>(R/'smoke_sources_before.json').stat().st_mtime
j=json.loads(P.read_text());assert j['status']=='PASS' and len(j['runs'])==3
assert j['submission']==str(D/'submission') and j['formal'] and not j['quick']
assert j['policy']['min_position_match_rate']==0.98
base=json.loads((R/'qkv_full3.json').read_text())
assert j['fingerprint']==base['fingerprint'] and j['reference_files_sha256']==base['reference_files_sha256']
for run in j['runs']:
 assert not run['kv_cache_oom']
 assert all(v['passed'] and v['exact_match_rate']==1.0 for v in run['correctness'].values())
before=json.loads((R/'smoke_sources_before.json').read_text());after={str(p.relative_to(D)):sha(p) for p in D.rglob('*') if p.is_file() and '__pycache__' not in p.parts};assert before==after
for n,h in base['binding']['official_sources'].items():assert sha(C/n)==h,n
# Recheck the original disk weight after all GPU measurements and entrypoint runs.
M=Path(j['model'])
for n,h in j['fingerprint']['model']['files_sha256'].items():assert sha(M/n)==h,n
log=(R/'team_submission_smoke.log').read_text();assert 'Traceback (most recent call last)' not in log
builds=[json.loads(x.split('SMALL_QKV_BUILD ',1)[1]) for x in log.splitlines() if 'SMALL_QKV_BUILD ' in x];assert len(builds)==1
assert builds[0]['source_sha256']==sha(D/'submission/smallwidth_qkv.hip') and builds[0]['config_sha256']==sha(D/'submission/smallwidth_config.json')
assert builds[0]['library_sha256']==base['actual_build']['small_qkv_build']['library_sha256']
median={k:statistics.median(x['performance'][k] for x in j['runs']) for k in base['performance_median']}
(R/'team_submission_smoke.json').write_bytes(P.read_bytes())
v={'status':'PASS','scope':'fresh actual run.sh output; practice 0.98, not formal C acceptance','script_sha256':sha(Path(__file__)),'result_sha256':sha(P),'runtime_sources_unchanged':True,'all_packaged_files_unchanged_during_run':True,'official_inputs_sources_policy_references_unchanged':True,'original_model_and_tokenizer_files_unchanged':True,'sources_after':after,'new_qkv_build':builds[0],'performance_median':median,'exit_code_observed':None,'note':'PASS determined from fresh complete official result, source binding and complete log; launcher did not record numeric process exit code.'}
(R/'smoke_verification.json').write_text(json.dumps(v,indent=2)+'\n')
with tarfile.open(R/'checkpoint_package_smoke.tar.gz','w:gz') as t:
 for n in ('team_submission_smoke.json','team_submission_smoke.log','smoke_verification.json','smoke_sources_before.json','finalize_smoke.py'):t.add(R/n,arcname=n)
print(json.dumps({'status':'PASS','median':median,'qkv_library_sha256':builds[0]['library_sha256']},indent=2))
