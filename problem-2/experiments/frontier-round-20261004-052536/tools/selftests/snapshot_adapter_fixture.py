#!/usr/bin/env python3
from pathlib import Path
import importlib.util, json, os, sys, tempfile
real=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(real/'tools'))
import build_final_targets as b
spec=importlib.util.spec_from_file_location('partial_snapshot_adapter',real/'tools/final_paired.py')
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
def writejson(path,value):
 path.write_text(json.dumps(value,ensure_ascii=False,indent=2)+'\n')
with tempfile.TemporaryDirectory(prefix='frontier-partial-snapshot-fixture-') as directory:
 root=Path(directory);m.ROOT=root
 for folder in ('package/测试代码','package/数据集','control','candidates','validation','tools','scripts'):
  (root/folder).mkdir(parents=True,exist_ok=True)
 (root/'control/CMakeLists.txt').write_bytes((real/'control/CMakeLists.txt').read_bytes())
 for name in ('ns_spmm.h','test_spmm.hip','run_all.sh'):
  (root/'package/测试代码'/name).write_text(name+' CPU-only fixture\n')
 for target in b.TARGETS:
  if target!='test_spmm':(root/'validation'/(target+'.hip')).write_text(target+' CPU-only fixture\n')
 for relative in ('protocol.json','tools/final_paired.py','tools/check_manifest.py','tools/build_final_targets.py','tools/frontier_screen.py','scripts/generate_frontier_data.py','scripts/generate_shared_holdout.py','scripts/data_common.py'):
  (root/relative).write_text(relative+' CPU-only fixture\n')
 versions=['current_control','trial']
 for version in versions:(root/'candidates'/(version+'.hip')).write_text(version+' CPU-only fixture\n')
 prepared=b.prepare_all(root,versions)
 sample='HIP_FLAGS = -O3 -DNDEBUG '+' '.join('--offload-arch='+a for a in sorted(b.ARCHITECTURES))+'\n'
 built={}
 for version in versions:
  work=root/'versions'/version;snapshots={}
  for target,(_,build) in b.TARGETS.items():
   exe=work/build/target;exe.parent.mkdir(parents=True,exist_ok=True);exe.write_text('CPU fixture; never executed\n');exe.chmod(0o700)
   flags=work/build/'CMakeFiles'/(target+'.dir')/'flags.make';flags.parent.mkdir(parents=True);flags.write_text(sample)
   snapshots[str(exe.relative_to(root))]=b.digest(exe)
  built[version]=dict(source_sha256=prepared[version]['source_sha256'],all_target_flags_equal=True,
      prepared_manifest_sha256=b.digest(work/'final-targets-prepared.json'),targets=b.TARGETS,snapshots=snapshots)
  writejson(work/'final-targets-built.json',built[version])
 files,gate=m.snapshot_versions(versions)
 assert gate=='stage3_validate'
 assert files['validation/frontier_partial_validate.hip']==b.digest(root/'validation/frontier_partial_validate.hip')
 assert all(str(root/'versions'/version/'frontier_partial_validate-build/frontier_partial_validate').removeprefix(str(root)+'/') in files for version in versions)
 work=root/'versions/current_control'
 def rejected(expected):
  try:m.snapshot_versions(versions)
  except RuntimeError as error:assert expected in str(error),str(error)
  else:raise AssertionError('invalid snapshot accepted '+expected)
 for mutation in ('missing','extra'):
  wrong=dict(built['current_control']);wrong['targets']=dict(b.TARGETS)
  if mutation=='missing':wrong['targets'].pop('frontier_partial_validate')
  else:wrong['targets']['unexpected_target']=['extra-src','extra-build']
  writejson(work/'final-targets-built.json',wrong);rejected('eight final build targets')
 writejson(work/'final-targets-built.json',built['current_control'])
 wrong=dict(prepared['current_control']);wrong['targets']=dict(b.TARGETS);wrong['targets'].pop('frontier_partial_validate')
 writejson(work/'final-targets-prepared.json',wrong)
 changed=dict(built['current_control']);changed['prepared_manifest_sha256']=b.digest(work/'final-targets-prepared.json')
 writejson(work/'final-targets-built.json',changed);rejected('eight final prepared targets')
 writejson(work/'final-targets-prepared.json',prepared['current_control']);writejson(work/'final-targets-built.json',built['current_control'])
 flag=work/'frontier_partial_validate-build/CMakeFiles/frontier_partial_validate.dir/flags.make'
 flag.write_text(sample.replace('-O3','-O2'));rejected('original/validation target flags differ')
 flag.write_text(sample);m.snapshot_versions(versions)
 print('SNAPSHOT_FIXTURE_PASS mandatory eight targets; new partial binary/flags/CMake/source frozen; seven/ninth built target and seven prepared target rejected; partial flags mismatch rejected; NO_GPU/ACTUAL_FREEZE/HOLDOUT')
