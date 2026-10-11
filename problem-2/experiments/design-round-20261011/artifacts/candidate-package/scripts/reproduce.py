#!/usr/bin/env python3
"""Portable isolated builds. Never contacts SSH or edits submitted inputs."""
import argparse, hashlib, json, math, os, re, shutil, statistics, subprocess
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
VERSIONS={'current_control':ROOT/'references/current_control.hip',
          'wave64_fp64_guarded':ROOT/'测试代码/solution_template.hip'}
TARGETS=['test_spmm','matched_bench','stage3_validate','fp64_split_stress_v2','fp64_split_boundaries','probe_cold_call','probe_dynamic_first']
BUILTIN_CASES=['uniform_50pct','extreme_99pct','longtail','misaligned']
OFFICIAL_CASE=re.compile(r'\[case\]\s+(.+?)\s+M=(\d+)\s+K=(\d+)\s+N=(\d+)\s+nnz=(\d+)\s+\(密度=(\S+)%\)')
OFFICIAL_CORRECT=re.compile(r'正确性:\s*(PASS|FAIL)\s+\(max_abs_err=(\S+)\)')
OFFICIAL_SUMMARY=re.compile(r'正确性汇总:\s*(\d+)/(\d+)\s*通过')
OFFICIAL_BENCH=re.compile(r'性能:\s*ns_spmm=(\S+)\s*ms\s+baseline=(\S+)\s*ms\s+加速比=(\S+)x\s+吞吐=(\S+)\s*GFLOP/s')
def sha(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def verify():
    manifest=json.loads((ROOT/'MANIFEST.json').read_text())
    for e in manifest['files']:
        p=ROOT/e['path']
        if p.is_symlink() or not p.is_file() or sha(p)!=e['sha256']: raise RuntimeError('Package differs: '+e['path'])
    return manifest
def command(out,name,args,env):
    d=out/'commands';d.mkdir(exist_ok=True)
    with (d/(name+'.argv.json')).open('x') as f:json.dump([str(x) for x in args],f)
    with (d/(name+'.log')).open('xb') as log:r=subprocess.run([str(x) for x in args],stdout=log,stderr=subprocess.STDOUT,env=env)
    (d/(name+'.exit')).write_text(str(r.returncode)+'\n')
    if r.returncode:raise RuntimeError('Command failed; retained '+str(d/(name+'.log')))
    return (d/(name+'.log')).read_text(errors='replace')
def build(out,version,target,env):
    src=out/version/target/'source';src.mkdir(parents=True)
    for name in ['CMakeLists.txt','ns_spmm.h','test_spmm.hip','run_all.sh']:shutil.copyfile(ROOT/'测试代码'/name,src/name)
    shutil.copyfile(VERSIONS[version],src/'solution_template.hip')
    if target!='test_spmm':
        text=(src/'CMakeLists.txt').read_text()
        if text.count('test_spmm')!=6:raise RuntimeError('Frozen CMake layout changed')
        (src/'CMakeLists.txt').write_text(text.replace('test_spmm',target))
        shutil.copyfile(ROOT/'validation'/(target+'.hip'),src/(target+'.hip'))
        if target=='probe_dynamic_first':shutil.copyfile(ROOT/'validation/stage3_validate.hip',src/'stage3_validate.hip')
    b=src.parent/'build';stem=version+'-'+target
    command(out,stem+'-configure',['cmake','-S',src,'-B',b,'-G','Unix Makefiles','-DCMAKE_BUILD_TYPE=Release'],env)
    command(out,stem+'-build',['cmake','--build',b,'-j2'],env)
    exe=b/target;flags=(b/'CMakeFiles'/(target+'.dir')/'flags.make').read_text()
    if '-O3' not in flags or any(x in flags for x in ['fast-math','-Ofast','-fassociative-math','-funsafe-math']):raise RuntimeError('Unexpected floating-point flags')
    receipt=dict(version=version,target=target,source_sha256=sha(src/'solution_template.hip'),binary_sha256=sha(exe),flags=flags,normalized_flags=flags.replace(str(src),'<SOURCE_DIR>'))
    (src.parent/'receipt.json').write_text(json.dumps(receipt,indent=2)+'\n')
    return exe,receipt
def datasets(panel,data_dir):
    if panel=='public':
        if not data_dir:raise RuntimeError('--data-dir must point to contest official data')
        inv=json.loads((ROOT/'evidence/reference-manifest.json').read_text())['manifest']['files']
        entries=[e for e in inv if e['path'].startswith('reference/数据集/') and e['path'].endswith('.bin') and '/dynamic/' not in e['path']]
        pairs=[(Path(data_dir)/Path(e['path']).name,e['sha256']) for e in entries]
    else:
        d=ROOT/'data'/panel;m=json.loads((d/'manifest.json').read_text());pairs=[(d/e['file'],e['sha256']) for e in m['cases']]
    for p,expected in pairs:
        if not p.is_file() or p.is_symlink() or sha(p)!=expected:raise RuntimeError('Dataset differs: '+str(p))
    return [p for p,_ in pairs]
def official_case(line,expected):
    match=OFFICIAL_CASE.fullmatch(line)
    if not match or match[1]!=expected:raise RuntimeError('Official case differs: '+expected)
    dimensions=list(map(int,match.groups()[1:5]))
    density=float(match[6])
    if any(x<=0 for x in dimensions[:3]) or dimensions[3]<0 or not math.isfinite(density) or density<0:raise RuntimeError('Invalid official case metadata')
    return dict(case=match[1],M=dimensions[0],K=dimensions[1],N=dimensions[2],nnz=dimensions[3])
def official_correctness(log,expected):
    """Validate one evaluator process; its own summary is the completion marker."""
    rows=[];current=None;completed=False
    for line in (x.strip() for x in log.splitlines() if x.strip()):
        if completed:raise RuntimeError('Output after official correctness summary')
        if line.startswith('[case]'):
            if current is not None or len(rows)>=len(expected):raise RuntimeError('Unexpected official correctness case')
            current=official_case(line,expected[len(rows)])
        elif OFFICIAL_CORRECT.fullmatch(line):
            match=OFFICIAL_CORRECT.fullmatch(line);error=float(match[2])
            if current is None or match[1]!='PASS' or not math.isfinite(error) or error<0:raise RuntimeError('Official correctness did not pass')
            rows.append(dict(current,status=match[1],max_abs_err=error));current=None
        elif OFFICIAL_SUMMARY.fullmatch(line):
            match=OFFICIAL_SUMMARY.fullmatch(line)
            if current is not None or len(rows)!=len(expected) or tuple(map(int,match.groups()))!=(len(expected),len(expected)):raise RuntimeError('Official correctness summary differs')
            completed=True
        else:raise RuntimeError('Unexpected official correctness output: '+line)
    if not completed:raise RuntimeError('Incomplete official correctness process')
    return rows
def official_benchmark(log,expected,iters,argv):
    """Evaluator stdout omits iters: bind them to the retained executed argv."""
    if not isinstance(iters,int) or isinstance(iters,bool) or not 1<=iters<=1000000:raise RuntimeError('Invalid official benchmark iterations')
    if not isinstance(argv,list) or len(argv)!=5 or not all(isinstance(x,str) for x in argv) or not argv[0]:raise RuntimeError('Invalid official benchmark argv')
    if argv[1:] not in [['--bench','--iters',str(iters),expected],['--bench',expected,'--iters',str(iters)]]:raise RuntimeError('Official benchmark argv differs')
    lines=[x.strip() for x in log.splitlines() if x.strip()]
    if len(lines)!=2:raise RuntimeError('Incomplete or duplicate official benchmark output')
    row=official_case(lines[0],expected);match=OFFICIAL_BENCH.fullmatch(lines[1])
    if not match:raise RuntimeError('Invalid official benchmark row')
    values=list(map(float,match.groups()))
    if not all(math.isfinite(x) and x>0 for x in values):raise RuntimeError('Invalid official benchmark numeric values')
    row.update(zip(['ns_spmm_ms','baseline_ms','speedup','gflops'],values))
    row.update(iters=iters,iters_basis='retained executed argv; evaluator stdout has no iters field')
    return row
def official_public(out,version,exe,files,dynamic,iters,env):
    """Direct official evaluator reproduction; does not execute run_all.sh."""
    rows=official_correctness(command(out,version+'-internal',[exe,'--correctness-only'],env),BUILTIN_CASES)
    for i,f in enumerate(files+dynamic):
        rows+=official_correctness(command(out,version+'-correct-'+str(i),[exe,'--correctness-only',f],env),[str(f)])
    if len(rows)!=18:raise RuntimeError('Official18 did not pass')
    benches=[]
    for i,f in enumerate(files):
        name=version+'-performance-'+str(i)
        log=command(out,name,[exe,'--bench','--iters',iters,f],env)
        argv=json.loads((out/'commands'/(name+'.argv.json')).read_text())
        benches.append(official_benchmark(log,str(f),iters,argv))
    if len(benches)!=6:raise RuntimeError('Official6 benchmarks incomplete')
    return dict(scope='direct official evaluator reproduction; run_all.sh not executed',version=version,correctness=rows,benchmarks=benches)
def matched_rows(log,files,iters):
    rows={};post={};mode=[]
    for line in log.splitlines():
        if line.startswith('MATCHED_MODE '):mode.append(json.loads(line.split(' ',1)[1]))
        elif line.startswith('MATCHED_POSTCHECK '):
            d=json.loads(line.split(' ',1)[1]);name=Path(d['file']).name
            if name in post or not all(d[x] is True for x in ['pass','finite','guards']):raise RuntimeError('Invalid postcheck')
            if not all(math.isfinite(d[x]) and d[x]>=0 for x in ['max_error','reference_norm','tolerance']) or d['max_error']>d['tolerance'] or not math.isclose(d['tolerance'],1e-3+1e-4*d['reference_norm'],rel_tol=1e-10,abs_tol=1e-12):raise RuntimeError('Invalid numeric check')
            post[name]=d
        elif line.startswith('PRECISION '):
            d=json.loads(line.split(' ',1)[1]);name=Path(d['file']).name
            if name in rows or d['iters']!=iters or d['mode']!='matched_ns_only_event_v1' or not math.isfinite(d['candidate_ms']) or d['candidate_ms']<=0:raise RuntimeError('Invalid timing row')
            rows[name]=d
    expected={p.name for p in files}
    if set(rows)!=expected or set(post)!=expected or len(mode)!=1 or mode[0]!={'mode':'matched_ns_only_event_v1','warmups':5,'caller_stream':0,'output_offset_bytes':16,'guard_floats_each_end':4,'naive_baseline_timed':False} or log.count('MATCHED_ALL_DATASETS_PASSED')!=1:raise RuntimeError('Incomplete matched process')
    return rows
def main():
    p=argparse.ArgumentParser();p.add_argument('action',choices=['verify','build','public','gates','paired']);p.add_argument('--out',type=Path);p.add_argument('--target',choices=TARGETS,default='test_spmm');p.add_argument('--panel',choices=['public','tuning','holdout'],default='public');p.add_argument('--data-dir',type=Path);p.add_argument('--pairs',type=int,default=6);p.add_argument('--iters',type=int,default=200);a=p.parse_args()
    verify()
    if a.action=='verify':print('PACKAGE_INPUTS_PASS');return
    if not a.out or a.out.exists() or not 1<=a.pairs<=100 or not 1<=a.iters<=1000000:raise RuntimeError('Require unused --out and positive valid count')
    out=a.out.resolve()
    if out.is_relative_to(ROOT):raise RuntimeError('Keep build output outside package')
    out.mkdir(parents=True);env=dict(os.environ)
    if not env.get('CMAKE_PREFIX_PATH') and Path('/opt/dtk-25.04/.hyhal').is_dir():env['CMAKE_PREFIX_PATH']='/opt/dtk-25.04/.hyhal'
    if a.action=='build':
        for v in VERSIONS:build(out,v,a.target,env)
    elif a.action=='gates':
        for v in VERSIONS:
            exe,_=build(out,v,'stage3_validate',env);command(out,v+'-expanded',[exe],env)
        for t in ['fp64_split_stress_v2','fp64_split_boundaries']:
            exe,_=build(out,'wave64_fp64_guarded',t,env);command(out,t+'-candidate',[exe],env)
    elif a.action=='public':
        files=datasets('public',a.data_dir)
        inv=json.loads((ROOT/'evidence/reference-manifest.json').read_text())['manifest']['files']
        dy=[e for e in inv if e['path'].startswith('reference/数据集/dynamic/')]
        dynamic=[a.data_dir/'dynamic'/Path(e['path']).name for e in dy]
        if len(files)!=6 or len(dynamic)!=8:raise RuntimeError('Official inventory differs')
        for e,f in zip(dy,dynamic):
            if not f.is_file() or sha(f)!=e['sha256']:raise RuntimeError('Dynamic dataset differs')
        results=[]
        for v in VERSIONS:
            exe,_=build(out,v,'test_spmm',env)
            results.append(official_public(out,v,exe,files,dynamic,a.iters,env))
        (out/'official-public-results.json').write_text(json.dumps(results,indent=2)+'\n')
    else:
        files=datasets(a.panel,a.data_dir);executables={};receipts={};raw={}
        for v in VERSIONS:executables[v],receipts[v]=build(out,v,'matched_bench',env)
        if len({r['normalized_flags'] for r in receipts.values()})!=1:raise RuntimeError('Compiler options differ')
        versions=list(VERSIONS)
        for pair in range(a.pairs):
            order=versions if pair%2==0 else list(reversed(versions))
            for v in order:
                exe=executables[v]
                if sha(exe)!=receipts[v]['binary_sha256']:raise RuntimeError('Binary changed')
                log=command(out,'pair-'+str(pair)+'-'+v,[exe,str(a.iters)]+files,env)
                raw[(pair,v)]=matched_rows(log,files,a.iters)
        summary={}
        for f in files:
            ratios=[raw[(q,versions[0])][f.name]['candidate_ms']/raw[(q,versions[1])][f.name]['candidate_ms'] for q in range(a.pairs)]
            summary[f.name]=dict(paired_ratios=ratios,median=statistics.median(ratios))
        result=dict(scope='reproduction; original frozen holdout already exposed',panel=a.panel,pairs=a.pairs,iters=a.iters,receipts=receipts,cases=summary,equal_case_gm=math.exp(statistics.mean(math.log(c['median']) for c in summary.values())))
        (out/'paired-results.json').write_text(json.dumps(result,indent=2)+'\n')
    verify();print('REPRODUCTION_PASS',out)
if __name__=='__main__':main()
