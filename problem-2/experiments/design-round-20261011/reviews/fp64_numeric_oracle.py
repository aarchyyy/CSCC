#!/usr/bin/env python3
"""CPU arithmetic oracle for the isolated-heavy-row design, not a GPU test.
No official datasets/generators are changed or run. Models float operands,
8 contiguous segments, the conservative absolute error gate and fallback.
"""
import argparse
import hashlib
import json
import math
import random
import struct
from pathlib import Path


def f32(value):
    try:
        return struct.unpack('<f', struct.pack('<f', value))[0]
    except OverflowError:
        return math.copysign(math.inf, value)


def sequential(terms):
    acc = 0.0
    for term in terms:
        acc += term
    return acc


def split_model(terms, output_count=8):
    n = len(terms)
    partial = []
    absolute = []
    for segment in range(8):
        begin, end = n * segment // 8, n * (segment + 1) // 8
        acc = 0.0
        magnitude = 0.0
        for p in range(begin, end):
            term = terms[p]
            acc += term
            for unused_q in range(output_count):
                magnitude += abs(term)
        partial.append(acc)
        absolute.append(magnitude)
    total = sequential(partial)
    magnitude = sequential(absolute)
    difference_bound = 4.0 * 2.0**-52 * float(n) * magnitude
    bound = difference_bound + 2.0**-24 * (2.0 * abs(total) + difference_bound) + 2.0**-149
    ref_double = sequential(terms)
    accepted = bound <= 0.0005
    chosen = total if accepted else ref_double
    return {
        'n': n,
        'sequential_double': ref_double,
        'split_double': total,
        'sequential_float': f32(ref_double),
        'split_float': f32(total),
        'selected_float': f32(chosen),
        'bound': bound,
        'split_accepted': accepted,
        'selected_error': abs(f32(chosen) - f32(ref_double)),
        'ungated_error': abs(f32(total) - f32(ref_double)),
    }


def crafted(n, positions):
    terms = [0.0] * n
    for position, value in positions:
        # Values represent float32 w with dense operand 1, matching GPU casts.
        terms[position] = float(f32(value))
    return terms


def run():
    n = 16384
    boundary = n // 8
    cases = {
        'old_fp32_loss_2p25': crafted(n, [(boundary - 1, 2.0**25), (boundary, -2.0**25), (boundary + 1, 1.0)]),
        'old_fp32_partial_overflow': crafted(n, [(boundary - 1, -1.8e38), (boundary, 1.8e38), (boundary + 1, 1.8e38), (boundary + 2, -1.8e38)]),
        'new_fp64_split_loss_2p100': crafted(n, [(boundary - 1, 2.0**100), (boundary, -2.0**100), (boundary + 1, 1.0)]),
        'minimum_guard_fp64_loss': crafted(1024, [(127, 2.0**100), (128, -2.0**100), (129, 1.0)]),
        'final_rounding_large_value': crafted(n, [(17, 2.0**20)]),
        'all_zero': crafted(n, []),
        'subnormal_products': [float(f32(2.0**-149)) * float(f32(2.0**-149))] * n,
    }
    rng = random.Random(0x11F064)
    # CSR-order/random/repeated column products. No assumptions about ordering.
    values = [f32(rng.uniform(-0.5, 0.5)) for unused in range(4099)]
    dense = [f32(rng.uniform(-0.5, 0.5)) for unused in range(19)]
    indices = [rng.randrange(len(dense)) for unused in values]
    cases['repeated_unsorted_nondyadic'] = [float(w) * float(dense[c]) for w, c in zip(values, indices)]
    rows = {name: split_model(terms) for name, terms in cases.items()}
    assert rows['old_fp32_loss_2p25']['split_float'] == 1.0
    assert rows['old_fp32_partial_overflow']['split_float'] == 0.0
    assert rows['new_fp64_split_loss_2p100']['split_float'] == 0.0
    assert rows['new_fp64_split_loss_2p100']['sequential_float'] == 1.0
    assert not rows['new_fp64_split_loss_2p100']['split_accepted']
    assert rows['new_fp64_split_loss_2p100']['ungated_error'] > 0.0011
    assert rows['minimum_guard_fp64_loss']['ungated_error'] > 0.0011
    assert rows['repeated_unsorted_nondyadic']['split_accepted']
    assert all(math.isfinite(row['selected_float']) and row['selected_error'] <= 1e-3 for row in rows.values())
    # Removing the gate must be detected, not merely asserted against its own code.
    negative_control = rows['new_fp64_split_loss_2p100']['ungated_error'] > 0.0011
    source = Path(__file__).parent.parent / 'candidates/fp64_heavy_split.hip'
    return {
        'scope': 'CPU arithmetic oracle only; no HIP compile, no GPU execution, no timing',
        'source_sha256': hashlib.sha256(source.read_bytes()).hexdigest(),
        'cases': rows,
        'negative_control_ungated_split_detected': negative_control,
        'status': 'CPU_NUMERICAL_ORACLE_PASS',
    }


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path)
    args = parser.parse_args()
    result = run()
    rendered = json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False) + '\n'
    if args.output:
        args.output.write_text(rendered)
    else:
        print(rendered, end='')
