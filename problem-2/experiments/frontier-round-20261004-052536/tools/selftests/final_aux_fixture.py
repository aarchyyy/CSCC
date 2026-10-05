#!/usr/bin/env python3
"""CPU-only exporter and exposed barrier4 pairing fixtures; no executables run."""
import argparse
from datetime import datetime,timedelta,timezone
import importlib.util
import json
from pathlib import Path
import re
import shutil
import struct
import sys
import tarfile

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]


def module(name,file):
    spec=importlib.util.spec_from_file_location(name,file);m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);return m


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--name',required=True);args=p.parse_args()
    assert re.fullmatch(r'[A-Za-z0-9_-]+',args.name)
    out=HERE/args.name;out.mkdir(exist_ok=False)
    sys.path.insert(0,str(ROOT/'tools'))
    audit=module('own_auditor',ROOT/'tools/audit_final_independent.py')
    exporter=module('own_exporter',ROOT/'tools/export_final_evidence.py')
    paired=module('own_barrier_pairs',ROOT/'tools/paired_barrier_diagnostics.py')
    source=HERE/'audit-final-cpu-proof-20261005-05'
    mirror,core=out/'mirror',out/'core'
    shutil.copytree(source/'mirror',mirror);shutil.copytree(source/'final',core)
    # Synthetic final-build evidence, never a cmake/HIP/compiler invocation.
    build=mirror/'final-build-logs';build.mkdir()
    (build/'CPU_fixture.log').write_text('CPU ONLY; no binary executed\n');(build/'CPU_fixture.exit').write_text('0\n')
    (build/'CPU_fixture.command.json').write_text(json.dumps(dict(exit_code=0,log_sha256=audit.sha(build/'CPU_fixture.log')))+'\n')
    rejects=[]
    def reject(label,fn):
        try:fn()
        except (ValueError,OSError,KeyError,TypeError) as e:rejects.append(dict(label=label,reason=str(e)))
        else:raise AssertionError('fault accepted: '+label)
    # Copy only already exposed diagnostic input bytes; no new holdout opened.
    shutil.copytree(ROOT/'barrier-diagnostics',mirror/'barrier-diagnostics')
    (mirror/'scripts/generate_barrier_diagnostics.py').write_bytes((ROOT/'scripts/generate_barrier_diagnostics.py').read_bytes())
    paired.EXPECTED_WINNER='CPU_fixture_trial'  # Fixture adapter only; production constant unchanged.
    output=paired.freeze(core,'CPU_aux_fixture',base=mirror,artifact_roots=[mirror])
    plan=audit.load(output/'plan.json');when=datetime.now(timezone.utc)+timedelta(seconds=1)
    for t in plan['tasks']:
        if t['kind']=='gate':
            body=''
            for path in t['files']:
                file=mirror/'barrier-diagnostics'/Path(path).name
                M,K,N,nnz=struct.unpack('<iiqqqq',file.open('rb').read(40))[2:]
                body+=f'PASS case={file.name} M={M} K={K} N={N} nnz={nnz} max_error=0 tolerance=0.001\n'
            body+='VALIDATION_PASS static_cases=4 dynamic_frames=0 default_suite=0\n'
        else:
            ratio=0.9 if t['files'][-1].endswith('bd_mixed_n513.bin') else 2
            # Per-case known diagnostic: mixed513 intentionally persistent slow.
            body=''
            for path in t['files']:
                ratio=0.9 if Path(path).name=='bd_mixed_n513.bin' else 2
                us=100 if t['version']=='current_control' else 100/ratio
                body+='PRECISION '+json.dumps(dict(file=path,iters=200,candidate_ms=us/1000,baseline_ms=1,speedup=1/(us/1000),gflops=0))+'\n'
        log=output/(t['id']+'.log');log.write_text(f"VERSION {t['version']} PANEL {t['panel']} LABEL final-r{t['round']} ITERS 200\n"+body)
        (output/(t['id']+'.exit')).write_text('0\n');begin=when;end=when+timedelta(seconds=1);when=end+timedelta(seconds=1)
        binary=str(Path(t['command'][0]).relative_to(Path(plan['execution_root'])))
        meta=dict(t,exit_code=0,log_sha256=audit.sha(log),started_utc=begin.isoformat(),finished_utc=end.isoformat(),
                  source_sha256=plan['source_sha256'][t['version']],binary_sha256=plan['snapshots'][binary],environment_overrides={'LC_ALL':'C','BENCH_ITERS':'200'})
        (output/(t['id']+'.command.json')).write_text(json.dumps(meta,indent=2)+'\n')
    result=paired.recalculate(output,base=mirror,artifact_roots=[mirror])
    assert len(result['raw'])==48 and len(result['cases'])==4
    assert next(c for c in result['cases'] if c['case']=='bd_mixed_n513.bin')['persistent_regression'] is True
    assert abs(result['geomean_case_median_paired_ratio']-(2*2*2*.9)**.25)<1e-12
    # Metadata SHA refresh ensures the parser catches semantic failures.
    timing=next(t for t in plan['tasks'] if t['kind']=='precision')
    log=output/(timing['id']+'.log');mp=output/(timing['id']+'.command.json');rawlog=log.read_text();rawmeta=audit.load(mp)
    def badlog(label,text):
        log.write_text(text);mp.write_text(json.dumps(dict(rawmeta,log_sha256=audit.sha(log)))+'\n')
        reject(label,lambda:paired.recalculate(output,base=mirror,artifact_roots=[mirror]))
        log.write_text(rawlog);mp.write_text(json.dumps(rawmeta)+'\n')
    line=next(l for l in rawlog.splitlines() if l.startswith('PRECISION '))
    badlog('aux-duplicate-record',rawlog+line+'\n')
    badlog('aux-iters50',rawlog.replace('"iters": 200','"iters": 50',1))
    badlog('aux-missing-case',rawlog.replace(line+'\n','',1))
    ep=output/(timing['id']+'.exit');ep.unlink();reject('aux-missing-exit',lambda:paired.recalculate(output,base=mirror,artifact_roots=[mirror]));ep.write_text('0\n')
    binp=mirror/'versions/current_control/precision_bench-build/precision_bench';raw=binp.read_bytes();binp.write_bytes(raw+b'tamper');reject('aux-binary-SHA',lambda:paired.verify(output,base=mirror,artifact_roots=[mirror]));binp.write_bytes(raw)
    diagnostic=mirror/'barrier-diagnostics/bd_empty_n259.bin';raw=diagnostic.read_bytes();diagnostic.write_bytes(raw+b'tamper');reject('aux-data-SHA',lambda:paired.verify(output,base=mirror,artifact_roots=[mirror]));diagnostic.write_bytes(raw)
    # Missing core evidence is rejected before creating any archive.
    cp=next(core.glob('r01-public-fixed-*.exit'));raw=cp.read_text();cp.unlink()
    reject('export-missing-raw',lambda:exporter.export(core,out/'missing.tar',[mirror]));cp.write_text(raw)
    binp.write_bytes(b'tamper');reject('export-binary-SHA',lambda:exporter.export(core,out/'tamper.tar',[mirror]));binp.write_bytes((source/'mirror/versions/current_control/precision_bench-build/precision_bench').read_bytes())
    export=exporter.export(core,out/'complete.tar',[mirror])
    assert export['raw_processes']==173
    with tarfile.open(out/'complete.tar') as archive:
        members=archive.getmembers();assert all(m.isfile() for m in members)
        assert not any(m.issym() or m.islnk() for m in members)
        assert any(m.name.endswith('/artifacts/package/测试代码/test_spmm.hip') for m in members)
        assert any('/artifacts/final-build-logs/' in m.name for m in members)
    reject('export-output-exclusive',lambda:exporter.export(core,out/'complete.tar',[mirror]))
    (out/'evidence.json').write_text(json.dumps(dict(outcome='FINAL_AUX_CPU_FIXTURE_PASS',GPU_executed=False,remote_called=False,
                                                   actual_final_or_diagnostic_GPU_run=False,new_holdout_performance_read=False,
                                                   command=[sys.executable,str(Path(__file__).resolve()),'--name',args.name],exit_code=0,
                                                   source_sha256={str(p.relative_to(ROOT)):audit.sha(p) for p in [ROOT/'tools/export_final_evidence.py',ROOT/'tools/paired_barrier_diagnostics.py',ROOT/'tools/audit_final_independent.py',Path(__file__).resolve()]},
                                                   export=export,auxiliary_result=result,rejected=rejects,
                                                   limitations=['CPU fixture uses nonexecuted fake binaries and synthetic core/timing; no GPU correctness or speed claim.']),ensure_ascii=False,indent=2)+'\n')
    print('FINAL_AUX_CPU_FIXTURE_PASS',out,'export173regular + aux2gate/12timing/48raw; rejects='+str(len(rejects))+'; NO_GPU')


if __name__=='__main__':main()
