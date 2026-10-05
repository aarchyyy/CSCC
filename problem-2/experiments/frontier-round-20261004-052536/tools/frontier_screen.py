#!/usr/bin/env python3
"""Immutable serial screening, same original CMake per side; sealed holdout."""
from pathlib import Path
from datetime import datetime, timezone
import argparse
import fcntl
import hashlib
import json
import os
import shutil
import subprocess

ROOT = Path(__file__).resolve().parents[1]

def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def save(path, value):
    with path.open('x') as f:
        f.write(json.dumps(value, ensure_ascii=False, indent=2) + '\n')

def flags(path):
    return {k:v for line in path.read_text().splitlines() if ' = ' in line
            for k,v in [line.split(' = ',1)] if k.endswith(('_FLAGS','_DEFINES'))}

def task(label, version, phase, command, cwd=None, **fields):
    stem = ROOT/'logs'/f'{version}-{label}-{phase}'
    log = stem.with_suffix('.log'); meta = stem.with_suffix('.command.json'); status = stem.with_suffix('.exit')
    assert not any(p.exists() for p in (log,meta,status)), str(stem)
    command = [str(x) for x in command]
    info = dict(version=version,label=label,phase=phase,command=command,cwd=str(cwd or ROOT),
                started_utc=datetime.now(timezone.utc).isoformat(), **fields)
    print('START',version,label,phase,flush=True)
    env=os.environ.copy();env.update(LC_ALL='C',BENCH_ITERS='50')
    with log.open('xb') as f:
        result=subprocess.run(command,cwd=info['cwd'],env=env,stdout=f,stderr=subprocess.STDOUT)
    status.write_text(str(result.returncode)+'\n')
    info.update(exit_code=result.returncode,finished_utc=datetime.now(timezone.utc).isoformat(),log_sha256=digest(log))
    save(meta,info)
    print('END',version,label,phase,result.returncode,flush=True)
    return result.returncode==0

def prepare(version,target):
    tests=ROOT/'versions'/version/'测试代码';out=tests.parent/(target+'-src')
    out.mkdir(exist_ok=True)
    source=(tests/'CMakeLists.txt').read_text()
    assert source.count('test_spmm')==6
    cmake=out/'CMakeLists.txt'; generated=source.replace('test_spmm',target)
    if cmake.exists():assert cmake.read_text()==generated
    else:cmake.write_text(generated)
    links={'solution_template.hip':tests/'solution_template.hip','ns_spmm.h':tests/'ns_spmm.h',
           'test_spmm.hip':tests/'test_spmm.hip'}
    links.update({p.name:p for p in (ROOT/'validation').glob('*.hip')})
    for name,destination in links.items():
        link=out/name
        if link.is_symlink():assert link.resolve()==destination.resolve()
        else:
            assert not link.exists();link.symlink_to(destination)
    return out

def run_version(version,label):
    candidate=ROOT/'candidates'/(version+'.hip');assert candidate.is_file()
    work=ROOT/'versions'/version; tests=work/'测试代码';tests.mkdir(parents=True,exist_ok=True)
    data=work/'数据集'
    if data.is_symlink():assert data.resolve()==(ROOT/'package/数据集').resolve()
    else:assert not data.exists();data.symlink_to(ROOT/'package/数据集')
    for name,source in {'solution_template.hip':candidate,'CMakeLists.txt':ROOT/'control/CMakeLists.txt',
                        'ns_spmm.h':ROOT/'package/测试代码/ns_spmm.h',
                        'test_spmm.hip':ROOT/'package/测试代码/test_spmm.hip',
                        'run_all.sh':ROOT/'package/测试代码/run_all.sh'}.items():
        p=tests/name
        if p.exists():assert p.read_bytes()==source.read_bytes(),str(p)
        else:shutil.copyfile(source,p)
    phases=[('original',tests,tests/'build','test_spmm'),
            *[(n,prepare(version,n),work/(n+'-build'),n) for n in ('precision_bench','stage3_validate','frontier_validate','frontier_deep_validate','frontier_partial_validate')]]
    for name,source,build,target in phases:
        if not task(label,version,name+'-configure',['cmake','-S',source,'-B',build,'-DCMAKE_BUILD_TYPE=Release']):return False
        if not task(label,version,name+'-build',['cmake','--build',build,'-j2']):return False
    f=flags(tests/'build/CMakeFiles/test_spmm.dir/flags.make');assert f
    for name in ('precision_bench','stage3_validate','frontier_validate','frontier_deep_validate','frontier_partial_validate'):
        assert f==flags(work/(name+'-build')/'CMakeFiles'/(name+'.dir')/'flags.make'),name
    gate=work/'stage3_validate-build/stage3_validate'
    if not task(label,version,'suite111-dynamic56-offset90',['timeout','180',gate],source_sha256=digest(candidate)):return False
    if not task(label,version,'frontier324',['timeout','180',work/'frontier_validate-build/frontier_validate'],source_sha256=digest(candidate)):return False
    if not task(label,version,'frontier-deep312',['timeout','180',work/'frontier_deep_validate-build/frontier_deep_validate'],source_sha256=digest(candidate)):return False
    if not task(label,version,'frontier-partial216',['timeout','180',work/'frontier_partial_validate-build/frontier_partial_validate'],source_sha256=digest(candidate)):return False
    numerical_manifest=json.loads((ROOT/'numerics/manifest.json').read_text())
    numerical=[ROOT/'numerics'/name for name in sorted(numerical_manifest)]
    assert len(numerical)==14
    for p in numerical: assert digest(p)==numerical_manifest[p.name]['sha256']
    if not task(label,version,'numerical14',[gate,*sum((['--dataset',p] for p in numerical),[])],source_sha256=digest(candidate)):return False
    if not task(label,version,'public18-original',['bash',tests/'run_all.sh'],cwd=tests,source_sha256=digest(candidate)):return False
    precision=work/'precision_bench-build/precision_bench'
    for panel,files in [('public6',sorted(p for p in (ROOT/'package/数据集').glob('*.bin') if not p.name.startswith('._'))),
                        ('tuning16',sorted(p for p in (ROOT/'data/tuning').glob('*.bin') if not p.name.startswith('._')))]:
        assert len(files)==(6 if panel=='public6' else 16)
        if not task(label,version,panel+'-gate',[gate,*sum((['--dataset',p] for p in files),[])],source_sha256=digest(candidate)):return False
        if not task(label,version,panel+'-precision50',[precision,'50',*files],source_sha256=digest(candidate),binary_sha256=digest(precision),files=[str(p) for p in files]):return False
    assert digest(tests/'solution_template.hip')==digest(candidate)
    save(ROOT/'logs'/f'{version}-{label}-completed.json',dict(source_sha256=digest(candidate),flags=f,holdout_untouched=True,all_success=True))
    return True

def main():
    parser=argparse.ArgumentParser();parser.add_argument('--label',required=True);parser.add_argument('versions',nargs='+');a=parser.parse_args()
    assert all(n and all(c in 'abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_-' for c in n) for n in [a.label,*a.versions])
    (ROOT/'logs').mkdir(exist_ok=True)
    lock=(ROOT/'gpu.lock').open('a');fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    results={}
    for v in a.versions:
        results[v]=run_version(v,a.label)
    save(ROOT/'logs'/(a.label+'-screen-summary.json'),results)
    assert results.get('current_control',True), 'control failed'
    print('SCREEN_COMPLETED',json.dumps(results),flush=True)

if __name__=='__main__':main()
