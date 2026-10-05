#!/usr/bin/env python3
from pathlib import Path
import argparse, hashlib, importlib.util, json, shutil, tempfile
real=Path(__file__).resolve().parents[2]
parser=argparse.ArgumentParser(description="CPU-only final parser and synthetic-plan fixture")
parser.add_argument("--evidence",type=Path,required=True)
evidence=parser.parse_args().evidence.resolve()
sp=importlib.util.spec_from_file_location('final_adapter',real/'tools/final_paired.py');m=importlib.util.module_from_spec(sp);sp.loader.exec_module(m)
def js(p,x):
 p.parent.mkdir(parents=True,exist_ok=True);p.write_text(json.dumps(x,ensure_ascii=False,indent=2)+'\n')
def emitbin(p,N=128):
 import struct
 p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(struct.pack('<iiqqqq',0x53504d4d,1,9,23,N,9))
with tempfile.TemporaryDirectory(prefix='frontier-final-adapter-') as d:
 root=Path(d);m.ROOT=root
 for name in ('generate_shared_holdout.py','data_common.py','generate_frontier_data.py'):
  q=root/'scripts'/name;q.parent.mkdir(exist_ok=True);shutil.copyfile(real/'scripts'/name,q)
 shutil.copytree(real/'shared-holdout',root/'shared-holdout')
 shared,mapping=m.shared_holdout_panel(root/'shared-holdout');assert len(shared)==12
 (root/'shared-holdout/._fs01.bin').write_bytes(b'AppleDouble fixture')
 assert len(m.shared_holdout_panel(root/'shared-holdout')[0])==12
 (root/'shared-holdout/unexpected.bin').write_bytes(b'extra')
 try:m.shared_holdout_panel(root/'shared-holdout')
 except RuntimeError as e:assert 'count' in str(e)
 else:raise AssertionError('extra shared case accepted')
 (root/'shared-holdout/unexpected.bin').unlink()
 # Parse the complete local CPU adapter gate output; this is no DCU evidence.
 out=root/'gate-fixture';out.mkdir();gate=dict(id='r00-frontier-deep312-trial',version='trial',panel='frontier-deep312',kind='gate',round=0,command=['fixture'],cwd=str(root),files=[],expected_cases=0)
 valid=(evidence/'deep-default.stdout.log').read_text()
 def gatecheck(text):
  log=out/(gate['id']+'.log');log.write_text(text)
  (out/(gate['id']+'.exit')).write_text('0\n')
  js(out/(gate['id']+'.command.json'),dict(gate,exit_code=0,log_sha256=m.digest(log)))
  return m.observations(out,gate)
 assert gatecheck(valid)==[]
 for text in (valid.replace('FRONTIER_DEEP_VALIDATION_PASS','FRONTIER_DEEP_SPEC_PASS'),valid.replace('PASS case=frontier_deep_exact_distinct_degree63_M9_N128','REMOVED case=frontier_deep_exact_distinct_degree63_M9_N128'),valid.replace('frontier_deep_dynamic_last_mismatch_M9_N128','frontier_deep_dynamic_fifth_mismatch_M9_N128').replace('frontier_dynamic_frame=2','frontier_dynamic_frame=1')):
  try:gatecheck(text)
  except RuntimeError:pass
  else:raise AssertionError('malformed deep gate accepted')
 # Partial-tail216 parsing uses a real full CPU adapter output, never DCU evidence.
 gate.update(id='r00-frontier-partial216-trial',panel='frontier-partial216')
 partial=(evidence/'partial-default.stdout.log').read_text()
 assert gatecheck(partial)==[]
 malformed=[
  partial.replace('FRONTIER_PARTIAL_VALIDATION_PASS','FRONTIER_PARTIAL_SPEC_PASS'),
  partial.replace('static_cases=40 static_launches=120 dynamic_suites=12 dynamic_frames=96 total_checked_launches=216 original_stage3_separate=1 original_frontier324_separate=1 original_frontier312_separate=1','static_cases=39 static_launches=117 dynamic_suites=12 dynamic_frames=96 total_checked_launches=213 original_stage3_separate=1 original_frontier324_separate=1 original_frontier312_separate=1'),
  partial.replace('PASS case=frontier_partial_exact_distinct_degree64_M10_N128','REMOVED case=frontier_partial_exact_distinct_degree64_M10_N128'),
  partial.replace('frontier_partial_dynamic_last_mismatch_M10_N128','frontier_partial_dynamic_fifth_mismatch_M10_N128').replace('frontier_dynamic_frame=2','frontier_dynamic_frame=1'),
  partial.replace('M=10 N=128 nondefault_stream=1 finite=1 guards=1 double_cpu=1','M=9 N=128 nondefault_stream=1 finite=1 guards=1 double_cpu=1'),
  partial.replace('M=11 N=128 nondefault_stream=1 finite=1 guards=1 double_cpu=1','M=10 N=128 nondefault_stream=1 finite=1 guards=1 double_cpu=1'),
  partial.replace('frontier_dynamic_frame=7','frontier_dynamic_frame=8'),
 ]
 for text in malformed:
  assert text!=partial
  try:gatecheck(text)
  except RuntimeError:pass
  else:raise AssertionError('malformed partial gate accepted')
 spec=(evidence/'partial-spec.stdout.log').read_text()
 try:gatecheck(spec)
 except RuntimeError:pass
 else:raise AssertionError('host-only partial spec accepted as validation')
 # Fake headers + CPU-only metadata test the plan adapter, never a benchmark.
 publicnames=[('block_1024x1024x256_d25.bin',256),('longtail_1024x1024x256_d5.bin',256),('misaligned_250x130x40_d30.bin',40),('uniform_1024x1024x256_d50.bin',256),('uniform_2048x2048x512_d10.bin',512),('extreme_2048x2048x512_d1pct.bin',512)]
 for name,N in publicnames:emitbin(root/'package/数据集'/name,N)
 for i in range(8):emitbin(root/'package/数据集/dynamic'/f'd{i}.bin')
 js(root/'source-manifest.json',{str(p.relative_to(root/'package')):m.digest(p) for p in (root/'package').rglob('*.bin')})
 for panel,n in [('tuning',16),('holdout',12)]:
  for i in range(n):emitbin(root/'data'/panel/f'{panel}{i}.bin')
 js(root/'data/sha256-manifest.json',{str(p.relative_to(root/'data')):m.digest(p) for p in (root/'data').rglob('*.bin')})
 for panel,n in [('tuning',16),('holdout',12)]:
  for i in range(n):emitbin(root/'regression-data'/panel/f'old{panel}{i}.bin')
 js(root/'regression-data/manifest.json',{'fixture':True})
 js(root/'regression-sha256-manifest.json',{str(p.relative_to(root/'regression-data')):m.digest(p) for p in (root/'regression-data').rglob('*') if p.is_file()})
 oldrows=[]
 for panel,n in [('tuning',16),('holdout',12)]:
  for i in range(n):
   p=root/'previous-deep-data'/panel/f'previous{panel}{i}.bin';emitbin(p);oldrows.append(dict(panel=panel,file=str(p.relative_to(root/'previous-deep-data')),sha256=m.digest(p)))
 js(root/'previous-deep-data/manifest.json',{'cases':oldrows})
 js(root/'previous-deep-data/sha256-manifest.json',{str(p.relative_to(root/'previous-deep-data')):m.digest(p) for p in (root/'previous-deep-data').rglob('*') if p.is_file()})
 numeric={}
 for i in range(14):
  p=root/'numerics'/f'n{i}.bin';emitbin(p);numeric[p.name]={'sha256':m.digest(p)}
 js(root/'numerics/manifest.json',numeric)
 for v in (m.CONTROL,'trial'):
  p=root/'candidates'/(v+'.hip');p.parent.mkdir(exist_ok=True);p.write_text(v+' CPU fixture\n')
 controlsha=m.digest(root/'candidates/current_control.hip')
 js(root/'protocol.json',{'baseline':m.CONTROL,'baseline_sha256':controlsha,'final_pairs':6,'final_iters':200,'primary_metric':m.PRIMARY_DESCRIPTION})
 selection={'winner_version':'trial','dispatch_frozen':True,'holdout_not_used_for_selection':True,'guard_summary':'CPU fixture only','control_sha256':controlsha,'winner_sha256':m.digest(root/'candidates/trial.hip'),'primary_metric':m.PRIMARY}
 js(root/'selection.json',selection)
 m.snapshot_versions=lambda versions: ({'candidates/current_control.hip':controlsha},'stage3_validate')
 m.freeze(argparse.Namespace(selection=root/'selection.json',name='fixture'))
 plan=m.read_json(root/'final-paired/fixture/plan.json');tasks=plan['tasks']
 assert len(tasks)==166 and sum(t['round']>0 for t in tasks)==144 and sum(t['round']==0 for t in tasks)==22
 assert len([t for t in tasks if t['panel']=='frontier-deep312'])==2
 assert len([t for t in tasks if t['panel']=='frontier-partial216'])==2
 assert all(t['command']==[str(root/'versions'/t['version']/'frontier_partial_validate-build/frontier_partial_validate')] and t['round']==0 and t['kind']=='gate' for t in tasks if t['panel']=='frontier-partial216')
 assert len([t for t in tasks if t['panel']=='secondary-shared12-gate'])==2
 sharedtasks=[t for t in tasks if t['panel']=='secondary-shared12'];assert len(sharedtasks)==12
 for i in range(1,7):
  both=[t for t in sharedtasks if t['round']==i];assert len(both)==2 and both[0]['files']==both[1]['files'] and both[0]['expected_cases']==12 and both[0]['command'][1]=='200'
  assert [t['version'] for t in both]==([m.CONTROL,'trial'] if i%2 else ['trial',m.CONTROL])
 assert len({tuple(t['files']) for t in sharedtasks})==6
 assert len([k for k in plan['data_sha256'] if k.startswith('shared-holdout/')])==17
 assert plan['independent_acceptance_panel']=='holdout12' and plan['secondary_shared_holdout_panel']=='secondary-shared12'
 # Known synthetic precision/original data exercise separate summary fields.
 def fakeobs(out,t):
  if t['kind'] not in ('precision','original'):return []
  scope='precision_event_batch' if t['kind']=='precision' else 'original_single_file_rounded_event_batch'
  ratio=3.0 if t['panel']=='secondary-shared12' else (2.0 if t['panel']=='holdout12' else 1.1)
  return [dict(version=t['version'],panel=t['panel'],round=t['round'],case=Path(p).name,scope=scope,value_us=100.0 if t['version']==m.CONTROL else 100.0/ratio,details={},log='CPU-FIXTURE',log_sha256='none',line=1) for p in t['files']]
 m.observations=fakeobs;m.summarize(argparse.Namespace(name='fixture'))
 summary=m.read_json(root/'final-paired/fixture/paired-results.json')
 assert abs(summary['primary']['geomean_of_case_median_paired_speedups']-1.1)<1e-12
 assert abs(summary['independent_holdout']['geomean_of_case_median_paired_speedups']-2.0)<1e-12
 assert abs(summary['secondary_shared_holdout']['geomean_of_case_median_paired_speedups']-3.0)<1e-12
 assert summary['secondary_shared_holdout']['cases']==12
 print('ADAPTER_FIXTURE_PASS deep312 + partial216 exact marker/count/shape/frame/duplicate/spec rejection; shared12 AppleDouble filter/extra rejection; 22 gates+144 timing tasks; 6 AB/BA matched random orders; shared17 SHA freeze; separate primary/holdout/shared metrics; NO_GPU')
