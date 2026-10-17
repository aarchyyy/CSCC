#!/usr/bin/env python3
"""Build isolated aligned-heavy candidate from the frozen d429 control."""
from pathlib import Path
import hashlib
import json

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / 'control/solution_template.hip'
TARGET = ROOT / 'candidates/aligned_heavy_fp64_s4.hip'
EXPECTED = 'd429c2634b07251ef19c70bd63a21531747ac7d10024f625937c112065b77acc'
control = SOURCE.read_bytes()
assert hashlib.sha256(control).hexdigest() == EXPECTED
text = control.decode()

start = text.index('__global__ void csr_wave64_scalar_vector4(')
body_start = text.index('    float4 acc{0.f, 0.f, 0.f, 0.f};', start)
end = text.index('\n}\n', body_start) + 2
original_body = text[body_start:end - 2]
helper = '''
// Arithmetic-identical original-p float32 fallback for non-heavy rows.
__device__ __forceinline__ void aligned_heavy_original_p4(
    size_t row, size_t j, int N, const int* __restrict__ rp,
    const int* __restrict__ ci, const float* __restrict__ val,
    const float* __restrict__ B, float* __restrict__ C) {
''' + original_body + '\n}\n'

kernel = r'''
// A logical CTA is assigned to every row. Four consecutive short rows share
// only their leading CTA (one unchanged wave per row); the other CTAs exit.
// Every heavy row instead owns all four waves of its own CTA, so adjacent
// heavy rows are distributed across CTAs and can use different compute units.
// Costs to measure: four times as many logical CTAs as the old row-group grid;
// every surviving CTA reserves 16 KiB static LDS, including short-row groups.
__device__ __forceinline__ bool aligned_heavy_selected(
    int degree, int M, int nnz) {
    return degree >= 512 && int64_t(degree) * int64_t(M) >= int64_t(nnz) * 4;
}

__device__ __forceinline__ void aligned_heavy_accumulate4(
    double (&acc)[4], double (&absolute)[4], float weight, float4 dense) {
    const double products[4] = {
        double(weight) * double(dense.x),
        double(weight) * double(dense.y),
        double(weight) * double(dense.z),
        double(weight) * double(dense.w)};
    #pragma unroll
    for (int q = 0; q < 4; ++q) {
        acc[q] += products[q];
        absolute[q] += __builtin_fabs(products[q]);
    }
}

__global__ void csr_aligned_heavy_fp64_s4(
    int M, int N, const int* __restrict__ rp, const int* __restrict__ ci,
    const float* __restrict__ val, const float* __restrict__ B,
    float* __restrict__ C) {
    constexpr int Segments = 4;
    constexpr int Wave = 64;
    // readfirstlane occurs while all lanes are active, before output masking.
    const int candidate_row = int(__builtin_amdgcn_readfirstlane(blockIdx.x));
    const int segment = int(__builtin_amdgcn_readfirstlane(threadIdx.y));
    const int lane = int(threadIdx.x);
    const size_t j = size_t(lane) * 4;
    const int begin = rp[candidate_row];
    const int end = rp[candidate_row + 1];
    const int degree = end - begin;
    const int nnz = rp[M] - rp[0];
    const bool heavy = aligned_heavy_selected(degree, M, nnz);
    const bool lead = (candidate_row & 3) == 0;
    if (!heavy && !lead) return; // CTA-uniform, before any barrier.

    if (lead) {
        const size_t short_row = size_t(candidate_row) + size_t(segment);
        if (short_row < size_t(M) && j < size_t(N)) {
            const int short_degree = rp[short_row + 1] - rp[short_row];
            if (!aligned_heavy_selected(short_degree, M, nnz))
                aligned_heavy_original_p4(size_t(short_row), j, N,
                                         rp, ci, val, B, C);
        }
    }
    if (!heavy) return; // CTA-uniform; no later barrier for short-only CTAs.

    // No per-lane return in heavy CTAs: masked N tails must reach the barrier.
    // Separate magnitudes avoid a serial four-output absolute-sum chain and
    // tighten the gate for each output independently.
    __shared__ double partial[4][Segments][Wave];
    __shared__ double absolute_sum[4][Segments][Wave];
    double acc[4] = {};
    double absolute[4] = {};
    const int part_begin = int(int64_t(begin)
        + int64_t(degree) * int64_t(segment) / Segments);
    const int part_end = int(int64_t(begin)
        + int64_t(degree) * int64_t(segment + 1) / Segments);
    if (j < size_t(N)) {
        int p = part_begin;
        // Four independent B loads retain the existing latency-hiding depth.
        for (; part_end - p >= 4; p += 4) {
            const float w0 = val[p];
            const float w1 = val[p + 1];
            const float w2 = val[p + 2];
            const float w3 = val[p + 3];
            const size_t b0 = size_t(ci[p]) * size_t(N) + j;
            const size_t b1 = size_t(ci[p + 1]) * size_t(N) + j;
            const size_t b2 = size_t(ci[p + 2]) * size_t(N) + j;
            const size_t b3 = size_t(ci[p + 3]) * size_t(N) + j;
            const float4 dense0 = *reinterpret_cast<const float4*>(B + b0);
            const float4 dense1 = *reinterpret_cast<const float4*>(B + b1);
            const float4 dense2 = *reinterpret_cast<const float4*>(B + b2);
            const float4 dense3 = *reinterpret_cast<const float4*>(B + b3);
            aligned_heavy_accumulate4(acc, absolute, w0, dense0);
            aligned_heavy_accumulate4(acc, absolute, w1, dense1);
            aligned_heavy_accumulate4(acc, absolute, w2, dense2);
            aligned_heavy_accumulate4(acc, absolute, w3, dense3);
        }
        for (; p < part_end; ++p) {
            const float weight = val[p];
            const size_t b = size_t(ci[p]) * size_t(N) + j;
            const float4 dense = *reinterpret_cast<const float4*>(B + b);
            aligned_heavy_accumulate4(acc, absolute, weight, dense);
        }
    }
    #pragma unroll
    for (int q = 0; q < 4; ++q) {
        partial[q][segment][lane] = acc[q];
        absolute_sum[q][segment][lane] = absolute[q];
    }
    // Every wave and every masked column lane publishes, including M-tail CTA.
    __syncthreads();
    if (segment != 0 || j >= size_t(N)) return; // No subsequent barrier.

    constexpr double DoubleEpsilon = 0x1p-52;
    constexpr double FloatUnitRoundoff = 0x1p-24;
    constexpr double FloatMinSubnormal = 0x1p-149;
    bool recompute[4] = {};
    bool needs_recompute = false;
    float output[4] = {};
    #pragma unroll
    for (int q = 0; q < 4; ++q) {
        double total = 0.0;
        double magnitude = 0.0;
        #pragma unroll
        for (int s = 0; s < Segments; ++s) {
            total += partial[q][s][lane];
            magnitude += absolute_sum[q][s][lane];
        }
        // Finite float32 products are exact, normal, finite double products.
        // For n>=512, each split/positive-magnitude tree has depth <=n;
        // n*u<2.4e-7 for n<=INT_MAX. Difference <=2*gamma_n*A, and
        // A<=magnitude/(1-gamma_n). 4*DBL_EPS*n*magnitude dominates this
        // with >3.99x slack, including positive bound-expression rounding.
        const double difference_bound =
            4.0 * DoubleEpsilon * double(degree) * magnitude;
        const double bound = difference_bound + FloatUnitRoundoff
            * (2.0 * __builtin_fabs(total) + difference_bound)
            + FloatMinSubnormal;
        // P2_ALIGNED_HEAVY_NUMERIC_GATE: negative control replaces only test.
        if (bound <= 0.0005) {
            output[q] = float(total);
        } else {
            recompute[q] = true;
            needs_recompute = true;
        }
        acc[q] = 0.0;
    }
    if (needs_recompute) {
        // Checker-order double recompute for cancellation / large magnitudes.
        // No shuffles: different output lanes may reject different components.
        for (int p = begin; p < end; ++p) {
            const double weight = double(val[p]);
            const size_t b = size_t(ci[p]) * size_t(N) + j;
            #pragma unroll
            for (int q = 0; q < 4; ++q)
                if (recompute[q]) acc[q] += weight * double(B[b + q]);
        }
        #pragma unroll
        for (int q = 0; q < 4; ++q)
            if (recompute[q]) output[q] = float(acc[q]);
    }
    *reinterpret_cast<float4*>(C + size_t(candidate_row) * size_t(N) + j) =
        float4{output[0], output[1], output[2], output[3]};
}
'''

anchor = '\n}\ntemplate<int Regs> void launch_registers('
assert text.count(anchor) == 1
text = text.replace(anchor, '\n' + helper + kernel + anchor)
old = '''            const dim3 grid((size_t(M) + 3) / 4,
                           (size_t(N) + 255) / 256);
            hipLaunchKernelGGL(csr_wave64_scalar_vector4, grid, block, 0, stream,
                               M, N, rp, ci, val, B, C);'''
new = '''            const dim3 grid(size_t(M), 1);
            hipLaunchKernelGGL(csr_aligned_heavy_fp64_s4, grid, block, 0, stream,
                               M, N, rp, ci, val, B, C);'''
assert text.count(old) == 1
text = text.replace(old, new)
text = '// EXPERIMENT R3: clustered aligned-heavy four-segment guarded FP64.\n' + text
assert not TARGET.exists(), TARGET
TARGET.write_text(text)
print(json.dumps({'source': str(TARGET), 'sha256': hashlib.sha256(TARGET.read_bytes()).hexdigest(),
                  'control_sha256': EXPECTED, 'static_lds_bytes': 16384}, indent=2))
