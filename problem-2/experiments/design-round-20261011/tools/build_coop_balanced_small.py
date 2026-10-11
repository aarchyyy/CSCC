#!/usr/bin/env python3
"""Build one small-path mechanism candidate; never generates evaluation data."""
from pathlib import Path
import hashlib
import json
import difflib

ROOT = Path(__file__).resolve().parents[1]
CONTROL_SHA = "55363c42e20443d10f9149dcfa4ae9ca79e28146dcd4e721db1bb4cfdd1b64a0"
COOP_SHA = "39739b6515364b524ce020bdfb79c16cd6bba929b9edb7b9f3f43fa55b6cb042"
control_blob = (ROOT / "control/solution_template.hip").read_bytes()
coop_blob = (ROOT / "candidates/coop_float4.hip").read_bytes()
assert hashlib.sha256(control_blob).hexdigest() == CONTROL_SHA
assert hashlib.sha256(coop_blob).hexdigest() == COOP_SHA
control = control_blob.decode()
coop = coop_blob.decode()


def kernel_span(text, name):
    start = text.index("__global__ void " + name + "(")
    opening = text.index("{", start)
    depth, end = 1, opening + 1
    while depth:
        depth += (text[end] == "{") - (text[end] == "}")
        end += 1
    return start, end


cstart, cend = kernel_span(coop, "csr_vector4_tile")
cooperative = coop[cstart:cend]
body = cooperative[cooperative.index("    float4 acc{0.f, 0.f, 0.f, 0.f};"): -1]
helper = """// Same ordered p4 cooperative body as the screened small float4 experiment.
// Output-tail lanes must still supply CSR metadata to their width-32 group.
__device__ __forceinline__ void csr_small_coop_balanced_body(
    int N, int begin, int end, int lane, size_t row, size_t j,
    bool valid_output, const int* __restrict__ ci,
    const float* __restrict__ val, const float* __restrict__ B,
    float* __restrict__ C) {
""" + body + "}\n\n"

start, end = kernel_span(control, "csr_vector4_tile")
original = control[start:end]
prefix = """    const size_t row = size_t(blockIdx.x) * Rows + threadIdx.y;
    const size_t j = (size_t(blockIdx.y) * Group + threadIdx.x) * 4;
    if (row >= size_t(M) || j >= size_t(N)) return;
    float4 acc{0.f, 0.f, 0.f, 0.f};
    const int end = rp[row + 1];
    int p = rp[row];"""
replacement = """    const size_t row = size_t(blockIdx.x) * Rows + threadIdx.y;
    const int lane = int(threadIdx.x);
    const size_t j = (size_t(blockIdx.y) * Group + size_t(lane)) * 4;
    const bool valid_row = row < size_t(M);
    const bool valid_output = valid_row && j < size_t(N);
    const int begin = valid_row ? rp[row] : 0;
    const int end = valid_row ? rp[row + 1] : 0;
    const int degree = end - begin;
    // Current device-side row length versus current matrix mean; no case ID,
    // host CSR copy, remembered nnz, classification pass, or division.
    if (degree >= 128 && uint64_t(degree) * uint64_t(M)
                          <= uint64_t(4) * uint64_t(rp[M])) {
        csr_small_coop_balanced_body(N, begin, end, lane, row, j,
                                    valid_output, ci, val, B, C);
        return;
    }
    if (!valid_output) return;
    float4 acc{0.f, 0.f, 0.f, 0.f};
    int p = begin;"""
assert original.count(prefix) == 1
modified = original.replace(prefix, replacement)
candidate = "// EXPERIMENT: small aligned CSR coop for degree>=128 and <=4x current mean.\n" + control[:start] + helper + modified + control[end:]

# The wide aligned kernel is restored byte for byte from 553. Both scalar
# fallback definitions and all host dispatch/launch functions remain identical.
for name in ["csr_dual4_p1"]:
    a,b = kernel_span(control, name)
    x,y = kernel_span(candidate, name)
    assert control[a:b] == candidate[x:y]
assert control[control.index("template<int Regs> void launch_registers"):]
assert control[control.index("template<int Regs> void launch_registers"):] == candidate[candidate.index("template<int Regs> void launch_registers"):]
for name in ["csr_coop_wide8", "csr_register_tile"]:
    a,b = kernel_span(control, name)
    x,y = kernel_span(candidate, name)
    assert control[a:b] == candidate[x:y]

path = ROOT / "candidates/coop_balanced_small.hip"
blob = candidate.encode()
if path.exists() and path.read_bytes() != blob:
    raise RuntimeError("Refusing to overwrite a different frozen candidate")
if not path.exists():
    path.write_bytes(blob)
diff = "".join(difflib.unified_diff(control.splitlines(True), candidate.splitlines(True),
    fromfile="control/solution_template.hip", tofile="candidates/coop_balanced_small.hip"))
path.with_suffix(".diff").write_text(diff)
record = {
    "candidate": "coop_balanced_small", "source_sha256": hashlib.sha256(blob).hexdigest(),
    "control_sha256": CONTROL_SHA, "cooperative_body_source_sha256": COOP_SHA,
    "degree_guard": "degree>=128 && uint64(degree)*M <= 4*uint64(rp[M])",
    "unchanged": ["wide aligned dual4 kernel", "wide scalar coop kernel", "small scalar kernel", "all host dispatch and launch functions"],
    "state": "source frozen; not GPU-qualified"
}
path.with_suffix(".manifest.json").write_text(json.dumps(record, indent=2) + "\n")
print(json.dumps(record, indent=2))
