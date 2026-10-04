// Original implementation for this competition; register tiling, fp32.
#include <hip/hip_runtime.h>
#include <cstddef>
#include <cstdint>
#include "ns_spmm.h"

namespace {
constexpr int Group = 32;
constexpr int Rows = 8;

template<int Regs>
__global__ void csr_register_tile(
    int M, int N, const int* __restrict__ rp, const int* __restrict__ ci,
    const float* __restrict__ val, const float* __restrict__ B,
    float* __restrict__ C) {
    const size_t row = size_t(blockIdx.x) * Rows + threadIdx.y;
    if (row >= size_t(M)) return;
    const size_t first = size_t(blockIdx.y) * (Group * Regs) + threadIdx.x;
    float acc[Regs] = {};
    for (int p = rp[row]; p < rp[row + 1]; ++p) {
        const float a = val[p];
        const size_t b = size_t(ci[p]) * size_t(N);
        #pragma unroll
        for (int q = 0; q < Regs; ++q) {
            const size_t j = first + q * Group;
            if (j < size_t(N)) acc[q] += a * B[b + j];
        }
    }
    #pragma unroll
    for (int q = 0; q < Regs; ++q) {
        const size_t j = first + q * Group;
        if (j < size_t(N)) C[row * size_t(N) + j] = acc[q];
    }
}

// Host dispatch guarantees both base-pointer alignment and N divisible by 4.
// Therefore every B/C row starts aligned, and j<N implies all four columns fit.
__global__ void csr_vector4_tile(
    int M, int N, const int* __restrict__ rp, const int* __restrict__ ci,
    const float* __restrict__ val, const float* __restrict__ B,
    float* __restrict__ C) {
    const size_t row = size_t(blockIdx.x) * Rows + threadIdx.y;
    const size_t j = (size_t(blockIdx.y) * Group + threadIdx.x) * 4;
    if (row >= size_t(M) || j >= size_t(N)) return;
    float4 acc{0.f, 0.f, 0.f, 0.f};
    const int end = rp[row + 1];
    int p = rp[row];
    // Issue four independent dense-row loads; retain the original p addition order.
    // Valid CSR ensures end>=p>=0, so end-p>=4 also protects p+1/p+2/p+3.
    for (; end - p >= 4; p += 4) {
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
        acc.x += w0 * dense0.x;
        acc.y += w0 * dense0.y;
        acc.z += w0 * dense0.z;
        acc.w += w0 * dense0.w;
        acc.x += w1 * dense1.x;
        acc.y += w1 * dense1.y;
        acc.z += w1 * dense1.z;
        acc.w += w1 * dense1.w;
        acc.x += w2 * dense2.x;
        acc.y += w2 * dense2.y;
        acc.z += w2 * dense2.z;
        acc.w += w2 * dense2.w;
        acc.x += w3 * dense3.x;
        acc.y += w3 * dense3.y;
        acc.z += w3 * dense3.z;
        acc.w += w3 * dense3.w;
    }
    for (; p < end; ++p) {
        const float a = val[p];
        const size_t b = size_t(ci[p]) * size_t(N) + j;
        const float4 dense = *reinterpret_cast<const float4*>(B + b);
        acc.x += a * dense.x;
        acc.y += a * dense.y;
        acc.z += a * dense.z;
        acc.w += a * dense.w;
    }
    *reinterpret_cast<float4*>(C + row * size_t(N) + j) = acc;
}

// Four adjacent scalar outputs; each component has its own bounds check.
// Base-pointer/row-stride alignment is deliberately not assumed.
__global__ void csr_adjacent4_p4(
    int M, int N, const int* __restrict__ rp, const int* __restrict__ ci,
    const float* __restrict__ val, const float* __restrict__ B,
    float* __restrict__ C) {
    const size_t row = size_t(blockIdx.x) * Rows + threadIdx.y;
    const size_t first = (size_t(blockIdx.y) * Group + threadIdx.x) * 4;
    if (row >= size_t(M) || first >= size_t(N)) return;
    float acc[4] = {};
    const int end = rp[row + 1];
    int p = rp[row];
    // Preserve each output's original p addition order.
    for (; end - p >= 4; p += 4) {
        const float w0 = val[p + 0];
        const size_t b0 = size_t(ci[p + 0]) * size_t(N);
        float dense0[4] = {};
        const float w1 = val[p + 1];
        const size_t b1 = size_t(ci[p + 1]) * size_t(N);
        float dense1[4] = {};
        const float w2 = val[p + 2];
        const size_t b2 = size_t(ci[p + 2]) * size_t(N);
        float dense2[4] = {};
        const float w3 = val[p + 3];
        const size_t b3 = size_t(ci[p + 3]) * size_t(N);
        float dense3[4] = {};
        #pragma unroll
        for (int q = 0; q < 4; ++q) {
            const size_t j = first + size_t(q);
            if (j < size_t(N)) {
                dense0[q] = B[b0 + j];
                dense1[q] = B[b1 + j];
                dense2[q] = B[b2 + j];
                dense3[q] = B[b3 + j];
            }
        }
        #pragma unroll
        for (int q = 0; q < 4; ++q) {
            if (first + size_t(q) < size_t(N)) {
                acc[q] += w0 * dense0[q];
                acc[q] += w1 * dense1[q];
                acc[q] += w2 * dense2[q];
                acc[q] += w3 * dense3[q];
            }
        }
    }
    for (; p < end; ++p) {
        const float a = val[p];
        const size_t b = size_t(ci[p]) * size_t(N);
        #pragma unroll
        for (int q = 0; q < 4; ++q) {
            const size_t j = first + size_t(q);
            if (j < size_t(N)) acc[q] += a * B[b + j];
        }
    }
    #pragma unroll
    for (int q = 0; q < 4; ++q) {
        const size_t j = first + size_t(q);
        if (j < size_t(N)) C[row * size_t(N) + j] = acc[q];
    }
}

}
template<int Regs> void launch_registers(int M, int N, const int* rp, const int* ci,
        const float* val, const float* B, float* C, hipStream_t stream) {
    const dim3 grid((size_t(M) + Rows - 1) / Rows,
                   (size_t(N) + Group * Regs - 1) / (Group * Regs));
    const dim3 block(Group, Rows);
    hipLaunchKernelGGL((csr_register_tile<Regs>), grid, block, 0, stream,
                       M, N, rp, ci, val, B, C);
    return;
}
void launch_adjacent4(int M, int N, const int* rp, const int* ci,
        const float* val, const float* B, float* C, hipStream_t stream) {
    const dim3 grid((size_t(M) + Rows - 1) / Rows,
                   (size_t(N) + 128 - 1) / 128);
    const dim3 block(Group, Rows);
    hipLaunchKernelGGL(csr_adjacent4_p4, grid, block, 0, stream,
                       M, N, rp, ci, val, B, C);
}
extern "C" void ns_spmm(int M, int N, int K, const int* rp, const int* ci,
                         const float* val, const float* B, float* C, hipStream_t stream) {
    if (M <= 0 || N <= 0) return;
    const bool aligned = (reinterpret_cast<std::uintptr_t>(B) & 15u) == 0 &&
                         (reinterpret_cast<std::uintptr_t>(C) & 15u) == 0;
    if (N <= 256 && N % 4 == 0 && aligned) {
        const dim3 grid((size_t(M) + Rows - 1) / Rows,
                       (size_t(N) + Group * 4 - 1) / (Group * 4));
        const dim3 block(Group, Rows);
        hipLaunchKernelGGL(csr_vector4_tile, grid, block, 0, stream,
                           M, N, rp, ci, val, B, C);
        return;
    }
    // Wide scalar path is unchanged; small-N fallback uses adjacent columns.
    if (N > 256) launch_registers<8>(M, N, rp, ci, val, B, C, stream);
    else launch_adjacent4(M, N, rp, ci, val, B, C, stream);
    return;
}
extern "C" void ns_spmm_fused_mask(int, int, int, const float*, const float*,
                                   const unsigned int*, float*, hipStream_t) {
    // Optional interface remains unimplemented, as in the original template.
}
