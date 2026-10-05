#!/usr/bin/env python3
"""CPU-only synthetic full final audit + actual known-format rejection fixtures."""
import argparse
import copy
from datetime import datetime, timedelta, timezone
import hashlib
import importlib.util
import json
from pathlib import Path
import re
import shutil
import struct
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--name', required=True)
    args = parser.parse_args()
    if not re.fullmatch(r'[A-Za-z0-9_-]+', args.name):
        raise SystemExit('invalid new evidence name')
    out = HERE / args.name
    out.mkdir(exist_ok=False)
    mirror, results = out / 'mirror', out / 'final'
    results.mkdir()
    spec = importlib.util.spec_from_file_location('own_independent_auditor', ROOT / 'tools/audit_final_independent.py')
    a = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(a)
    before = a.sha(ROOT / 'tools/audit_final_independent.py')
    rejects = []

    def js(path, value):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n')

    def put(relative, raw):
        path = mirror / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(raw)
        return path

    def fail(label, action):
        try:
            action()
        except (ValueError, OSError, KeyError, TypeError) as exc:
            rejects.append(dict(label=label, reason=str(exc)))
        else:
            raise AssertionError('malformed evidence accepted: ' + label)

    # Test new parsers against actual known screen correctness formats only.
    # No real holdout performance or GPU/remote command is read/executed.
    for panel in ('frontier324', 'frontier-deep312', 'frontier-partial216', 'suite111-dynamic56-offset90'):
        text = (ROOT / 'logs' / ('current_control-s09-' + panel + '.log')).read_text()
        task = dict(kind='gate', panel=panel, id='CPU-format-' + panel, expected_cases=0, files=[])
        assert a.parse_log(text.splitlines(), task) == []
        first_static = next(line for line in text.splitlines() if line.startswith('PASS case='))
        fail(panel + '-missing-static', lambda: a.parse_log(text.replace(first_static + '\n', '', 1).splitlines(), task))
        fail(panel + '-duplicate-static', lambda: a.parse_log((text + first_static + '\n').splitlines(), task))
        fail(panel + '-nonfinite-error', lambda: a.parse_log(text.replace(first_static, first_static.replace('max_error=', 'max_error=nan#'), 1).splitlines(), task))
        if panel.startswith('frontier'):
            marker = next(line for line in text.splitlines() if '_VALIDATION_PASS ' in line)
            fail(panel + '-spec-is-not-gpu-pass', lambda: a.parse_log(text.replace(marker, marker.replace('_VALIDATION_PASS', '_SPEC_PASS')).splitlines(), task))
            fail(panel + '-wrong-count', lambda: a.parse_log(text.replace(marker, marker.replace('static_cases=', 'static_cases=9#')).splitlines(), task))
            frame = next(line for line in text.splitlines() if line.startswith('PASS frontier_dynamic_frame='))
            fail(panel + '-duplicate-frame', lambda: a.parse_log((text + frame + '\n').splitlines(), task))
    control, winner = 'current_control', 'CPU_fixture_trial'
    execution = Path('/CPU_ONLY_FRONTIER_FIXTURE')
    versions = [control, winner]
    protocol = dict(baseline=control, baseline_sha256=a.BASELINE_SHA, final_pairs=6, final_iters=200,
                    primary_metric='public6 eachcase same-round paired median speeds then equalcase geomean')
    put('protocol.json', (json.dumps(protocol, indent=2)+'\n').encode())
    put('candidates/current_control.hip', (ROOT / 'candidates/current_control.hip').read_bytes())
    put('candidates/CPU_fixture_trial.hip', b'CPU ONLY FAKE CANDIDATE; NEVER EXECUTE\n')
    selection = dict(winner_version=winner, dispatch_frozen=True, holdout_not_used_for_selection=True,
                     guard_summary='CPU fixture only; no real winner selection or GPU', primary_metric=a.PRIMARY,
                     control_sha256=a.BASELINE_SHA, winner_sha256=a.sha(mirror/'candidates/CPU_fixture_trial.hip'))
    public = [('block_1024x1024x256_d25.bin',256), ('extreme_2048x2048x512_d1pct.bin',512),
              ('longtail_1024x1024x256_d5.bin',256), ('misaligned_250x130x40_d30.bin',40),
              ('uniform_1024x1024x256_d50.bin',256), ('uniform_2048x2048x512_d10.bin',512)]
    files, dims = {}, {}
    def data(panel, base, names):
        files[panel]=[]
        for name,N in names:
            relative=base+'/'+name
            put(relative,struct.pack('<iiqqqq',0x5053534E,1,9,23,N,9))
            path=str(execution/relative)
            files[panel].append(path); dims[path]=(9,23,N,9)
    data('public', 'package/数据集',public)
    data('dynamic-public', 'package/数据集/dynamic',[(f'CPU_dyn{i}.bin',128) for i in range(8)])
    for panel, base, count in [('tuning16','data/tuning',16),('holdout12','data/holdout',12),
                              ('regression28','regression-data/tuning',28),('previous-deep28','previous-deep-data/tuning',28),
                              ('secondary-shared12','shared-holdout',12),('numeric14','numerics',14)]:
        data(panel,base,[(f'CPU_{panel}_{i}.bin',128) for i in range(count)])
    cmake=(ROOT/'control/CMakeLists.txt').read_bytes()
    assert hashlib.sha256(cmake).hexdigest()==a.FORMAL_CMAKE_SHA
    # Exercise the two real CMake provenances instead of giving the public
    # template the formal Release default and hiding the provenance mismatch.
    package_cmake=(ROOT.parents[1]/'teammate-audit/20261003/origin-snapshot/problem-2/测试代码/CMakeLists.txt').read_bytes()
    assert hashlib.sha256(package_cmake).hexdigest()==a.PUBLIC_TEMPLATE_CMAKE_SHA
    assert package_cmake!=cmake
    for name in ('ns_spmm.h','test_spmm.hip','run_all.sh','solution_template.hip'):
        put('package/测试代码/'+name,('CPU ONLY protected package fixture '+name+'\n').encode())
    put('package/测试代码/CMakeLists.txt',package_cmake)
    put('package/README.md',b'CPU ONLY\n')
    public_manifest={str(p.relative_to(mirror/'package')):a.sha(p) for p in (mirror/'package').rglob('*') if p.is_file()}
    assert len(public_manifest)==20
    js(mirror/'source-manifest.json',public_manifest)
    for name in ('generate_frontier_data.py','generate_shared_holdout.py','data_common.py'):
        put('scripts/'+name,('CPU ONLY synthetic script '+name+'\n').encode())
    js(mirror/'data/spec.json',{'CPU_fixture':True})
    js(mirror/'data/manifest.json',{'CPU_fixture':True})
    js(mirror/'data/sha256-manifest.json',{str(p.relative_to(mirror/'data')):a.sha(p) for p in (mirror/'data').rglob('*') if p.is_file()})
    js(mirror/'regression-data/manifest.json',{'CPU_fixture':True})
    js(mirror/'regression-sha256-manifest.json',{str(p.relative_to(mirror/'regression-data')):a.sha(p) for p in (mirror/'regression-data').rglob('*') if p.is_file()})
    previous_rows=[dict(panel='tuning' if i<16 else 'holdout',file=str(Path(p).relative_to(execution/'previous-deep-data')),sha256=a.sha(mirror/Path(p).relative_to(execution))) for i,p in enumerate(files['previous-deep28'])]
    js(mirror/'previous-deep-data/manifest.json',{'cases':previous_rows})
    js(mirror/'previous-deep-data/sha256-manifest.json',{str(p.relative_to(mirror/'previous-deep-data')):a.sha(p) for p in (mirror/'previous-deep-data').rglob('*') if p.is_file()})
    js(mirror/'numerics/manifest.json',{Path(p).name:{'sha256':a.sha(mirror/Path(p).relative_to(execution))} for p in files['numeric14']})
    shared_rows=[dict(file=Path(p).name,sha256=a.sha(mirror/Path(p).relative_to(execution))) for p in files['secondary-shared12']]
    shared_spec=dict(case_count=12,role='secondary_sealed_mechanism_holdout',cases=shared_rows,
                     primary_holdout_unchanged='data/holdout',generator_sha256=a.sha(mirror/'scripts/generate_shared_holdout.py'),
                     reused_data_common_sha256=a.sha(mirror/'scripts/data_common.py'))
    js(mirror/'shared-holdout/spec.json',shared_spec)
    js(mirror/'shared-holdout/manifest.json',dict(case_count=12,role=shared_spec['role'],cases=shared_rows,spec_sha256=a.sha(mirror/'shared-holdout/spec.json')))
    js(mirror/'shared-holdout/sha256-manifest.json',{str(p.relative_to(mirror/'shared-holdout')):a.sha(p) for p in (mirror/'shared-holdout').rglob('*') if p.is_file()})
    # Fake artifact bytes test SHA/adapters only. No fake executable is run.
    snapshots={}
    def snap(relative):snapshots[relative]=a.sha(mirror/relative)
    flags_raw=b'HIP_DEFINES = \nHIP_FLAGS = -O3 -DNDEBUG --offload-arch=gfx906 --offload-arch=gfx926 --offload-arch=gfx928 --offload-arch=gfx936\n'
    for version in versions:
        prefix='versions/'+version+'/'
        for name in ('solution_template.hip','CMakeLists.txt','ns_spmm.h','test_spmm.hip','run_all.sh'):
            raw=((mirror/'candidates'/f'{version}.hip').read_bytes() if name=='solution_template.hip' else
                 cmake if name=='CMakeLists.txt' else (mirror/'package/测试代码'/name).read_bytes())
            put(prefix+'测试代码/'+name,raw);snap(prefix+'测试代码/'+name)
        built_snap={}
        for target,(build,src) in a.TARGETS.items():
            binary=prefix+build+'/'+target;put(binary,('CPU ONLY FAKE BINARY '+target+' '+version+'\n').encode());snap(binary);built_snap[binary]=snapshots[binary]
            flag=prefix+build+'/CMakeFiles/'+target+'.dir/flags.make';put(flag,flags_raw);snap(flag)
            cm=prefix+src+'/CMakeLists.txt';put(cm,cmake if target=='test_spmm' else cmake.decode().replace('test_spmm',target).encode());snap(cm)
        prepared=dict(targets=a.TARGETS,source_sha256=selection['control_sha256' if version==control else 'winner_sha256'],
                      inputs_sha256={prefix+'测试代码/'+n:snapshots[prefix+'测试代码/'+n] for n in ('solution_template.hip','CMakeLists.txt','ns_spmm.h','test_spmm.hip','run_all.sh')})
        js(mirror/(prefix+'final-targets-prepared.json'),prepared);snap(prefix+'final-targets-prepared.json')
        built=dict(targets=a.TARGETS,source_sha256=prepared['source_sha256'],all_target_flags_equal=True,
                   architectures=sorted(a.ARCHES),flags={'HIP_DEFINES':'','HIP_FLAGS':'-O3 -DNDEBUG --offload-arch=gfx906 --offload-arch=gfx926 --offload-arch=gfx928 --offload-arch=gfx936'},
                   prepared_manifest_sha256=snapshots[prefix+'final-targets-prepared.json'],snapshots=built_snap)
        js(mirror/(prefix+'final-targets-built.json'),built);snap(prefix+'final-targets-built.json')
    for target in a.TARGETS:
        if target!='test_spmm':
            put('validation/'+target+'.hip',('CPU ONLY SOURCE '+target+'\n').encode());snap('validation/'+target+'.hip')
    for relative in ('protocol.json','scripts/generate_frontier_data.py','scripts/generate_shared_holdout.py','scripts/data_common.py'):
        snap(relative)
    data_shas={str(p.relative_to(mirror)):a.sha(p) for base in ('data','shared-holdout','package/数据集','regression-data','previous-deep-data','numerics') for p in (mirror/base).rglob('*') if p.is_file() and p.suffix=='.bin'}
    for base in ('data','shared-holdout'):
        mapping=a.load(mirror/base/'sha256-manifest.json');data_shas.update({base+'/'+n:h for n,h in mapping.items()})
    for relative in ('source-manifest.json','data/sha256-manifest.json','regression-sha256-manifest.json','regression-data/manifest.json','previous-deep-data/sha256-manifest.json','previous-deep-data/manifest.json','numerics/manifest.json','shared-holdout/sha256-manifest.json'):
        data_shas[relative]=a.sha(mirror/relative)
    tasks=[]
    def task(version,panel,kind,r,cmd,inputs=(),cwd=None,count=None):
        tasks.append(dict(id=f'r{r:02d}-{panel}-{version}',version=version,panel=panel,kind=kind,round=r,
                          command=cmd,cwd=str(cwd or execution),files=list(inputs),expected_cases=len(inputs) if count is None else count))
    for version in versions:
        work=execution/'versions'/version
        for panel,target in [('suite111-dynamic56-offset90','stage3_validate'),('frontier324','frontier_validate'),('frontier-deep312','frontier_deep_validate'),('frontier-partial216','frontier_partial_validate')]:
            task(version,panel,'gate',0,[str(work/(target+'-build')/target)])
        for panel,count in a.GATE_COUNTS.items():
            key={'public6-gate':'public','numerical14-gate':'numeric14'}.get(panel,panel.removesuffix('-gate'))
            inputs=files[key]
            task(version,panel,'gate',0,[str(work/'stage3_validate-build/stage3_validate')]+[x for p in inputs for x in ('--dataset',p)],inputs)
    for r in range(1,7):
        order=versions if r%2 else versions[::-1]
        for panel,(kind,count) in a.TIMING_PANELS.items():
            inputs=files['public'] if panel.startswith('public-') else files.get(panel,[])
            if panel=='public-random':inputs=inputs[r%6:]+inputs[:r%6]
            if panel.startswith('cold-'):inputs=[files['public'][3 if panel=='cold-N40' else 5]]
            for version in order:
                work=execution/'versions'/version
                if kind=='precision':cmd=[str(work/'precision_bench-build/precision_bench'),'200']+inputs;cwd=None
                elif kind=='original':cmd=['bash',str(work/'测试代码/run_all.sh')];cwd=work/'测试代码'
                elif kind=='cold':cmd=[str(work/'cold-build/probe_cold_call')]+inputs;cwd=None
                else:cmd=([str(work/'stage3_validate-build/stage3_validate'),'--dynamic-dir',str(execution/'package/数据集/dynamic'),'--timing','--dynamic-repeats','3'] if count==8 else [str(work/'stage3_dynamic_bench-build/stage3_dynamic_bench')]);cwd=None
                task(version,panel,kind,r,cmd,inputs,cwd,count)
    plan=dict(rounds=6,iters=200,primary_metric=a.PRIMARY,primary_panel='public-fixed',independent_acceptance_panel='holdout12',
              control=control,winner=winner,selection=selection,correctness_gate_target='stage3_validate',extra_correctness_gate=None,
              execution_root=str(execution),created_utc='2026-10-04T00:00:00+00:00',snapshots=snapshots,data_sha256=data_shas,tasks=tasks,
              secondary_shared_holdout_panel='secondary-shared12',known_regression_panels=['regression28','previous-deep28'],
              protocol_sha256=snapshots['protocol.json'],selection_file_sha256='',
              shared_holdout_provenance={p:(snapshots|data_shas)[p] for p in ('scripts/generate_shared_holdout.py','scripts/data_common.py','shared-holdout/spec.json','shared-holdout/manifest.json','shared-holdout/sha256-manifest.json')},
              secondary_groups={'public_N512_two':[n for n,N in public if N==512],'public_Nle256_four':[n for n,N in public if N<=256],'public_N40_separate':[n for n,N in public if N==40]})
    js(results/'selection-before-holdout.json',selection);plan['selection_file_sha256']=a.sha(results/'selection-before-holdout.json')
    js(results/'plan.json',plan);(results/'plan.sha256').write_text(a.sha(results/'plan.json')+'\n')
    when=datetime(2026,10,4,tzinfo=timezone.utc)
    def emit(t,body):
        nonlocal when
        begin=when+timedelta(seconds=1);end=begin+timedelta(seconds=1);when=end
        text=f"VERSION {t['version']} PANEL {t['panel']} LABEL final-r{t['round']} ITERS 200\n"+body
        log=results/(t['id']+'.log');log.write_text(text);(results/(t['id']+'.exit')).write_text('0\n')
        js(results/(t['id']+'.command.json'),dict(t,exit_code=0,log_sha256=a.sha(log),environment_overrides={'LC_ALL':'C','BENCH_ITERS':'200'},started_utc=begin.isoformat(),finished_utc=end.isoformat()))
    previous=None
    for t in tasks:
        if previous!=t['round']:
            previous=t['round'];emit(dict(id=f'r{previous:02d}-state-before',version='environment',panel='environment',kind='state',round=previous,command=['rocm-smi'],cwd=str(execution),files=[],expected_cases=0),'CPU ONLY SYNTHETIC STATE\n')
        kind=t['kind'];iscontrol=t['version']==control
        if kind=='gate':
            if t['panel'] in ('suite111-dynamic56-offset90','frontier324','frontier-deep312','frontier-partial216'):
                body=(ROOT/'logs'/('current_control-s09-'+t['panel']+'.log')).read_text()
            else:
                body=''.join(f'PASS case={Path(p).name} M=9 K=23 N={dims[p][2]} nnz=9 max_error=0 tolerance=0.001\n' for p in t['files'])+f"VALIDATION_PASS static_cases={t['expected_cases']} dynamic_frames=0 default_suite=0\n"
        elif kind=='precision':
            ratios=[0.8,1.4,1.2,1.5,1.1,1.3];controls=[100,110,90,130,80,120]
            ratio=2 if t['panel']=='holdout12' else 3 if t['panel']=='secondary-shared12' else ratios[t['round']-1]
            ms=controls[t['round']-1]/1000/(1 if iscontrol else ratio)
            body=''.join('PRECISION '+json.dumps(dict(file=p,iters=200,candidate_ms=ms,baseline_ms=0.5,speedup=0.5/ms,gflops=1))+'\n' for p in t['files'])
        elif kind=='original':
            ms=0.1 if iscontrol else 0.05
            body='静态数据性能（200 次）\n' + ''.join(f'[case] {p}  M=9 K=23 N={dims[p][2]} nnz=9\n性能: ns_spmm={ms:.3f} ms\n' for p in t['files'])
            body+='正确性汇总: 4/4 通过\n'+'正确性汇总: 1/1 通过\n'*14+'ALL PUBLIC TESTS PASSED\n'
        elif kind=='dynamic':
            body=''.join(f'PASS dynamic_frame={i} case=CPU_dyn_{t["expected_cases"]}_{i} nnz=9 max_error=0\n' for i in range(t['expected_cases']))
            for rep in range(3):
                for i in range(t['expected_cases']):
                    us=100+rep+i if iscontrol else (100+rep+i)/2
                    body+=f'TIMING_DYNAMIC repeat={rep} frame={i} case=CPU_dyn_{t["expected_cases"]}_{i} nnz=9 event_us={us} instrumented_call_wait_wall_us={us+1} serial_call_wait_wall_us={us+2}\n'
            body+=f'VALIDATION_PASS static_cases=0 dynamic_frames={t["expected_cases"]} default_suite=0\n'
        else:
            prep=dict(file=t['files'][0],warmup=5,steady_iterations=200,nondefault_nonblocking_stream=True,no_prior_operator_launch=True,runtime_and_stream_init_us=1000,device_allocation_us=200,external_H2D_and_dirty_C_us=300)
            body='COLD_PREPARATION '+json.dumps(prep)+'\n';us=100 if iscontrol else 50
            for tag,count in [('FIRST_CALL',1),('WARMUP_CALL',5),('STEADY_CALL',200)]:
                for i in range(count):body+=tag+' '+json.dumps(dict(iteration=i,finite=True,guards=True,max_abs_error=0,tolerance=0.001,call_wait_us=us))+'\n'
            body+='COLD_SUMMARY '+json.dumps(dict(file=t['files'][0],pass_=True,validated_calls=206,first_call_wait_us=us,steady_median_call_wait_us=us,steady_mean_call_wait_us=us,steady_min_call_wait_us=us,steady_max_call_wait_us=us)).replace('"pass_"','"pass"')+'\n'
        emit(t,body)
    result=a.recalculate(results,[mirror])
    assert len(result['raw_observations'])==13176 and len(result['cases'])==316 and len(result['panels'])==24
    assert abs(result['primary']['geomean_of_case_median_paired_speedups']-1.25)<1e-12
    assert abs(result['independent_holdout']['geomean_of_case_median_paired_speedups']-2)<1e-12
    assert abs(result['secondary_shared_holdout']['geomean_of_case_median_paired_speedups']-3)<1e-12
    assert result['primary']['geomean_of_ratios_of_median_latencies'] != result['primary']['geomean_of_case_median_paired_speedups']
    assert len(tasks)==166 and result['correctness_processes']==22 and result['timing_processes']==144 and result['environment_records']==7
    js(out/'synthetic-independent-result.json',result)
    # Reference summaries never supply timing input. Compare only after the
    # complete independent raw computation, and reject a fabricated primary.
    correct_summary=out/'correct-reference-fixture.json'
    js(correct_summary,result)
    comparison=copy.deepcopy(result);a.compare_summary(comparison,correct_summary)
    assert comparison['frozen_summary_comparison']['matched'] is True
    forged=copy.deepcopy(result)
    forged['primary']['geomean_of_case_median_paired_speedups']=999.0
    js(out/'forged-reference-fixture.json',forged)
    fail('wrong-summary-primary',lambda:a.compare_summary(copy.deepcopy(result),out/'forged-reference-fixture.json'))
    # Mutate one raw record at a time; its command SHA is deliberately refreshed
    # to ensure semantic parser checks, not just transport SHA, reject it.
    precision=next(t for t in tasks if t['panel']=='public-fixed' and t['round']==1)
    log=results/(precision['id']+'.log');meta=results/(precision['id']+'.command.json')
    rawlog,rawmeta=log.read_text(),a.load(meta)
    fail('log-SHA-mismatch',lambda: (log.write_text(rawlog+'tamper\n'),a.recalculate(results,[mirror])))
    log.write_text(rawlog)
    js(meta,dict(rawmeta,exit_code=1));fail('exit-metadata-failed',lambda:a.recalculate(results,[mirror]));js(meta,rawmeta)
    record=next(line for line in rawlog.splitlines() if line.startswith('PRECISION '))
    log.write_text(rawlog+record+'\n');js(meta,dict(rawmeta,log_sha256=a.sha(log)))
    fail('duplicate-precision-record',lambda:a.recalculate(results,[mirror]));log.write_text(rawlog);js(meta,rawmeta)
    original_flags=mirror/'versions/current_control/precision_bench-build/CMakeFiles/precision_bench.dir/flags.make'
    original_flags.write_bytes(flags_raw+b'# tamper\n');fail('flags-byte-SHA',lambda:a.recalculate(results,[mirror]));original_flags.write_bytes(flags_raw)
    binary=mirror/'versions/current_control/precision_bench-build/precision_bench';raw=binary.read_bytes();binary.write_bytes(raw+b'tamper');fail('binary-byte-SHA',lambda:a.recalculate(results,[mirror]));binary.write_bytes(raw)
    data_file=mirror/'data/holdout/CPU_holdout12_0.bin';raw=data_file.read_bytes();data_file.write_bytes(raw+b'tamper');fail('data-byte-SHA',lambda:a.recalculate(results,[mirror]));data_file.write_bytes(raw)
    formal_cmake=mirror/'versions/current_control/测试代码/CMakeLists.txt'
    formal_cmake.write_bytes(cmake+b'# wrong formal CMake\n')
    fail('wrongformalCMA',lambda:a.recalculate(results,[mirror]));formal_cmake.write_bytes(cmake)
    public_cmake=mirror/'package/测试代码/CMakeLists.txt'
    public_cmake.write_bytes(package_cmake+b'# wrong public template CMake\n')
    fail('wrongpackageCMA',lambda:a.recalculate(results,[mirror]));public_cmake.write_bytes(package_cmake)
    # Missing artifact and a forged same-SHA transport record must both fail.
    status=results/(precision['id']+'.exit');raw=status.read_text();status.unlink()
    fail('missing-exit-artifact',lambda:a.recalculate(results,[mirror]));status.write_text(raw)
    def corrupt_log(task, transform, label):
        lp=results/(task['id']+'.log');mp=results/(task['id']+'.command.json')
        lt=lp.read_text();mt=a.load(mp)
        changed=transform(lt);assert changed!=lt
        lp.write_text(changed);js(mp,dict(mt,log_sha256=a.sha(lp)))
        fail(label,lambda:a.recalculate(results,[mirror]))
        lp.write_text(lt);js(mp,mt)
    dynamic=next(t for t in tasks if t['panel']=='dynamic-public8' and t['round']==1)
    corrupt_log(dynamic,lambda text:text.replace('TIMING_DYNAMIC repeat=0 frame=0','TIMING_DYNAMIC repeat=0 frame=1',1),'duplicate-dynamic-timing-ID')
    corrupt_log(dynamic,lambda text:text.replace('PASS dynamic_frame=0','REMOVED dynamic_frame=0',1),'missing-dynamic-finite-guard-check')
    cold=next(t for t in tasks if t['panel']=='cold-N40' and t['round']==1)
    corrupt_log(cold,lambda text:text.replace('"iteration": 199','"iteration": 198',1),'duplicate-cold-iteration')
    corrupt_log(cold,lambda text:text.replace('"guards": true','"guards": false',1),'cold-guard-failed')
    original=next(t for t in tasks if t['panel']=='public-original-single' and t['round']==1)
    corrupt_log(original,lambda text:text.replace('正确性汇总: 4/4 通过','正确性汇总: 3/4 通过',1),'missing-original18-success')
    # Rehash a malicious plan to bypass transport SHA and exercise AB/BA
    # semantics. The original plan and checksum are restored afterwards.
    raw_plan=(results/'plan.json').read_text();raw_hash=(results/'plan.sha256').read_text()
    changed=copy.deepcopy(plan)
    indices=[i for i,t in enumerate(changed['tasks']) if t['round']==1 and t['panel']=='public-fixed']
    changed['tasks'][indices[0]],changed['tasks'][indices[1]]=changed['tasks'][indices[1]],changed['tasks'][indices[0]]
    js(results/'plan.json',changed);(results/'plan.sha256').write_text(a.sha(results/'plan.json')+'\n')
    fail('forged-ABBA-order',lambda:a.recalculate(results,[mirror]))
    (results/'plan.json').write_text(raw_plan);(results/'plan.sha256').write_text(raw_hash)
    assert a.recalculate(results,[mirror])['primary']==result['primary']
    assert a.sha(ROOT/'tools/audit_final_independent.py')==before
    js(out/'evidence.json',dict(outcome='INDEPENDENT_FINAL_CPU_FIXTURE_PASS',GPU_executed=False,remote_called=False,real_holdout_performance_accessed=False,
                               actual_selection_or_final_run=False,auditor_sha256=before,fixture_sha256=a.sha(__file__),
                               command=[sys.executable,str(Path(__file__).resolve()),'--name',args.name],exit_code=0,
                               core_tasks=166,gates=22,timing=144,state=7,raw_values=13176,cases=316,scopes=24,
                               synthetic_primary=1.25,synthetic_main_holdout=2,synthetic_shared_holdout=3,
                               cmake_provenance=dict(formal_sha256=a.FORMAL_CMAKE_SHA,
                                                     public_template_sha256=a.PUBLIC_TEMPLATE_CMAKE_SHA,
                                                     distinct_sources=True,public_package_files=20),
                               rejected=rejects,limitations=['Synthetic artifacts include fake nonexecuted binaries and dataset headers; they are not GPU correctness/performance evidence.',
                                                           'Known s09 correctness logs test real output format; no newly sealed performance is read.']))
    print('INDEPENDENT_FINAL_CPU_FIXTURE_PASS',out,'166core+7state raw13176; separate1.25/2/3 metrics; rejected='+str(len(rejects))+'; NO_GPU')


if __name__=='__main__':main()
