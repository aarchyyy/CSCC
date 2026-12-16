from pathlib import Path
import struct
import sys

M, K, N = 3, 4097, 68
weights = [0.25] * 512 + [2.0**-17] * 1024 + [-0.25] * 512
nnz = len(weights)
with Path(sys.argv[1]).open("xb") as out:
    out.write(struct.pack("<IIqqqq", 0x5053534E, 1, M, K, N, nnz))
    out.write(struct.pack("<4i", 0, nnz, nnz, nnz))
    out.write(struct.pack(f"<{nnz}i", *range(nnz)))
    out.write(struct.pack(f"<{nnz}f", *weights))
    out.write(struct.pack("<f", 0.25) * (K * N))
