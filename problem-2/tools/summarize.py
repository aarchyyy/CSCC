"""Extract raw evaluator output and independent precision/timing evidence."""
from pathlib import Path
import hashlib
import json
import math
import re
import statistics

root = Path(__file__).resolve().parents[1]
run = root.parent / (root / 'experiments/ACTIVE_RUN').read_text().strip()
logs = {}
for path in sorted(run.glob('*.log')):
    s = path.read_text(errors='replace')
    cases = []
    case = None
    for line in s.splitlines():
        m = re.match(r'\[case\] (.*?)  M=(\d+) K=(\d+) N=(\d+) nnz=(\d+)', line)
        if m:
            case = {'file':Path(m[1]).name,'M':int(m[2]),'K':int(m[3]),'N':int(m[4]),'nnz':int(m[5])}
        m = re.search(r'性能: ns_spmm=([\d.]+) ms  baseline=([\d.]+) ms  加速比=([\d.]+)x  吞吐=([\d.]+)',line)
        if m and case:
            cases.append({**case,'candidate_ms_printed':float(m[1]),'baseline_ms_printed':float(m[2]),
                          'speedup_printed':float(m[3]),'gflops_printed':float(m[4])})
    precision = [json.loads(x) for x in re.findall(r'^PRECISION (.*)$',s,re.M)]
    for p in precision: p['file'] = Path(p['file']).name
    timing = []
    for line in s.splitlines():
        if line.startswith(('TIMING_STATIC ', 'TIMING_DYNAMIC ')):
            row = {'type':line.split()[0]}
            for field in line.split()[1:]:
                k,v = field.split('=',1)
                try: v=float(v) if '.' in v else int(v)
                except ValueError: pass
                row[k]=v
            timing.append(row)
    command_file = path.with_suffix('.command.json')
    meta = json.loads(command_file.read_text()) if command_file.exists() else {}
    logs[path.stem] = {'exit_code':meta.get('exit_code'),'command':meta.get('command'),
        'sha256':hashlib.sha256(path.read_bytes()).hexdigest(),
        'public_pass': 'ALL PUBLIC TESTS PASSED' in s,
        'validation_summaries':re.findall(r'VALIDATION_PASS .*',s),
        'public_performance_rounded':cases,'precision':precision,'timing':timing}
summary = {'run':run.name,'metric_note':'engineering comparison, not official contest score',
           'logs':logs}
summary['source_manifest']=json.loads((run/'source-manifest.json').read_text())
summary['run_config']=json.loads((run/'run-config.json').read_text())
summary['best']={'version':'vector4',
    'source':'problem-2/第二题/测试代码/solution_template.hip',
    'sha256':hashlib.sha256((run/'candidates/vector4.hip').read_bytes()).hexdigest(),
    'cmake_sha256':hashlib.sha256((run/'candidates/CMakeLists.txt').read_bytes()).hexdigest(),
    'validation_sha256':hashlib.sha256((root/'validation/validate_spmm.hip').read_bytes()).hexdigest()}
summary['best']['workspace_source_matches_snapshot']=(root/'第二题/测试代码/solution_template.hip').read_bytes()==(run/'candidates/vector4.hip').read_bytes()
summary['best']['workspace_cmake_matches_snapshot']=(root/'第二题/测试代码/CMakeLists.txt').read_bytes()==(run/'candidates/CMakeLists.txt').read_bytes()
baseline_flags=re.findall(r'^HIP_FLAGS = (.+)$',(run/'baseline-o3-screen.log').read_text(),re.M)
summary['uniform_cmake_hip_flags']=baseline_flags[0] if baseline_flags else None
all_flags=[]
for path in run.glob('*screen.log'):
    all_flags+=re.findall(r'^HIP_FLAGS = (.+)$',path.read_text(),re.M)
summary['all_screen_flags_match_release_baseline']=bool(all_flags) and all(x==summary['uniform_cmake_hip_flags'] for x in all_flags)
supplement=logs.get('vector4-supplement',{})
groups={}
for row in supplement.get('timing',[]):
    key=(row['type'],row['case'])
    groups.setdefault(key,[]).append(row)
summary['supplement_aggregates']=[]
for (kind,case),rows in sorted(groups.items()):
    group={'type':kind,'case':case,'samples':len(rows)}
    for field in ['event_us','batch_call_wait_wall_us','serial_call_wait_wall_us','instrumented_call_wait_wall_us']:
        values=[r[field] for r in rows if field in r]
        if values: group[field]={'median':statistics.median(values),'min':min(values),'max':max(values)}
    summary['supplement_aggregates'].append(group)
finals = [v for k,v in logs.items() if re.search(r'final-r[123]$',k)]
if len(finals)==3 and all(v['exit_code']==0 and v['public_pass'] and len(v['precision'])==6 for v in finals):
    agg = []
    files = sorted(p['file'] for p in finals[0]['precision'])
    for name in files:
        rows = [next(p for p in v['precision'] if p['file']==name) for v in finals]
        out = {'file':name,'rounds':rows}
        for field in ['candidate_ms','baseline_ms','speedup','gflops']:
            values = [r[field] for r in rows]
            out[field]={'median':statistics.median(values),'min':min(values),'max':max(values),
                        'relative_range':(max(values)-min(values))/statistics.median(values)}
        agg.append(out)
    summary['final_three_rounds']=agg
    summary['geomean_median_speedup']=math.exp(statistics.mean(math.log(x['speedup']['median']) for x in agg))
    summary['worst_median_speedup']=min(x['speedup']['median'] for x in agg)
    # Keep the unchanged public entry authoritative and distinct from the
    # independent reporter: its host entry is different, especially for tiny kernels.
    published=[]
    for name in files:
        rows=[next(p for p in v['public_performance_rounded'] if p['file']==name) for v in finals]
        out={'file':name,'rounds':rows,'precision_note':'public output rounds milliseconds to 3 decimals and ratio to 2 decimals'}
        for field in ['candidate_ms_printed','baseline_ms_printed','speedup_printed','gflops_printed']:
            values=[r[field] for r in rows]
            out[field]={'median':statistics.median(values),'min':min(values),'max':max(values)}
        published.append(out)
    summary['final_public_three_rounds']=published
    summary['public_geomean_median_speedup']=math.exp(statistics.mean(math.log(x['speedup_printed']['median']) for x in published))
    summary['public_worst_median_speedup']=min(x['speedup_printed']['median'] for x in published)
(run/'results.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2)+'\n')
for name,v in logs.items():
    if v['public_performance_rounded']:
        print(name,'exit',v['exit_code'],'PASS',v['public_pass'],
              [(x['file'].split('_')[0],x['candidate_ms_printed'],x['speedup_printed']) for x in v['public_performance_rounded']])
if 'geomean_median_speedup' in summary:
    print('FINAL independent precision geomean',summary['geomean_median_speedup'],'worst',summary['worst_median_speedup'])
    print('FINAL unchanged public geomean',summary['public_geomean_median_speedup'],'worst',summary['public_worst_median_speedup'])
print(run/'results.json')
