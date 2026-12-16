"""Isolated P2 audit vectors using the official test_spmm.hip little-endian format."""

import argparse
from pathlib import Path
import struct


def fp32(value):
    return struct.unpack("<f", struct.pack("<f", value))[0]


def accumulate(values, round_value=float):
    result = 0.0
    for value in values:
        result = round_value(result + value)
    return result


def write_single_active_row(path, m, k, n, weights, dense_rows):
    nnz = len(weights)
    assert len(dense_rows) == k and nnz <= k
    with path.open("xb") as output:
        output.write(struct.pack("<IIqqqq", 0x5053534E, 1, m, k, n, nnz))
        output.write(struct.pack(f"<{m + 1}i", 0, *[nnz] * m))
        output.write(struct.pack(f"<{nnz}i", *range(nnz)))
        output.write(struct.pack(f"<{nnz}f", *weights))
        for dense_value in dense_rows:
            output.write(struct.pack(f"<{n}f", *[dense_value] * n))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--write-inputs", type=Path)
    args = parser.parse_args()

    fp32_weights = [0.25] * 512 + [2.0**-17] * 1024 + [-0.25] * 512
    fp32_rows = [0.25] * 4097
    fp32_terms = [weight * value for weight, value in zip(fp32_weights, fp32_rows)]
    fp32_actual = accumulate(fp32_terms, fp32)
    fp32_reference = fp32(accumulate(fp32_terms))

    fp64_weights = [1.0] * 512
    fp64_weights[0] = 2.0**54
    fp64_weights[128] = -(2.0**54)
    fp64_rows = [float(index in (0, 128, 129)) for index in range(1024)]
    fp64_terms = [weight * value for weight, value in zip(fp64_weights, fp64_rows)]
    partials = []
    for start in range(0, len(fp64_terms), 128):
        segment = fp64_terms[start:start + 128]
        batches = [accumulate(segment[i:i + 5]) for i in range(0, 125, 5)]
        partials.append(accumulate(batches + segment[125:]))
    fp64_actual = fp32(accumulate(partials))
    fp64_reference = fp32(accumulate(fp64_terms))

    for name, actual, reference in (
        ("fp32_bounded", fp32_actual, fp32_reference),
        ("fp64_split", fp64_actual, fp64_reference),
    ):
        error = abs(actual - reference)
        tolerance = 1e-3 + 1e-4 * abs(reference)
        assert error > tolerance
        print(f"{name}: model={actual:.12g} cpu_ref={reference:.12g} "
              f"abs_error={error:.12g} tolerance={tolerance:.12g}")

    if args.write_inputs:
        write_single_active_row(
            args.write_inputs / "fp32_bounded.bin", 3, 4097, 1, fp32_weights, fp32_rows
        )
        write_single_active_row(
            args.write_inputs / "fp64_split.bin", 1, 1024, 128, fp64_weights, fp64_rows
        )


if __name__ == "__main__":
    main()
