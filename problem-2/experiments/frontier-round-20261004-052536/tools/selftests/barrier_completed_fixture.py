#!/usr/bin/env python3
"""CPU-only completed-barrier adapter proof; no executable or remote call.

Uses only the synthetic proof06 core and already exposed barrier inputs. The
production tools and original fixtures are never rewritten or executed as
commands. A legacy absolute core path is deliberately left in the frozen aux
plan; the copied local core directory must suffice for portable verification.
"""
import argparse
import copy
from datetime import datetime, timedelta, timezone
import importlib.util
import json
from pathlib import Path
import re
import shutil
import struct
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
FIXTURE_WINNER = 'CPU_fixture_trial'


def module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    loaded = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(loaded)
    return loaded


def save(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--name', required=True)
    args = parser.parse_args()
    if re.fullmatch(r'[A-Za-z0-9_-]+', args.name) is None:
        raise SystemExit('invalid new proof name')
    adapter_path = ROOT / 'tools/audit_barrier_completed.py'
    if not adapter_path.is_file():
        raise SystemExit('completed-barrier adapter must be in place before running')
    sys.path.insert(0, str(ROOT / 'tools'))
    audit = module('barrier_fixture_core_audit', ROOT / 'tools/audit_final_independent.py')
    paired = module('barrier_fixture_pairs', ROOT / 'tools/paired_barrier_diagnostics.py')
    adapter = module('barrier_fixture_completed', adapter_path)
    # Only in-memory module constants change. Production file bytes stay fixed.
    paired.EXPECTED_WINNER = FIXTURE_WINNER
    adapter.EXPECTED_WINNER = FIXTURE_WINNER
    original_source = HERE / 'audit-final-cpu-proof-20261005-06'
    source_files = [ROOT / 'tools/audit_final_independent.py',
                    ROOT / 'tools/paired_barrier_diagnostics.py', adapter_path,
                    HERE / 'audit_final_fixture.py', HERE / 'final_aux_fixture.py',
                    Path(__file__).resolve()]
    original_hashes = {str(p.relative_to(ROOT)): audit.sha(p) for p in source_files}
    proof06_hashes = {str(p.relative_to(original_source)): audit.sha(p)
                      for p in original_source.rglob('*') if p.is_file()}
    source_evidence = audit.load(original_source / 'evidence.json')
    assert source_evidence['outcome'] == 'INDEPENDENT_FINAL_CPU_FIXTURE_PASS'
    assert source_evidence['auditor_sha256'] == audit.sha(ROOT / 'tools/audit_final_independent.py')
    out = HERE / args.name
    out.mkdir(exist_ok=False)
    mirror, old_core, core = out / 'mirror', out / 'legacy-core', out / 'core'
    shutil.copytree(original_source / 'mirror', mirror)
    shutil.copytree(original_source / 'final', old_core)
    shutil.copytree(ROOT / 'barrier-diagnostics', mirror / 'barrier-diagnostics')
    (mirror / 'scripts/generate_barrier_diagnostics.py').write_bytes(
        (ROOT / 'scripts/generate_barrier_diagnostics.py').read_bytes())
    (mirror / 'tools').mkdir(exist_ok=True)
    for path in source_files[:3]:
        (mirror / 'tools' / path.name).write_bytes(path.read_bytes())
    output = paired.freeze(old_core, 'CPU_completed_fixture', base=mirror,
                           artifact_roots=[mirror])
    frozen_plan_bytes = (output / 'plan.json').read_bytes()
    frozen_plan_sha_bytes = (output / 'plan.sha256').read_bytes()
    plan = audit.load(output / 'plan.json')
    assert Path(plan['core_plan_file']) == old_core / 'plan.json'
    shutil.move(str(old_core), str(core))
    assert not Path(plan['core_plan_file']).exists()
    assert audit.sha(core / 'plan.json') == plan['core_plan_sha256']
    assert len(plan['tasks']) == 14
    core_triplet_ids = {p.name.removesuffix('.log') for p in core.glob('r*.log')}
    assert len(core_triplet_ids) == 173

    when = max(datetime.fromisoformat(plan['created_utc']),
               max(datetime.fromisoformat(audit.load(p)['finished_utc'])
                   for p in core.glob('r*.command.json'))) + timedelta(seconds=1)
    for task in plan['tasks']:
        body = ''
        for path in task['files']:
            name = Path(path).name
            if task['kind'] == 'gate':
                with (mirror / 'barrier-diagnostics' / name).open('rb') as stream:
                    M, K, N, nnz = struct.unpack('<iiqqqq', stream.read(40))[2:]
                body += (f'PASS case={name} M={M} K={K} N={N} nnz={nnz} '
                         'max_error=0 tolerance=0.001\n')
            else:
                ratio = .9 if name == 'bd_mixed_n513.bin' else 2
                us = 100 if task['version'] == plan['control'] else 100 / ratio
                body += 'PRECISION ' + json.dumps(dict(file=path, iters=200,
                    candidate_ms=us / 1000, baseline_ms=1, speedup=1000 / us,
                    gflops=0)) + '\n'
        if task['kind'] == 'gate':
            body += 'VALIDATION_PASS static_cases=4 dynamic_frames=0 default_suite=0\n'
        # Model the real Python-buffered header bug: precisely one at log end.
        header = (f"VERSION {task['version']} PANEL {task['panel']} "
                  f"LABEL final-r{task['round']} ITERS 200\n")
        log = output / (task['id'] + '.log')
        log.write_text(body + header)
        (output / (task['id'] + '.exit')).write_text('0\n')
        begin, end = when, when + timedelta(seconds=1)
        when = end + timedelta(seconds=1)
        binary = str(Path(task['command'][0]).relative_to(Path(plan['execution_root'])))
        save(output / (task['id'] + '.command.json'), dict(task,
            exit_code=0, log_sha256=audit.sha(log), started_utc=begin.isoformat(),
            finished_utc=end.isoformat(), source_sha256=plan['source_sha256'][task['version']],
            binary_sha256=plan['snapshots'][binary],
            environment_overrides={'LC_ALL': 'C', 'BENCH_ITERS': '200'}))

    rejected = []

    def recalculate():
        return adapter.recalculate(output, core, artifact_roots=[mirror])

    def fail(label, action):
        try:
            action()
        except (ValueError, OSError, KeyError, TypeError) as exc:
            rejected.append(dict(label=label, reason=str(exc)))
        else:
            raise AssertionError('malformed evidence accepted: ' + label)

    def byte_fault(label, path, replacement=None, remove=False):
        original = path.read_bytes()
        try:
            if remove:
                path.unlink()
            else:
                path.write_bytes(replacement if replacement is not None else original + b'tamper\n')
            fail(label, recalculate)
        finally:
            path.write_bytes(original)

    def meta_fault(label, task, edit):
        path = output / (task['id'] + '.command.json')
        original = path.read_bytes()
        changed = audit.load(path)
        edit(changed)
        try:
            save(path, changed)
            fail(label, recalculate)
        finally:
            path.write_bytes(original)

    def log_fault(label, task, transform):
        log = output / (task['id'] + '.log')
        meta = output / (task['id'] + '.command.json')
        original_log, original_meta = log.read_bytes(), meta.read_bytes()
        changed = transform(log.read_text())
        assert changed != log.read_text(), label + ': mutation had no effect'
        try:
            log.write_text(changed)
            record = audit.load(meta)
            record['log_sha256'] = audit.sha(log)
            save(meta, record)
            fail(label, recalculate)
        finally:
            log.write_bytes(original_log)
            meta.write_bytes(original_meta)

    def plan_fault(label, edit):
        changed = copy.deepcopy(plan)
        edit(changed)
        try:
            save(output / 'plan.json', changed)
            (output / 'plan.sha256').write_text(audit.sha(output / 'plan.json') + '\n')
            fail(label, recalculate)
        finally:
            (output / 'plan.json').write_bytes(frozen_plan_bytes)
            (output / 'plan.sha256').write_bytes(frozen_plan_sha_bytes)

    result = recalculate()
    assert len(result['raw']) == 48 and len(result['cases']) == 4
    assert result['core_verified']['processes'] == 173
    assert result['core_verified']['raw_values'] == 13176
    assert result['core_verified']['frozen_artifacts']['verified'] is True
    assert len(result['task_evidence']) == 14
    assert all(row['raw_header_line'] == (6 if task['kind'] == 'gate' else 5)
               for row, task in zip(result['task_evidence'], plan['tasks']))
    expected_gm = (2 * 2 * 2 * .9) ** .25
    assert abs(result['geomean_case_median_paired_ratio'] - expected_gm) < 1e-12
    slow = next(c for c in result['cases'] if c['case'] == 'bd_mixed_n513.bin')
    assert slow['persistent_regression'] is True and slow['pairs_over5pct'] == 6
    assert abs(slow['median_paired_ratio'] - .9) < 1e-12
    assert all(c['persistent_regression'] is False for c in result['cases'] if c != slow)
    save(out / 'synthetic-completed-result.json', result)

    timing = next(t for t in plan['tasks'] if t['kind'] == 'precision')
    gate = next(t for t in plan['tasks'] if t['kind'] == 'gate')
    header = (f"VERSION {timing['version']} PANEL {timing['panel']} "
              f"LABEL final-r{timing['round']} ITERS 200\n")
    log_fault('header-duplicate-head-tail', timing, lambda text: header + text)
    log_fault('header-duplicate-tail-tail', timing, lambda text: text + header)
    log_fault('header-missing', timing, lambda text: text.replace(header, ''))
    log_fault('header-at-head', timing, lambda text: header + text.replace(header, ''))
    log_fault('header-wrong-version', timing,
              lambda text: text.replace(header, header.replace(timing['version'], 'wrong_version')))
    log_fault('header-iters50', timing, lambda text: text.replace('ITERS 200', 'ITERS 50'))
    log_fault('precision-iters50', timing, lambda text: text.replace('"iters": 200', '"iters": 50', 1))
    first = next(line for line in (output / (timing['id'] + '.log')).read_text().splitlines()
                 if line.startswith('PRECISION '))
    log_fault('precision-missing-case', timing, lambda text: text.replace(first + '\n', '', 1))
    log_fault('precision-duplicate-case', timing, lambda text: first + '\n' + text)
    log_fault('precision-negative-time', timing,
              lambda text: text.replace('"candidate_ms": 0.1', '"candidate_ms": -0.1', 1))
    gate_first = next(line for line in (output / (gate['id'] + '.log')).read_text().splitlines()
                      if line.startswith('PASS case='))
    log_fault('gate-missing-case', gate, lambda text: text.replace(gate_first + '\n', '', 1))
    log_fault('gate-duplicate-case', gate, lambda text: gate_first + '\n' + text)
    log_fault('gate-wrong-summary', gate,
              lambda text: text.replace('static_cases=4', 'static_cases=3', 1))
    log_fault('gate-wrong-dimensions', gate,
              lambda text: text.replace(' M=145 ', ' M=146 ', 1))
    for key, value in [('id', 'wrong_task'), ('version', 'wrong_version'),
                       ('panel', 'wrong_panel'), ('kind', 'gate'), ('round', 99),
                       ('cwd', '/WRONG'), ('files', []), ('expected_cases', 3),
                       ('source_sha256', '0' * 64), ('binary_sha256', '0' * 64),
                       ('exit_code', 1), ('log_sha256', '0' * 64),
                       ('environment_overrides', {'LC_ALL': 'C', 'BENCH_ITERS': '50'})]:
        meta_fault('metadata-' + key, timing, lambda meta, k=key, v=value: meta.__setitem__(k, v))
    meta_fault('metadata-argv', timing,
               lambda meta: meta['command'].__setitem__(1, '50'))
    meta_fault('metadata-reversed-time', timing,
               lambda meta: meta.__setitem__('finished_utc', '2026-10-04T00:00:00+00:00'))
    byte_fault('aux-exit-nonzero', output / (timing['id'] + '.exit'), b'1\n')
    byte_fault('aux-log-SHA', output / (timing['id'] + '.log'))
    for suffix in ('.log', '.exit', '.command.json'):
        byte_fault('aux-missing-triplet-' + suffix, output / (timing['id'] + suffix), remove=True)
        extra = output / ('r99-unknown' + suffix)
        try:
            extra.write_text('CPU ONLY extra artifact\n')
            fail('aux-extra-triplet-' + suffix, recalculate)
        finally:
            extra.unlink()
    plan_fault('aux-core-plan-SHA', lambda p: p.__setitem__('core_plan_sha256', '0' * 64))
    plan_fault('aux-iters50', lambda p: p.__setitem__('iters', 50))
    plan_fault('aux-source-binding', lambda p: p['source_sha256'].__setitem__(p['control'], '0' * 64))
    binary_name = str(Path(timing['command'][0]).relative_to(Path(plan['execution_root'])))
    plan_fault('aux-binary-binding', lambda p: p['snapshots'].__setitem__(binary_name, '0' * 64))
    plan_fault('aux-argv', lambda p: p['tasks'][2]['command'].__setitem__(1, '50'))
    plan_fault('aux-ABBA-order', lambda p: p['tasks'].__setitem__(slice(2, 4), p['tasks'][2:4][::-1]))
    byte_fault('core-plan-byte-SHA', core / 'plan.json')
    for suffix in ('.log', '.exit', '.command.json'):
        byte_fault('core-missing-triplet-' + suffix,
                   core / ('r01-public-fixed-current_control' + suffix), remove=True)
    byte_fault('core-missing-state', core / 'r00-state-before.exit', remove=True)
    byte_fault('core-binary-byte-SHA', mirror / binary_name)
    core_plan = audit.load(core / 'plan.json')
    core_data = next(name for name in core_plan['data_sha256'] if name.endswith('.bin') and name.startswith('data/holdout/'))
    byte_fault('core-data-byte-SHA', mirror / core_data)
    # A correct ROOT fallback may satisfy the original exposed input SHA even
    # if its mirror copy is damaged. Bind the damaged mirror bytes in a rehashed
    # aux plan, leaving the original SHA manifest unchanged: semantic binding
    # must fail, without tampering with any real original diagnostic file.
    diagnostic = mirror / 'barrier-diagnostics/bd_empty_n259.bin'
    original_diagnostic = diagnostic.read_bytes()
    try:
        diagnostic.write_bytes(original_diagnostic + b'tamper\n')
        plan_fault('aux-damaged-data-manifest-binding', lambda p: p['data_sha256'].__setitem__(
            'barrier-diagnostics/bd_empty_n259.bin', audit.sha(diagnostic)))
    finally:
        diagnostic.write_bytes(original_diagnostic)
    core_task = next(t for t in core_plan['tasks']
                     if t['panel'] == 'public-fixed' and t['round'] == 1)
    core_log = core / (core_task['id'] + '.log')
    core_meta = core / (core_task['id'] + '.command.json')
    original_log, original_meta = core_log.read_bytes(), core_meta.read_bytes()
    try:
        core_log.write_text(core_log.read_text().replace('"iters": 200', '"iters": 50', 1))
        changed = audit.load(core_meta)
        changed['log_sha256'] = audit.sha(core_log)
        save(core_meta, changed)
        fail('core-semantic-iters50-refreshed-SHA', recalculate)
    finally:
        core_log.write_bytes(original_log)
        core_meta.write_bytes(original_meta)

    restored_result = recalculate()
    assert restored_result == result
    assert (output / 'plan.json').read_bytes() == frozen_plan_bytes
    assert (output / 'plan.sha256').read_bytes() == frozen_plan_sha_bytes
    assert not Path(plan['core_plan_file']).exists()
    assert {str(p.relative_to(ROOT)): audit.sha(p) for p in source_files} == original_hashes
    assert {str(p.relative_to(original_source)): audit.sha(p)
            for p in original_source.rglob('*') if p.is_file()} == proof06_hashes
    result_path = out / 'synthetic-completed-result.json'
    save(out / 'evidence.json', dict(
        outcome='BARRIER_COMPLETED_CPU_FIXTURE_PASS', exit_code=0,
        command=[sys.executable, str(Path(__file__).resolve()), '--name', args.name],
        GPU_executed=False, remote_called=False, new_holdout_performance_read=False,
        actual_final_or_diagnostic_GPU_run=False, production_or_original_fixture_modified=False,
        source_sha256=original_hashes, copied_source='audit-final-cpu-proof-20261005-06',
        copied_source_evidence_sha256=audit.sha(original_source / 'evidence.json'),
        core_process_triplets=173, auxiliary_process_triplets=14,
        auxiliary_values=48, auxiliary_cases=4, synthetic_geomean=expected_gm,
        synthetic_persistent_regression='bd_mixed_n513.bin',
        portable_core=dict(frozen_original_core_plan_file=plan['core_plan_file'],
                           original_path_absent=True, provided_core_directory=str(core),
                           original_aux_plan_bytes_preserved=True),
        result_sha256=audit.sha(result_path), rejected=rejected,
        limitations=['Synthetic timing and nonexecuted fake core binaries prove CPU validation only.',
                     'Already exposed barrier input bytes are copied; no sealed GPU performance is read.']))
    print('BARRIER_COMPLETED_CPU_FIXTURE_PASS', out, 'core173 + aux14/48values/4cases',
          'rejects=' + str(len(rejected)), 'resultSHA=' + audit.sha(result_path), 'NO_GPU')


if __name__ == '__main__':
    main()
