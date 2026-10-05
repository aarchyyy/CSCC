#!/usr/bin/env python3
"""Frozen known barrier4 auxiliary pairs, never a primary or holdout metric.

freeze/summarize are CPU only. Only explicit run launches the frozen executables;
the root agent must run it serially after the complete core final queue.
"""
import argparse
from collections import defaultdict
from datetime import datetime, timezone
import fcntl
import json
import os
from pathlib import Path
import re
import statistics
import struct
import subprocess

import audit_final_independent as audit

ROOT = Path(__file__).resolve().parents[1]
EXPECTED_WINNER = 'numeric_long_stage_p8_shortfast'
NAMES = {'bd_empty_n259.bin','bd_empty_n513.bin','bd_mixed_n259.bin','bd_mixed_n513.bin'}


def save(path, value):
    with path.open('x') as stream:
        json.dump(value, stream, ensure_ascii=False, indent=2); stream.write('\n')


def freeze(core_directory, name, base=ROOT, artifact_roots=()):
    core = audit.validate_plan(core_directory)
    audit.ensure(core['winner'] == EXPECTED_WINNER, 'auxiliary candidate must be exact frozen shortfast')
    audit.verify_frozen_artifacts(core_directory, core, artifact_roots)
    mapping = audit.load(base / 'barrier-diagnostics/sha256-manifest.json')
    audit.ensure(set(mapping) == NAMES and {p.name for p in (base/'barrier-diagnostics').glob('*.bin') if not p.name.startswith('._')} == NAMES,
                 'four exposed diagnostic filenames differ')
    data = {'barrier-diagnostics/'+name:h for name,h in mapping.items()}
    for relative, expected in data.items():
        audit.ensure(audit.sha(base/relative) == expected, 'diagnostic data SHA differs')
    for relative in ('barrier-diagnostics/spec.json','barrier-diagnostics/manifest.json','barrier-diagnostics/sha256-manifest.json','scripts/generate_barrier_diagnostics.py'):
        data[relative]=audit.sha(base/relative)
    # Bind all eight built targets and their provenance to the exact core freeze.
    snapshots = {p:h for p,h in core['snapshots'].items() if p.startswith('versions/') or p.startswith('validation/')}
    snapshots['tools/paired_barrier_diagnostics.py']=audit.sha(__file__)
    snapshots['tools/audit_final_independent.py']=audit.sha(Path(audit.__file__))
    root=Path(core['execution_root']);versions=[core['control'],core['winner']]
    files=[str(root/'barrier-diagnostics'/name) for name in sorted(NAMES)]
    tasks=[]
    def task(version,kind,r):
        work=root/'versions'/version
        executable=work/('stage3_validate-build/stage3_validate' if kind=='gate' else 'precision_bench-build/precision_bench')
        command=[str(executable)]+([x for p in files for x in ('--dataset',p)] if kind=='gate' else ['200']+files)
        tasks.append(dict(id=f'r{r:02d}-known-barrier4-{version}',version=version,panel='known-barrier4',kind=kind,round=r,
                          command=command,cwd=str(root),files=files,expected_cases=4))
    for version in versions:task(version,'gate',0)
    for r in range(1,7):
        for version in (versions if r%2 else versions[::-1]):task(version,'precision',r)
    out=base/'paired-barrier-diagnostics'/name
    out.mkdir(parents=True,exist_ok=False)
    plan=dict(schema_version=1,created_utc=datetime.now(timezone.utc).isoformat(),execution_root=str(root),
              core_directory=str(core_directory),core_plan_sha256=audit.sha(core_directory/'plan.json'),
              core_plan_file=str(core_directory/'plan.json'),core_selection=core['selection'],control=core['control'],winner=core['winner'],
              rounds=6,iters=200,scope='known exposed barrier4 only; auxiliary; not independent holdout or primary',
              snapshots=snapshots,data_sha256=data,tasks=tasks,source_sha256={v:core['selection'][k] for v,k in zip(versions,('control_sha256','winner_sha256'))},
              regression_rule='median6 ratio<1/1.05 and at least4/6 pairs exceed5pct candidate latency regression')
    save(out/'plan.json',plan);(out/'plan.sha256').write_text(audit.sha(out/'plan.json')+'\n')
    print('BARRIER_AUX_FROZEN',out,'2gates+12timing; noGPU')
    return out


def verify(directory, base=ROOT, artifact_roots=()):
    audit.ensure(audit.sha(directory/'plan.json') == (directory/'plan.sha256').read_text().strip(), 'aux plan SHA differs')
    plan=audit.load(directory/'plan.json')
    audit.ensure(plan['rounds']==6 and plan['iters']==200 and plan['winner']==EXPECTED_WINNER and plan['control']=='current_control', 'aux protocol differs')
    core_path=Path(plan['core_plan_file'])
    audit.ensure(audit.sha(core_path)==plan['core_plan_sha256'], 'core freeze changed')
    core=audit.validate_plan(core_path.parent)
    _,resolve=audit.verify_frozen_artifacts(core_path.parent,core,artifact_roots)
    audit.ensure(core['selection']==plan['core_selection'], 'aux selection differs from core freeze')
    for relative,expected in plan['snapshots'].items():resolve(relative,expected)
    for relative,expected in plan['data_sha256'].items():
        audit.ensure(audit.sha(base/relative)==expected, 'aux dataset/provenance SHA differs: '+relative)
    audit.ensure({Path(p).name for p in plan['tasks'][0]['files']}==NAMES, 'aux datasets differ')
    audit.ensure(len(plan['tasks'])==14 and len({t['id'] for t in plan['tasks']})==14, 'aux task count/ID differs')
    versions=[plan['control'],plan['winner']]
    for r in range(7):
        rows=[t for t in plan['tasks'] if t['round']==r]
        audit.ensure([t['version'] for t in rows]==(versions if r==0 or r%2 else versions[::-1]), 'aux ABBA order differs')
        audit.ensure(rows[0]['files']==rows[1]['files'] and rows[0]['files']==plan['tasks'][0]['files'], 'aux paired files/order differ')
        for t in rows:
            kind='gate' if r==0 else 'precision';root=Path(plan['execution_root']);work=root/'versions'/t['version']
            exe=work/('stage3_validate-build/stage3_validate' if r==0 else 'precision_bench-build/precision_bench')
            args=[x for p in t['files'] for x in ('--dataset',p)] if r==0 else ['200']+t['files']
            audit.ensure(t['kind']==kind and t['expected_cases']==4 and t['command']==[str(exe)]+args and t['cwd']==str(root), 'aux command/count/iters differs')
    return plan


def execute(directory, task, plan):
    paths=[directory/(task['id']+s) for s in ('.log','.exit','.command.json')]
    if any(p.exists() for p in paths):
        audit.ensure(all(p.is_file() for p in paths),'partial immutable aux task; use new label')
        audit.evidence(directory,task)
        print('SKIP_COMPLETE',task['id'],flush=True);return
    log,status,meta=paths
    started=datetime.now(timezone.utc).isoformat()
    with log.open('xb') as stream:
        stream.write((f"VERSION {task['version']} PANEL {task['panel']} LABEL final-r{task['round']} ITERS 200\n").encode())
        result=subprocess.run(task['command'],cwd=task['cwd'],stdout=stream,stderr=subprocess.STDOUT,
                              env=dict(os.environ,LC_ALL='C',BENCH_ITERS='200'),check=False)
    status.open('x').write(str(result.returncode)+'\n')
    source=plan['source_sha256'][task['version']]
    binary=str(Path(task['command'][0]).relative_to(Path(plan['execution_root'])))
    save(meta,dict(task,started_utc=started,finished_utc=datetime.now(timezone.utc).isoformat(),exit_code=result.returncode,
                   log_sha256=audit.sha(log),source_sha256=source,binary_sha256=plan['snapshots'][binary],
                   environment_overrides={'LC_ALL':'C','BENCH_ITERS':'200'}))
    audit.ensure(result.returncode==0,'aux process failed; raw evidence retained')
    print('END',task['id'],'exit0',flush=True)


def recalculate(directory,base=ROOT,artifact_roots=()):
    plan=verify(directory,base,artifact_roots);values=defaultdict(dict);raw=[];prior=None
    expected={t['id'] for t in plan['tasks']}
    for suffix in ('.log','.exit','.command.json'):
        audit.ensure({p.name[:-len(suffix)] for p in directory.glob('r*'+suffix)}==expected,'aux missing/extra triplet')
    for task in plan['tasks']:
        lines,meta,start,finish=audit.evidence(directory,task)
        audit.ensure(prior is None or start>=prior,'aux processes overlap');prior=finish
        binary=str(Path(task['command'][0]).relative_to(Path(plan['execution_root'])))
        audit.ensure(meta['source_sha256']==plan['source_sha256'][task['version']] and meta['binary_sha256']==plan['snapshots'][binary], 'aux source/binary receipt differs')
        if task['kind']=='gate':
            audit.pass_summary(lines,(4,0,0),task['id'])
            records=[audit.correctness_record(s,audit.STATIC_RECORD,task['id']) for s in lines if s.startswith('PASS case=')]
            audit.ensure([r[0] for r in records]==[Path(p).name for p in task['files']], 'aux gate case coverage differs')
            for fields,path in zip(records,task['files']):
                with (base/'barrier-diagnostics'/Path(path).name).open('rb') as stream:
                    header=struct.unpack('<iiqqqq',stream.read(40))
                audit.ensure(tuple(map(int,fields[1:5]))==header[2:], 'aux gate dimensions differ from data')
        else:
            # Raw parser independently requires exactly4 unique ordered records,
            # positive candidate_ms and iters200; no screen summary is input.
            rows=audit.parse_log(lines,task)
            for case,scope,us,sample,line in rows:
                key=(case,task['round']);audit.ensure(task['version'] not in values[key],'duplicate aux pair record')
                values[key][task['version']]=us;raw.append(dict(case=case,round=task['round'],version=task['version'],us=us,line=line,log_sha256=meta['log_sha256']))
    cases=[]
    for case in sorted(NAMES):
        controls=[];candidates=[];ratios=[]
        for r in range(1,7):
            pair=values[(case,r)];audit.ensure(set(pair)=={plan['control'],plan['winner']},'missing aux paired case')
            c,w=pair[plan['control']],pair[plan['winner']];controls.append(c);candidates.append(w);ratios.append(c/w)
        slow=sum(x<1/1.05 for x in ratios)
        cases.append(dict(case=case,control_us=controls,candidate_us=candidates,paired_ratios=ratios,median_paired_ratio=statistics.median(ratios),
                          worst_pair_ratio=min(ratios),pairs_over5pct=slow,persistent_regression=statistics.median(ratios)<1/1.05 and slow>=4))
    audit.ensure(len(raw)==48 and len(cases)==4,'aux raw count differs')
    return dict(scope=plan['scope'],plan_sha256=audit.sha(directory/'plan.json'),core_plan_sha256=plan['core_plan_sha256'],
                independently_recomputed_from_raw=True,geomean_case_median_paired_ratio=audit.geo(c['median_paired_ratio'] for c in cases),
                paired_round_geomeans=[audit.geo(c['paired_ratios'][r] for c in cases) for r in range(6)],cases=cases,raw=raw,
                promotion='not automatic; does not modify or replace main frozen results')


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action',choices=('freeze','run','summarize'))
    parser.add_argument('--name',required=True)
    parser.add_argument('--core-name')
    parser.add_argument('--artifact-root',action='append',type=Path,default=[])
    args=parser.parse_args();audit.ensure(re.fullmatch(r'[A-Za-z0-9_-]+',args.name) is not None,'invalid label')
    out=ROOT/'paired-barrier-diagnostics'/args.name
    if args.action=='freeze':
        audit.ensure(args.core_name is not None and re.fullmatch(r'[A-Za-z0-9_-]+',args.core_name) is not None,'core frozen label required')
        freeze(ROOT/'final-paired'/args.core_name,args.name,artifact_roots=args.artifact_root);return
    if args.action=='run':
        plan=verify(out,artifact_roots=args.artifact_root)
        audit.ensure(plan['execution_root']==str(ROOT),'GPU run must use exact frozen execution root')
        locks=[]
        for filename in ('final-paired.lock','gpu.lock'):
            lock=(ROOT/filename).open('a');fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB);locks.append(lock)
        # Require every core process complete before any auxiliary GPU launch.
        core=audit.validate_plan(Path(plan['core_plan_file']).parent)
        for task in core['tasks']:audit.evidence(Path(plan['core_plan_file']).parent,task)
        for task in plan['tasks']:
            verify(out,artifact_roots=args.artifact_root);execute(out,task,plan)
    result=recalculate(out,artifact_roots=args.artifact_root)
    save(out/'independent-paired-results.json',result)
    print('BARRIER_AUX_COMPLETE',result['geomean_case_median_paired_ratio'])


if __name__=='__main__':main()
