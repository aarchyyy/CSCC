#!/usr/bin/env python3
"""Independent deterministic design-round CSR data, never an official generator.

Freeze specifications first, generate tuning, and leave holdout unopened until
candidate sources, guards and timing protocol have been frozen independently.
All writes are exclusive and restricted to this round's data/ directory.
"""
import argparse
from array import array
import hashlib
import json
import math
from pathlib import Path
import statistics
import struct
import sys

ROUND = Path(__file__).resolve().parents[1]
DATA_ROOT = ROUND / "data"
SPEC_PATH = DATA_ROOT / "design-specifications.json"
MASK64 = (1 << 64) - 1
CONTROL_SHA = "55363c42e20443d10f9149dcfa4ae9ca79e28146dcd4e721db1bb4cfdd1b64a0"


class StableRNG:
    """The prior helper's specified xorshift64* semantics; no external imports."""
    def __init__(self, seed):
        self.state = seed & MASK64
        if not self.state:
            raise ValueError("Zero xorshift state")

    def u64(self):
        x = self.state
        x ^= x >> 12
        x ^= (x << 25) & MASK64
        x ^= x >> 27
        self.state = x & MASK64
        return (self.state * 2685821657736338717) & MASK64

    def bounded(self, n):
        if n <= 0:
            raise ValueError("Invalid bounded RNG population")
        limit = (1 << 64) - (1 << 64) % n
        while True:
            value = self.u64()
            if value < limit:
                return value % n

    def signed_value(self):
        value = (self.u64() >> 11) / float(1 << 53) - 0.5
        return (0.002 if value >= 0 else -0.002) if abs(value) < 0.002 else value

    def sample(self, population, count):
        if count < 0 or count > population:
            raise ValueError("Sample count outside population")
        remap, output = {}, []
        for i in range(count):
            j = i + self.bounded(population - i)
            output.append(remap.get(j, j))
            remap[j] = remap.get(i, i)
        return output


def sha(data):
    return hashlib.sha256(data).hexdigest()


def little_endian_bytes(values):
    if values.itemsize != 4:
        raise RuntimeError("Required 32-bit int/float arrays unavailable")
    if sys.byteorder != "little":
        values = array(values.typecode, values)
        values.byteswap()
    return values.tobytes()


def specifications():
    # Old exposed inputs are tuning only; holdout uses new frozen seeds and additional widths.
    return [{'K': 383, 'M': 137, 'N': 128, 'columns_seed': 21117611422, 'dense_seed': 20472558368, 'file': 'dt01_n128_dense_sorted.bin', 'id': 'dt01_n128_dense_sorted', 'panel': 'tuning', 'parameters': {'degree': 192, 'order': 'sorted'}, 'pattern': 'uniform', 'seed': 20261011001, 'values_seed': 19703678860}, {'K': 509, 'M': 145, 'N': 192, 'columns_seed': 21117611421, 'dense_seed': 20472558371, 'file': 'dt02_n192_dense_unsorted.bin', 'id': 'dt02_n192_dense_unsorted', 'panel': 'tuning', 'parameters': {'degree': 254, 'order': 'unsorted'}, 'pattern': 'uniform', 'seed': 20261011002, 'values_seed': 19703678863}, {'K': 641, 'M': 513, 'N': 256, 'columns_seed': 21117611420, 'dense_seed': 20472558370, 'file': 'dt03_n256_dense_sorted.bin', 'id': 'dt03_n256_dense_sorted', 'panel': 'tuning', 'parameters': {'degree': 384, 'order': 'sorted'}, 'pattern': 'uniform', 'seed': 20261011003, 'values_seed': 19703678862}, {'K': 769, 'M': 521, 'N': 256, 'columns_seed': 21117611419, 'dense_seed': 20472558373, 'file': 'dt04_n256_dense_unsorted.bin', 'id': 'dt04_n256_dense_unsorted', 'panel': 'tuning', 'parameters': {'degree': 346, 'order': 'unsorted'}, 'pattern': 'uniform', 'seed': 20261011004, 'values_seed': 19703678857}, {'K': 1027, 'M': 257, 'N': 256, 'columns_seed': 21117611418, 'dense_seed': 20472558372, 'file': 'dt05_n256_clustered617.bin', 'id': 'dt05_n256_clustered617', 'panel': 'tuning', 'parameters': {'heavy_rows': 13, 'long_degree': 617, 'order': 'unsorted', 'short_degree': 21}, 'pattern': 'clustered', 'seed': 20261011005, 'values_seed': 19703678856}, {'K': 281, 'M': 81, 'N': 257, 'columns_seed': 21117611417, 'dense_seed': 20472558375, 'file': 'dt06_n257_isolated4099.bin', 'id': 'dt06_n257_isolated4099', 'panel': 'tuning', 'parameters': {'heavy_row': 37, 'long_degree': 4099, 'order': 'unsorted', 'short_degree': 3}, 'pattern': 'isolated', 'seed': 20261011006, 'values_seed': 19703678859}, {'K': 353, 'M': 89, 'N': 777, 'columns_seed': 21117611416, 'dense_seed': 20472558374, 'file': 'dt07_n777_isolated16387.bin', 'id': 'dt07_n777_isolated16387', 'panel': 'tuning', 'parameters': {'heavy_row': 53, 'long_degree': 16387, 'order': 'unsorted', 'short_degree': 3}, 'pattern': 'isolated', 'seed': 20261011007, 'values_seed': 19703678858}, {'K': 83, 'M': 79, 'N': 511, 'columns_seed': 21117611495, 'dense_seed': 20472558425, 'file': 'dt08_n511_empty_short.bin', 'id': 'dt08_n511_empty_short', 'panel': 'tuning', 'parameters': {'degrees': [0, 1, 2, 3, 4, 7, 11], 'order': 'unsorted'}, 'pattern': 'mixed', 'seed': 20261011008, 'values_seed': 19703678965}, {'K': 71, 'M': 83, 'N': 259, 'columns_seed': 21117611494, 'dense_seed': 20472558424, 'file': 'dt09_n259_all_empty.bin', 'id': 'dt09_n259_all_empty', 'panel': 'tuning', 'parameters': {'order': 'sorted'}, 'pattern': 'empty', 'seed': 20261011009, 'values_seed': 19703678964}, {'K': 2303, 'M': 257, 'N': 512, 'columns_seed': 21117611493, 'dense_seed': 20472558427, 'file': 'dt10_n512_Bgt4MiB.bin', 'id': 'dt10_n512_Bgt4MiB', 'panel': 'tuning', 'parameters': {'degree': 115, 'order': 'unsorted'}, 'pattern': 'uniform', 'seed': 20261011010, 'values_seed': 19703678967}, {'K': 431, 'M': 101, 'N': 1027, 'columns_seed': 21117653530, 'dense_seed': 20472564900, 'file': 'dh01_n1027_isolated24773.bin', 'id': 'dh01_n1027_isolated24773', 'panel': 'tuning', 'parameters': {'heavy_row': 69, 'long_degree': 24773, 'order': 'unsorted', 'short_degree': 5}, 'pattern': 'isolated', 'seed': 20261011901, 'values_seed': 19703707656}, {'K': 199, 'M': 107, 'N': 259, 'columns_seed': 21117653529, 'dense_seed': 20472564903, 'file': 'dh02_n259_isolated8191.bin', 'id': 'dh02_n259_isolated8191', 'panel': 'tuning', 'parameters': {'heavy_row': 86, 'long_degree': 8191, 'order': 'unsorted', 'short_degree': 4}, 'pattern': 'isolated', 'seed': 20261011902, 'values_seed': 19703707659}, {'K': 1151, 'M': 129, 'N': 192, 'columns_seed': 21117653528, 'dense_seed': 20472564902, 'file': 'dh03_n192_dense_sorted.bin', 'id': 'dh03_n192_dense_sorted', 'panel': 'tuning', 'parameters': {'degree': 576, 'order': 'sorted'}, 'pattern': 'uniform', 'seed': 20261011903, 'values_seed': 19703707658}, {'K': 1409, 'M': 137, 'N': 256, 'columns_seed': 21117653607, 'dense_seed': 20472564953, 'file': 'dh04_n256_dense_unsorted.bin', 'id': 'dh04_n256_dense_unsorted', 'panel': 'tuning', 'parameters': {'degree': 634, 'order': 'unsorted'}, 'pattern': 'uniform', 'seed': 20261011904, 'values_seed': 19703707765}, {'K': 1409, 'M': 145, 'N': 192, 'columns_seed': 21117653606, 'dense_seed': 20472564952, 'file': 'dh05_n192_dense_unsorted.bin', 'id': 'dh05_n192_dense_unsorted', 'panel': 'tuning', 'parameters': {'degree': 634, 'order': 'unsorted'}, 'pattern': 'uniform', 'seed': 20261011905, 'values_seed': 19703707764}, {'K': 1151, 'M': 153, 'N': 256, 'columns_seed': 21117653605, 'dense_seed': 20472564955, 'file': 'dh06_n256_dense_sorted.bin', 'id': 'dh06_n256_dense_sorted', 'panel': 'tuning', 'parameters': {'degree': 576, 'order': 'sorted'}, 'pattern': 'uniform', 'seed': 20261011906, 'values_seed': 19703707767}, {'K': 1123, 'M': 281, 'N': 256, 'columns_seed': 21117653604, 'dense_seed': 20472564954, 'file': 'dh07_n256_clustered701.bin', 'id': 'dh07_n256_clustered701', 'panel': 'tuning', 'parameters': {'heavy_rows': 15, 'long_degree': 701, 'order': 'unsorted', 'short_degree': 17}, 'pattern': 'clustered', 'seed': 20261011907, 'values_seed': 19703707766}, {'K': 331, 'M': 173, 'N': 127, 'columns_seed': 21117653603, 'dense_seed': 20472564957, 'file': 'dh08_n127_small_scalar.bin', 'id': 'dh08_n127_small_scalar', 'panel': 'tuning', 'parameters': {'degree': 67, 'order': 'unsorted'}, 'pattern': 'uniform', 'seed': 20261011908, 'values_seed': 19703707761}, {'K': 587, 'M': 193, 'N': 320, 'columns_seed': 21117653602, 'dense_seed': 20472564956, 'file': 'dh09_n320_midwidth.bin', 'id': 'dh09_n320_midwidth', 'panel': 'tuning', 'parameters': {'degree': 103, 'order': 'sorted'}, 'pattern': 'uniform', 'seed': 20261011909, 'values_seed': 19703707760}, {'K': 269, 'M': 199, 'N': 768, 'columns_seed': 21117653601, 'dense_seed': 20472564959, 'file': 'dh10_n768_wide.bin', 'id': 'dh10_n768_wide', 'panel': 'tuning', 'parameters': {'degree': 43, 'order': 'unsorted'}, 'pattern': 'uniform', 'seed': 20261011910, 'values_seed': 19703707763}, {'K': 211, 'M': 109, 'N': 263, 'columns_seed': 21117653600, 'dense_seed': 20472564958, 'file': 'dh11_n263_isolated1023.bin', 'id': 'dh11_n263_isolated1023', 'panel': 'tuning', 'parameters': {'heavy_row': 62, 'long_degree': 1023, 'order': 'unsorted', 'short_degree': 3}, 'pattern': 'isolated', 'seed': 20261011911, 'values_seed': 19703707762}, {'K': 257, 'M': 117, 'N': 781, 'columns_seed': 21117653615, 'dense_seed': 20472564945, 'file': 'dh12_n781_isolated1024.bin', 'id': 'dh12_n781_isolated1024', 'panel': 'tuning', 'parameters': {'heavy_row': 77, 'long_degree': 1024, 'order': 'unsorted', 'short_degree': 3}, 'pattern': 'isolated', 'seed': 20261011912, 'values_seed': 19703707773}, {'K': 431, 'M': 101, 'N': 1027, 'columns_seed': 21117654530, 'dense_seed': 20472563900, 'file': 'dh01_n1027_isolated24773.bin', 'id': 'dh01_n1027_isolated24773', 'panel': 'holdout', 'parameters': {'heavy_row': 69, 'long_degree': 24773, 'order': 'unsorted', 'short_degree': 5}, 'pattern': 'isolated', 'seed': 20261012901, 'values_seed': 19703708688}, {'K': 199, 'M': 107, 'N': 259, 'columns_seed': 21117654529, 'dense_seed': 20472563903, 'file': 'dh02_n259_isolated8191.bin', 'id': 'dh02_n259_isolated8191', 'panel': 'holdout', 'parameters': {'heavy_row': 86, 'long_degree': 8191, 'order': 'unsorted', 'short_degree': 4}, 'pattern': 'isolated', 'seed': 20261012902, 'values_seed': 19703708691}, {'K': 1151, 'M': 129, 'N': 192, 'columns_seed': 21117654528, 'dense_seed': 20472563902, 'file': 'dh03_n192_dense_sorted.bin', 'id': 'dh03_n192_dense_sorted', 'panel': 'holdout', 'parameters': {'degree': 576, 'order': 'sorted'}, 'pattern': 'uniform', 'seed': 20261012903, 'values_seed': 19703708690}, {'K': 1409, 'M': 137, 'N': 256, 'columns_seed': 21117654543, 'dense_seed': 20472563889, 'file': 'dh04_n256_dense_unsorted.bin', 'id': 'dh04_n256_dense_unsorted', 'panel': 'holdout', 'parameters': {'degree': 634, 'order': 'unsorted'}, 'pattern': 'uniform', 'seed': 20261012904, 'values_seed': 19703708701}, {'K': 1409, 'M': 145, 'N': 192, 'columns_seed': 21117654542, 'dense_seed': 20472563888, 'file': 'dh05_n192_dense_unsorted.bin', 'id': 'dh05_n192_dense_unsorted', 'panel': 'holdout', 'parameters': {'degree': 634, 'order': 'unsorted'}, 'pattern': 'uniform', 'seed': 20261012905, 'values_seed': 19703708700}, {'K': 1151, 'M': 153, 'N': 256, 'columns_seed': 21117654541, 'dense_seed': 20472563891, 'file': 'dh06_n256_dense_sorted.bin', 'id': 'dh06_n256_dense_sorted', 'panel': 'holdout', 'parameters': {'degree': 576, 'order': 'sorted'}, 'pattern': 'uniform', 'seed': 20261012906, 'values_seed': 19703708703}, {'K': 1123, 'M': 281, 'N': 256, 'columns_seed': 21117654540, 'dense_seed': 20472563890, 'file': 'dh07_n256_clustered701.bin', 'id': 'dh07_n256_clustered701', 'panel': 'holdout', 'parameters': {'heavy_rows': 15, 'long_degree': 701, 'order': 'unsorted', 'short_degree': 17}, 'pattern': 'clustered', 'seed': 20261012907, 'values_seed': 19703708702}, {'K': 331, 'M': 173, 'N': 127, 'columns_seed': 21117654539, 'dense_seed': 20472563893, 'file': 'dh08_n127_small_scalar.bin', 'id': 'dh08_n127_small_scalar', 'panel': 'holdout', 'parameters': {'degree': 67, 'order': 'unsorted'}, 'pattern': 'uniform', 'seed': 20261012908, 'values_seed': 19703708697}, {'K': 587, 'M': 193, 'N': 320, 'columns_seed': 21117654538, 'dense_seed': 20472563892, 'file': 'dh09_n320_midwidth.bin', 'id': 'dh09_n320_midwidth', 'panel': 'holdout', 'parameters': {'degree': 103, 'order': 'sorted'}, 'pattern': 'uniform', 'seed': 20261012909, 'values_seed': 19703708696}, {'K': 269, 'M': 199, 'N': 768, 'columns_seed': 21117654537, 'dense_seed': 20472563895, 'file': 'dh10_n768_wide.bin', 'id': 'dh10_n768_wide', 'panel': 'holdout', 'parameters': {'degree': 43, 'order': 'unsorted'}, 'pattern': 'uniform', 'seed': 20261012910, 'values_seed': 19703708699}, {'K': 211, 'M': 109, 'N': 263, 'columns_seed': 21117654536, 'dense_seed': 20472563894, 'file': 'dh11_n263_isolated1023.bin', 'id': 'dh11_n263_isolated1023', 'panel': 'holdout', 'parameters': {'heavy_row': 62, 'long_degree': 1023, 'order': 'unsorted', 'short_degree': 3}, 'pattern': 'isolated', 'seed': 20261012911, 'values_seed': 19703708698}, {'K': 257, 'M': 117, 'N': 781, 'columns_seed': 21117654551, 'dense_seed': 20472563881, 'file': 'dh12_n781_isolated1024.bin', 'id': 'dh12_n781_isolated1024', 'panel': 'holdout', 'parameters': {'heavy_row': 77, 'long_degree': 1024, 'order': 'unsorted', 'short_degree': 3}, 'pattern': 'isolated', 'seed': 20261012912, 'values_seed': 19703708677}, {'id': 'dh13_n288_unsorted', 'panel': 'holdout', 'file': 'dh13_n288_unsorted.bin', 'M': 113, 'K': 431, 'N': 288, 'pattern': 'uniform', 'parameters': {'degree': 87, 'order': 'unsorted'}, 'seed': 20261012913, 'columns_seed': 21117654550, 'values_seed': 19703708676, 'dense_seed': 20472563880}, {'id': 'dh14_n352_sorted', 'panel': 'holdout', 'file': 'dh14_n352_sorted.bin', 'M': 211, 'K': 601, 'N': 352, 'pattern': 'uniform', 'parameters': {'degree': 127, 'order': 'sorted'}, 'seed': 20261012914, 'columns_seed': 21117654549, 'values_seed': 19703708679, 'dense_seed': 20472563883}, {'id': 'dh15_n384_unsorted', 'panel': 'holdout', 'file': 'dh15_n384_unsorted.bin', 'M': 281, 'K': 773, 'N': 384, 'pattern': 'uniform', 'parameters': {'degree': 231, 'order': 'unsorted'}, 'seed': 20261012915, 'columns_seed': 21117654548, 'values_seed': 19703708678, 'dense_seed': 20472563882}, {'id': 'dh16_n448_sorted', 'panel': 'holdout', 'file': 'dh16_n448_sorted.bin', 'M': 139, 'K': 587, 'N': 448, 'pattern': 'uniform', 'parameters': {'degree': 193, 'order': 'sorted'}, 'seed': 20261012916, 'columns_seed': 21117654547, 'values_seed': 19703708673, 'dense_seed': 20472563885}, {'id': 'dh17_n480_largeM', 'panel': 'holdout', 'file': 'dh17_n480_largeM.bin', 'M': 2049, 'K': 513, 'N': 480, 'pattern': 'uniform', 'parameters': {'degree': 51, 'order': 'unsorted'}, 'seed': 20261012917, 'columns_seed': 21117654546, 'values_seed': 19703708672, 'dense_seed': 20472563884}, {'id': 'dh18_n512_newwide', 'panel': 'holdout', 'file': 'dh18_n512_newwide.bin', 'M': 273, 'K': 1021, 'N': 512, 'pattern': 'uniform', 'parameters': {'degree': 203, 'order': 'unsorted'}, 'seed': 20261012918, 'columns_seed': 21117654545, 'values_seed': 19703708675, 'dense_seed': 20472563887}, {'id': 'dh19_n640_sorted', 'panel': 'holdout', 'file': 'dh19_n640_sorted.bin', 'M': 309, 'K': 701, 'N': 640, 'pattern': 'uniform', 'parameters': {'degree': 141, 'order': 'sorted'}, 'seed': 20261012919, 'columns_seed': 21117654544, 'values_seed': 19703708674, 'dense_seed': 20472563886}, {'id': 'dh20_n516_tail', 'panel': 'holdout', 'file': 'dh20_n516_tail.bin', 'M': 317, 'K': 683, 'N': 516, 'pattern': 'uniform', 'parameters': {'degree': 137, 'order': 'unsorted'}, 'seed': 20261012920, 'columns_seed': 21117654559, 'values_seed': 19703708685, 'dense_seed': 20472563873}]


def degrees_for(spec):
    M, pattern, parameters = spec["M"], spec["pattern"], spec["parameters"]
    if pattern == "uniform":
        return [parameters["degree"]] * M
    if pattern == "empty":
        return [0] * M
    if pattern == "mixed":
        allowed = parameters["degrees"]
        return [allowed[row % len(allowed)] for row in range(M)]
    degrees = [parameters["short_degree"]] * M
    if pattern == "clustered":
        count = parameters["heavy_rows"]
        if not 0 < count < M:
            raise ValueError("Invalid clustered count")
        degrees[:count] = [parameters["long_degree"]] * count
    elif pattern == "isolated":
        degrees[parameters["heavy_row"]] = parameters["long_degree"]
    else:
        raise ValueError("Unknown CSR pattern " + pattern)
    return degrees


def expected_size(spec):
    return 40 + 4 * (spec["M"] + 1) + 8 * sum(degrees_for(spec)) + 4 * spec["K"] * spec["N"]


def frozen_document():
    specs = specifications()
    return dict(schema=1, generator_sha256=sha(Path(__file__).read_bytes()),
                baseline_source_sha256=CONTROL_SHA,
                format="little-endian NSSP-v1: int32 magic/version; int64 M,K,N,nnz; int32 rp/ci; fp32 values/B",
                rng="xorshift64* shifts12,25,27 multiplier2685821657736338717; rejection bounded selection; sparse partial Fisher-Yates",
                prior_helpers="Only StableRNG integer semantics reused; no official or historical generator imported or called",
                freshness="New 20261011 seeds and changed dimensions/patterns; prior exposed sets are regression only",
                holdout_policy="No holdout data generation/GPU/latency until candidate sources, all guards and complete timing protocol freeze",
                scopes="Independent research data, not official or inferred hidden-test distribution; spot references are not numerical stress coverage",
                expected_panel_bytes={panel: sum(expected_size(spec) for spec in specs if spec["panel"] == panel)
                                      for panel in ("tuning", "holdout")},
                cases=specs)


def exclusive_json(path, value):
    with path.open("x", encoding="utf-8") as output:
        json.dump(value, output, indent=2, ensure_ascii=False, sort_keys=True)
        output.write("\n")


def generate_buffers(spec):
    columns_rng = StableRNG(spec["columns_seed"])
    values_rng = StableRNG(spec["values_seed"])
    dense_rng = StableRNG(spec["dense_seed"])
    rp, ci, values = array("i", [0]), array("i"), array("f")
    duplicate_rows, unsorted_rows = 0, 0
    order = spec["parameters"]["order"]
    degrees = degrees_for(spec)
    for degree in degrees:
        columns = (columns_rng.sample(spec["K"], degree) if degree <= spec["K"]
                   else [columns_rng.bounded(spec["K"]) for _ in range(degree)])
        if order == "sorted":
            columns.sort()
        elif order == "unsorted":
            # Guarantee an inversion for all rows with >=2 distinct columns.
            if len(columns) > 1 and not any(a > b for a, b in zip(columns, columns[1:])):
                columns.reverse()
        else:
            raise ValueError("Unknown column order")
        ci.extend(columns)
        values.extend(values_rng.signed_value() for _ in columns)
        rp.append(len(ci))
        duplicate_rows += len(set(columns)) != len(columns)
        unsorted_rows += any(a > b for a, b in zip(columns, columns[1:]))
    dense = array("f", (dense_rng.signed_value() for _ in range(spec["K"] * spec["N"])))
    details = dict(duplicate_rows=duplicate_rows, unsorted_rows=unsorted_rows,
                   column_order=order, heavy_rows=[row for row, degree in enumerate(degrees) if degree >= 512],
                   every_physical_partial_R8_group=bool(spec["M"] % 8),
                   repeated_columns_allowed=True, row_ptr_tail_equals_actual_nnz=True)
    return rp, ci, values, dense, details


def percentile(ordered, fraction):
    return ordered[int(math.ceil(fraction * len(ordered))) - 1]


def validate_and_encode(spec):
    rp, ci, values, dense, details = generate_buffers(spec)
    M, K, N = spec["M"], spec["K"], spec["N"]
    degrees = [end - begin for begin, end in zip(rp, rp[1:])]
    if len(rp) != M + 1 or rp[0] != 0 or rp[-1] != len(ci) or len(ci) != len(values):
        raise ValueError("CSR length mismatch")
    if len(ci) > 2147483647 or len(dense) != K * N:
        raise ValueError("CSR/B size violation")
    if degrees != degrees_for(spec) or any(not 0 <= column < K for column in ci):
        raise ValueError("CSR degree/column violation")
    if any(not math.isfinite(value) for value in values) or any(not math.isfinite(value) for value in dense):
        raise ValueError("Nonfinite generated input")
    if spec["parameters"]["order"] == "sorted" and details["unsorted_rows"]:
        raise ValueError("Sorted column-order violation")
    spots = []
    rows = {0, min(7, M - 1), M - 1, max(range(M), key=lambda row: degrees[row])}
    if spec["pattern"] == "isolated":
        rows.add(spec["parameters"]["heavy_row"])
    for row in sorted(rows):
        for column in sorted({0, N // 2, N - 1}):
            # Python float is binary64. Each input was already rounded to fp32.
            value = 0.0
            for p in range(rp[row], rp[row + 1]):
                value += float(values[p]) * float(dense[ci[p] * N + column])
            if not math.isfinite(value):
                raise ValueError("Nonfinite reference spot")
            spots.append(dict(row=row, column=column, double_reference=value,
                              reference_rounded_fp32=struct.unpack("<f", struct.pack("<f", value))[0]))
    pieces = [little_endian_bytes(part) for part in (rp, ci, values, dense)]
    blob = struct.pack("<iiqqqq", 0x5053534E, 1, M, K, N, len(ci)) + b"".join(pieces)
    if len(blob) != expected_size(spec):
        raise ValueError("Encoded size mismatch")
    ordered = sorted(degrees)
    mean = statistics.mean(degrees)
    stdev = statistics.pstdev(degrees)
    row_stats = dict(min=min(degrees), max=max(degrees), mean=mean,
                     median=statistics.median(degrees), p90=percentile(ordered, .90),
                     p95=percentile(ordered, .95), p99=percentile(ordered, .99),
                     empty=sum(degree == 0 for degree in degrees),
                     population_stdev=stdev, cv=stdev / mean if mean else 0,
                     degree_multiset_sha256=sha(little_endian_bytes(array("i", ordered))))
    record = dict(spec, bytes=len(blob), nnz=len(ci), sha256=sha(blob),
                  row_ptr_sha256=sha(pieces[0]), col_idx_sha256=sha(pieces[1]),
                  values_sha256=sha(pieces[2]), B_sha256=sha(pieces[3]),
                  allocated_B_bytes=4 * K * N, allocated_C_bytes=4 * M * N,
                  logical_B_bytes=4 * len(ci) * N, effective_flops=2 * len(ci) * N,
                  ideal_distinct_B_row_bytes=4 * len(set(ci)) * N,
                  row_stats=row_stats, pattern_details=details,
                  double_reference_spots=spots, local_format_and_finite_validation="PASS")
    return blob, record


def read_specs():
    if not SPEC_PATH.is_file() or SPEC_PATH.is_symlink():
        raise ValueError("Freeze specifications first with --freeze-specs")
    frozen = json.loads(SPEC_PATH.read_text())
    if frozen != frozen_document():
        raise ValueError("Frozen specifications or generator hash differ; refuse to mutate this round")
    return frozen


def safe_output(requested):
    path = requested.resolve()
    root = DATA_ROOT.resolve()
    if not path.is_relative_to(root) or path == root:
        raise ValueError("Output must be a subdirectory of this round's data/")
    if requested.is_symlink() or (path.exists() and (not path.is_dir() or any(path.iterdir()))):
        raise ValueError("Refusing to overwrite populated output or follow a symlink")
    return path


def acceptance_receipt(path):
    if path is None or not path.is_file() or path.is_symlink():
        raise ValueError("Holdout remains closed: provide --acceptance-freeze JSON")
    data = path.read_bytes()
    frozen = json.loads(data)
    # Contents are reviewed by root; this gate ensures an explicit immutable
    # declaration exists, rather than opening holdout with a bare boolean flag.
    if frozen.get("frozen") is not True or not frozen.get("candidates") or not frozen.get("protocol"):
        raise ValueError("Acceptance freeze needs frozen:true, nonempty candidates and protocol")
    return dict(file=path.name, sha256=sha(data), declaration=frozen)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--freeze-specs", action="store_true")
    parser.add_argument("--panel", choices=["tuning", "holdout"])
    parser.add_argument("--out", type=Path)
    parser.add_argument("--acceptance-freeze", type=Path,
                        help="holdout only: JSON with frozen:true, candidates, protocol")
    parser.add_argument("--verify-existing", action="store_true",
                        help="read/regenerate selected existing panel in memory; never overwrite")
    args = parser.parse_args()
    if args.freeze_specs:
        if args.panel or args.out or args.verify_existing or args.acceptance_freeze:
            parser.error("--freeze-specs is exclusive")
        if DATA_ROOT.is_symlink():
            raise ValueError("Refusing symlink data root")
        DATA_ROOT.mkdir(parents=True, exist_ok=True)
        frozen = frozen_document()
        exclusive_json(SPEC_PATH, frozen)
        print(json.dumps(dict(action="SPECIFICATIONS_FROZEN", path=str(SPEC_PATH),
                              sha256=sha(SPEC_PATH.read_bytes()),
                              expected_panel_bytes=frozen["expected_panel_bytes"])), flush=True)
        return
    if not args.panel:
        parser.error("--panel is required for generation or verification")
    frozen = read_specs()
    receipt = acceptance_receipt(args.acceptance_freeze) if args.panel == "holdout" else None
    requested = args.out or DATA_ROOT / args.panel
    if args.verify_existing:
        outdir = requested.resolve()
        if not outdir.is_relative_to(DATA_ROOT.resolve()) or not outdir.is_dir() or requested.is_symlink():
            raise ValueError("Invalid existing panel path")
        manifest = json.loads((outdir / "manifest.json").read_text())
        if manifest["generator_sha256"] != frozen["generator_sha256"] or manifest["panel"] != args.panel:
            raise ValueError("Existing panel manifest provenance mismatch")
    else:
        outdir = safe_output(requested)
        outdir.mkdir(parents=True, exist_ok=True)
    records = []
    specs = [spec for spec in frozen["cases"] if spec["panel"] == args.panel]
    for spec in specs:
        blob, record = validate_and_encode(spec)
        target = outdir / spec["file"]
        if args.verify_existing:
            if target.is_symlink() or target.read_bytes() != blob:
                raise ValueError("Existing case differs from deterministic regeneration: " + spec["id"])
        else:
            with target.open("xb") as output:
                output.write(blob)
        records.append(record)
        print(json.dumps(dict(action="VERIFIED" if args.verify_existing else "GENERATED",
                              panel=args.panel, file=spec["file"], bytes=len(blob), nnz=record["nnz"],
                              sha256=record["sha256"])), flush=True)
    result = dict(schema=1, panel=args.panel, generator_sha256=frozen["generator_sha256"],
                  frozen_specifications_sha256=sha(SPEC_PATH.read_bytes()),
                  baseline_source_sha256=CONTROL_SHA,
                  acceptance_freeze=receipt, data_only=True, measured_on_GPU=False,
                  total_bytes=sum(record["bytes"] for record in records), cases=records)
    if args.verify_existing:
        if manifest != result:
            raise ValueError("Manifest differs from full deterministic regeneration")
    else:
        exclusive_json(outdir / "manifest.json", result)
    print(json.dumps(dict(action="DESIGN_DATA_VERIFIED" if args.verify_existing else "DESIGN_DATA_GENERATED",
                          panel=args.panel, case_count=len(records), total_bytes=result["total_bytes"],
                          manifest_sha256=sha((outdir / "manifest.json").read_bytes())), sort_keys=True), flush=True)


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, KeyError, json.JSONDecodeError) as error:
        raise SystemExit("DESIGN_DATA_FAIL " + str(error))
