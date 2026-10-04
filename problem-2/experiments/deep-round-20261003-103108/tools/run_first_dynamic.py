#!/usr/bin/env python3
"""Serial, immutable six-pair diagnostic; never changes the main final plan."""
from pathlib import Path
from datetime import datetime, timezone
import hashlib
import json
import os
import subprocess
import fcntl

ROOT = Path(__file__).resolve().parents[1]


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def save(path, value):
    with path.open('x') as f:
        f.write(json.dumps(value, ensure_ascii=False, indent=2) + '\n')


def flags(path):
    return {line.split(' = ', 1)[0]: line.split(' = ', 1)[1]
            for line in path.read_text().splitlines()
            if ' = ' in line and line.split(' = ', 1)[0].endswith(('_FLAGS', '_DEFINES'))}


def main():
    protocol = json.loads((ROOT / 'first-dynamic-protocol.json').read_text())
    original = json.loads((ROOT / 'final-paired/qualified-coop6/plan.json').read_text())
    sides = [protocol['control'], protocol['winner']]
    out = ROOT / 'first-dynamic-paired/n260-first6'
    out.mkdir(parents=True, exist_ok=False)
    lock = (ROOT / 'final-paired.lock').open('a')
    fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    snapshots = {name: sha(ROOT / name) for name in
                 ['first-dynamic-protocol.json', 'validation/probe_dynamic_first.hip',
                  'validation/stage3_validate.hip', 'tools/prepare_first_dynamic.py',
                  'tools/run_first_dynamic.py']}
    flag_vectors = []
    for side in sides:
        work = ROOT / 'versions' / side
        tested = work / '测试代码/solution_template.hip'
        assert sha(tested) == original['snapshots'][str(tested.relative_to(ROOT))]
        for p in [tested, work / '测试代码/CMakeLists.txt',
                  work / 'first_dynamic-build/probe_dynamic_first',
                  work / 'first_dynamic-build/CMakeFiles/probe_dynamic_first.dir/flags.make',
                  work / 'first_dynamic-src/CMakeLists.txt',
                  work / 'first_dynamic-src/first-dynamic-provenance.json']:
            snapshots[str(p.relative_to(ROOT))] = sha(p)
        f = flags(work / 'first_dynamic-build/CMakeFiles/probe_dynamic_first.dir/flags.make')
        assert f and f == flags(work / '测试代码/build/CMakeFiles/test_spmm.dir/flags.make')
        flag_vectors.append(f)
    assert flag_vectors[0] == flag_vectors[1]
    tasks = []
    for round_id in range(1, 7):
        for side in (sides if round_id % 2 else sides[::-1]):
            tasks.append(dict(id=f'r{round_id:02d}-{side}', round=round_id, version=side,
                              command=[str(ROOT / 'versions' / side / 'first_dynamic-build/probe_dynamic_first')],
                              cwd=str(ROOT)))
    plan = dict(protocol=protocol, original_final_plan_sha256=sha(ROOT / 'final-paired/qualified-coop6/plan.json'),
                created_utc=datetime.now(timezone.utc).isoformat(), snapshots=snapshots,
                flags=flag_vectors[0], tasks=tasks)
    save(out / 'plan.json', plan)
    (out / 'plan.sha256').write_text(sha(out / 'plan.json') + '\n')
    env = os.environ.copy()
    env['LC_ALL'] = 'C'
    for task in tasks:
        for name, expected in snapshots.items():
            assert sha(ROOT / name) == expected, name
        print('START_FIRST_DYNAMIC', task['id'], flush=True)
        meta = dict(task, started_utc=datetime.now(timezone.utc).isoformat())
        with (out / (task['id'] + '.log')).open('xb') as f:
            process = subprocess.run(task['command'], cwd=task['cwd'], env=env, stdout=f, stderr=subprocess.STDOUT)
        (out / (task['id'] + '.exit')).write_text(str(process.returncode) + '\n')
        meta.update(exit_code=process.returncode, finished_utc=datetime.now(timezone.utc).isoformat(),
                    log_sha256=sha(out / (task['id'] + '.log')))
        save(out / (task['id'] + '.command.json'), meta)
        print('END_FIRST_DYNAMIC', task['id'], process.returncode, flush=True)
        assert process.returncode == 0
    for name, expected in snapshots.items():
        assert sha(ROOT / name) == expected, name
    save(out / 'completed.json', dict(completed_utc=datetime.now(timezone.utc).isoformat(),
                                    processes=12, source_and_flags_unchanged=True,
                                    all_exit_zero=True, expected_values=9600))


if __name__ == '__main__':
    main()
