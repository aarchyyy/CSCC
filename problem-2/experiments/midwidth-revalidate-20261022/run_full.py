#!/usr/bin/env python3
"""Full midwidth revalidation: current 2fe7a85 vs same source without the window.
R5 matched_bench, 6 AB/BA pairs x 200 iters, 30 cases. New directory only."""
import fcntl
import json
import os
import re
import statistics
import subprocess
import sys
import time
from pathlib import Path

BASE = Path('/root/private_data/p2-midwidth-feasibility-20261022')
LOCK = Path('/root/private_data/p2-workspace-20261008/.p2-test.lock')
BINS = {
    'candidate': BASE / 'candidate/matched-build/matched_bench',
    'control': BASE / 'control/matched-build/matched_bench',
}
CASES = json.loads((BASE / 'cases_full.json').read_text())['cases']
OUT = BASE / 'results_full'
OUT.mkdir(parents=True, exist_ok=True)
LOG = (BASE / 'full_revalidation.log').open('a', buffering=1)


def say(msg):
    print(msg, flush=True)
    LOG.write(msg + '\n')


def sha(path):
    import hashlib
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for chunk in iter(lambda: f.read(8 * 1024 * 1024), b''):
            h.update(chunk)
    return h.hexdigest()


def check_identity():
    expected = {
        'candidate': '2fe7a85ae88b85499b0e877dc63907af5b1491e169f11d9f17986de6fad697bd',
        'control': '1a4923d6f8c9d815860239c49220e7ddc2b9fb5d026c550492bd2fd60e01f7ff',
    }
    for v in ('candidate', 'control'):
        src = BASE / v / 'solution_template.hip'
        assert sha(src) == expected[v], (v, sha(src))
        assert BINS[v].is_file() and os.access(BINS[v], os.X_OK), BINS[v]
        say('IDENTITY_OK %s %s' % (v, expected[v]))


def smi():
    out = subprocess.check_output(['rocm-smi', '--showuse', '--showmeminfo', 'vram'], text=True, timeout=30)
    use = re.findall(r'DCU use \(%\):\s*([\d.]+)', out)
    mem = re.findall(r'vram Total Used Memory \(MiB\):\s*(\d+)', out)
    assert len(use) >= 1 and len(mem) >= 1, out
    return float(use[0]), int(mem[0])


def wait_idle():
    for i in range(60):
        use, mem = smi()
        if use <= 5 and mem <= 256:
            say('GPU_IDLE use=%.1f mem=%d' % (use, mem))
            return
        say('GPU_BUSY use=%.1f mem=%d (%d/60)' % (use, mem, i + 1))
        time.sleep(10)
    raise RuntimeError('GPU busy')


def run_one(binary, path, log_path):
    started = time.perf_counter()
    proc = subprocess.run([str(binary), '200', str(path)], capture_output=True, text=True, timeout=600)
    elapsed = time.perf_counter() - started
    log_path.write_text(proc.stdout + '\n--- STDERR ---\n' + proc.stderr)
    if proc.returncode != 0:
        raise RuntimeError('matched_bench rc=%d %s' % (proc.returncode, log_path))
    m = re.search(r'PRECISION (\{.*?\})', proc.stdout)
    if not m:
        raise RuntimeError('no PRECISION ' + str(log_path))
    data = json.loads(m.group(1))
    p = re.search(r'MATCHED_POSTCHECK (\{.*?\})', proc.stdout)
    if not p or json.loads(p.group(1)).get('pass') is not True:
        raise RuntimeError('POSTCHECK failed ' + str(log_path))
    return float(data['candidate_ms']), elapsed


def main():
    say('FULL_REVALIDATION_START ' + time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()))
    check_identity()
    fd = os.open(str(LOCK), os.O_CREAT | os.O_RDWR, 0o600)
    deadline = time.time() + 3600
    while True:
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            break
        except BlockingIOError:
            if time.time() > deadline:
                raise RuntimeError('lock timeout')
            say('LOCK_WAIT')
            time.sleep(5)
    say('LOCK_ACQUIRED')
    wait_idle()
    raw = {'cases': {}, 'protocol': '6 AB/BA pairs x 200 iters, matched_bench', 'started': time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())}
    try:
        for ci, case in enumerate(CASES, 1):
            name, path = case['name'], Path(case['path'])
            if not path.is_file():
                raise RuntimeError('missing case ' + str(path))
            rows = []
            for pair in range(6):
                order = ['candidate', 'control'] if pair % 2 == 0 else ['control', 'candidate']
                vals = {}
                for v in order:
                    log = OUT / ('%s.pair%d.%s.log' % (name, pair, v))
                    ms, elapsed = run_one(BINS[v], path, log)
                    vals[v] = ms
                ratio = vals['control'] / vals['candidate']
                rows.append({'pair': pair, 'order': order, 'candidate_ms': vals['candidate'],
                             'control_ms': vals['control'], 'ratio': ratio})
            med = statistics.median(r['ratio'] for r in rows)
            raw['cases'][name] = {'panel': case['panel'], 'group': case['group'], 'path': str(path),
                                  'pairs': rows, 'median_ratio': med}
            say('CASE_DONE %d/%d %s group=%s median=%.6f' % (ci, len(CASES), name, case['group'], med))
            (BASE / 'full_raw.json').write_text(json.dumps(raw, ensure_ascii=False, indent=2) + '\n')
        raw['finished'] = time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())
        (BASE / 'full_raw.json').write_text(json.dumps(raw, ensure_ascii=False, indent=2) + '\n')
        say('FULL_REVALIDATION_DONE')
    finally:
        fcntl.flock(fd, fcntl.LOCK_UN)
        os.close(fd)
        LOG.close()


if __name__ == '__main__':
    try:
        main()
    except BaseException as exc:
        print('FULL_REVALIDATION_FAILED ' + repr(exc), file=sys.stderr, flush=True)
        raise
