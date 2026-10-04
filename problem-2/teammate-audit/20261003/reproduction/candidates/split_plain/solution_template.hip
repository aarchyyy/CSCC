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
    for (int p = rp[row]; p < rp[row + 1]; ++p) {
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

// Isolated row-split experiment: preserve the current column tile and stream.
// Each 64-item CSR chunk belongs to one of eight independent grid.z slots.
constexpr size_t SplitChunk = 64;
constexpr size_t SplitSlots = 8;
constexpr bool RotateChunks = false;

__global__ void csr_vector4_rowsplit(
    int M, int N, const int* __restrict__ rp, const int* __restrict__ ci,
    const float* __restrict__ val, const float* __restrict__ B,
    float* __restrict__ C) {
    const size_t row = size_t(blockIdx.x) * Rows + threadIdx.y;
    const size_t j = (size_t(blockIdx.y) * Group + threadIdx.x) * 4;
    if (row >= size_t(M) || j >= size_t(N)) return;

    const size_t begin = size_t(rp[row]);
    const size_t end = size_t(rp[row + 1]);
    const size_t length = end - begin; // Valid CSR has monotone nonnegative offsets.
    if (length == 0) return;          // This call's same-stream memset writes zero.
    const size_t chunks = length / SplitChunk + (length % SplitChunk != 0);
    const size_t slot = size_t(blockIdx.z);
    const size_t first_chunk = RotateChunks
        ? (slot + SplitSlots - row % SplitSlots) % SplitSlots : slot;
    const bool need_reduce = chunks > 1;
    float* const output = C + row * size_t(N) + j;

    for (size_t chunk = first_chunk; chunk < chunks; chunk += SplitSlots) {
        const size_t p0 = begin + chunk * SplitChunk;
        const size_t remaining = end - p0;
        const size_t p1 = p0 + (remaining < SplitChunk ? remaining : SplitChunk);
        float4 acc{0.f, 0.f, 0.f, 0.f};
        // Keep the original ascending p order within each chunk. No p unroll.
        for (size_t p = p0; p < p1; ++p) {
            const float a = val[p];
            const size_t b = size_t(ci[p]) * size_t(N) + j;
            const float4 dense = *reinterpret_cast<const float4*>(B + b);
            acc.x += a * dense.x;
            acc.y += a * dense.y;
            acc.z += a * dense.z;
            acc.w += a * dense.w;
        }
        if (need_reduce) {
            atomicAdd(output + 0, acc.x);
            atomicAdd(output + 1, acc.y);
            atomicAdd(output + 2, acc.z);
            atomicAdd(output + 3, acc.w);
        } else {
            // A one-chunk row has exactly one active slot and uses plain stores.
            *reinterpret_cast<float4*>(output) = acc;
        }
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
extern "C" void ns_spmm(int M, int N, int K, const int* rp, const int* ci,
                         const float* val, const float* B, float* C, hipStream_t stream) {
    if (M <= 0 || N <= 0) return;
    const bool aligned = (reinterpret_cast<std::uintptr_t>(B) & 15u) == 0 &&
                         (reinterpret_cast<std::uintptr_t>(C) & 15u) == 0;
    if (N <= 256 && N % 4 == 0 && aligned) {
        // Initialization is necessary for atomic partial sums and is operator cost.
        hipMemsetAsync(C, 0, size_t(M) * size_t(N) * sizeof(float), stream);
        const dim3 grid((size_t(M) + Rows - 1) / Rows,
                       (size_t(N) + Group * 4 - 1) / (Group * 4),
                       SplitSlots);
        const dim3 block(Group, Rows);
        hipLaunchKernelGGL(csr_vector4_rowsplit, grid, block, 0, stream,
                           M, N, rp, ci, val, B, C);
        return;
    }
    // Identical scalar dispatch and implementation to the measured adaptive.
    if (N > 256) launch_registers<8>(M, N, rp, ci, val, B, C, stream);
    else launch_registers<2>(M, N, rp, ci, val, B, C, stream);
    return;
}
extern "C" void ns_spmm_fused_mask(int, int, int, const float*, const float*,
                                   const unsigned int*, float*, hipStream_t) {
    // Optional interface remains unimplemented, as in the original template.
}
