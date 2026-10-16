#!/usr/bin/env python3
"""Pure-memory protocol fixtures; no holdout generation, runner, compiler or GPU.

Fake ELF receipts, timing observations and a fake context exercise parser grammar.
They deliberately do not claim to qualify missing real freeze/holdout artifacts.
No fixture files are written. The real local preflight must still reject when its
acceptance freeze is missing.
"""
import copy
import importlib.util
import json
from pathlib import Path
import shlex
import sys
import base64
import struct
import zlib

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location('qualification_review', HERE / 'analyze_qualification.py')
A = importlib.util.module_from_spec(spec)
spec.loader.exec_module(A)


def jline(tag, value):
    return tag + ' ' + json.dumps(value, ensure_ascii=False)


def context_and_receipts():
    root = A.ROUND
    remote, remote_root, scripts = A.trusted_environment()
    specifications = json.loads((root / 'data/design-specifications.json').read_text())
    reference = json.loads((root / 'reference-manifest.json').read_text())
    versions = ['current_control', next(p.stem for p in sorted((root / 'candidates').glob('*.hip')))]
    sources = {v: A.sha((root / ('control/solution_template.hip' if v == 'current_control'
                                else 'candidates/' + v + '.hip')).read_bytes()) for v in versions}
    validator_raw = (root / 'validation/matched_bench.hip').read_bytes()
    validator = dict(name='matched_bench.hip', sha256=A.sha(validator_raw), content=base64.b64encode(validator_raw).decode())
    cases = []
    metadata = {}
    for entry in reference['manifest']['files']:
        if entry['path'].startswith('reference/数据集/') and '/dynamic/' not in entry['path'] and entry['path'].endswith('.bin'):
            name = Path(entry['path']).name
            raw = (A.P2 / '第二题/数据集' / name).read_bytes()
            M, K, N, nnz = struct.unpack_from('<qqqq', raw, 8)
            cases.append(dict(panel='public', file=name, sha256=entry['sha256'], relative=entry['path']))
            metadata[entry['path']] = dict(M=M, K=K, N=N, nnz=nnz)
    # Shape metadata only. No new dataset bytes are generated or materialized.
    for entry in specifications['cases']:
        if entry['panel'] == 'holdout':
            relative = 'experiments/' + root.name + '/data/holdout/' + entry['file']
            cases.append(dict(panel='holdout', file=entry['file'], relative=relative,
                              sha256=A.sha(('SYNTHETIC_NO_GPU_NOT_INPUT_BYTES ' + entry['file']).encode())))
            metadata[relative] = {key: entry[key] for key in ('M', 'K', 'N')}
            metadata[relative]['nnz'] = 0 if entry['pattern'] == 'empty' else 1
    receipts = {}
    for version in versions:
        wrapper = remote + '/versions/' + version + '/matched_bench-src'
        flags = '# CPU fixture compiler flags\nHIP_INCLUDES = -I' + wrapper + '\nHIP_FLAGS = -O3 --offload-arch=gfx906\n'
        receipts[version] = dict(version=version, source_sha256=sources[version],
            official_sha256=A.sha(('SYNTHETIC_NO_GPU_OFFICIAL ' + version).encode()),
            validator_sha256=validator['sha256'], binary_sha256=A.sha(('SYNTHETIC_NO_GPU_ELF ' + version).encode()),
            flags=flags, flags_sha256=A.sha(flags.encode()),
            compile_flags_sha256=A.sha(flags.replace(wrapper, '<MATCHED_SOURCE_DIR>').encode()),
            cmake_sha256=A.sha((A.P2 / '第二题/测试代码/CMakeLists.txt').read_text().replace('test_spmm', 'matched_bench').encode()))
    frozen = dict(frozen=True, candidates=sources, binaries={v: receipts[v]['binary_sha256'] for v in versions},
                  flags_sha256={v: receipts[v]['flags_sha256'] for v in versions},
                  validator_sha256=validator['sha256'], compile_flags_sha256=receipts[versions[0]]['compile_flags_sha256'],
                  matched_cmake_sha256=receipts[versions[0]]['cmake_sha256'],
                  protocol=dict(pairs=6, iters=200, panels=['public', 'holdout'], mode=A.MODE['mode'], warmups=5, output_offset_bytes=16),
                  fixture_spec_sha256=A.sha((root / 'data/design-specifications.json').read_bytes()),
                  protected_reference_sha256=reference['manifest_sha256'],
                  acceptance=dict(public_gm_min=1.05, public_gm_without_unchanged_N40_min=1.05, fresh_holdout_gm_min=1.05))
    raw = (json.dumps(frozen, indent=2) + '\n').encode()
    context = dict(scope='final_acceptance', rounds=6, iters=200, panels=['public', 'holdout'],
                   frozen=frozen, freeze_raw=raw, freeze_sha256=A.sha(raw), versions=versions, sources=sources,
                   remote=remote, remote_root=remote_root, scripts=scripts, cases=cases, metadata=metadata,
                   manifest_sha256=reference['manifest_sha256'], manifest_hashes={}, validator=validator,
                   freshness=dict(synthetic_context_only=True, actual_holdout_bytes_reviewed=False))
    return context, receipts


def lines(context, receipts, mode):
    result = [A.SYNTHETIC]
    if mode == 'build':
        for version in context['versions']:
            root = context['remote'] + '/versions/' + version
            result.extend([jline('COMMAND', ['cmake', '-S', root + '/matched_bench-src', '-B', root + '/matched_bench-build']),
                           jline('COMMAND', ['cmake', '--build', root + '/matched_bench-build', '-j2']),
                           '[100%] Built target matched_bench', jline('MATCHED_BUILD_RECEIPT', receipts[version])])
        result.append('MATCHED_BUILD_PASS')
        return result
    payload = A.expected_payload(context, mode)
    result.append(jline('QUALIFICATION_PLAN', {key: payload[key] for key in
                  ('versions', 'sources', 'rounds', 'iters', 'panels', 'cases', 'scope')}))
    for pair in range(6):
        order = context['versions'] if pair % 2 == 0 else list(reversed(context['versions']))
        for position, version in enumerate(order):
            result.append(jline('QUALIFY_PROCESS_BEGIN', dict(pair=pair, version=version, order=position, receipt=receipts[version])))
            command = ['timeout', '1800', context['remote'] + '/versions/' + version + '/matched_bench-build/matched_bench', '200']
            command += [context['remote_root'] + '/' + c['relative'] for c in context['cases']]
            result.extend([jline('COMMAND', command), jline('MATCHED_MODE', A.MODE)])
            for case in context['cases']:
                shape = context['metadata'][case['relative']]
                duration = 10 if version == 'current_control' else 8
                norm = 0 if shape['nnz'] == 0 else .5
                path = context['remote_root'] + '/' + case['relative']
                result.extend([jline('MATCHED_POSTCHECK', dict(file=path, finite=True, guards=True, max_error=0,
                                   reference_norm=norm, tolerance=.001 + .0001 * norm, **{'pass': True})),
                               jline('PRECISION', dict(file=path, iters=200, candidate_ms=duration, baseline_ms=None,
                                   speedup=None, gflops=2 * shape['nnz'] * shape['N'] / (duration * 1e6), mode=A.MODE['mode']))])
            result.extend(['MATCHED_ALL_DATASETS_PASSED', jline('QUALIFY_PROCESS_END', dict(pair=pair, version=version, exit_code=0))])
    result.append('QUALIFICATION_PASS')
    return result


def memory_bundle(context, mode, records):
    folder = Path('/synthetic-no-gpu-' + mode)
    code = 'payload = ' + repr(A.expected_payload(context, mode)) + '\n' + context['scripts'][mode]
    command = 'python3 -c ' + shlex.quote(code)
    invocation = command
    if len(command) > 40000:
        packed = base64.b64encode(zlib.compress(code.encode(), 9)).decode()
        loader = 'import base64,zlib; exec(zlib.decompress(base64.b64decode(' + repr(packed) + ')).decode())'
        invocation = 'python3 -c ' + shlex.quote(loader)
    return {folder / 'run.log': ('\n'.join(records) + '\n').encode(), folder / 'command.sh': (command + '\n').encode(),
            folder / 'command.json': (json.dumps(dict(runner=str(A.P2 / 'tools/new-account/dcu-run-new'), command=invocation)) + '\n').encode(),
            folder / 'exit-code.txt': b'0\n'}


def mutate_json(records, tag, mutate, occurrence=0):
    indices = [i for i, line in enumerate(records) if line.startswith(tag + ' ')]
    i = indices[occurrence]
    value = json.loads(records[i][len(tag) + 1:])
    mutate(value)
    records[i] = jline(tag, value)


def drop(records, tag):
    i = next(i for i, line in enumerate(records) if line == tag or line.startswith(tag + ' '))
    del records[i]


def duplicate(records, tag):
    i = next(i for i, line in enumerate(records) if line == tag or line.startswith(tag + ' '))
    records.insert(i + 1, records[i])


def main():
    context, receipts = context_and_receipts()
    build_lines, measure_lines = lines(context, receipts, 'build'), lines(context, receipts, 'measure')
    original_read, original_context = A.regular_bytes, A.load_context
    def run(m, b, special=None):
        files = {**memory_bundle(context, 'build', b), **memory_bundle(context, 'measure', m)}
        measure = Path('/synthetic-no-gpu-measure/run.log')
        build = Path('/synthetic-no-gpu-build/run.log')
        if special == 'outer_exit': files[measure.parent / 'exit-code.txt'] = b'139\n'
        if special == 'build_exit': files[build.parent / 'exit-code.txt'] = b'1\n'
        if special == 'missing_exit': del files[measure.parent / 'exit-code.txt']
        if special == 'wrong_command_json': files[measure.parent / 'command.json'] = b'{"runner":"old-account","command":"wrong"}'
        if special == 'wrong_script': files[measure.parent / 'command.sh'] = files[measure.parent / 'command.sh'].replace(b'payload =', b'payloadX =', 1)
        if special == 'payload_iters':
            original = shlex.split(files[measure.parent / 'command.sh'].decode())[2]
            changed = original.replace("'iters': 200", "'iters': 201", 1)
            assert changed != original
            files[measure.parent / 'command.sh'] = ('python3 -c ' + shlex.quote(changed) + '\n').encode()
        if special == 'missing_command': del files[measure.parent / 'command.sh']
        def read(path, label):
            path = Path(path).absolute()
            if str(path).startswith('/synthetic-no-gpu-'):
                if path not in files: raise A.Rejected('missing synthetic fixture ' + str(path))
                return files[path]
            return original_read(path, label)
        A.regular_bytes, A.load_context = read, lambda: context
        try:
            return A.analyze(measure, build, special != 'without_synthetic_optin')
        finally:
            A.regular_bytes, A.load_context = original_read, original_context
    positive = run(measure_lines, build_lines)
    assert positive['parser_pass'] and positive['row_count'] == positive['postcheck_count'] == 312
    assert positive['evidence_kind'] == 'synthetic_no_GPU' and positive['actual_GPU_validation_claim'] is False
    assert all(abs(p['equal_case_geometric_mean'] - 1.25) < 1e-12 for p in positive['panels'].values())
    faults = []
    def exercise(name, measure=None, build=None, special=None):
        m, b = list(measure_lines), list(build_lines)
        if measure: measure(m)
        if build: build(b)
        try:
            run(m, b, special)
        except (A.Rejected, OSError, ValueError, KeyError, TypeError, IndexError, SyntaxError, OverflowError, ZeroDivisionError) as error:
            faults.append(dict(name=name, rejected=True, error=str(error)))
        else:
            faults.append(dict(name=name, rejected=False))
    for tag in ('QUALIFICATION_PLAN', 'QUALIFY_PROCESS_BEGIN', 'MATCHED_MODE', 'MATCHED_POSTCHECK', 'PRECISION',
                'MATCHED_ALL_DATASETS_PASSED', 'QUALIFY_PROCESS_END', 'QUALIFICATION_PASS'):
        exercise('missing_' + tag, measure=lambda records, tag=tag: drop(records, tag))
        exercise('duplicate_' + tag, measure=lambda records, tag=tag: duplicate(records, tag))
    tests = [
        ('wrong_pair', 'QUALIFY_PROCESS_BEGIN', 'pair', 5),
        ('wrong_order', 'QUALIFY_PROCESS_BEGIN', 'order', 1),
        ('wrong_stream', 'MATCHED_MODE', 'caller_stream', 1),
        ('nonzero_process_exit', 'QUALIFY_PROCESS_END', 'exit_code', 139),
        ('bool_process_exit', 'QUALIFY_PROCESS_END', 'exit_code', False),
        ('failed_guard', 'MATCHED_POSTCHECK', 'guards', False),
        ('nonfinite_error', 'MATCHED_POSTCHECK', 'max_error', float('nan')),
        ('error_too_large', 'MATCHED_POSTCHECK', 'max_error', 1),
        ('wrong_tolerance', 'MATCHED_POSTCHECK', 'tolerance', 1),
        ('wrong_case', 'PRECISION', 'file', '/wrong.bin'),
        ('wrong_iters', 'PRECISION', 'iters', 199),
        ('bool_iters', 'PRECISION', 'iters', True),
        ('zero_timing', 'PRECISION', 'candidate_ms', 0),
        ('negative_timing', 'PRECISION', 'candidate_ms', -1),
        ('nonfinite_timing', 'PRECISION', 'candidate_ms', float('inf')),
        ('wrong_gflops', 'PRECISION', 'gflops', 12345),
        ('mixed_baseline_scope', 'PRECISION', 'baseline_ms', 1),
    ]
    for name, tag, field, value in tests:
        exercise(name, measure=lambda records, t=tag, f=field, v=value: mutate_json(records, t, lambda d: d.__setitem__(f, v)))
    exercise('cross_version_inflated_reference', measure=lambda records: mutate_json(records, 'MATCHED_POSTCHECK',
             lambda d: d.update(reference_norm=1000, tolerance=.101)))
    exercise('build_source_mismatch', build=lambda records: mutate_json(records, 'MATCHED_BUILD_RECEIPT',
             lambda d: d.__setitem__('source_sha256', '0' * 64)))
    exercise('build_ELF_mismatch', build=lambda records: mutate_json(records, 'MATCHED_BUILD_RECEIPT',
             lambda d: d.__setitem__('binary_sha256', '0' * 64)))
    exercise('missing_build_receipt', build=lambda records: drop(records, 'MATCHED_BUILD_RECEIPT'))
    exercise('missing_build_pass', build=lambda records: drop(records, 'MATCHED_BUILD_PASS'))
    exercise('trailing_record', measure=lambda records: records.append('PRECISION {}'))
    exercise('missing_synthetic_marker', measure=lambda records: records.remove(A.SYNTHETIC))
    for special in ('outer_exit', 'build_exit', 'missing_exit', 'wrong_command_json', 'wrong_script', 'payload_iters',
                    'missing_command', 'without_synthetic_optin'):
        exercise(special, special=special)
    # Finite original times must not produce an accepted nonfinite derived metric.
    for name, base, candidate in [('ratio_overflow', 1e308, .1), ('median_overflow', 1e307, .1),
                                   ('delay_overflow', .1, 1e308), ('ratio_underflow', 5e-324, 1e308)]:
        fake_rows = {(p, v, c['file']): dict(candidate_ms=base if v == 'current_control' else candidate)
                     for p in range(6) for v in context['versions'] for c in context['cases']}
        try:
            A.paired_reports(fake_rows, context)
        except (A.Rejected, OverflowError, ZeroDivisionError) as error:
            faults.append(dict(name=name, rejected=True, error=str(error)))
        else:
            faults.append(dict(name=name, rejected=False))
    summary = dict(evidence_kind='synthetic_no_GPU', actual_GPU_validation_claim=False,
                   synthetic_positive_pass=True, rows=positive['row_count'], negative_controls=len(faults),
                   negative_controls_rejected=sum(f['rejected'] for f in faults), all_expected=all(f['rejected'] for f in faults),
                   missing_real_freeze=not (A.ROUND / 'acceptance-freeze.json').exists(),
                   meaning='Pure-memory command/protocol grammar only; no real freeze, holdout bytes or GPU qualification proved.')
    print(json.dumps(summary, indent=2, ensure_ascii=False))
    for fault in faults:
        if not fault['rejected']: print('INCORRECT_ACCEPT', fault['name'])
    return 0 if summary['all_expected'] else 1


if __name__ == '__main__':
    sys.exit(main())
