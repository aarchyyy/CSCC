"""Parse retained stdout without changing evaluator data, source, or flags."""
import hashlib
import json
import math
import re
import statistics
from pathlib import Path

root = Path(__file__).resolve().parent
performance = re.compile(r'性能: ns_spmm=([\d.]+) ms  baseline=([\d.]+) ms  加速比=([\d.]+)x  吞吐=([\d.]+)')
case_pattern = re.compile(r'\[case\] (.*?)  M=(\d+) K=(\d+) N=(\d+) nnz=(\d+)')
logs = {}
finals = {}
screen_map = {'vector4-screen': 'vector4', 'split-plain-screen': 'split_plain',
              'split-rotate-screen': 'split_rotate', 'p4-prefetch-screen': 'p4_prefetch'}
for path in sorted((root / 'logs').glob('*.log')):
    body = path.read_text(errors='replace')
    meta_path = path.with_suffix('.command.json')
    meta = json.loads(meta_path.read_text()) if meta_path.exists() else {}
    entry = {'exit_code': meta.get('exit_code'), 'command': meta.get('command'),
             'started_utc': meta.get('started_utc'), 'finished_utc': meta.get('finished_utc'),
             'log_sha256': hashlib.sha256(path.read_bytes()).hexdigest(),
             'public_pass': 'ALL PUBLIC TESTS PASSED' in body,
             'validation_summaries': re.findall(r'^VALIDATION_PASS .*', body, re.M),
             'public_performance': [], 'precision': [], 'timing': []}
    phase = None
    wall_phase = None
    case = None
    for line in body.splitlines():
        m = re.match(r'WALL_CHECK VERSION=(\S+) ROUND=(\d+)', line)
        if m:
            wall_phase = (m[1], int(m[2]))
        m = re.match(r'FINAL VERSION=(\S+) ROUND=(\S+) ITERS=200', line)
        if m:
            phase = (m[1], m[2])
            finals.setdefault(m[1], {})[m[2]] = {'public': [], 'precision': []}
        m = case_pattern.match(line)
        if m:
            case = {'file': Path(m[1]).name, 'M': int(m[2]), 'K': int(m[3]),
                    'N': int(m[4]), 'nnz': int(m[5])}
        m = performance.search(line)
        if m and case:
            row = {**case, 'candidate_ms': float(m[1]), 'naive_ms': float(m[2]),
                   'speedup_vs_naive': float(m[3]), 'gflops': float(m[4])}
            entry['public_performance'].append(row)
            if phase:
                finals[phase[0]][phase[1]]['public'].append(row)
        if line.startswith('PRECISION '):
            row = json.loads(line[len('PRECISION '):])
            row['file'] = Path(row['file']).name
            entry['precision'].append(row)
            if phase:
                finals[phase[0]][phase[1]]['precision'].append(row)
        if line.startswith(('TIMING_STATIC ', 'TIMING_DYNAMIC ')):
            row = {'type': line.split()[0]}
            if wall_phase:
                row.update(wall_check_version=wall_phase[0], wall_check_round=wall_phase[1])
            for field in line.split()[1:]:
                key, value = field.split('=', 1)
                try:
                    value = float(value) if '.' in value else int(value)
                except ValueError:
                    pass
                row[key] = value
            entry['timing'].append(row)
    logs[path.stem] = entry

def stats(values):
    return {'median': statistics.median(values), 'min': min(values), 'max': max(values)}

summary = {'schema_version': 1, 'note': 'Engineering metrics, not official score. Public rounded and independent precision outputs remain separate.',
           'run_config': json.loads((root / 'run-config.json').read_text()), 'logs': logs,
           'source_sha256': {p.parent.name: hashlib.sha256(p.read_bytes()).hexdigest()
                             for p in (root / 'candidates').glob('*/solution_template.hip')},
           'previous_best_sha256': 'a5d59706fb73d8a8b0f4a754a859079f74cbd85aef519d3c8cd362c203b4f40e',
           'harness_sha256': hashlib.sha256((root / 'validation/validate_spmm.hip').read_bytes()).hexdigest(),
           'screen_comparison': {}, 'final_rounds': finals, 'final_public': {}, 'final_precision': {}}
control = logs.get('vector4-screen', {}).get('public_performance', [])
for log_name, version in screen_map.items():
    rows = logs.get(log_name, {}).get('public_performance', [])
    if len(rows) != 6 or len(control) != 6:
        continue
    gains = [next(c for c in control if c['file'] == r['file'])['candidate_ms'] / r['candidate_ms'] for r in rows]
    summary['screen_comparison'][version] = {'relative_vector4_geomean': math.prod(gains) ** (1 / len(gains)),
                                            'case_gains': dict(zip([r['file'] for r in rows], gains))}
for version, rounds in finals.items():
    values = list(rounds.values())
    if len(values) != 3 or any(len(r['public']) != 6 for r in values):
        continue
    aggregate = []
    for file in sorted(r['file'] for r in values[0]['public']):
        rows = [next(r for r in v['public'] if r['file'] == file) for v in values]
        aggregate.append({'file': file, 'rounds': rows, **{key: stats([r[key] for r in rows])
                         for key in ['candidate_ms', 'naive_ms', 'speedup_vs_naive', 'gflops']}})
    summary['final_public'][version] = {'cases': aggregate,
                                       'geomean_median_speedup_vs_naive': math.prod(r['speedup_vs_naive']['median'] for r in aggregate) ** (1 / 6)}
    if all(len(v['precision']) == 6 for v in values):
        precise = []
        for file in sorted(r['file'] for r in values[0]['precision']):
            rows = [next(r for r in v['precision'] if r['file'] == file) for v in values]
            precise.append({'file': file, 'rounds': rows, **{key: stats([r[key] for r in rows])
                            for key in ['candidate_ms', 'baseline_ms', 'speedup', 'gflops']}})
        summary['final_precision'][version] = {'cases': precise,
            'geomean_median_speedup_vs_naive': math.prod(r['speedup']['median'] for r in precise) ** (1 / 6)}
if all(v in summary['final_public'] for v in ['vector4', 'p4_prefetch']):
    control = summary['final_public']['vector4']['cases']
    candidate = summary['final_public']['p4_prefetch']['cases']
    gains = {r['file']: next(c for c in control if c['file'] == r['file'])['candidate_ms']['median'] / r['candidate_ms']['median'] for r in candidate}
    summary['final_relative_previous_best'] = {'case_gains_from_public_median_ms': gains,
                                               'geomean': math.prod(gains.values()) ** (1 / 6),
                                               'worst': min(gains.values()),
                                               'note': 'Ratios of median rounded public milliseconds; use separate precision records for small cases.'}
if all(v in summary['final_precision'] for v in ['vector4', 'p4_prefetch']):
    control = summary['final_precision']['vector4']['cases']
    candidate = summary['final_precision']['p4_prefetch']['cases']
    gains = {r['file']: next(c for c in control if c['file'] == r['file'])['candidate_ms']['median'] / r['candidate_ms']['median'] for r in candidate}
    summary['final_relative_previous_best_precision'] = {'case_gains': gains,
        'geomean': math.prod(gains.values()) ** (1 / 6), 'note': 'Separate executable and invocation; not substituted for public entry results.'}
public_names = {r['file'] for r in summary['final_public'].get('vector4', {}).get('cases', [])}
summary['supplement_comparison'] = {'scope': 'One supplemental run per version. Each static timing is 200 calls. Dynamic repeats=3 with same addresses; external H2D is outside event/call+wait. First wall includes event API, serial wall uses separate poisoned re-call of the same frame.', 'static': [], 'dynamic': []}
control_timing = logs.get('vector4-supplement', {}).get('timing', [])
candidate_timing = logs.get('p4-prefetch-supplement', {}).get('timing', [])
for file in sorted(public_names):
    a = next((r for r in control_timing if r['type'] == 'TIMING_STATIC' and r['case'] == file), None)
    b = next((r for r in candidate_timing if r['type'] == 'TIMING_STATIC' and r['case'] == file), None)
    if a and b:
        summary['supplement_comparison']['static'].append({'case': file, 'vector4': a, 'p4_prefetch': b,
            'serial_call_wait_wall_gain': a['serial_call_wait_wall_us'] / b['serial_call_wait_wall_us']})
for file in sorted({r['case'] for r in control_timing if r['type'] == 'TIMING_DYNAMIC' and str(r['case']).startswith('frame_')}):
    a = [r for r in control_timing if r['type'] == 'TIMING_DYNAMIC' and r['case'] == file]
    b = [r for r in candidate_timing if r['type'] == 'TIMING_DYNAMIC' and r['case'] == file]
    if a and b:
        summary['supplement_comparison']['dynamic'].append({'case': file, 'vector4_rounds': a, 'p4_prefetch_rounds': b,
            'vector4': {key: stats([r[key] for r in a]) for key in ['event_us', 'instrumented_call_wait_wall_us', 'serial_call_wait_wall_us']},
            'p4_prefetch': {key: stats([r[key] for r in b]) for key in ['event_us', 'instrumented_call_wait_wall_us', 'serial_call_wait_wall_us']}})
wall_rows = logs.get('n512-wall-check', {}).get('timing', [])
summary['n512_wall_recheck'] = []
for file in sorted({r['case'] for r in wall_rows}):
    a = [r for r in wall_rows if r.get('wall_check_version') == 'vector4' and r['case'] == file]
    b = [r for r in wall_rows if r.get('wall_check_version') == 'p4_prefetch' and r['case'] == file]
    if len(a) == len(b) == 3:
        a_stats = {key: stats([r[key] for r in a]) for key in ['event_us', 'batch_call_wait_wall_us', 'serial_call_wait_wall_us']}
        b_stats = {key: stats([r[key] for r in b]) for key in ['event_us', 'batch_call_wait_wall_us', 'serial_call_wait_wall_us']}
        summary['n512_wall_recheck'].append({'case': file, 'vector4_rounds': a, 'p4_prefetch_rounds': b,
            'vector4': a_stats, 'p4_prefetch': b_stats, 'serial_call_wait_wall_gain_from_medians':
            a_stats['serial_call_wait_wall_us']['median'] / b_stats['serial_call_wait_wall_us']['median']})
(root / 'results.json').write_text(json.dumps(summary, ensure_ascii=False, indent=2) + '\n')
print(json.dumps({'screens': summary['screen_comparison'], 'final_relative': summary.get('final_relative_previous_best'),
                  'final_naive': {v: r['geomean_median_speedup_vs_naive'] for v, r in summary['final_public'].items()}}, ensure_ascii=False, indent=2))
