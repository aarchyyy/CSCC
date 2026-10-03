// Original implementation for this competition; register tiling, fp32.
#include <hip/hip_runtime.h>
#include <cstddef>
#include "ns_spmm.h"

namespace {
constexpr int Group = 32;
constexpr int Rows = 256 / Group;
constexpr int Regs = 8;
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
}
extern "C" void ns_spmm(int M, int N, int K, const int* rp, const int* ci,
                         const float* val, const float* B, float* C,
                         hipStream_t stream) {
    if (M <= 0 || N <= 0) return;
    const dim3 grid((size_t(M) + Rows - 1) / Rows,
                    (size_t(N) + Group * Regs - 1) / (Group * Regs));
    const dim3 block(Group, Rows);
    hipLaunchKernelGGL(csr_register_tile, grid, block, 0, stream,
                       M, N, rp, ci, val, B, C);
}
extern "C" void ns_spmm_fused_mask(int, int, int, const float*, const float*,
                                   const unsigned int*, float*, hipStream_t) {
    // Optional interface remains unimplemented, as in the original template.
}
