#!/usr/bin/env python3
"""Known non-staging diagnostics with immutable gates/timing, never holdout."""
import argparse
import fcntl
import json
import math
from pathlib import Path

from frontier_screen import ROOT, digest, save, task


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--label', required=True)
    parser.add_argument('versions', nargs='+')
    args = parser.parse_args()
    assert len(set(args.versions)) == len(args.versions)
    assert 'current_control' in args.versions
    assert all(n and all(c in 'abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_-' for c in n) for n in [args.label, *args.versions])
    lock = (ROOT / 'gpu.lock').open('a')
    fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    directory = ROOT / 'barrier-diagnostics'
    mapping = json.loads((directory / 'sha256-manifest.json').read_text())
    files = [directory / n for n in sorted(mapping)]
    assert len(files) == 4 and {p.name for p in directory.glob('*.bin')} == set(mapping)
    for p in files:
        assert digest(p) == mapping[p.name]
    records = {}
    for version in args.versions:
        work = ROOT / 'versions' / version
        source = ROOT / 'candidates' / (version + '.hip')
        assert digest(work / '测试代码/solution_template.hip') == digest(source)
        source_sha = digest(source)
        gate = work / 'stage3_validate-build/stage3_validate'
        exe = work / 'precision_bench-build/precision_bench'
        assert task(args.label, version, 'barrier4-gate', [gate, *[x for p in files for x in ('--dataset', p)]], source_sha256=source_sha)
        assert task(args.label, version, 'barrier4-precision50', [exe, '50', *files], source_sha256=source_sha, binary_sha256=digest(exe), files=[str(p) for p in files])
        log = ROOT / 'logs' / f'{version}-{args.label}-barrier4-precision50.log'
        rows = [json.loads(l.partition(' ')[2]) for l in log.read_text().splitlines() if l.startswith('PRECISION ')]
        assert len(rows) == 4 and {Path(r['file']).name for r in rows} == set(mapping)
        assert all(r['iters'] == 50 and math.isfinite(r['candidate_ms']) and r['candidate_ms'] > 0 for r in rows)
        records[version] = {Path(r['file']).name: r['candidate_ms'] for r in rows}
    control = records['current_control']
    summary = dict(label=args.label, scope='screen only; four known non-staging cost diagnostics; not fresh acceptance',
                   holdout_read=False, timing_ms=records,
                   speedups={v: {n: control[n] / a[n] for n in control} for v, a in records.items()})
    save(ROOT / f'barrier-analysis-{args.label}.json', summary)
    print('BARRIER_DIAGNOSTIC_SCREEN_COMPLETED', json.dumps(summary), flush=True)


if __name__ == '__main__':
    main()
