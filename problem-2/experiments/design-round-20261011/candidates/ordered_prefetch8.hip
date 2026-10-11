// EXPERIMENT: degree>=128 small aligned float4 ordered prefetch ring.
// Original implementation for this competition; register tiling, fp32.
// Shape/alignment dispatch combines independently measured paths:
// small aligned multiples-of-four: original vector4+p4;
// small scalar fallback: original 32-strided Regs2+p4;
// wide aligned multiples-of-four: two float4 accumulators, p1;
// other wide inputs: 32-lane cooperative CSR reads, strided Regs8, original p order.
// Each output consumes CSR terms in the original p order; no input caching.
#include <hip/hip_runtime.h>
#include <cstddef>
#include <cstdint>
#include "ns_spmm.h"

namespace {
constexpr int Group = 32;
constexpr int Rows = 8;

template<int Regs>
__global__ void csr_coop_wide8(
    int M, int N, const int* __restrict__ rp, const int* __restrict__ ci,
    const float* __restrict__ val, const float* __restrict__ B,
    float* __restrict__ C) {
    static_assert(Regs == 8, "wide cooperative kernel uses Regs8");
    const size_t row = size_t(blockIdx.x) * Rows + threadIdx.y;
    const int lane = int(threadIdx.x);
    const size_t first = size_t(blockIdx.y) * (Group * Regs) + lane;
    const bool valid_row = row < size_t(M);
    const int begin = valid_row ? rp[row] : 0;
    const int end = valid_row ? rp[row+1] : 0;
    float acc[Regs] = {};
    // Every lane in each logical group participates, including output tails.
    for (int base=begin; base<end; ) {
        const int count = end-base < Group ? end-base : Group;
        const bool active = lane<count;
        const int c = active ? ci[base+lane] : 0;
        const float w = active ? val[base+lane] : 0.f;
        for (int k=0;k<count;++k) {
            const int column = __shfl(c,k,Group);
            const float weight = __shfl(w,k,Group);
            const size_t b=size_t(column)*size_t(N);
            #pragma unroll
            for(int q=0;q<Regs;++q) {
                const size_t j=first+size_t(q)*Group;
                if(j<size_t(N)) acc[q]+=weight*B[b+j];
            }
        }
        base += count;
    }
    if (valid_row) {
        #pragma unroll
        for (int q=0; q<Regs; ++q) {
            const size_t j=first+size_t(q)*Group;
            if (j < size_t(N)) C[row*size_t(N)+j]=acc[q];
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
// A per-row register pipeline, not cross-row LDS staging. Every width-32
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

__global__ void csr_vector4_tile(
    int M, int N, const int* __restrict__ rp, const int* __restrict__ ci,
    const float* __restrict__ val, const float* __restrict__ B,
    float* __restrict__ C) {
    const size_t row = size_t(blockIdx.x) * Rows + threadIdx.y;
    const size_t j = (size_t(blockIdx.y) * Group + threadIdx.x) * 4;
    const bool valid_row = row < size_t(M);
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
    int p = begin;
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
// Wide scalar fallback only; all lanes participate in width-32 CSR broadcasts.
void launch_coop_wide8(int M, int N, const int* rp, const int* ci,
        const float* val, const float* B, float* C, hipStream_t stream) {
    const dim3 grid((size_t(M) + Rows - 1) / Rows,
                   (size_t(N) + Group * 8 - 1) / (Group * 8));
    const dim3 block(Group, Rows);
    hipLaunchKernelGGL((csr_coop_wide8<8>), grid, block, 0, stream,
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
    // Safe scalar paths: wide Regs8+p1 or small Regs2+p4, without vector alignment assumptions.
    if (N > 256) launch_coop_wide8(M, N, rp, ci, val, B, C, stream);
    else launch_registers<2>(M, N, rp, ci, val, B, C, stream);
    return;
}
extern "C" void ns_spmm_fused_mask(int, int, int, const float*, const float*,
                                   const unsigned int*, float*, hipStream_t) {
    // Optional interface remains unimplemented, as in the original template.
}
