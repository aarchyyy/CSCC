#!/usr/bin/env python3
"""Build the independent no-LDS two-segment wave candidate from d429."""
from pathlib import Path
import hashlib
import json

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / 'control/solution_template.hip'
TARGET = ROOT / 'candidates/aligned_heavy_fp64_s2_wave.hip'
EXPECTED = 'd429c2634b07251ef19c70bd63a21531747ac7d10024f625937c112065b77acc'
control = SOURCE.read_bytes()
assert hashlib.sha256(control).hexdigest() == EXPECTED
text = control.decode()
start = text.index('__global__ void csr_wave64_scalar_vector4(')
body_start = text.index('    float4 acc{0.f, 0.f, 0.f, 0.f};', start)
end = text.index('\n}\n', body_start) + 2
helper = '''
__device__ __forceinline__ void aligned_heavy_wave_original_p4(
    size_t row, size_t j, int N, const int* __restrict__ rp,
    const int* __restrict__ ci, const float* __restrict__ val,
    const float* __restrict__ B, float* __restrict__ C) {
''' + text[body_start:end - 2] + '\n}\n'

kernel = r'''
__device__ __forceinline__ double aligned_heavy_wave_xor32(double value) {
    uint64_t bits;
    __builtin_memcpy(&bits, &value, sizeof(bits));
    const uint32_t lo = __shfl_xor(uint32_t(bits), 32, 64);
    const uint32_t hi = __shfl_xor(uint32_t(bits >> 32), 32, 64);
    const uint64_t other_bits = uint64_t(lo) | (uint64_t(hi) << 32);
    double other;
    __builtin_memcpy(&other, &other_bits, sizeof(other));
    return other;
}

__device__ __forceinline__ void aligned_heavy_wave_accumulate4(
    double (&acc)[8], int first, double& magnitude, float weight, float4 dense) {
    const double p0 = double(weight) * double(dense.x);
    const double p1 = double(weight) * double(dense.y);
    const double p2 = double(weight) * double(dense.z);
    const double p3 = double(weight) * double(dense.w);
    acc[first] += p0;
    acc[first + 1] += p1;
    acc[first + 2] += p2;
    acc[first + 3] += p3;
    // A balanced local positive sum avoids four dependent magnitude updates.
    magnitude += (__builtin_fabs(p0) + __builtin_fabs(p1))
               + (__builtin_fabs(p2) + __builtin_fabs(p3));
}

// One wave per row, exactly the control's four-row CTA grid. For heavy rows,
// two 32-lane subgroups split the CSR p range, each covering up to eight output
// columns per lane. No LDS, no CTA barriers, no extra CTAs or launches.
__global__ void csr_aligned_heavy_fp64_s2_wave(
    int M, int N, const int* __restrict__ rp, const int* __restrict__ ci,
    const float* __restrict__ val, const float* __restrict__ B,
    float* __restrict__ C) {
    const unsigned int row_index = blockIdx.x * 4u + threadIdx.y;
    const size_t row = size_t(__builtin_amdgcn_readfirstlane(row_index));
    if (row >= size_t(M)) return; // Whole-wave tail, never partial-wave.
    const int begin = rp[row];
    const int end = rp[row + 1];
    const int degree = end - begin;
    const int nnz = rp[M] - rp[0];
    const bool heavy = degree >= 512
        && int64_t(degree) * int64_t(M) >= 4 * int64_t(nnz);
    if (!heavy) {
        const size_t original_j = size_t(threadIdx.x) * 4;
        if (original_j < size_t(N))
            aligned_heavy_wave_original_p4(row, original_j, N, rp, ci, val, B, C);
        return; // No heavy-path shuffle is reached by this ordinary wave.
    }

    const int lane = int(threadIdx.x);
    const int segment = lane / 32;
    const size_t j0 = size_t(lane & 31) * 4;
    const size_t j1 = j0 + 128;
    const bool valid1 = j1 < size_t(N);
    const int part_begin = int(int64_t(begin) + int64_t(degree) * segment / 2);
    const int part_end = int(int64_t(begin) + int64_t(degree) * (segment + 1) / 2);
    double acc[8] = {};
    double magnitude = 0.0;
    int p = part_begin;
    for (; part_end - p >= 4; p += 4) {
        const float w0 = val[p];
        const float w1 = val[p + 1];
        const float w2 = val[p + 2];
        const float w3 = val[p + 3];
        const size_t b0 = size_t(ci[p]) * size_t(N);
        const size_t b1 = size_t(ci[p + 1]) * size_t(N);
        const size_t b2 = size_t(ci[p + 2]) * size_t(N);
        const size_t b3 = size_t(ci[p + 3]) * size_t(N);
        const float4 d00 = *reinterpret_cast<const float4*>(B + b0 + j0);
        const float4 d10 = *reinterpret_cast<const float4*>(B + b1 + j0);
        const float4 d20 = *reinterpret_cast<const float4*>(B + b2 + j0);
        const float4 d30 = *reinterpret_cast<const float4*>(B + b3 + j0);
        float4 d01{}, d11{}, d21{}, d31{};
        if (valid1) {
            d01 = *reinterpret_cast<const float4*>(B + b0 + j1);
            d11 = *reinterpret_cast<const float4*>(B + b1 + j1);
            d21 = *reinterpret_cast<const float4*>(B + b2 + j1);
            d31 = *reinterpret_cast<const float4*>(B + b3 + j1);
        }
        aligned_heavy_wave_accumulate4(acc, 0, magnitude, w0, d00);
        if (valid1) aligned_heavy_wave_accumulate4(acc, 4, magnitude, w0, d01);
        aligned_heavy_wave_accumulate4(acc, 0, magnitude, w1, d10);
        if (valid1) aligned_heavy_wave_accumulate4(acc, 4, magnitude, w1, d11);
        aligned_heavy_wave_accumulate4(acc, 0, magnitude, w2, d20);
        if (valid1) aligned_heavy_wave_accumulate4(acc, 4, magnitude, w2, d21);
        aligned_heavy_wave_accumulate4(acc, 0, magnitude, w3, d30);
        if (valid1) aligned_heavy_wave_accumulate4(acc, 4, magnitude, w3, d31);
    }
    for (; p < part_end; ++p) {
        const float weight = val[p];
        const size_t b = size_t(ci[p]) * size_t(N);
        const float4 d0 = *reinterpret_cast<const float4*>(B + b + j0);
        aligned_heavy_wave_accumulate4(acc, 0, magnitude, weight, d0);
        if (valid1) {
            const float4 d1 = *reinterpret_cast<const float4*>(B + b + j1);
            aligned_heavy_wave_accumulate4(acc, 4, magnitude, weight, d1);
        }
    }
    // All 64 lanes reconverge and execute every shuffle, including masked q1.
    // uint32 halves preserve the complete double bits, with no conversion.
    const double magnitude_total = magnitude + aligned_heavy_wave_xor32(magnitude);
    #pragma unroll
    for (int q = 0; q < 8; ++q)
        acc[q] += aligned_heavy_wave_xor32(acc[q]);
    if (segment != 0) return; // The low half-wave is the sole output owner.

    constexpr double DoubleEpsilon = 0x1p-52;
    constexpr double FloatUnitRoundoff = 0x1p-24;
    constexpr double FloatMinSubnormal = 0x1p-149;
    // This magnitude covers eight different output sums. Its conservative
    // positive reduction depth <=4*n+4 is still safe for n<=INT_MAX;
    // see aligned-heavy-s2-wave-design.md for the complete gate inequality.
    const double difference_bound =
        4.0 * DoubleEpsilon * double(degree) * magnitude_total;
    bool recompute[8] = {};
    bool needs_recompute = false;
    float output[8] = {};
    #pragma unroll
    for (int q = 0; q < 8; ++q) {
        const bool valid = q < 4 || valid1;
        if (valid) {
            const double bound = difference_bound + FloatUnitRoundoff
                * (2.0 * __builtin_fabs(acc[q]) + difference_bound)
                + FloatMinSubnormal;
            // P2_ALIGNED_HEAVY_WAVE_NUMERIC_GATE: negative control only here.
            if (bound <= 0.0005) {
                output[q] = float(acc[q]);
            } else {
                recompute[q] = true;
                needs_recompute = true;
            }
        }
        acc[q] = 0.0;
    }
    if (needs_recompute) {
        for (int p = begin; p < end; ++p) {
            const double weight = double(val[p]);
            const size_t b = size_t(ci[p]) * size_t(N);
            #pragma unroll
            for (int q = 0; q < 8; ++q) {
                const size_t j = (q < 4 ? j0 : j1) + size_t(q & 3);
                if (recompute[q]) acc[q] += weight * double(B[b + j]);
            }
        }
        #pragma unroll
        for (int q = 0; q < 8; ++q)
            if (recompute[q]) output[q] = float(acc[q]);
    }
    *reinterpret_cast<float4*>(C + row * size_t(N) + j0) =
        float4{output[0], output[1], output[2], output[3]};
    if (valid1)
        *reinterpret_cast<float4*>(C + row * size_t(N) + j1) =
            float4{output[4], output[5], output[6], output[7]};
}
'''
anchor = '\n}\ntemplate<int Regs> void launch_registers('
assert text.count(anchor) == 1
text = text.replace(anchor, '\n' + helper + kernel + anchor)
old = 'hipLaunchKernelGGL(csr_wave64_scalar_vector4, grid, block, 0, stream,'
new = 'hipLaunchKernelGGL(csr_aligned_heavy_fp64_s2_wave, grid, block, 0, stream,'
assert text.count(old) == 1
text = text.replace(old, new)
text = '// EXPERIMENT R3: aligned-heavy two-segment in-wave guarded FP64.\n' + text
assert not TARGET.exists(), TARGET
TARGET.write_text(text)
print(json.dumps({'source': str(TARGET), 'sha256': hashlib.sha256(TARGET.read_bytes()).hexdigest(),
                  'control_sha256': EXPECTED, 'static_lds_bytes': 0,
                  'grid_identical_to_control': True}, indent=2))
