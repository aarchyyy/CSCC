#!/usr/bin/env python3
"""Make two mechanism candidates from the immutable 55363c42 control.

This script constructs source only. It does not generate or modify test data.
"""
from pathlib import Path
import hashlib
import json
import difflib

ROOT = Path(__file__).resolve().parents[1]
CONTROL = ROOT / "control/solution_template.hip"
EXPECTED = "55363c42e20443d10f9149dcfa4ae9ca79e28146dcd4e721db1bb4cfdd1b64a0"
raw = CONTROL.read_bytes()
assert hashlib.sha256(raw).hexdigest() == EXPECTED
source = raw.decode()

COOP_VECTOR = r'''__global__ void csr_vector4_tile(
    int M, int N, const int* __restrict__ rp, const int* __restrict__ ci,
    const float* __restrict__ val, const float* __restrict__ B,
    float* __restrict__ C) {
    const size_t row = size_t(blockIdx.x) * Rows + threadIdx.y;
    const int lane = int(threadIdx.x);
    const size_t j = (size_t(blockIdx.y) * Group + size_t(lane)) * 4;
    const bool valid_row = row < size_t(M);
    const bool valid_output = valid_row && j < size_t(N);
    const int begin = valid_row ? rp[row] : 0;
    const int end = valid_row ? rp[row + 1] : 0;
    float4 acc{0.f, 0.f, 0.f, 0.f};
    // Metadata suppliers include output-tail lanes. Width 32 keeps the two
    // logical rows in a physical wave64 separate; no CTA barrier or LDS.
    for (int base = begin; base < end; ) {
        const int count = end - base < Group ? end - base : Group;
        const bool supplies = lane < count;
        const int c = supplies ? ci[base + lane] : 0;
        const float w = supplies ? val[base + lane] : 0.f;
        int k = 0;
        // Keep the control's p4 dense preloads and p-ordered FMAs.
        for (; count - k >= 4; k += 4) {
            float weights[4];
            float4 dense[4] = {};
            #pragma unroll
            for (int q = 0; q < 4; ++q) {
                const int column = __shfl(c, k + q, Group);
                weights[q] = __shfl(w, k + q, Group);
                if (valid_output) {
                    const size_t b = size_t(column) * size_t(N) + j;
                    dense[q] = *reinterpret_cast<const float4*>(B + b);
                }
            }
            #pragma unroll
            for (int q = 0; q < 4; ++q) {
                if (valid_output) {
                    acc.x += weights[q] * dense[q].x;
                    acc.y += weights[q] * dense[q].y;
                    acc.z += weights[q] * dense[q].z;
                    acc.w += weights[q] * dense[q].w;
                }
            }
        }
        for (; k < count; ++k) {
            const int column = __shfl(c, k, Group);
            const float weight = __shfl(w, k, Group);
            if (valid_output) {
                const size_t b = size_t(column) * size_t(N) + j;
                const float4 dense = *reinterpret_cast<const float4*>(B + b);
                acc.x += weight * dense.x;
                acc.y += weight * dense.y;
                acc.z += weight * dense.z;
                acc.w += weight * dense.w;
            }
        }
        base += count;
    }
    if (valid_output)
        *reinterpret_cast<float4*>(C + row * size_t(N) + j) = acc;
}
'''

COOP_DUAL = r'''__global__ void csr_dual4_p1(
    int M, int N, const int* __restrict__ rp, const int* __restrict__ ci,
    const float* __restrict__ val, const float* __restrict__ B,
    float* __restrict__ C) {
    const size_t row = size_t(blockIdx.x) * Rows + threadIdx.y;
    const int lane = int(threadIdx.x);
    const size_t j0 = size_t(blockIdx.y) * (Group * 8) + size_t(lane) * 4;
    const size_t j1 = j0 + Group * 4;
    const bool valid_row = row < size_t(M);
    const bool valid0 = valid_row && j0 < size_t(N);
    const bool valid1 = valid_row && j1 < size_t(N);
    const int begin = valid_row ? rp[row] : 0;
    const int end = valid_row ? rp[row + 1] : 0;
    float4 acc0{0.f, 0.f, 0.f, 0.f};
    float4 acc1{0.f, 0.f, 0.f, 0.f};
    // Only metadata organization changes: dense p1 arithmetic remains ordered.
    for (int base = begin; base < end; ) {
        const int count = end - base < Group ? end - base : Group;
        const bool supplies = lane < count;
        const int c = supplies ? ci[base + lane] : 0;
        const float w = supplies ? val[base + lane] : 0.f;
        for (int k = 0; k < count; ++k) {
            const int column = __shfl(c, k, Group);
            const float weight = __shfl(w, k, Group);
            const size_t b = size_t(column) * size_t(N);
            float4 d0{0.f, 0.f, 0.f, 0.f};
            float4 d1{0.f, 0.f, 0.f, 0.f};
            // As in the dual4 control, issue both dense vectors before FMAs.
            if (valid0) d0 = *reinterpret_cast<const float4*>(B + b + j0);
            if (valid1) d1 = *reinterpret_cast<const float4*>(B + b + j1);
            if (valid0) {
                acc0.x += weight * d0.x;
                acc0.y += weight * d0.y;
                acc0.z += weight * d0.z;
                acc0.w += weight * d0.w;
            }
            if (valid1) {
                acc1.x += weight * d1.x;
                acc1.y += weight * d1.y;
                acc1.z += weight * d1.z;
                acc1.w += weight * d1.w;
            }
        }
        base += count;
    }
    if (valid0) *reinterpret_cast<float4*>(C + row * size_t(N) + j0) = acc0;
    if (valid1) *reinterpret_cast<float4*>(C + row * size_t(N) + j1) = acc1;
}
'''

PREFETCH = r'''// A per-row register pipeline, not cross-row LDS staging. Every width-32
// lane supplies metadata even when it owns no output columns.
__device__ __forceinline__ void ordered_vector4_prefetch8(
    int N, int begin, int end, int lane, size_t row, size_t j,
    bool valid_output, const int* __restrict__ ci,
    const float* __restrict__ val, const float* __restrict__ B,
    float* __restrict__ C) {
    float4 acc{0.f, 0.f, 0.f, 0.f};
    float4 pending[8] = {};
    int base = begin;
    int count = end - base < Group ? end - base : Group;
    int c = lane < count ? ci[base + lane] : 0;
    float w = lane < count ? val[base + lane] : 0.f;
    // Prime exactly eight p-ordered dense operands. Constant indices enable
    // register scalarization; output-tail lanes still execute every shuffle.
    #pragma unroll
    for (int q = 0; q < 8; ++q) {
        const int column = __shfl(c, q, Group);
        if (q < count && valid_output) {
            const size_t b = size_t(column) * size_t(N) + j;
            pending[q] = *reinterpret_cast<const float4*>(B + b);
        }
    }
    while (base < end) {
        count = end - base < Group ? end - base : Group;
        const int after = end - base - count;
        const int next_count = after < Group ? after : Group;
        // Source-level next-chunk metadata prefetch precedes consuming the
        // current chunk. Actual issue/wait overlap must be checked in ISA.
        const int next_c = lane < next_count ? ci[base + count + lane] : 0;
        const float next_w = lane < next_count ? val[base + count + lane] : 0.f;
        for (int k = 0; k < count; k += 8) {
            #pragma unroll
            for (int q = 0; q < 8; ++q) {
                if (k + q < count) {
                    // Read p+8 before consuming p, then replace that ring slot.
                    // Future reads crossing a chunk use already-read metadata.
                    const int future_index = k + q + 8;
                    const bool same_chunk = future_index < count;
                    const int source_lane = same_chunk ? future_index
                        : future_index - count;
                    const int future_column = __shfl(
                        same_chunk ? c : next_c, source_lane, Group);
                    const bool have_future = future_index < count + next_count;
                    float4 future{0.f, 0.f, 0.f, 0.f};
                    if (have_future && valid_output) {
                        const size_t b = size_t(future_column) * size_t(N) + j;
                        future = *reinterpret_cast<const float4*>(B + b);
                    }
                    const float weight = __shfl(w, k + q, Group);
                    if (valid_output) {
                        acc.x += weight * pending[q].x;
                        acc.y += weight * pending[q].y;
                        acc.z += weight * pending[q].z;
                        acc.w += weight * pending[q].w;
                    }
                    pending[q] = future;
                }
            }
        }
        base += count;
        c = next_c;
        w = next_w;
    }
    if (valid_output)
        *reinterpret_cast<float4*>(C + row * size_t(N) + j) = acc;
}

'''


def replace_kernel(text, name, replacement):
    start = text.index("__global__ void " + name + "(")
    opening = text.index("{", start)
    depth = 1
    end = opening + 1
    while depth:
        depth += (text[end] == "{") - (text[end] == "}")
        end += 1
    return text[:start] + replacement.rstrip() + text[end:]


coop = replace_kernel(source, "csr_vector4_tile", COOP_VECTOR)
coop = replace_kernel(coop, "csr_dual4_p1", COOP_DUAL)
coop = "// EXPERIMENT: cooperative CSR metadata on both aligned float4 paths.\n" + coop

original_vector_start = source.index("__global__ void csr_vector4_tile(")
prefetch = source[:original_vector_start] + PREFETCH + source[original_vector_start:]
old_prefix = """    if (row >= size_t(M) || j >= size_t(N)) return;
    float4 acc{0.f, 0.f, 0.f, 0.f};
    const int end = rp[row + 1];
    int p = rp[row];"""
new_prefix = """    const bool valid_row = row < size_t(M);
    const bool valid_output = valid_row && j < size_t(N);
    const int begin = valid_row ? rp[row] : 0;
    const int end = valid_row ? rp[row + 1] : 0;
    // Runtime degree only; no case identity or host-side CSR inspection.
    if (end - begin >= 128) {
        ordered_vector4_prefetch8(N, begin, end, int(threadIdx.x), row, j,
                                 valid_output, ci, val, B, C);
        return;
    }
    if (!valid_output) return;
    float4 acc{0.f, 0.f, 0.f, 0.f};
    int p = begin;"""
assert prefetch.count(old_prefix) == 1
prefetch = prefetch.replace(old_prefix, new_prefix)
prefetch = "// EXPERIMENT: degree>=128 small aligned float4 ordered prefetch ring.\n" + prefetch

(ROOT / "candidates").mkdir(exist_ok=True)
manifest = {"control_sha256": EXPECTED, "candidates": []}
for name, content in [("coop_float4", coop), ("ordered_prefetch8", prefetch)]:
    path = ROOT / "candidates" / f"{name}.hip"
    path.write_text(content)
    patch = "".join(difflib.unified_diff(source.splitlines(True), content.splitlines(True),
        fromfile="control/solution_template.hip", tofile=f"candidates/{name}.hip"))
    path.with_suffix(".diff").write_text(patch)
    manifest["candidates"].append({"name": name, "sha256": hashlib.sha256(path.read_bytes()).hexdigest()})
(ROOT / "candidates/ordered-candidates-manifest.json").write_text(
    json.dumps(manifest, indent=2) + "\n")
print(json.dumps(manifest, indent=2))
