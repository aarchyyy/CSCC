#!/usr/bin/env python3
"""CPU-only harness, fault-injection and final-adapter evidence. Never HIP/GPU."""
import argparse
import collections
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def write_new(path, value):
    with path.open('x') as stream:
        json.dump(value, stream, ensure_ascii=False, indent=2)
        stream.write('\n')


def producer_geometry():
    models = invalid_models = 0
    for chunk, half in ((16, True), (8, False)):
        for N in (128, 256):
            for tile in range(N // 128):
                for participating in range(2, 9):
                    for count in range(1, chunk + 1):
                        dense, rows = collections.Counter(), collections.Counter()
                        invalid = False
                        for y in range(8):
                            for lane in range(32):
                                for index in range(y * 32 + lane, chunk * 32, 256):
                                    q, col = divmod(index, 32)
                                    j = tile * 128 + col * 4
                                    if q < count and j < N:
                                        dense[q, col] += 1
                                        if half and col == 0:
                                            rows[q] += 1
                                        invalid |= y >= participating
                        assert set(dense) == {(q, col) for q in range(count) for col in range(32)}
                        assert set(dense.values()) == {1}
                        if half:
                            assert rows == collections.Counter({q: 1 for q in range(count)})
                        for lane in range(32):
                            j = tile * 128 + lane * 4
                            assert j + 3 < N and j * 4 % 16 == 0 and (j + 2) * 4 % 8 == 0
                        models += 1
                        invalid_models += invalid
        for degree in (64, 65, 127, 128, 129, 4099, 16384):
            sequence, offset = [], 0
            while offset < degree:
                count = min(degree - offset, chunk)
                sequence.extend(range(offset, offset + count))
                offset += count
            assert sequence == list(range(degree))
    return dict(models=models, models_with_invalid_M_producer=invalid_models,
                unique_dense_writers=True, unique_half_row_id_writer=True,
                float2_alignment_and_complete_vectors=True, original_p_order=True,
                limitation='Source geometry model only; no compiled candidate/barrier execution.')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--name', help='new evidence directory name; refuses existing output')
    args = parser.parse_args()
    name = args.name or ('cpu-' + datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ') + '-' + str(os.getpid()))
    if not re.fullmatch(r'[A-Za-z0-9_-]+', name):
        raise SystemExit('invalid evidence name')
    output = HERE / name
    output.mkdir(exist_ok=False)
    compiler = shutil.which('clang++')
    if compiler is None:
        raise SystemExit('clang++ is required for host C++ only; no HIP compiler is used')
    inputs = sorted(p for p in HERE.rglob('*') if p.is_file() and output not in p.parents and not any(part.startswith('cpu-') for part in p.relative_to(HERE).parts) and '__pycache__' not in p.parts)
    inputs += [ROOT / 'validation' / n for n in ('stage3_validate.hip', 'frontier_validate.hip', 'frontier_deep_validate.hip', 'frontier_partial_validate.hip')]
    inputs += [ROOT / 'tools' / n for n in ('final_paired.py', 'build_final_targets.py', 'frontier_screen.py')]
    before = {str(p.relative_to(ROOT)): sha(p) for p in inputs}
    tasks = []

    def task(label, command, expected=0, contains=()):
        command = [str(x) for x in command]
        result = subprocess.run(command, cwd=ROOT, capture_output=True, text=True,
                                env=dict(os.environ, LC_ALL='C'), check=False)
        stdout, stderr = output / (label + '.stdout.log'), output / (label + '.stderr.log')
        stdout.write_text(result.stdout); stderr.write_text(result.stderr)
        (output / (label + '.exit')).write_text(str(result.returncode) + '\n')
        entry = dict(label=label, command=command, cwd=str(ROOT), exit_code=result.returncode,
                     expected_exit=expected, stdout_sha256=sha(stdout), stderr_sha256=sha(stderr))
        write_new(output / (label + '.command.json'), entry)
        tasks.append(entry)
        assert result.returncode == expected, (label, result.returncode, result.stderr)
        for token in contains:
            assert token in result.stdout + result.stderr, (label, token)
        print('CPU_CHECK_PASS', label, 'exit', result.returncode, flush=True)
        return result.stdout

    task('compiler-version', [compiler, '--version'])
    flags = ['-std=c++17', '-O2', '-x', 'c++', '-I' + str(HERE / 'host_stub')]
    programs = (
        ('deep', 'frontier_deep_validate.hip', 'ns_stub.cpp', []),
        ('partial', 'frontier_partial_validate.hip', 'ns_stub.cpp', []),
        ('prefix4-bad', 'frontier_deep_validate.hip', 'prefix4_bug.cpp', []),
        ('prefix128-bad', 'frontier_deep_validate.hip', 'prefix128_bug.cpp', []),
        ('loss-bad', 'frontier_partial_validate.hip', 'partial_order_fault.cpp', []),
        ('overflow-bad', 'frontier_partial_validate.hip', 'partial_order_fault.cpp', ['-DONLY_OVERFLOW']),
    )
    for name, validator, adapter, definitions in programs:
        binary = output / name
        task(name + '-compile', [compiler, *flags, *definitions, ROOT / 'validation' / validator,
                                HERE / 'host_stub' / adapter, '-o', binary])
    task('deep-spec', [output / 'deep', '--host-spec-only'], contains=('FRONTIER_DEEP_SPEC_PASS',))
    deep = task('deep-default', [output / 'deep'], contains=('DEVICE name=HOST STUB', 'FRONTIER_DEEP_VALIDATION_PASS'))
    task('partial-spec', [output / 'partial', '--host-spec-only'], contains=('FRONTIER_PARTIAL_SPEC_PASS',))
    partial = task('partial-default', [output / 'partial'], contains=('DEVICE name=HOST STUB', 'FRONTIER_PARTIAL_VALIDATION_PASS'))
    for text, count in ((deep, 72), (partial, 40)):
        assert len(re.findall(r'^PASS case=', text, re.MULTILINE)) == count
        assert len(re.findall(r'^PASS frontier_dynamic_frame=', text, re.MULTILINE)) == 96
        assert len(re.findall(r'^PASS frontier_same_address_dynamic ', text, re.MULTILINE)) == 12
    task('prefix4-fault', [output / 'prefix4-bad'], expected=1,
         contains=('FAIL case=frontier_deep_dynamic_fifth_mismatch_M9_N128', 'whole-matrix error exceeds tolerance'))
    task('prefix128-fault', [output / 'prefix128-bad'], expected=1,
         contains=('FAIL case=frontier_deep_dynamic_last_mismatch_M9_N128', 'whole-matrix error exceeds tolerance'))
    task('loss-fault', [output / 'loss-bad'], expected=1,
         contains=('FAIL case=frontier_partial_order_loss16384_M10_N128', 'max_error=1 tolerance=0.002'))
    task('overflow-fault', [output / 'overflow-bad'], expected=1,
         contains=('FAIL case=frontier_partial_order_overflow16384_M10_N128', 'NaN/Inf output or reference'))
    task('parser-adapter', [sys.executable, HERE / 'parser_adapter_fixture.py', '--evidence', output],
         contains=('ADAPTER_FIXTURE_PASS', '22 gates+144 timing tasks'))
    task('snapshot-adapter', [sys.executable, HERE / 'snapshot_adapter_fixture.py'], contains=('SNAPSHOT_FIXTURE_PASS',))
    task('build-adapter', [sys.executable, ROOT / 'tools/build_final_targets.py', '--selftest'], contains=('SELFTEST_PASS eight targets',))
    assert before == {str(p.relative_to(ROOT)): sha(p) for p in inputs}, 'source changed during CPU checks'
    geometry = producer_geometry()
    write_new(output / 'producer-geometry.json', geometry)
    evidence = dict(schema_version=1, created_utc=datetime.now(timezone.utc).isoformat(),
                    outcome='CPU_SELFTEST_PASS', GPU_executed=False, remote_called=False,
                    actual_final_selection_or_run=False, holdout_performance_accessed=False,
                    test_scope='Host C++ with local HIP API stub and CPU ns_spmm; candidate GPU source is not compiled or run.',
                    limitations=['Cannot establish real HIP stream semantics, GPU barrier behavior, candidate correctness, numerical equivalence of DTK compilation, or performance.',
                                 'Parser freeze/snapshot fixtures use synthetic temporary roots, fake executable bytes and synthetic metrics; no actual freeze or acceptance result.'],
                    source_sha256=before, host_compile_flags=flags, tasks=tasks,
                    host_binaries_sha256={name: sha(output / name) for name, _, _, _ in programs}, geometry=geometry)
    write_new(output / 'evidence.json', evidence)
    print('CPU_SELFTEST_PASS', output, 'tasks=' + str(len(tasks)), 'GPU_executed=False', flush=True)


if __name__ == '__main__':
    main()
