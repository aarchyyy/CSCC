#!/usr/bin/env python3
"""Frozen stdlib xorshift64* CSR helper, copied from prior generator.

Only helper semantics are reused; every deep-round seed/spec is new.
"""
from array import array
import statistics
import sys

MASK = (1 << 64) - 1


class StableRNG:
    """Fully specified integer RNG and unbiased bounded integer selection."""

    def __init__(self, seed):
        self.state = seed & MASK
        if self.state == 0:
            raise ValueError("zero xorshift state")

    def u64(self):
        x = self.state
        x ^= x >> 12
        x ^= (x << 25) & MASK
        x ^= x >> 27
        self.state = x & MASK
        return (self.state * 2685821657736338717) & MASK

    def bounded(self, n):
        limit = (1 << 64) - ((1 << 64) % n)
        while True:
            value = self.u64()
            if value < limit:
                return value % n

    def signed_value(self):
        # Random nontrivial fp32 data. Computation in double, serialization to
        # IEEE fp32; no exact-arithmetic assumption is used by the validator.
        value = ((self.u64() >> 11) / float(1 << 53)) - 0.5
        if abs(value) < 0.002:
            value = 0.002 if value >= 0 else -0.002
        return value

    def sample(self, population, count):
        # Partial Fisher-Yates with sparse remapping, explicitly defined here
        # rather than relying on CPython random.sample implementation details.
        remap = {}
        output = []
        for i in range(count):
            j = i + self.bounded(population - i)
            output.append(remap.get(j, j))
            remap[j] = remap.get(i, i)
        return output

    def shuffle(self, values):
        for i in range(len(values) - 1, 0, -1):
            j = self.bounded(i + 1)
            values[i], values[j] = values[j], values[i]


def case(name, panel, M, K, N, pattern, seed, **parameters):
    return dict(id=name, panel=panel, M=M, K=K, N=N, pattern=pattern,
                seed=seed, parameters=parameters, file=f"{panel}/{name}.bin")


def build_rows(spec, rng):
    M, K = spec["M"], spec["K"]
    parameters, pattern = spec["parameters"], spec["pattern"]
    pattern_details = {}
    if pattern == "uniform":
        degrees = [parameters["degree"]] * M
    elif pattern == "multitier":
        # Heavy rows scatter across physical row groups, not just a prefix.
        tier_counts = [round(M * 0.70), round(M * 0.20), round(M * 0.08)]
        tier_counts.append(M - sum(tier_counts))
        tier_degrees = [4, 64, 256, 2049]
        degrees = [d for d, count in zip(tier_degrees, tier_counts) for _ in range(count)]
        rng.shuffle(degrees)
        pattern_details = dict(tier_degrees=tier_degrees, tier_counts=tier_counts,
                               heavy_rows=[i for i, d in enumerate(degrees) if d >= 256])
    elif pattern == "isolated":
        degrees = [parameters["short_degree"]] * M
        long_row = rng.bounded(M)
        degrees[long_row] = parameters["long_degree"]
        pattern_details = dict(isolated_long_row=long_row)
    elif pattern == "block":
        block, keep = parameters["block"], parameters["kept_blocks"]
        k_blocks = (K + block - 1) // block
        row_columns = []
        for group_start in range(0, M, block):
            selected = rng.sample(k_blocks, keep)
            columns = [c for column_block in selected
                       for c in range(column_block * block, min((column_block + 1) * block, K))]
            for _ in range(min(block, M - group_start)):
                row_columns.append(columns)
        degrees = [len(columns) for columns in row_columns]
        pattern_details = dict(row_block_count=(M + block - 1) // block,
                               column_block_count=k_blocks,
                               incomplete_M_block=bool(M % block),
                               incomplete_K_block=bool(K % block))
    else:
        raise ValueError(pattern)

    rp = array("i", [0])
    ci, values = array("i"), array("f")
    duplicate_rows, unsorted_rows = 0, 0
    for i, degree in enumerate(degrees):
        if pattern == "block":
            columns = row_columns[i]
        elif degree <= K:
            columns = rng.sample(K, degree)
        else:
            columns = [rng.bounded(K) for _ in range(degree)]
        ci.extend(columns)
        values.extend(rng.signed_value() for _ in columns)
        rp.append(len(ci))
        duplicate_rows += len(set(columns)) != len(columns)
        unsorted_rows += any(a > b for a, b in zip(columns, columns[1:]))
    pattern_details.update(duplicate_column_rows=duplicate_rows,
                           unsorted_column_rows=unsorted_rows)
    return rp, ci, values, degrees, pattern_details


def little_endian_bytes(values):
    if values.itemsize != 4:
        raise RuntimeError("int and float arrays must use 4-byte items")
    if sys.byteorder != "little":
        values.byteswap()
    return values.tobytes()


def percentile(ordered, fraction):
    return ordered[round((len(ordered) - 1) * fraction)]


