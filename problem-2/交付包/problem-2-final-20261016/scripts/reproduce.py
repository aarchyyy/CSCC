#!/usr/bin/env python3
"""Portable isolated builds. Never contacts SSH or edits submitted inputs."""
import argparse, hashlib, json, math, os, re, shutil, statistics, struct, subprocess
from pathlib import Path, PurePosixPath

ROOT=Path(__file__).resolve().parents[1]
VERSIONS={'current_control':ROOT/'references/current_control.hip',
          'wave64_fp64_guarded':ROOT/'测试代码/solution_template.hip'}
TARGETS=['test_spmm','matched_bench','stage3_validate','fp64_split_stress_v2','fp64_split_boundaries','probe_cold_call','probe_dynamic_first']
BUILTIN_CASES=['uniform_50pct','extreme_99pct','longtail','misaligned']
SOURCES={'current_control':'55363c42e20443d10f9149dcfa4ae9ca79e28146dcd4e721db1bb4cfdd1b64a0',
         'wave64_fp64_guarded':'d429c2634b07251ef19c70bd63a21531747ac7d10024f625937c112065b77acc'}
FREEZE_SHA256='59190a775fdf61cdfc13ad43263d78903817a433b7eb771eb9359774ec559485'
PROTECTED_SHA256='74343d6ac3667bc76b2c5d1dc6196b5a9f534a76e82a575cb7342709c3129fed'
OFFICIAL_CASE=re.compile(r'\[case\]\s+(.+?)\s+M=(\d+)\s+K=(\d+)\s+N=(\d+)\s+nnz=(\d+)\s+\(密度=(\S+)%\)')
OFFICIAL_CORRECT=re.compile(r'正确性:\s*(PASS|FAIL)\s+\(max_abs_err=(\S+)\)')
OFFICIAL_SUMMARY=re.compile(r'正确性汇总:\s*(\d+)/(\d+)\s*通过')
OFFICIAL_BENCH=re.compile(r'性能:\s*ns_spmm=(\S+)\s*ms\s+baseline=(\S+)\s*ms\s+加速比=(\S+)x\s+吞吐=(\S+)\s*GFLOP/s')
def sha(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def strict_json(text):
    def pairs(items):
        result={}
        for key,value in items:
            if key in result:raise RuntimeError('Duplicate JSON field: '+key)
            result[key]=value
        return result
    def bad(value):raise RuntimeError('Nonfinite JSON constant: '+value)
    def floating(value):
        result=float(value)
        if not math.isfinite(result):raise RuntimeError('Nonfinite JSON number')
        return result
    return json.loads(text,object_pairs_hook=pairs,parse_constant=bad,parse_float=floating)
def regular(p):
    p=Path(p).absolute()
    if not p.is_file() or p.is_symlink() or p.resolve()!=p:raise RuntimeError('Nonregular input: '+str(p))
    return p
def dataset_shape(p):
    raw=regular(p).read_bytes()
    if len(raw)<40:raise RuntimeError('Truncated dataset')
    magic,version,M,K,N,nnz=struct.unpack_from('<IIqqqq',raw)
    if (magic,version)!=(0x5053534e,1) or M<=0 or K<0 or N<=0 or nnz<0 or len(raw)!=40+4*(M+1+2*nnz+K*N):raise RuntimeError('Invalid dataset header/length')
    return dict(M=M,K=K,N=N,nnz=nnz)
def reference_inventory():
    ref=strict_json((ROOT/'evidence/reference-manifest.json').read_text())
    authority=regular(ROOT/'evidence/authoritative-reference-manifest.json')
    if ref['manifest_sha256']!=PROTECTED_SHA256 or sha(authority)!=PROTECTED_SHA256 or ref['manifest']!=strict_json(authority.read_text()):raise RuntimeError('Protected reference identity differs')
    entries=[e for e in ref['manifest']['files'] if e['path'].startswith('reference/测试代码/') or (e['path'].startswith('reference/数据集/') and e['path'].endswith('.bin'))]
    if len(entries)!=18 or len({e['path'] for e in entries})!=18:raise RuntimeError('Require protected4 plus official14')
    return entries
def verify():
    manifest=strict_json(regular(ROOT/'MANIFEST.json').read_text())
    expected={}
    for e in manifest['files']:
        if set(e)!={'path','sha256','size'}:raise RuntimeError('Manifest entry inventory differs')
        rel=PurePosixPath(e['path'])
        if not isinstance(e['path'],str) or str(rel)!=e['path'] or rel.is_absolute() or '..' in rel.parts or '\\' in e['path'] or e['path'] in ('MANIFEST.json','SHA256SUMS','.') or e['path'] in expected:raise RuntimeError('Unsafe/duplicate manifest path')
        p=regular(ROOT/e['path'])
        if type(e['size']) is not int or p.stat().st_size!=e['size'] or sha(p)!=e['sha256']:raise RuntimeError('Package differs: '+e['path'])
        expected[e['path']]=e['sha256']
    actual=set()
    for p in ROOT.rglob('*'):
        if p.is_symlink():raise RuntimeError('Package symlink')
        if p.is_file():actual.add(str(p.relative_to(ROOT)))
        elif not p.is_dir():raise RuntimeError('Package special file')
    if actual!=set(expected)|{'MANIFEST.json','SHA256SUMS'}:raise RuntimeError('Unlisted/missing package files')
    sums=''.join(digest+'  '+name+'\n' for name,digest in sorted(dict(expected,**{'MANIFEST.json':sha(ROOT/'MANIFEST.json')}).items()))
    if regular(ROOT/'SHA256SUMS').read_text()!=sums:raise RuntimeError('SHA256SUMS differs')
    freeze=strict_json((ROOT/'acceptance-freeze.json').read_text())
    if sha(ROOT/'acceptance-freeze.json')!=FREEZE_SHA256 or freeze['candidates']!=SOURCES or freeze['protected_reference_sha256']!=PROTECTED_SHA256:raise RuntimeError('Freeze identity differs')
    if any(sha(VERSIONS[v])!=wanted for v,wanted in SOURCES.items()):raise RuntimeError('Frozen solution source differs')
    if sha(ROOT/'references/negative_fp64_ungated_v2.hip')!=freeze['negative_control_sources']['negative_fp64_ungated_v2']:raise RuntimeError('Negative-control source differs')
    for name,wanted in freeze['additional_frozen_files'].items():
        if sha(regular(ROOT/name))!=wanted:raise RuntimeError('Frozen validator differs')
    for e in reference_inventory():
        p=ROOT/Path(e['path']).relative_to('reference')
        if sha(regular(p))!=e['sha256'] or p.stat().st_size!=e['size']:raise RuntimeError('Protected package input differs')
    specs=strict_json((ROOT/'data/design-specifications.json').read_text())
    if sha(ROOT/'data/design-specifications.json')!=freeze['fixture_spec_sha256'] or specs['generator_sha256']!=sha(ROOT/'validation/fresh_design_data.py'):raise RuntimeError('Frozen data specification differs')
    for panel,count in [('tuning',22),('holdout',20)]:
        m=strict_json((ROOT/'data'/panel/'manifest.json').read_text());cases=[s for s in specs['cases'] if s['panel']==panel]
        if len(m['cases'])!=count or len(cases)!=count or [e['file'] for e in m['cases']]!=[s['file'] for s in cases] or m['panel']!=panel or m['frozen_specifications_sha256']!=freeze['fixture_spec_sha256'] or m['generator_sha256']!=specs['generator_sha256']:raise RuntimeError('Research panel inventory/provenance differs')
        if panel=='holdout' and (m['acceptance_freeze']['sha256']!=FREEZE_SHA256 or m['acceptance_freeze']['declaration']!=freeze):raise RuntimeError('Holdout freeze receipt differs')
        if panel=='tuning' and m['acceptance_freeze'] is not None:raise RuntimeError('Exposed tuning must not claim a holdout freeze')
        for e,s in zip(m['cases'],cases):
            p=ROOT/'data'/panel/e['file']
            if {k:e[k] for k in s}!=s or sha(regular(p))!=e['sha256'] or p.stat().st_size!=e['bytes'] or dataset_shape(p)!={k:e[k] for k in ('M','K','N','nnz')}:raise RuntimeError('Research dataset differs')
        if m['total_bytes']!=sum(e['bytes'] for e in m['cases']):raise RuntimeError('Research panel bytes differ')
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
    receipt=dict(version=version,target=target,source_sha256=sha(src/'solution_template.hip'),binary_sha256=sha(exe),flags=flags,flags_sha256=hashlib.sha256(flags.encode()).hexdigest(),normalized_flags=flags.replace(str(src),'<SOURCE_DIR>'),configured_cmake_sha256=sha(src/'CMakeLists.txt'),protected_original_sha256={name:sha(ROOT/'测试代码'/name) for name in ['CMakeLists.txt','ns_spmm.h','test_spmm.hip','run_all.sh']},acceptance_freeze_sha256=FREEZE_SHA256)
    (src.parent/'receipt.json').write_text(json.dumps(receipt,indent=2)+'\n')
    return exe,receipt
def datasets(panel,data_dir):
    if panel=='public':
        if not data_dir:raise RuntimeError('--data-dir must point to contest official data')
        inv=reference_inventory()
        entries=[e for e in inv if e['path'].startswith('reference/数据集/') and e['path'].endswith('.bin') and '/dynamic/' not in e['path']]
        pairs=[(Path(data_dir)/Path(e['path']).name,e['sha256']) for e in entries]
    else:
        d=ROOT/'data'/panel;m=json.loads((d/'manifest.json').read_text());pairs=[(d/e['file'],e['sha256']) for e in m['cases']]
    for p,expected in pairs:
        if sha(regular(p))!=expected:raise RuntimeError('Dataset differs: '+str(p))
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
        checked=official_correctness(command(out,version+'-correct-'+str(i),[exe,'--correctness-only',f],env),[str(f)])
        if {k:checked[0][k] for k in ('M','K','N','nnz')}!=dataset_shape(f):raise RuntimeError('Official correctness case/header differs')
        rows+=checked
    if len(rows)!=18:raise RuntimeError('Official18 did not pass')
    benches=[]
    for i,f in enumerate(files):
        name=version+'-performance-'+str(i)
        log=command(out,name,[exe,'--bench','--iters',iters,f],env)
        argv=json.loads((out/'commands'/(name+'.argv.json')).read_text())
        row=official_benchmark(log,str(f),iters,argv)
        if {k:row[k] for k in ('M','K','N','nnz')}!=dataset_shape(f):raise RuntimeError('Official benchmark case/header differs')
        benches.append(row)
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
        if a.data_dir:a.data_dir=a.data_dir.resolve()
        files=datasets('public',a.data_dir)
        inv=reference_inventory()
        dy=[e for e in inv if e['path'].startswith('reference/数据集/dynamic/')]
        dynamic=[a.data_dir/'dynamic'/Path(e['path']).name for e in dy]
        if len(files)!=6 or len(dynamic)!=8:raise RuntimeError('Official inventory differs')
        for e,f in zip(dy,dynamic):
            if sha(regular(f))!=e['sha256']:raise RuntimeError('Dynamic dataset differs')
        results=[];receipts={}
        for v in VERSIONS:
            exe,receipts[v]=build(out,v,'test_spmm',env)
            results.append(dict(official_public(out,v,exe,files,dynamic,a.iters,env),receipt=receipts[v]))
        if len({r['normalized_flags'] for r in receipts.values()})!=1:raise RuntimeError('Public compiler options differ')
        datasets('public',a.data_dir)
        for e,f in zip(dy,dynamic):
            if sha(regular(f))!=e['sha256']:raise RuntimeError('Post-run dynamic dataset differs')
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
