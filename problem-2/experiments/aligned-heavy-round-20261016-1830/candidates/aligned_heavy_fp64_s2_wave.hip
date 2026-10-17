// EXPERIMENT R3: aligned-heavy two-segment in-wave guarded FP64.
// EXPERIMENT: wave64 scalar CSR aligned paths + guarded FP64 wide scalar split.
// Original implementation for this competition; register tiling, fp32.
// Shape/alignment dispatch combines independently measured paths:
// small aligned multiples-of-four: original vector4+p4;
// small scalar fallback: original 32-strided Regs2+p4;
// wide aligned multiples-of-four: two float4 accumulators, p1;
// other wide inputs: 32-lane cooperative CSR reads, strided Regs8, original p order.
// Each output consumes CSR terms in the original p order; no input caching.
// Experimental aligned N>=128 path: whole-wave row readfirstlane scalarization.
#include <hip/hip_runtime.h>
#include <cstddef>
#include <cstdint>
#include "ns_spmm.h"

namespace {
constexpr int Group = 32;
constexpr int Rows = 8;

// Experimental replacement only for the wide scalar fallback.
// This is a new kernel so the three retained official paths do not acquire LDS.
// All CTAs of this replacement still pay its static LDS allocation, even when
// the runtime degree test rejects splitting; this requires real-card auditing.
__device__ __forceinline__ void fp64_split_original_coop_row(
    int N, int begin, int end, size_t row, size_t first, bool valid_row,
    const int* __restrict__ ci, const float* __restrict__ val,
    const float* __restrict__ B, float* __restrict__ C) {
    const int lane = int(threadIdx.x);
    float acc[8] = {};
    for (int base = begin; base < end; ) {
        const int count = end - base < Group ? end - base : Group;
        const bool active = lane < count;
        const int c = active ? ci[base + lane] : 0;
        const float w = active ? val[base + lane] : 0.f;
        for (int k = 0; k < count; ++k) {
            const int column = __shfl(c, k, Group);
            const float weight = __shfl(w, k, Group);
            const size_t b = size_t(column) * size_t(N);
            #pragma unroll
            for (int q = 0; q < 8; ++q) {
                const size_t j = first + size_t(q) * Group;
                if (j < size_t(N)) acc[q] += weight * B[b + j];
            }
        }
        base += count;
    }
    if (valid_row) {
        #pragma unroll
        for (int q = 0; q < 8; ++q) {
            const size_t j = first + size_t(q) * Group;
            if (j < size_t(N)) C[row * size_t(N) + j] = acc[q];
        }
    }
}

__device__ __forceinline__ bool fp64_split_select_owner(
    const int* lengths, int& owner, int& maximum) {
    owner = 0;
    maximum = lengths[0];
    int second = 0;
    #pragma unroll
    for (int r = 1; r < Rows; ++r) {
        const int n = lengths[r];
        if (n > maximum) {
            second = maximum;
            maximum = n;
            owner = r;
        } else if (n > second) second = n;
    }
    return maximum >= 1024 && int64_t(maximum) >= int64_t(second) * 4;
}

template<int Regs>
__global__ void csr_fp64_heavy_wide8(
    int M, int N, const int* __restrict__ rp, const int* __restrict__ ci,
    const float* __restrict__ val, const float* __restrict__ B,
    float* __restrict__ C) {
    static_assert(Regs == 8, "experimental FP64 split uses Regs8");
    const size_t group_begin = size_t(blockIdx.x) * Rows;
    const size_t row = group_begin + threadIdx.y;
    const int lane = int(threadIdx.x);
    const size_t first = size_t(blockIdx.y) * (Group * Regs) + lane;
    const bool valid_row = row < size_t(M);
    const int begin = valid_row ? rp[row] : 0;
    const int end = valid_row ? rp[row + 1] : 0;
    __shared__ int lengths[Rows];
    __shared__ double partial[Regs][Rows][Group];
    // One conservative absolute sum covers this lane's eight output columns.
    // It is at least the absolute term sum needed for each individual output.
    __shared__ double absolute_sum[Rows][Group];

    // A CTA cannot contain a >=1024 row if its complete current nnz is <1024.
    // Whole-CTA rejection precedes the first barrier; no pointer/length cache.
    const size_t group_end = group_begin + Rows < size_t(M)
        ? group_begin + Rows : size_t(M);
    if (rp[group_end] - rp[group_begin] < 1024) {
        fp64_split_original_coop_row(N, begin, end, row, first, valid_row,
                                    ci, val, B, C);
        return;
    }
    if (lane == 0) lengths[threadIdx.y] = end - begin;
    __syncthreads();
    int owner = 0, maximum = 0;
    const bool split = fp64_split_select_owner(lengths, owner, maximum);
    if (!split) {
        fp64_split_original_coop_row(N, begin, end, row, first, valid_row,
                                    ci, val, B, C);
        return; // Uniform decision; this branch has no later barrier.
    }
    // Other seven row slots keep the original float32 CSR addition order.
    // Width-32 shuffles remain confined to a full logical row group.
    if (int(threadIdx.y) != owner)
        fp64_split_original_coop_row(N, begin, end, row, first, valid_row,
                                    ci, val, B, C);

    const size_t long_row = group_begin + size_t(owner);
    const int long_begin = rp[long_row];
    const int part_begin = int(size_t(long_begin)
        + size_t(maximum) * size_t(threadIdx.y) / Rows);
    const int part_end = int(size_t(long_begin)
        + size_t(maximum) * (size_t(threadIdx.y) + 1) / Rows);
    double acc[Regs] = {};
    double magnitude = 0.0;
    for (int base = part_begin; base < part_end; ) {
        const int count = part_end - base < Group ? part_end - base : Group;
        const bool active = lane < count;
        const int c = active ? ci[base + lane] : 0;
        const float w = active ? val[base + lane] : 0.f;
        for (int k = 0; k < count; ++k) {
            const int column = __shfl(c, k, Group);
            const float weight = __shfl(w, k, Group);
            const size_t b = size_t(column) * size_t(N);
            #pragma unroll
            for (int q = 0; q < Regs; ++q) {
                const size_t j = first + size_t(q) * Group;
                if (j < size_t(N)) {
                    // Convert both operands before multiplication. Products of
                    // finite float32 values are exact, normal, finite double.
                    const double product = double(weight) * double(B[b + j]);
                    acc[q] += product;
                    magnitude += __builtin_fabs(product);
                }
            }
        }
        base += count;
    }
    #pragma unroll
    for (int q = 0; q < Regs; ++q)
        partial[q][threadIdx.y][lane] = acc[q];
    absolute_sum[threadIdx.y][lane] = magnitude;
    // All 256 threads, including M tails and N tails, publish and arrive here.
    __syncthreads();
    if (int(threadIdx.y) != owner) return; // No subsequent CTA barrier.

    double magnitude_total = 0.0;
    #pragma unroll
    for (int segment = 0; segment < Rows; ++segment)
        magnitude_total += absolute_sum[segment][lane];
    // For degree<=INT_MAX, n*DBL_EPS<=4.77e-7. The factor four
    // conservatively covers both summation trees and the rounding of this
    // positive absolute-sum estimate (details in fp64-heavy-review.md).
    constexpr double DoubleEpsilon = 0x1p-52;
    constexpr double FloatUnitRoundoff = 0x1p-24;
    constexpr double FloatMinSubnormal = 0x1p-149;
    const double difference_bound =
        4.0 * DoubleEpsilon * double(maximum) * magnitude_total;
    bool recompute[Regs] = {};
    bool needs_recompute = false;
    #pragma unroll
    for (int q = 0; q < Regs; ++q) {
        const size_t j = first + size_t(q) * Group;
        if (j < size_t(N)) {
            double total = 0.0;
            #pragma unroll
            for (int segment = 0; segment < Rows; ++segment)
                total += partial[q][segment][lane];
            // Bound |float(split)-float(sequential double)|, including both
            // float32 roundings and subnormals. This absolute gate is stricter
            // than public atol=1e-3, so it needs no whole-matrix max norm.
            const double bound = difference_bound + FloatUnitRoundoff
                * (2.0 * __builtin_fabs(total) + difference_bound)
                + FloatMinSubnormal;
            if (bound <= 0.0005) {
                C[long_row * size_t(N) + j] = float(total);
            } else {
                recompute[q] = true;
                needs_recompute = true;
            }
        }
        acc[q] = 0.0;
    }
    if (needs_recompute) {
        // Rare cancellation/large-magnitude outputs use the checker's exact
        // original CSR p order in double, not the unsafe original fp32 split.
        // No shuffles here: the per-output decision may differ between lanes.
        const int long_end = long_begin + maximum;
        for (int p = long_begin; p < long_end; ++p) {
            const double weight = double(val[p]);
            const size_t b = size_t(ci[p]) * size_t(N);
            #pragma unroll
            for (int q = 0; q < Regs; ++q) {
                const size_t j = first + size_t(q) * Group;
                if (recompute[q]) acc[q] += weight * double(B[b + j]);
            }
        }
        #pragma unroll
        for (int q = 0; q < Regs; ++q) {
            const size_t j = first + size_t(q) * Group;
            if (recompute[q]) C[long_row * size_t(N) + j] = float(acc[q]);
        }
    }
}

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

// Experimental whole-wave row scalarization, with no value broadcast rewrite.
// Scalarizing only the known-uniform row lets the compiler propagate uniform
// CSR addresses naturally. All mathematical accumulation expressions stay intact.
__global__ void csr_wave64_scalar_vector4(
    int M, int N, const int* __restrict__ rp, const int* __restrict__ ci,
    const float* __restrict__ val, const float* __restrict__ B,
    float* __restrict__ C) {
    // blockDim.x=64: threadIdx.y is constant throughout each wave64.
    // Its maximum row is M+3 <= INT_MAX+3, so uint32_t preserves the index.
    const unsigned int row_index = blockIdx.x * 4u + threadIdx.y;
    const size_t row = size_t(__builtin_amdgcn_readfirstlane(row_index));
    if (row >= size_t(M)) return;
    const size_t j = (size_t(blockIdx.y) * 64 + threadIdx.x) * 4;
    if (j >= size_t(N)) return;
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

__global__ void csr_wave64_scalar_dual4(
    int M, int N, const int* __restrict__ rp, const int* __restrict__ ci,
    const float* __restrict__ val, const float* __restrict__ B,
    float* __restrict__ C) {
    // readfirstlane runs before column masking and never mixes two CSR rows.
    const unsigned int row_index = blockIdx.x * 4u + threadIdx.y;
    const size_t row = size_t(__builtin_amdgcn_readfirstlane(row_index));
    if (row >= size_t(M)) return;
    const size_t j0 = size_t(blockIdx.y) * 512 + size_t(threadIdx.x) * 4;
    const size_t j1 = j0 + 256;
    if (j0 >= size_t(N)) return;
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


__device__ __forceinline__ void aligned_heavy_wave_original_p4(
    size_t row, size_t j, int N, const int* __restrict__ rp,
    const int* __restrict__ ci, const float* __restrict__ val,
    const float* __restrict__ B, float* __restrict__ C) {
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
    hipLaunchKernelGGL((csr_fp64_heavy_wide8<8>), grid, block, 0, stream,
                       M, N, rp, ci, val, B, C);
}
extern "C" void ns_spmm(int M, int N, int K, const int* rp, const int* ci,
                         const float* val, const float* B, float* C, hipStream_t stream) {
    if (M <= 0 || N <= 0) return;
    const bool aligned = (reinterpret_cast<std::uintptr_t>(B) & 15u) == 0 &&
                         (reinterpret_cast<std::uintptr_t>(C) & 15u) == 0;
    if (N >= 128 && (N <= 256 || N >= 512) && N % 4 == 0 && aligned) {
        const dim3 block(64, 4);
        if (N <= 256) {
            const dim3 grid((size_t(M) + 3) / 4,
                           (size_t(N) + 255) / 256);
            hipLaunchKernelGGL(csr_aligned_heavy_fp64_s2_wave, grid, block, 0, stream,
                               M, N, rp, ci, val, B, C);
        } else {
            const dim3 grid((size_t(M) + 3) / 4,
                           (size_t(N) + 511) / 512);
            hipLaunchKernelGGL(csr_wave64_scalar_dual4, grid, block, 0, stream,
                               M, N, rp, ci, val, B, C);
        }
        return;
    }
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
