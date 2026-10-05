#!/usr/bin/env python3
"""CPU-only source/geometry model and host syntax checks, never HIP execution."""
import argparse
import collections
import hashlib
import json
import math
from pathlib import Path
import re
import shutil
import struct
import subprocess
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
CANDIDATE = ROOT / 'candidates/wavepair_exact_min64.hip'
CONTROL = ROOT / 'candidates/current_control.hip'


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def write_json(path, obj):
    with path.open('x') as stream:
        json.dump(obj, stream, ensure_ascii=False, indent=2)
        stream.write('\n')


def pair_match(rows, pair, width=64, fault=None):
    if width != 64 or pair + 1 >= len(rows):
        return False, []
    first, second = rows[pair], rows[pair + 1]
    length = len(first)
    if length < 64 or len(second) != length:
        return False, []
    trace = [64]  # All 64 lanes execute the prefix shuffle and vote.
    if first[:4] != second[:4]:
        return False, trace
    if fault == 'prefix4':
        return True, trace
    if fault == 'prefix128':
        return first[:128] == second[:128], trace
    equal = [True] * 64
    offset = 4
    checked = list(range(4))
    while offset < length:
        count = min(length - offset, 32)
        current = [(first if lane < 32 else second)[offset + lane % 32]
                   if lane % 32 < count else 0 for lane in range(64)]
        shuffled = [current[lane % 32] for lane in range(64)]
        for lane in range(32, 64):
            if lane % 32 < count and current[lane] != shuffled[lane]:
                equal[lane] = False
        checked.extend(range(offset, offset + count))
        trace.append(64)  # Even unused chunk-tail lanes execute the shuffle.
        offset += count
    assert checked == list(range(length))
    assert all(x == 64 for x in trace)
    return all(equal), trace


def f32(value):
    try:
        return struct.unpack('<f', struct.pack('<f', value))[0]
    except OverflowError:
        return math.copysign(math.inf, value)


def cpu_separate_add(weights, dense):
    # This intentionally models separately rounded float product/add, not DTK
    # contraction. Both semantic paths use identical bits and p order here.
    out = 0.0
    for w, d in zip(weights, dense):
        out = f32(out + f32(w * d))
    return out


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--name', required=True)
    args = parser.parse_args()
    if not re.fullmatch(r'[A-Za-z0-9_-]+', args.name):
        raise SystemExit('invalid new output name')
    output = HERE / args.name
    output.mkdir(exist_ok=False)
    inputs = [Path(__file__).resolve(), CANDIDATE, CONTROL]
    before = {str(p.relative_to(ROOT)): sha(p) for p in inputs}
    source, base = CANDIDATE.read_text(), CONTROL.read_text()
    added_start = source.index('// Exact old vector4 body used by uniform wave/pair fallback.')
    added_end = source.index('// Host dispatch guarantees aligned B/C and an N stride divisible by four.', added_start)
    removed = source[:added_start] + source[added_end:]
    dispatch_start = removed.index('    if (N >= 128 && N <= 256 && N % (Group * 4) == 0 && aligned) {')
    dispatch_end = removed.index('    if (N <= 256 && N % 4 == 0 && aligned) {', dispatch_start)
    removed = removed[:dispatch_start] + removed[dispatch_end:]
    assert removed == base, 'non-wavepair code changed'
    orig_start = base.index('__global__ void csr_vector4_tile(')
    orig_end = base.index('// Host dispatch guarantees aligned B/C and an N stride divisible by four.', orig_start)
    old = base[orig_start:orig_end].rstrip()
    fallback = old.replace('__global__ void csr_vector4_tile(', '__device__ __forceinline__ void wavepair_vector4_fallback(', 1)
    assert source.count(fallback) == 1, 'fallback is not exact original body'
    addition = source[added_start:added_end]
    assert '__shared__' not in addition and '__syncthreads' not in addition
    assert addition.index('if (warpSize != 64)') < addition.index('const int prefix_ci')
    model_count = active_pairs = unmatched_tail_pairs = 0
    for N in (128, 256):
        for M in (1, 2, 3, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17):
            for degree in (0, 1, 63, 64, 65, 127, 128, 129):
                rows = [[(p * 7 + 3) % 23 for p in range(degree)] for _ in range(M)]
                for block in range((M + 7) // 8):
                    for tile in range(N // 128):
                        for wave in range(4):
                            even_y = wave * 2
                            pair = block * 8 + even_y
                            matched, trace = pair_match(rows, pair)
                            expected = pair + 1 < M and degree >= 64
                            assert matched == expected
                            assert not pair_match(rows, pair, width=32)[0]
                            active_pairs += matched
                            unmatched_tail_pairs += pair < M and pair + 1 >= M
                            for physical_lane in range(64):
                                y = even_y + physical_lane // 32
                                x = physical_lane % 32
                                assert x + 32 * y == wave * 64 + physical_lane
                                source_lane = (x & 63) + (physical_lane & ~63)
                                assert source_lane == x < 32
                                source_row = block * 8 + even_y
                                row = block * 8 + y
                                j = tile * 128 + x * 4
                                assert 0 <= j and j + 3 < N and j * 4 % 16 == 0
                                if matched:
                                    assert source_row < M and row < M
                            model_count += 1
    negative_checks = []
    for degree in (64, 65, 127, 128, 129, 16384):
        original = [(p * 7 + 3) % 23 for p in range(degree)]
        for changed in sorted({0, 3, 4, degree - 1}):
            rows = [original[:], original[:], original[:], original[:]]
            rows[1][changed] = (rows[1][changed] + 1) % 23
            assert not pair_match(rows, 0)[0]
            assert pair_match(rows, 2)[0], 'one mismatch affected a different physical wave'
            negative_checks.append(dict(degree=degree, offset=changed, kind='single_CI_mismatch'))
        swapped = original[:]
        swapped[-1], swapped[-2] = swapped[-2], swapped[-1]
        assert collections.Counter(swapped) == collections.Counter(original)
        assert not pair_match([original, swapped], 0)[0]
        assert not pair_match([original, original[:-1]], 0)[0]
        assert not pair_match([[], original], 0)[0]
    late = [[(p * 7 + 3) % 23 for p in range(129)] for _ in range(2)]
    late[1][4] = (late[1][4] + 1) % 23
    assert pair_match(late, 0, fault='prefix4')[0] and not pair_match(late, 0)[0]
    late[1] = late[0][:]
    late[1][128] = (late[1][128] + 1) % 23
    assert pair_match(late, 0, fault='prefix128')[0] and not pair_match(late, 0)[0]
    # Same row-list objects, fresh checks. Restore after late mismatches, values/B
    # refresh does not alter CI equality, and row-length refresh changes the guard.
    identity = tuple(map(id, late))
    decisions = []
    late[1][:] = late[0]
    decisions.append(pair_match(late, 0)[0])
    late[1][4] = (late[1][4] + 1) % 23
    decisions.append(pair_match(late, 0)[0])
    late[1][:] = late[0]
    late[1][128] = (late[1][128] + 1) % 23
    decisions.append(pair_match(late, 0)[0])
    late[1][:] = late[0]
    decisions.append(pair_match(late, 0)[0])
    late[1].pop()
    decisions.append(pair_match(late, 0)[0])
    late[1][:] = late[0]
    decisions.append(pair_match(late, 0)[0])
    late[1][-1], late[1][-2] = late[1][-2], late[1][-1]
    decisions.append(pair_match(late, 0)[0])
    late[1][:] = late[0]
    decisions.append(pair_match(late, 0)[0])
    assert tuple(map(id, late)) == identity
    assert decisions == [True, False, False, True, False, True, False, True]
    p_order_cases = 0
    for degree in (64, 65, 127, 128, 129, 4099, 16384):
        sequence = []
        p = 0
        while degree - p >= 4:
            sequence.extend((p, p + 1, p + 2, p + 3))
            p += 4
        sequence.extend(range(p, degree))
        assert sequence == list(range(degree))
        for row in range(10):
            vals = [f32(((p % 13) - 6) * 0.017 + row * 0.003) for p in range(degree)]
            dense = [f32((((p * 7 + 3) % 23) - 11) * 0.11) for p in range(degree)]
            # Own-row weights, copied raw B bits, and identical p are sufficient.
            shared = [struct.unpack('<f', struct.pack('<f', dense[p]))[0] for p in sequence]
            assert struct.pack('<f', cpu_separate_add(vals, dense)) == struct.pack('<f', cpu_separate_add(vals, shared))
            p_order_cases += 1
    for row in range(10):
        loss = [0.0] * 16384
        loss[4095:4098] = [33554432.0, -33554432.0, float(row + 1)]
        assert cpu_separate_add(loss, [1.0] * 16384) == row + 1
        a = f32(1.8e38 - row * 1e36)
        overflow = [0.0] * 16384
        overflow[4095:4099] = [-a, a, a, -a]
        assert cpu_separate_add(overflow, [1.0] * 16384) == 0.0
    # Source syntax only. These scalar stubs DO NOT implement wave operations,
    # dispatch, device addressing, HIP parsing, ISA or candidate execution.
    stub = output / 'syntax_stub/hip'
    stub.mkdir(parents=True)
    (stub / 'hip_runtime.h').write_text('''#pragma once
#include <cstddef>
#define __global__
#define __device__
#define __forceinline__ inline
struct dim3 { unsigned int x,y,z; dim3(unsigned int a=1,unsigned int b=1,unsigned int c=1):x(a),y(b),z(c){} };
inline dim3 threadIdx,blockIdx;
struct alignas(16) float4 { float x,y,z,w; };
using hipStream_t=void*;
constexpr int warpSize=MODEL_WAVE;
inline int __all(int p){return p;}
template<class T> T __shfl(T v,int,int){return v;}
#define hipLaunchKernelGGL(...) ((void)0)
''')
    interface = output / 'syntax_stub/ns_spmm.h'
    interface.write_bytes((HERE / 'host_stub/ns_spmm.h').read_bytes())
    compiler = shutil.which('clang++')
    assert compiler
    tasks = []
    for width in (32, 64):
        command = [compiler, '-std=c++17', '-fsyntax-only', '-x', 'c++',
                   '-DMODEL_WAVE=' + str(width), '-I' + str(stub.parent), str(CANDIDATE)]
        result = subprocess.run(command, cwd=ROOT, capture_output=True, text=True, check=False)
        label = 'host-syntax-wave' + str(width)
        stdout, stderr = output / (label + '.stdout.log'), output / (label + '.stderr.log')
        stdout.write_text(result.stdout)
        stderr.write_text(result.stderr)
        (output / (label + '.exit')).write_text(str(result.returncode) + '\n')
        task = dict(command=command, cwd=str(ROOT), exit_code=result.returncode,
                    stdout_sha256=sha(stdout), stderr_sha256=sha(stderr))
        write_json(output / (label + '.command.json'), task)
        tasks.append(task)
        assert result.returncode == 0, result.stderr
    assert before == {str(p.relative_to(ROOT)): sha(p) for p in inputs}
    evidence = dict(outcome='WAVEPAIR_CPU_MODEL_PASS', GPU_executed=False, remote_called=False,
                    candidate_HIP_compiled=False, source_sha256=before,
                    source_rest_exact_control=True, fallback_exact_old_vector4=True,
                    source_LDS_or_CTA_barrier=False, geometry_models=model_count,
                    matched_models=active_pairs, incomplete_valid_row_pair_models=unmatched_tail_pairs,
                    negative_CI_checks=negative_checks, independent_wave_decisions=True,
                    late_prefix_faults_detected=2, same_objects_dynamic_decisions=decisions,
                    p_order_and_own_val_models=p_order_cases, ordered_numeric_models=20,
                    syntax_tasks=tasks, command=[sys.executable, str(Path(__file__).resolve()), '--name', args.name],
                    limitations=['Pure Python semantic/geometry model; actual candidate GPU source never executed.',
                                 'Host syntax uses scalar HIP stubs; proves neither DTK compilation nor physical wave participation.',
                                 'Float model uses separately rounded product/add, not actual compiler FMA contraction or performance.'])
    write_json(output / 'evidence.json', evidence)
    print('WAVEPAIR_CPU_MODEL_PASS', output, 'geometry_models=' + str(model_count), 'GPU_executed=False')


if __name__ == '__main__':
    main()
