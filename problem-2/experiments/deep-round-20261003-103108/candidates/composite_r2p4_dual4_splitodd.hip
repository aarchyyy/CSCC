// Original implementation for this competition; register tiling, fp32.
// Shape/alignment dispatch combines independently measured paths:
// small aligned multiples-of-four: original vector4+p4;
// small scalar fallback: original 32-strided Regs2+p4;
// wide aligned multiples-of-four: two float4 accumulators, p1;
// other wide inputs: online CTA long-row split, Regs8 original p1 segments.
// Original p order except fixed-segment accumulation for exceptional wide rows; no input caching.
#include <hip/hip_runtime.h>
#include <cstddef>
#include <cstdint>
#include "ns_spmm.h"

namespace {
constexpr int Group = 32;
constexpr int Rows = 8;

// Read every row's current length per CTA. Ties cannot satisfy the 4x ratio.
// All threads derive the same decision only after the lengths barrier.
__device__ __forceinline__ bool select_wide_split_row(const int* lengths,
                                                      int& owner, int& maximum) {
    owner = 0;
    maximum = lengths[0];
    int second = 0;
    #pragma unroll
    for (int r = 1; r < Rows; ++r) {
        const int count = lengths[r];
        if (count > maximum) {
            second = maximum;
            maximum = count;
            owner = r;
        } else if (count > second) {
            second = count;
        }
    }
    return maximum >= 1024 && int64_t(maximum) >= int64_t(second) * 4;
}

template<int Regs>
__device__ __forceinline__ void accumulate_wide_scalar_original(
    int N, int begin, int end, size_t first,
    const int* __restrict__ ci, const float* __restrict__ val,
    const float* __restrict__ B, float (&acc)[Regs]) {
    for (int p = begin; p < end; ++p) {
        const float a = val[p];
        const size_t b = size_t(ci[p]) * size_t(N);
        #pragma unroll
        for (int q = 0; q < Regs; ++q) {
            const size_t j = first + q * Group;
            if (j < size_t(N)) acc[q] += a * B[b + j];
        }
    }
}

template<int Regs>
__global__ void csr_split_wide8(
    int M, int N, const int* __restrict__ rp, const int* __restrict__ ci,
    const float* __restrict__ val, const float* __restrict__ B,
    float* __restrict__ C) {
    static_assert(Regs == 8, "wide split kernel supports only Regs8");
    const size_t row = size_t(blockIdx.x) * Rows + threadIdx.y;
    const size_t first = size_t(blockIdx.y) * (Group * Regs) + threadIdx.x;
    const bool valid_row = row < size_t(M);
    const int begin = valid_row ? rp[row] : 0;
    const int end = valid_row ? rp[row + 1] : 0;
    __shared__ int lengths[Rows];
    // Contiguous lanes at a fixed output index avoid a stride-Regs LDS layout.
    __shared__ float partial[Regs][Rows][Group];
    if (threadIdx.x == 0) lengths[threadIdx.y] = end - begin;
    __syncthreads();
    int owner = 0, maximum = 0;
    const bool split = select_wide_split_row(lengths, owner, maximum);
    float acc[Regs] = {};
    // Nonexceptional blocks and all seven other rows retain original p order.
    if (valid_row && (!split || int(threadIdx.y) != owner)) {
        accumulate_wide_scalar_original<Regs>(N, begin, end, first, ci, val, B, acc);
        #pragma unroll
        for (int q = 0; q < Regs; ++q) {
            const size_t j = first + size_t(q) * Group;
            if (j < size_t(N)) C[row * size_t(N) + j] = acc[q];
        }
    }
    // This decision is identical for all CTA threads: no later barrier on this path.
    if (!split) return;
    const size_t long_row = size_t(blockIdx.x) * Rows + size_t(owner);
    const int long_begin = rp[long_row];
    // Positive maximum proves the selected owner is a valid, nonempty row.
    // Wide arithmetic and floor boundaries give eight contiguous disjoint segments.
    const int part_begin = int(size_t(long_begin) + size_t(maximum) * size_t(threadIdx.y) / Rows);
    const int part_end = int(size_t(long_begin) + size_t(maximum) * (size_t(threadIdx.y) + 1) / Rows);
    #pragma unroll
    for (int q = 0; q < Regs; ++q) acc[q] = 0.f;
    accumulate_wide_scalar_original<Regs>(N, part_begin, part_end, first, ci, val, B, acc);
    // Even output-tail and M-tail threads publish their partials and join the barrier.
    #pragma unroll
    for (int q = 0; q < Regs; ++q) partial[q][threadIdx.y][threadIdx.x] = acc[q];
    __syncthreads();
    if (int(threadIdx.y) == owner) {
        #pragma unroll
        for (int q = 0; q < Regs; ++q) {
            const size_t j = first + size_t(q) * Group;
            if (j < size_t(N)) {
                float total = 0.f;
                #pragma unroll
                for (int segment = 0; segment < Rows; ++segment)
                    total += partial[q][segment][threadIdx.x];
                C[long_row * size_t(N) + j] = total;
            }
        }
    }
}

template<int Regs>
__global__ void csr_register_tile(
    int M, int N, const int* __restrict__ rp, const int* __restrict__ ci,
    const float* __restrict__ val, const float* __restrict__ B,
    float* __restrict__ C) {
    const size_t row = size_t(blockIdx.x) * Rows + threadIdx.y;
    if (row >= size_t(M)) return;
    const size_t first = size_t(blockIdx.y) * (Group * Regs) + threadIdx.x;
    float acc[Regs] = {};
    if constexpr (Regs == 2) {
        const int end = rp[row + 1];
        int p = rp[row];
        // Preload 4 CSR items and their 2 strided dense values before accumulation.
        // Keep each output accumulator in the original CSR p addition order.
        for (; end - p >= 4; p += 4) {
            const float w0 = val[p];
            const float w1 = val[p + 1];
            const float w2 = val[p + 2];
            const float w3 = val[p + 3];
            const size_t b0 = size_t(ci[p]) * size_t(N);
            const size_t b1 = size_t(ci[p + 1]) * size_t(N);
            const size_t b2 = size_t(ci[p + 2]) * size_t(N);
            const size_t b3 = size_t(ci[p + 3]) * size_t(N);
            float dense0[Regs] = {};
            float dense1[Regs] = {};
            float dense2[Regs] = {};
            float dense3[Regs] = {};
            #pragma unroll
            for (int q = 0; q < Regs; ++q) {
                const size_t j = first + q * Group;
                if (j < size_t(N)) {
                    dense0[q] = B[b0 + j];
                    dense1[q] = B[b1 + j];
                    dense2[q] = B[b2 + j];
                    dense3[q] = B[b3 + j];
                }
            }
            #pragma unroll
            for (int q = 0; q < Regs; ++q) {
                const size_t j = first + q * Group;
                if (j < size_t(N)) {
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
            for (int q = 0; q < Regs; ++q) {
                const size_t j = first + q * Group;
                if (j < size_t(N)) acc[q] += a * B[b + j];
            }
        }
    } else {
        for (int p = rp[row]; p < rp[row + 1]; ++p) {
            const float a = val[p];
            const size_t b = size_t(ci[p]) * size_t(N);
            #pragma unroll
            for (int q = 0; q < Regs; ++q) {
                const size_t j = first + q * Group;
                if (j < size_t(N)) acc[q] += a * B[b + j];
            }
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

// Host dispatch guarantees aligned B/C and an N stride divisible by four.
// Each group is tested separately: every issued float4 is complete and aligned.
__global__ void csr_dual4_p1(
    int M, int N, const int* __restrict__ rp, const int* __restrict__ ci,
    const float* __restrict__ val, const float* __restrict__ B,
    float* __restrict__ C) {
    const size_t row = size_t(blockIdx.x) * Rows + threadIdx.y;
    const size_t j0 = size_t(blockIdx.y) * (Group * 8) + size_t(threadIdx.x) * 4;
    const size_t j1 = j0 + Group * 4;
    if (row >= size_t(M) || j0 >= size_t(N)) return;
    const bool valid1 = j1 < size_t(N);
    float4 acc0{0.f, 0.f, 0.f, 0.f};
    float4 acc1{0.f, 0.f, 0.f, 0.f};
    const int end = rp[row + 1];
    int p = rp[row];
    for (; p < end; ++p) {
        const float w0 = val[p];
        const size_t b0 = size_t(ci[p]) * size_t(N);
        {
            const float4 d0 = *reinterpret_cast<const float4*>(B + b0 + j0);
            if (valid1) {
                const float4 d1 = *reinterpret_cast<const float4*>(B + b0 + j1);
                acc0.x += w0 * d0.x;
                acc0.y += w0 * d0.y;
                acc0.z += w0 * d0.z;
                acc0.w += w0 * d0.w;
                acc1.x += w0 * d1.x;
                acc1.y += w0 * d1.y;
                acc1.z += w0 * d1.z;
                acc1.w += w0 * d1.w;
            } else {
                acc0.x += w0 * d0.x;
                acc0.y += w0 * d0.y;
                acc0.z += w0 * d0.z;
                acc0.w += w0 * d0.w;
            }
        }
    }
    *reinterpret_cast<float4*>(C + row * size_t(N) + j0) = acc0;
    if (valid1) *reinterpret_cast<float4*>(C + row * size_t(N) + j1) = acc1;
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
void launch_dual4(int M, int N, const int* rp, const int* ci,
        const float* val, const float* B, float* C, hipStream_t stream) {
    const dim3 grid((size_t(M) + Rows - 1) / Rows,
                   (size_t(N) + 256 - 1) / 256);
    const dim3 block(Group, Rows);
    hipLaunchKernelGGL(csr_dual4_p1, grid, block, 0, stream,
                       M, N, rp, ci, val, B, C);
}
// Only the wide scalar fallback calls this one-kernel online split path.
void launch_split_wide8(int M, int N, const int* rp, const int* ci,
        const float* val, const float* B, float* C, hipStream_t stream) {
    const dim3 grid((size_t(M) + Rows - 1) / Rows,
                   (size_t(N) + Group * 8 - 1) / (Group * 8));
    const dim3 block(Group, Rows);
    hipLaunchKernelGGL((csr_split_wide8<8>), grid, block, 0, stream,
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
    if (N > 256 && N % 4 == 0 && aligned) {
        launch_dual4(M, N, rp, ci, val, B, C, stream);
        return;
    }
    // Wide scalar fallback classifies this CTA; small fallback remains Regs2+p4.
    if (N > 256) launch_split_wide8(M, N, rp, ci, val, B, C, stream);
    else launch_registers<2>(M, N, rp, ci, val, B, C, stream);
    return;
}
extern "C" void ns_spmm_fused_mask(int, int, int, const float*, const float*,
                                   const unsigned int*, float*, hipStream_t) {
    // Optional interface remains unimplemented, as in the original template.
}
