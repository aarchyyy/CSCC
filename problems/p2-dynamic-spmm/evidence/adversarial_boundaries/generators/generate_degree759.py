#!/usr/bin/env python3
"""Generate a bounded FP32 cancellation fixture for the NS-SpMM test driver."""

import argparse
from array import array
import hashlib
import math
from pathlib import Path
import struct
import sys


def f32(value):
    return struct.unpack("<f", struct.pack("<f", value))[0]


def next_f32(value, steps):
    bits = struct.unpack("<I", struct.pack("<f", value))[0]
    bits += steps if value >= 0.0 else -steps
    return struct.unpack("<f", struct.pack("<I", bits & 0xFFFFFFFF))[0]


def bounded_terms():
    """Preserve rounding residue as the accumulator rises and falls."""
    weight = next_f32(0.5, -1)
    running = 0.0
    dense_values = []

    def add(value):
        nonlocal running
        dense_values.append(value)
        running = f32(running + weight * value)

    def step_towards(target, fallback):
        # Among nearby bounded float32 inputs that round to target, select
        # the input that contributes the most upward rounding error.
        nearest = f32((target - running) / weight)
        best_error = -math.inf
        best = fallback
        for offset in range(-14, 15):
            value = next_f32(nearest, offset)
            if not math.isfinite(value) or abs(value) >= 0.5:
                continue
            exact = running + weight * value
            if f32(exact) == target and target - exact > best_error:
                best = value
                best_error = target - exact
        add(best)

    for _ in range(257):
        step_towards(f32(running + 0.24999), weight)
    for _ in range(244):
        distance_to_previous = running - next_f32(running, -1)
        add(f32(-0.499 * distance_to_previous / weight))
    for _ in range(257):
        step_towards(f32(running - 0.24999), -weight)
    add(f32(-running / weight))

    assert len(dense_values) == 759
    assert 0.0 < weight < 0.5
    assert all(abs(value) < 0.5 for value in dense_values)
    return weight, dense_values


def write_array(file, typecode, values):
    data = array(typecode, values)
    assert data.itemsize == 4
    if sys.byteorder != "little":
        data.byteswap()
    data.tofile(file)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", nargs="?", type=Path,
                        default=Path(__file__).with_name("fp32_bounded_degree759.bin"))
    args = parser.parse_args()

    weight, dense_values = bounded_terms()
    rows, inner, columns = 8, len(dense_values), 128
    nonzeros = rows * inner
    double_ref = 0.0
    fused = 0.0
    unfused = 0.0
    for value in dense_values:
        product = weight * value
        double_ref += product
        fused = f32(fused + product)
        unfused = f32(unfused + f32(product))
    ref = f32(double_ref)
    tolerance = 1e-3 + 1e-4 * abs(ref)
    fused_error = abs(fused - ref)
    unfused_error = abs(unfused - ref)
    assert fused_error > tolerance and unfused_error > tolerance

    with args.output.open("wb") as handle:
        handle.write(struct.pack("<IIqqqq", 0x5053534E, 1, rows, inner,
                                 columns, nonzeros))
        write_array(handle, "i", (row * inner for row in range(rows + 1)))
        write_array(handle, "i", (col for _ in range(rows) for col in range(inner)))
        write_array(handle, "f", (weight for _ in range(nonzeros)))
        # Every row and both simulated accumulation modes differ on the
        # first output column. All remaining output columns are exactly zero.
        dense = (value if j == 0 else 0.0
                 for value in dense_values for j in range(columns))
        write_array(handle, "f", dense)

    print(f"M={rows} K={inner} N={columns} nnz={nonzeros}")
    print(f"double_ref_as_float32={ref:.17g} tolerance={tolerance:.17g}")
    print(f"fused={fused:.17g} error={fused_error:.17g}")
    print(f"unfused={unfused:.17g} error={unfused_error:.17g}")
    print(f"{hashlib.sha256(args.output.read_bytes()).hexdigest()}  {args.output}")


if __name__ == "__main__":
    main()
