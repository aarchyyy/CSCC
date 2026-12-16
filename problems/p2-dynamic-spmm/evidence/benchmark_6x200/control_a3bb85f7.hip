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

typedef float float4_v __attribute__((ext_vector_type(4)));

__device__ __forceinline__ void store_nt(float* ptr, float4 val) {
    float4_v v = {val.x, val.y, val.z, val.w};
    __builtin_nontemporal_store(v, reinterpret_cast<float4_v*>(ptr));
    return;
}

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
    return;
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
        const size_t j0 = first;
        const size_t j1 = first + Group;
        const bool valid0 = j0 < size_t(N);
        const bool valid1 = j1 < size_t(N);
        if (valid0) {
            for (; end - p >= 4; p += 4) {
                const float w0 = val[p];
                const size_t b0 = size_t(ci[p]) * size_t(N);
                acc[0] += w0 * B[b0 + j0];
                if (valid1) acc[1] += w0 * B[b0 + j1];

                const float w1 = val[p + 1];
                const size_t b1 = size_t(ci[p + 1]) * size_t(N);
                acc[0] += w1 * B[b1 + j0];
                if (valid1) acc[1] += w1 * B[b1 + j1];

                const float w2 = val[p + 2];
                const size_t b2 = size_t(ci[p + 2]) * size_t(N);
                acc[0] += w2 * B[b2 + j0];
                if (valid1) acc[1] += w2 * B[b2 + j1];

                const float w3 = val[p + 3];
                const size_t b3 = size_t(ci[p + 3]) * size_t(N);
                acc[0] += w3 * B[b3 + j0];
                if (valid1) acc[1] += w3 * B[b3 + j1];
            }
            for (; p < end; ++p) {
                const float a = val[p];
                const size_t b = size_t(ci[p]) * size_t(N);
                acc[0] += a * B[b + j0];
                if (valid1) acc[1] += a * B[b + j1];
            }
        }
        if (valid0) C[row * size_t(N) + j0] = acc[0];
        if (valid1) C[row * size_t(N) + j1] = acc[1];
        return;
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
        const size_t b0 = size_t(ci[p]) * size_t(N);
        const float4 d0 = *reinterpret_cast<const float4*>(B + b0 + j);
        acc.x += w0 * d0.x;
        acc.y += w0 * d0.y;
        acc.z += w0 * d0.z;
        acc.w += w0 * d0.w;

        const size_t b1 = size_t(ci[p + 1]) * size_t(N);
        const float4 d1 = *reinterpret_cast<const float4*>(B + b1 + j);
        acc.x += w1 * d1.x;
        acc.y += w1 * d1.y;
        acc.z += w1 * d1.z;
        acc.w += w1 * d1.w;

        const size_t b2 = size_t(ci[p + 2]) * size_t(N);
        const float4 d2 = *reinterpret_cast<const float4*>(B + b2 + j);
        acc.x += w2 * d2.x;
        acc.y += w2 * d2.y;
        acc.z += w2 * d2.z;
        acc.w += w2 * d2.w;

        const size_t b3 = size_t(ci[p + 3]) * size_t(N);
        const float4 d3 = *reinterpret_cast<const float4*>(B + b3 + j);
        acc.x += w3 * d3.x;
        acc.y += w3 * d3.y;
        acc.z += w3 * d3.z;
        acc.w += w3 * d3.w;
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
    store_nt(C + row * size_t(N) + j, acc);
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
    if (valid1) {
        for (; end - p >= 4; p += 4) {
            const float w0 = val[p];
            const float w1 = val[p + 1];
            const float w2 = val[p + 2];
            const float w3 = val[p + 3];

            const size_t b0 = size_t(ci[p]) * size_t(N);
            const float4 d0_0 = *reinterpret_cast<const float4*>(B + b0 + j0);
            const float4 d0_1 = *reinterpret_cast<const float4*>(B + b0 + j1);
            acc0.x += w0 * d0_0.x;
            acc0.y += w0 * d0_0.y;
            acc0.z += w0 * d0_0.z;
            acc0.w += w0 * d0_0.w;
            acc1.x += w0 * d0_1.x;
            acc1.y += w0 * d0_1.y;
            acc1.z += w0 * d0_1.z;
            acc1.w += w0 * d0_1.w;

            const size_t b1 = size_t(ci[p + 1]) * size_t(N);
            const float4 d1_0 = *reinterpret_cast<const float4*>(B + b1 + j0);
            const float4 d1_1 = *reinterpret_cast<const float4*>(B + b1 + j1);
            acc0.x += w1 * d1_0.x;
            acc0.y += w1 * d1_0.y;
            acc0.z += w1 * d1_0.z;
            acc0.w += w1 * d1_0.w;
            acc1.x += w1 * d1_1.x;
            acc1.y += w1 * d1_1.y;
            acc1.z += w1 * d1_1.z;
            acc1.w += w1 * d1_1.w;

            const size_t b2 = size_t(ci[p + 2]) * size_t(N);
            const float4 d2_0 = *reinterpret_cast<const float4*>(B + b2 + j0);
            const float4 d2_1 = *reinterpret_cast<const float4*>(B + b2 + j1);
            acc0.x += w2 * d2_0.x;
            acc0.y += w2 * d2_0.y;
            acc0.z += w2 * d2_0.z;
            acc0.w += w2 * d2_0.w;
            acc1.x += w2 * d2_1.x;
            acc1.y += w2 * d2_1.y;
            acc1.z += w2 * d2_1.z;
            acc1.w += w2 * d2_1.w;

            const size_t b3 = size_t(ci[p + 3]) * size_t(N);
            const float4 d3_0 = *reinterpret_cast<const float4*>(B + b3 + j0);
            const float4 d3_1 = *reinterpret_cast<const float4*>(B + b3 + j1);
            acc0.x += w3 * d3_0.x;
            acc0.y += w3 * d3_0.y;
            acc0.z += w3 * d3_0.z;
            acc0.w += w3 * d3_0.w;
            acc1.x += w3 * d3_1.x;
            acc1.y += w3 * d3_1.y;
            acc1.z += w3 * d3_1.z;
            acc1.w += w3 * d3_1.w;
        }
        for (; p < end; ++p) {
            const float w0 = val[p];
            const size_t b0 = size_t(ci[p]) * size_t(N);
            const float4 d0 = *reinterpret_cast<const float4*>(B + b0 + j0);
            const float4 d1 = *reinterpret_cast<const float4*>(B + b0 + j1);
            acc0.x += w0 * d0.x;
            acc0.y += w0 * d0.y;
            acc0.z += w0 * d0.z;
            acc0.w += w0 * d0.w;
            acc1.x += w0 * d1.x;
            acc1.y += w0 * d1.y;
            acc1.z += w0 * d1.z;
            acc1.w += w0 * d1.w;
        }
    } else {
        for (; end - p >= 4; p += 4) {
            const float w0 = val[p];
            const float w1 = val[p + 1];
            const float w2 = val[p + 2];
            const float w3 = val[p + 3];

            const size_t b0 = size_t(ci[p]) * size_t(N);
            const float4 d0 = *reinterpret_cast<const float4*>(B + b0 + j0);
            acc0.x += w0 * d0.x;
            acc0.y += w0 * d0.y;
            acc0.z += w0 * d0.z;
            acc0.w += w0 * d0.w;

            const size_t b1 = size_t(ci[p + 1]) * size_t(N);
            const float4 d1 = *reinterpret_cast<const float4*>(B + b1 + j0);
            acc0.x += w1 * d1.x;
            acc0.y += w1 * d1.y;
            acc0.z += w1 * d1.z;
            acc0.w += w1 * d1.w;

            const size_t b2 = size_t(ci[p + 2]) * size_t(N);
            const float4 d2 = *reinterpret_cast<const float4*>(B + b2 + j0);
            acc0.x += w2 * d2.x;
            acc0.y += w2 * d2.y;
            acc0.z += w2 * d2.z;
            acc0.w += w2 * d2.w;

            const size_t b3 = size_t(ci[p + 3]) * size_t(N);
            const float4 d3 = *reinterpret_cast<const float4*>(B + b3 + j0);
            acc0.x += w3 * d3.x;
            acc0.y += w3 * d3.y;
            acc0.z += w3 * d3.z;
            acc0.w += w3 * d3.w;
        }
        for (; p < end; ++p) {
            const float w0 = val[p];
            const size_t b0 = size_t(ci[p]) * size_t(N);
            const float4 d0 = *reinterpret_cast<const float4*>(B + b0 + j0);
            acc0.x += w0 * d0.x;
            acc0.y += w0 * d0.y;
            acc0.z += w0 * d0.z;
            acc0.w += w0 * d0.w;
        }
    }
    store_nt(C + row * size_t(N) + j0, acc0);
    if (valid1) store_nt(C + row * size_t(N) + j1, acc1);
}

__device__ __forceinline__ float4 vector4_original_p4(
    int N, int begin, int end, size_t j, const int* __restrict__ ci,
    const float* __restrict__ val, const float* __restrict__ B, float4 acc) {
    int p = begin;
    for (; end - p >= 16; p += 16) {
        const float w0 = val[p], w1 = val[p + 1], w2 = val[p + 2], w3 = val[p + 3];
        const float w4 = val[p + 4], w5 = val[p + 5], w6 = val[p + 6], w7 = val[p + 7];
        const float w8 = val[p + 8], w9 = val[p + 9], w10 = val[p + 10], w11 = val[p + 11];
        const float w12 = val[p + 12], w13 = val[p + 13], w14 = val[p + 14], w15 = val[p + 15];

        const size_t b0 = size_t(ci[p]) * size_t(N);
        const size_t b1 = size_t(ci[p + 1]) * size_t(N);
        const size_t b2 = size_t(ci[p + 2]) * size_t(N);
        const size_t b3 = size_t(ci[p + 3]) * size_t(N);
        const size_t b4 = size_t(ci[p + 4]) * size_t(N);
        const size_t b5 = size_t(ci[p + 5]) * size_t(N);
        const size_t b6 = size_t(ci[p + 6]) * size_t(N);
        const size_t b7 = size_t(ci[p + 7]) * size_t(N);
        const size_t b8 = size_t(ci[p + 8]) * size_t(N);
        const size_t b9 = size_t(ci[p + 9]) * size_t(N);
        const size_t b10 = size_t(ci[p + 10]) * size_t(N);
        const size_t b11 = size_t(ci[p + 11]) * size_t(N);
        const size_t b12 = size_t(ci[p + 12]) * size_t(N);
        const size_t b13 = size_t(ci[p + 13]) * size_t(N);
        const size_t b14 = size_t(ci[p + 14]) * size_t(N);
        const size_t b15 = size_t(ci[p + 15]) * size_t(N);

        const float4 d0 = *reinterpret_cast<const float4*>(B + b0 + j);
        const float4 d1 = *reinterpret_cast<const float4*>(B + b1 + j);
        const float4 d2 = *reinterpret_cast<const float4*>(B + b2 + j);
        const float4 d3 = *reinterpret_cast<const float4*>(B + b3 + j);
        const float4 d4 = *reinterpret_cast<const float4*>(B + b4 + j);
        const float4 d5 = *reinterpret_cast<const float4*>(B + b5 + j);
        const float4 d6 = *reinterpret_cast<const float4*>(B + b6 + j);
        const float4 d7 = *reinterpret_cast<const float4*>(B + b7 + j);
        const float4 d8 = *reinterpret_cast<const float4*>(B + b8 + j);
        const float4 d9 = *reinterpret_cast<const float4*>(B + b9 + j);
        const float4 d10 = *reinterpret_cast<const float4*>(B + b10 + j);
        const float4 d11 = *reinterpret_cast<const float4*>(B + b11 + j);
        const float4 d12 = *reinterpret_cast<const float4*>(B + b12 + j);
        const float4 d13 = *reinterpret_cast<const float4*>(B + b13 + j);
        const float4 d14 = *reinterpret_cast<const float4*>(B + b14 + j);
        const float4 d15 = *reinterpret_cast<const float4*>(B + b15 + j);

        acc.x += w0 * d0.x; acc.y += w0 * d0.y; acc.z += w0 * d0.z; acc.w += w0 * d0.w;
        acc.x += w1 * d1.x; acc.y += w1 * d1.y; acc.z += w1 * d1.z; acc.w += w1 * d1.w;
        acc.x += w2 * d2.x; acc.y += w2 * d2.y; acc.z += w2 * d2.z; acc.w += w2 * d2.w;
        acc.x += w3 * d3.x; acc.y += w3 * d3.y; acc.z += w3 * d3.z; acc.w += w3 * d3.w;
        acc.x += w4 * d4.x; acc.y += w4 * d4.y; acc.z += w4 * d4.z; acc.w += w4 * d4.w;
        acc.x += w5 * d5.x; acc.y += w5 * d5.y; acc.z += w5 * d5.z; acc.w += w5 * d5.w;
        acc.x += w6 * d6.x; acc.y += w6 * d6.y; acc.z += w6 * d6.z; acc.w += w6 * d6.w;
        acc.x += w7 * d7.x; acc.y += w7 * d7.y; acc.z += w7 * d7.z; acc.w += w7 * d7.w;
        acc.x += w8 * d8.x; acc.y += w8 * d8.y; acc.z += w8 * d8.z; acc.w += w8 * d8.w;
        acc.x += w9 * d9.x; acc.y += w9 * d9.y; acc.z += w9 * d9.z; acc.w += w9 * d9.w;
        acc.x += w10 * d10.x; acc.y += w10 * d10.y; acc.z += w10 * d10.z; acc.w += w10 * d10.w;
        acc.x += w11 * d11.x; acc.y += w11 * d11.y; acc.z += w11 * d11.z; acc.w += w11 * d11.w;
        acc.x += w12 * d12.x; acc.y += w12 * d12.y; acc.z += w12 * d12.z; acc.w += w12 * d12.w;
        acc.x += w13 * d13.x; acc.y += w13 * d13.y; acc.z += w13 * d13.z; acc.w += w13 * d13.w;
        acc.x += w14 * d14.x; acc.y += w14 * d14.y; acc.z += w14 * d14.z; acc.w += w14 * d14.w;
        acc.x += w15 * d15.x; acc.y += w15 * d15.y; acc.z += w15 * d15.z; acc.w += w15 * d15.w;
    }
    for (; end - p >= 4; p += 4) {
        const float w0 = val[p], w1 = val[p + 1], w2 = val[p + 2], w3 = val[p + 3];
        const size_t b0 = size_t(ci[p]) * size_t(N);
        const size_t b1 = size_t(ci[p + 1]) * size_t(N);
        const size_t b2 = size_t(ci[p + 2]) * size_t(N);
        const size_t b3 = size_t(ci[p + 3]) * size_t(N);
        const float4 d0 = *reinterpret_cast<const float4*>(B + b0 + j);
        const float4 d1 = *reinterpret_cast<const float4*>(B + b1 + j);
        const float4 d2 = *reinterpret_cast<const float4*>(B + b2 + j);
        const float4 d3 = *reinterpret_cast<const float4*>(B + b3 + j);
        acc.x += w0 * d0.x; acc.y += w0 * d0.y; acc.z += w0 * d0.z; acc.w += w0 * d0.w;
        acc.x += w1 * d1.x; acc.y += w1 * d1.y; acc.z += w1 * d1.z; acc.w += w1 * d1.w;
        acc.x += w2 * d2.x; acc.y += w2 * d2.y; acc.z += w2 * d2.z; acc.w += w2 * d2.w;
        acc.x += w3 * d3.x; acc.y += w3 * d3.y; acc.z += w3 * d3.z; acc.w += w3 * d3.w;
    }
    for (; p < end; ++p) {
        const float a = val[p];
        const size_t b = size_t(ci[p]) * size_t(N);
        const float4 dense = *reinterpret_cast<const float4*>(B + b + j);
        acc.x += a * dense.x; acc.y += a * dense.y;
        acc.z += a * dense.z; acc.w += a * dense.w;
    }
    return acc;
}

__global__ void csr_wave64_scalar_vector4(
    int M, int N, const int* __restrict__ rp, const int* __restrict__ ci,
    const float* __restrict__ val, const float* __restrict__ B,
    float* __restrict__ C) {
    const size_t j = (size_t(blockIdx.y) * 64u + size_t(threadIdx.x)) * 4u;
    if (j >= size_t(N)) return;

    const unsigned int cta_x = __builtin_amdgcn_readfirstlane(blockIdx.x);
    const unsigned int wy = __builtin_amdgcn_readfirstlane(threadIdx.y);

    // 1. 聚簇重行跨步负载均衡分支 (针对 longtail / wmh22 / clustered617/701)
    // 仅当首行度 >= 256 且 >= 4 倍全表平均度，且首两行非块共享列时触发
    bool use_strided = false;
    if (M >= 64) {
        const int r0 = rp[0], r1 = rp[1];
        const int deg0 = r1 - r0;
        if (deg0 >= 256) {
            const int r2 = rp[2], rM = rp[M];
            const int deg1 = r2 - r1;
            const int total_nnz = rM - r0;
            if (int64_t(deg0) * int64_t(M) >= 4 * int64_t(total_nnz)) {
                const bool head_block = (deg0 == deg1 && deg0 >= 4 && ci[r0] == ci[r1]);
                use_strided = !head_block;
            }
        }
    }

    // Experimental cooperative dot-product splitting for online-detected clustered heavy rows.
    if (use_strided && (N % 256 == 0)) {
        __shared__ double parts[4][64][4];
        const size_t groups = size_t(M) / 4u;
        const size_t own_row = size_t(cta_x) < groups ? size_t(wy) * groups + cta_x : 4u * groups + wy;
        if (own_row < size_t(M) && rp[own_row + 1] - rp[own_row] < 256) {
            double x=0, y=0, z=0, w=0;
            for(int p=rp[own_row]; p<rp[own_row+1]; ++p) {
                const double v=double(val[p]);
                const float4 d=*reinterpret_cast<const float4*>(B+size_t(ci[p])*size_t(N)+j);
                x+=v*double(d.x);y+=v*double(d.y);z+=v*double(d.z);w+=v*double(d.w);
            }
            float4 own{float(x),float(y),float(z),float(w)};
            store_nt(C + own_row * size_t(N) + j, own);
        }
        for (unsigned r = 0; r < 4; ++r) {
            const size_t row = size_t(cta_x) < groups ? size_t(r) * groups + cta_x : 4u * groups + r;
            if (row >= size_t(M)) continue;
            const int begin = rp[row], end = rp[row + 1];
            if (end - begin < 256) continue;
            const int b = begin + int(int64_t(end - begin) * wy / 4);
            const int e = begin + int(int64_t(end - begin) * (wy + 1) / 4);
            double x=0, y=0, z=0, w=0;
            int p=b;
            for (;e-p>=3;p+=3) {
                const double v0=double(val[p+0]);
                const float4 d0=*reinterpret_cast<const float4*>(B+size_t(ci[p+0])*size_t(N)+j);
                const double v1=double(val[p+1]);
                const float4 d1=*reinterpret_cast<const float4*>(B+size_t(ci[p+1])*size_t(N)+j);
                const double v2=double(val[p+2]);
                const float4 d2=*reinterpret_cast<const float4*>(B+size_t(ci[p+2])*size_t(N)+j);
                x+=v0*double(d0.x); y+=v0*double(d0.y); z+=v0*double(d0.z); w+=v0*double(d0.w);
                x+=v1*double(d1.x); y+=v1*double(d1.y); z+=v1*double(d1.z); w+=v1*double(d1.w);
                x+=v2*double(d2.x); y+=v2*double(d2.y); z+=v2*double(d2.z); w+=v2*double(d2.w);
            }
            for (;p<e;++p) {
                const double v=double(val[p]);
                const float4 d=*reinterpret_cast<const float4*>(B+size_t(ci[p])*size_t(N)+j);
                x+=v*double(d.x);y+=v*double(d.y);z+=v*double(d.z);w+=v*double(d.w);
            }
            parts[wy][threadIdx.x][0]=x; parts[wy][threadIdx.x][1]=y;
            parts[wy][threadIdx.x][2]=z; parts[wy][threadIdx.x][3]=w;
            __syncthreads();
            if (wy == 0) {
                float4 out;
                out.x=float(parts[0][threadIdx.x][0]+parts[1][threadIdx.x][0]+parts[2][threadIdx.x][0]+parts[3][threadIdx.x][0]);
                out.y=float(parts[0][threadIdx.x][1]+parts[1][threadIdx.x][1]+parts[2][threadIdx.x][1]+parts[3][threadIdx.x][1]);
                out.z=float(parts[0][threadIdx.x][2]+parts[1][threadIdx.x][2]+parts[2][threadIdx.x][2]+parts[3][threadIdx.x][2]);
                out.w=float(parts[0][threadIdx.x][3]+parts[1][threadIdx.x][3]+parts[2][threadIdx.x][3]+parts[3][threadIdx.x][3]);
                store_nt(C + row * size_t(N) + j, out);
            }
            __syncthreads();
        }
        return;
    }

    // 2. 邻接双行块结构检测 (针对 block_1024x1024x256_d25 等块稀疏矩阵)
    const size_t pair_base = size_t(cta_x) * 4u + size_t(wy & 2u);
    bool near = false;
    int ab = 0, ae = 0, a1e = 0;
    if (!use_strided && pair_base + 1u < size_t(M)) {
        ab = rp[pair_base];
        ae = rp[pair_base + 1u];
        a1e = rp[pair_base + 2u];
        if (ae - ab >= 4 && ae - ab == a1e - ae) {
            near = (ci[ab] == ci[ae]) && (ci[ab + 1] == ci[ae + 1]) &&
                   (ci[ab + 2] == ci[ae + 2]) && (ci[ab + 3] == ci[ae + 3]);
        }
    }

    // 3. 非块稀疏普通矩阵 (uniform / dynamic / strided 等)：1 Wave = 1 Row
    if (!near) {
        size_t row;
        int row_begin, row_end;
        if (use_strided) {
            const size_t G_full = size_t(M) / 4u;
            row = (size_t(cta_x) < G_full)
                ? (size_t(wy) * G_full + size_t(cta_x))
                : (4u * G_full + size_t(wy));
            if (row >= size_t(M)) return;
            row_begin = rp[row];
            row_end = rp[row + 1u];
        } else {
            row = pair_base + size_t(wy & 1u);
            if (row >= size_t(M)) return;
            if (row + 1u < size_t(M) && pair_base + 1u < size_t(M)) {
                row_begin = ((wy & 1u) == 0u) ? ab : ae;
                row_end = ((wy & 1u) == 0u) ? ae : a1e;
            } else {
                row_begin = rp[row];
                row_end = rp[row + 1u];
            }
        }
        float4 acc{0.f, 0.f, 0.f, 0.f};
        acc = vector4_original_p4(N, row_begin, row_end, j, ci, val, B, acc);
        store_nt(C + row * size_t(N) + j, acc);
        return;
    }

    // 4. 块稀疏双行寄存器合并路径 (near == true)：奇数 Wave 立即退出释放槽位，偶数 Wave 合并计算两行
    if ((wy & 1u) != 0u) return;

    const size_t row0 = pair_base;
    const size_t row1 = pair_base + 1u;
    const int begin0 = rp[row0], end0 = rp[row0 + 1u];
    const int begin1 = end0, end1 = rp[row1 + 1u];
    int p0 = begin0, p1 = begin1;
    float4 acc0{0.f, 0.f, 0.f, 0.f};
    float4 acc1{0.f, 0.f, 0.f, 0.f};
    bool mismatch = false;

    for (; end0 - p0 >= 4; p0 += 4, p1 += 4) {
        const int c0 = ci[p0], c1 = ci[p0 + 1];
        const int c2 = ci[p0 + 2], c3 = ci[p0 + 3];
        if (c0 != ci[p1] || c1 != ci[p1 + 1] ||
            c2 != ci[p1 + 2] || c3 != ci[p1 + 3]) {
            mismatch = true;
            break;
        }
        const float w00 = val[p0], w01 = val[p0 + 1];
        const float w02 = val[p0 + 2], w03 = val[p0 + 3];
        const float w10 = val[p1], w11 = val[p1 + 1];
        const float w12 = val[p1 + 2], w13 = val[p1 + 3];
        const float4 d0 = *reinterpret_cast<const float4*>(B + size_t(c0) * size_t(N) + j);
        const float4 d1 = *reinterpret_cast<const float4*>(B + size_t(c1) * size_t(N) + j);
        const float4 d2 = *reinterpret_cast<const float4*>(B + size_t(c2) * size_t(N) + j);
        const float4 d3 = *reinterpret_cast<const float4*>(B + size_t(c3) * size_t(N) + j);
        acc0.x += w00 * d0.x; acc0.y += w00 * d0.y; acc0.z += w00 * d0.z; acc0.w += w00 * d0.w;
        acc1.x += w10 * d0.x; acc1.y += w10 * d0.y; acc1.z += w10 * d0.z; acc1.w += w10 * d0.w;
        acc0.x += w01 * d1.x; acc0.y += w01 * d1.y; acc0.z += w01 * d1.z; acc0.w += w01 * d1.w;
        acc1.x += w11 * d1.x; acc1.y += w11 * d1.y; acc1.z += w11 * d1.z; acc1.w += w11 * d1.w;
        acc0.x += w02 * d2.x; acc0.y += w02 * d2.y; acc0.z += w02 * d2.z; acc0.w += w02 * d2.w;
        acc1.x += w12 * d2.x; acc1.y += w12 * d2.y; acc1.z += w12 * d2.z; acc1.w += w12 * d2.w;
        acc0.x += w03 * d3.x; acc0.y += w03 * d3.y; acc0.z += w03 * d3.z; acc0.w += w03 * d3.w;
        acc1.x += w13 * d3.x; acc1.y += w13 * d3.y; acc1.z += w13 * d3.z; acc1.w += w13 * d3.w;
    }
    if (!mismatch) {
        for (; p0 < end0; ++p0, ++p1) {
            const int column = ci[p0];
            if (column != ci[p1]) { mismatch = true; break; }
            const float w0 = val[p0], w1 = val[p1];
            const float4 dense = *reinterpret_cast<const float4*>(B + size_t(column) * size_t(N) + j);
            acc0.x += w0 * dense.x; acc0.y += w0 * dense.y; acc0.z += w0 * dense.z; acc0.w += w0 * dense.w;
            acc1.x += w1 * dense.x; acc1.y += w1 * dense.y; acc1.z += w1 * dense.z; acc1.w += w1 * dense.w;
        }
    }
    if (mismatch) {
        #pragma unroll 1
        for (; p0 < end0; ++p0) {
            const float w = val[p0];
            const float4 dense = *reinterpret_cast<const float4*>(B + size_t(ci[p0]) * size_t(N) + j);
            acc0.x += w * dense.x; acc0.y += w * dense.y; acc0.z += w * dense.z; acc0.w += w * dense.w;
        }
        store_nt(C + row0 * size_t(N) + j, acc0);
        #pragma unroll 1
        for (; p1 < end1; ++p1) {
            const float w = val[p1];
            const float4 dense = *reinterpret_cast<const float4*>(B + size_t(ci[p1]) * size_t(N) + j);
            acc1.x += w * dense.x; acc1.y += w * dense.y; acc1.z += w * dense.z; acc1.w += w * dense.w;
        }
        store_nt(C + row1 * size_t(N) + j, acc1);
        return;
    }
    store_nt(C + row0 * size_t(N) + j, acc0);
    store_nt(C + row1 * size_t(N) + j, acc1);
}


__global__ void csr_wave64_scalar_vector4_small(
    int M, int N, const int* __restrict__ rp, const int* __restrict__ ci,
    const float* __restrict__ val, const float* __restrict__ B,
    float* __restrict__ C) {
    const size_t j = (size_t(blockIdx.y) * 64u + size_t(threadIdx.x)) * 4u;
    if (j >= size_t(N)) return;

    const unsigned int cta_x = __builtin_amdgcn_readfirstlane(blockIdx.x);
    const unsigned int wy = __builtin_amdgcn_readfirstlane(threadIdx.y);

    // 1. 聚簇重行跨步负载均衡分支 (针对 longtail / wmh22 / clustered617/701)
    // 仅当首行度 >= 256 且 >= 4 倍全表平均度，且首两行非块共享列时触发
    bool use_strided = false;
    if (M >= 64) {
        const int r0 = rp[0], r1 = rp[1];
        const int deg0 = r1 - r0;
        if (deg0 >= 256) {
            const int r2 = rp[2], rM = rp[M];
            const int deg1 = r2 - r1;
            const int total_nnz = rM - r0;
            if (int64_t(deg0) * int64_t(M) >= 4 * int64_t(total_nnz)) {
                const bool head_block = (deg0 == deg1 && deg0 >= 4 && ci[r0] == ci[r1]);
                use_strided = !head_block;
            }
        }
    }

    // Experimental cooperative dot-product splitting for online-detected clustered heavy rows.
    if (use_strided && (N % 256 == 0)) {
        __shared__ double parts[4][64][4];
        const size_t groups = size_t(M) / 4u;
        const size_t own_row = size_t(cta_x) < groups ? size_t(wy) * groups + cta_x : 4u * groups + wy;
        if (own_row < size_t(M) && rp[own_row + 1] - rp[own_row] < 256) {
            double x=0, y=0, z=0, w=0;
            for(int p=rp[own_row]; p<rp[own_row+1]; ++p) {
                const double v=double(val[p]);
                const float4 d=*reinterpret_cast<const float4*>(B+size_t(ci[p])*size_t(N)+j);
                x+=v*double(d.x);y+=v*double(d.y);z+=v*double(d.z);w+=v*double(d.w);
            }
            float4 own{float(x),float(y),float(z),float(w)};
            store_nt(C + own_row * size_t(N) + j, own);
        }
        for (unsigned r = 0; r < 4; ++r) {
            const size_t row = size_t(cta_x) < groups ? size_t(r) * groups + cta_x : 4u * groups + r;
            if (row >= size_t(M)) continue;
            const int begin = rp[row], end = rp[row + 1];
            if (end - begin < 256) continue;
            const int b = begin + int(int64_t(end - begin) * wy / 4);
            const int e = begin + int(int64_t(end - begin) * (wy + 1) / 4);
            double x=0, y=0, z=0, w=0;
            int p=b;
            for (;e-p>=5;p+=5) {
                const double v0=double(val[p+0]);
                const float4 d0=*reinterpret_cast<const float4*>(B+size_t(ci[p+0])*size_t(N)+j);
                const double v1=double(val[p+1]);
                const float4 d1=*reinterpret_cast<const float4*>(B+size_t(ci[p+1])*size_t(N)+j);
                const double v2=double(val[p+2]);
                const float4 d2=*reinterpret_cast<const float4*>(B+size_t(ci[p+2])*size_t(N)+j);
                const double v3=double(val[p+3]);
                const float4 d3=*reinterpret_cast<const float4*>(B+size_t(ci[p+3])*size_t(N)+j);
                const double v4=double(val[p+4]);
                const float4 d4=*reinterpret_cast<const float4*>(B+size_t(ci[p+4])*size_t(N)+j);
                x+=v0*double(d0.x); y+=v0*double(d0.y); z+=v0*double(d0.z); w+=v0*double(d0.w);
                x+=v1*double(d1.x); y+=v1*double(d1.y); z+=v1*double(d1.z); w+=v1*double(d1.w);
                x+=v2*double(d2.x); y+=v2*double(d2.y); z+=v2*double(d2.z); w+=v2*double(d2.w);
                x+=v3*double(d3.x); y+=v3*double(d3.y); z+=v3*double(d3.z); w+=v3*double(d3.w);
                x+=v4*double(d4.x); y+=v4*double(d4.y); z+=v4*double(d4.z); w+=v4*double(d4.w);
            }
            for (;p<e;++p) {
                const double v=double(val[p]);
                const float4 d=*reinterpret_cast<const float4*>(B+size_t(ci[p])*size_t(N)+j);
                x+=v*double(d.x);y+=v*double(d.y);z+=v*double(d.z);w+=v*double(d.w);
            }
            parts[wy][threadIdx.x][0]=x; parts[wy][threadIdx.x][1]=y;
            parts[wy][threadIdx.x][2]=z; parts[wy][threadIdx.x][3]=w;
            __syncthreads();
            if (wy == 0) {
                float4 out;
                out.x=float(parts[0][threadIdx.x][0]+parts[1][threadIdx.x][0]+parts[2][threadIdx.x][0]+parts[3][threadIdx.x][0]);
                out.y=float(parts[0][threadIdx.x][1]+parts[1][threadIdx.x][1]+parts[2][threadIdx.x][1]+parts[3][threadIdx.x][1]);
                out.z=float(parts[0][threadIdx.x][2]+parts[1][threadIdx.x][2]+parts[2][threadIdx.x][2]+parts[3][threadIdx.x][2]);
                out.w=float(parts[0][threadIdx.x][3]+parts[1][threadIdx.x][3]+parts[2][threadIdx.x][3]+parts[3][threadIdx.x][3]);
                store_nt(C + row * size_t(N) + j, out);
            }
            __syncthreads();
        }
        return;
    }

    // 2. 邻接双行块结构检测 (针对 block_1024x1024x256_d25 等块稀疏矩阵)
    const size_t pair_base = size_t(cta_x) * 4u + size_t(wy & 2u);
    bool near = false;
    int ab = 0, ae = 0, a1e = 0;
    if (!use_strided && pair_base + 1u < size_t(M)) {
        ab = rp[pair_base];
        ae = rp[pair_base + 1u];
        a1e = rp[pair_base + 2u];
        if (ae - ab >= 4 && ae - ab == a1e - ae) {
            near = (ci[ab] == ci[ae]) && (ci[ab + 1] == ci[ae + 1]) &&
                   (ci[ab + 2] == ci[ae + 2]) && (ci[ab + 3] == ci[ae + 3]);
        }
    }

    // 3. 非块稀疏普通矩阵 (uniform / dynamic / strided 等)：1 Wave = 1 Row
    if (!near) {
        size_t row;
        int row_begin, row_end;
        if (use_strided) {
            const size_t G_full = size_t(M) / 4u;
            row = (size_t(cta_x) < G_full)
                ? (size_t(wy) * G_full + size_t(cta_x))
                : (4u * G_full + size_t(wy));
            if (row >= size_t(M)) return;
            row_begin = rp[row];
            row_end = rp[row + 1u];
        } else {
            row = pair_base + size_t(wy & 1u);
            if (row >= size_t(M)) return;
            if (row + 1u < size_t(M) && pair_base + 1u < size_t(M)) {
                row_begin = ((wy & 1u) == 0u) ? ab : ae;
                row_end = ((wy & 1u) == 0u) ? ae : a1e;
            } else {
                row_begin = rp[row];
                row_end = rp[row + 1u];
            }
        }
        float4 acc{0.f, 0.f, 0.f, 0.f};
        acc = vector4_original_p4(N, row_begin, row_end, j, ci, val, B, acc);
        store_nt(C + row * size_t(N) + j, acc);
        return;
    }

    // 4. 块稀疏双行寄存器合并路径 (near == true)：奇数 Wave 立即退出释放槽位，偶数 Wave 合并计算两行
    if ((wy & 1u) != 0u) return;

    const size_t row0 = pair_base;
    const size_t row1 = pair_base + 1u;
    const int begin0 = rp[row0], end0 = rp[row0 + 1u];
    const int begin1 = end0, end1 = rp[row1 + 1u];
    int p0 = begin0, p1 = begin1;
    float4 acc0{0.f, 0.f, 0.f, 0.f};
    float4 acc1{0.f, 0.f, 0.f, 0.f};
    bool mismatch = false;

    for (; end0 - p0 >= 4; p0 += 4, p1 += 4) {
        const int c0 = ci[p0], c1 = ci[p0 + 1];
        const int c2 = ci[p0 + 2], c3 = ci[p0 + 3];
        if (c0 != ci[p1] || c1 != ci[p1 + 1] ||
            c2 != ci[p1 + 2] || c3 != ci[p1 + 3]) {
            mismatch = true;
            break;
        }
        const float w00 = val[p0], w01 = val[p0 + 1];
        const float w02 = val[p0 + 2], w03 = val[p0 + 3];
        const float w10 = val[p1], w11 = val[p1 + 1];
        const float w12 = val[p1 + 2], w13 = val[p1 + 3];
        const float4 d0 = *reinterpret_cast<const float4*>(B + size_t(c0) * size_t(N) + j);
        const float4 d1 = *reinterpret_cast<const float4*>(B + size_t(c1) * size_t(N) + j);
        const float4 d2 = *reinterpret_cast<const float4*>(B + size_t(c2) * size_t(N) + j);
        const float4 d3 = *reinterpret_cast<const float4*>(B + size_t(c3) * size_t(N) + j);
        acc0.x += w00 * d0.x; acc0.y += w00 * d0.y; acc0.z += w00 * d0.z; acc0.w += w00 * d0.w;
        acc1.x += w10 * d0.x; acc1.y += w10 * d0.y; acc1.z += w10 * d0.z; acc1.w += w10 * d0.w;
        acc0.x += w01 * d1.x; acc0.y += w01 * d1.y; acc0.z += w01 * d1.z; acc0.w += w01 * d1.w;
        acc1.x += w11 * d1.x; acc1.y += w11 * d1.y; acc1.z += w11 * d1.z; acc1.w += w11 * d1.w;
        acc0.x += w02 * d2.x; acc0.y += w02 * d2.y; acc0.z += w02 * d2.z; acc0.w += w02 * d2.w;
        acc1.x += w12 * d2.x; acc1.y += w12 * d2.y; acc1.z += w12 * d2.z; acc1.w += w12 * d2.w;
        acc0.x += w03 * d3.x; acc0.y += w03 * d3.y; acc0.z += w03 * d3.z; acc0.w += w03 * d3.w;
        acc1.x += w13 * d3.x; acc1.y += w13 * d3.y; acc1.z += w13 * d3.z; acc1.w += w13 * d3.w;
    }
    if (!mismatch) {
        for (; p0 < end0; ++p0, ++p1) {
            const int column = ci[p0];
            if (column != ci[p1]) { mismatch = true; break; }
            const float w0 = val[p0], w1 = val[p1];
            const float4 dense = *reinterpret_cast<const float4*>(B + size_t(column) * size_t(N) + j);
            acc0.x += w0 * dense.x; acc0.y += w0 * dense.y; acc0.z += w0 * dense.z; acc0.w += w0 * dense.w;
            acc1.x += w1 * dense.x; acc1.y += w1 * dense.y; acc1.z += w1 * dense.z; acc1.w += w1 * dense.w;
        }
    }
    if (mismatch) {
        #pragma unroll 1
        for (; p0 < end0; ++p0) {
            const float w = val[p0];
            const float4 dense = *reinterpret_cast<const float4*>(B + size_t(ci[p0]) * size_t(N) + j);
            acc0.x += w * dense.x; acc0.y += w * dense.y; acc0.z += w * dense.z; acc0.w += w * dense.w;
        }
        store_nt(C + row0 * size_t(N) + j, acc0);
        #pragma unroll 1
        for (; p1 < end1; ++p1) {
            const float w = val[p1];
            const float4 dense = *reinterpret_cast<const float4*>(B + size_t(ci[p1]) * size_t(N) + j);
            acc1.x += w * dense.x; acc1.y += w * dense.y; acc1.z += w * dense.z; acc1.w += w * dense.w;
        }
        store_nt(C + row1 * size_t(N) + j, acc1);
        return;
    }
    store_nt(C + row0 * size_t(N) + j, acc0);
    store_nt(C + row1 * size_t(N) + j, acc1);
}


__global__ void csr_wave64_scalar_dual4_full(
    int M, int N, const int* __restrict__ rp, const int* __restrict__ ci,
    const float* __restrict__ val, const float* __restrict__ B,
    float* __restrict__ C) {
    const unsigned int cta_x = __builtin_amdgcn_readfirstlane(blockIdx.x);
    const unsigned int wy = __builtin_amdgcn_readfirstlane(threadIdx.y);

    bool use_strided = false;
    if (M >= 64) {
        const int r0 = rp[0], r1 = rp[1];
        const int deg0 = r1 - r0;
        if (deg0 >= 256) {
            const int r2 = rp[2], rM = rp[M];
            const int deg1 = r2 - r1;
            const int total_nnz = rM - r0;
            if (int64_t(deg0) * int64_t(M) >= 4 * int64_t(total_nnz)) {
                const bool head_block = (deg0 == deg1 && deg0 >= 4 && ci[r0] == ci[r1]);
                use_strided = !head_block;
            }
        }
    }

    size_t row;
    if (use_strided) {
        const size_t G_full = size_t(M) / 4u;
        row = (size_t(cta_x) < G_full)
            ? (size_t(wy) * G_full + size_t(cta_x))
            : (4u * G_full + size_t(wy));
    } else {
        row = size_t(cta_x * 4u + wy);
    }
    if (row >= size_t(M)) return;

    const size_t tile_base = size_t(blockIdx.y) * 512;
    const size_t j0 = tile_base + size_t(threadIdx.x) * 4;
    const size_t j1 = j0 + 256;
    float4 acc0{0.f, 0.f, 0.f, 0.f};
    float4 acc1{0.f, 0.f, 0.f, 0.f};
    const int end = rp[row + 1];
    int p = rp[row];

    for (; end - p >= 8; p += 8) {
        const float w0 = val[p], w1 = val[p + 1], w2 = val[p + 2], w3 = val[p + 3];
        const float w4 = val[p + 4], w5 = val[p + 5], w6 = val[p + 6], w7 = val[p + 7];

        const size_t b0 = size_t(ci[p]) * size_t(N);
        const size_t b1 = size_t(ci[p + 1]) * size_t(N);
        const size_t b2 = size_t(ci[p + 2]) * size_t(N);
        const size_t b3 = size_t(ci[p + 3]) * size_t(N);
        const size_t b4 = size_t(ci[p + 4]) * size_t(N);
        const size_t b5 = size_t(ci[p + 5]) * size_t(N);
        const size_t b6 = size_t(ci[p + 6]) * size_t(N);
        const size_t b7 = size_t(ci[p + 7]) * size_t(N);

        const float4 d0_0 = *reinterpret_cast<const float4*>(B + b0 + j0);
        const float4 d0_1 = *reinterpret_cast<const float4*>(B + b0 + j1);
        const float4 d1_0 = *reinterpret_cast<const float4*>(B + b1 + j0);
        const float4 d1_1 = *reinterpret_cast<const float4*>(B + b1 + j1);
        const float4 d2_0 = *reinterpret_cast<const float4*>(B + b2 + j0);
        const float4 d2_1 = *reinterpret_cast<const float4*>(B + b2 + j1);
        const float4 d3_0 = *reinterpret_cast<const float4*>(B + b3 + j0);
        const float4 d3_1 = *reinterpret_cast<const float4*>(B + b3 + j1);
        const float4 d4_0 = *reinterpret_cast<const float4*>(B + b4 + j0);
        const float4 d4_1 = *reinterpret_cast<const float4*>(B + b4 + j1);
        const float4 d5_0 = *reinterpret_cast<const float4*>(B + b5 + j0);
        const float4 d5_1 = *reinterpret_cast<const float4*>(B + b5 + j1);
        const float4 d6_0 = *reinterpret_cast<const float4*>(B + b6 + j0);
        const float4 d6_1 = *reinterpret_cast<const float4*>(B + b6 + j1);
        const float4 d7_0 = *reinterpret_cast<const float4*>(B + b7 + j0);
        const float4 d7_1 = *reinterpret_cast<const float4*>(B + b7 + j1);

        acc0.x += w0 * d0_0.x; acc0.y += w0 * d0_0.y; acc0.z += w0 * d0_0.z; acc0.w += w0 * d0_0.w;
        acc1.x += w0 * d0_1.x; acc1.y += w0 * d0_1.y; acc1.z += w0 * d0_1.z; acc1.w += w0 * d0_1.w;
        acc0.x += w1 * d1_0.x; acc0.y += w1 * d1_0.y; acc0.z += w1 * d1_0.z; acc0.w += w1 * d1_0.w;
        acc1.x += w1 * d1_1.x; acc1.y += w1 * d1_1.y; acc1.z += w1 * d1_1.z; acc1.w += w1 * d1_1.w;
        acc0.x += w2 * d2_0.x; acc0.y += w2 * d2_0.y; acc0.z += w2 * d2_0.z; acc0.w += w2 * d2_0.w;
        acc1.x += w2 * d2_1.x; acc1.y += w2 * d2_1.y; acc1.z += w2 * d2_1.z; acc1.w += w2 * d2_1.w;
        acc0.x += w3 * d3_0.x; acc0.y += w3 * d3_0.y; acc0.z += w3 * d3_0.z; acc0.w += w3 * d3_0.w;
        acc1.x += w3 * d3_1.x; acc1.y += w3 * d3_1.y; acc1.z += w3 * d3_1.z; acc1.w += w3 * d3_1.w;
        acc0.x += w4 * d4_0.x; acc0.y += w4 * d4_0.y; acc0.z += w4 * d4_0.z; acc0.w += w4 * d4_0.w;
        acc1.x += w4 * d4_1.x; acc1.y += w4 * d4_1.y; acc1.z += w4 * d4_1.z; acc1.w += w4 * d4_1.w;
        acc0.x += w5 * d5_0.x; acc0.y += w5 * d5_0.y; acc0.z += w5 * d5_0.z; acc0.w += w5 * d5_0.w;
        acc1.x += w5 * d5_1.x; acc1.y += w5 * d5_1.y; acc1.z += w5 * d5_1.z; acc1.w += w5 * d5_1.w;
        acc0.x += w6 * d6_0.x; acc0.y += w6 * d6_0.y; acc0.z += w6 * d6_0.z; acc0.w += w6 * d6_0.w;
        acc1.x += w6 * d6_1.x; acc1.y += w6 * d6_1.y; acc1.z += w6 * d6_1.z; acc1.w += w6 * d6_1.w;
        acc0.x += w7 * d7_0.x; acc0.y += w7 * d7_0.y; acc0.z += w7 * d7_0.z; acc0.w += w7 * d7_0.w;
        acc1.x += w7 * d7_1.x; acc1.y += w7 * d7_1.y; acc1.z += w7 * d7_1.z; acc1.w += w7 * d7_1.w;
    }
    for (; end - p >= 4; p += 4) {
        const float w0 = val[p];
        const float w1 = val[p + 1];
        const float w2 = val[p + 2];
        const float w3 = val[p + 3];

        const size_t b0 = size_t(ci[p]) * size_t(N);
        const size_t b1 = size_t(ci[p + 1]) * size_t(N);
        const size_t b2 = size_t(ci[p + 2]) * size_t(N);
        const size_t b3 = size_t(ci[p + 3]) * size_t(N);

        const float4 d0_0 = *reinterpret_cast<const float4*>(B + b0 + j0);
        const float4 d0_1 = *reinterpret_cast<const float4*>(B + b0 + j1);
        const float4 d1_0 = *reinterpret_cast<const float4*>(B + b1 + j0);
        const float4 d1_1 = *reinterpret_cast<const float4*>(B + b1 + j1);
        const float4 d2_0 = *reinterpret_cast<const float4*>(B + b2 + j0);
        const float4 d2_1 = *reinterpret_cast<const float4*>(B + b2 + j1);
        const float4 d3_0 = *reinterpret_cast<const float4*>(B + b3 + j0);
        const float4 d3_1 = *reinterpret_cast<const float4*>(B + b3 + j1);

        acc0.x += w0 * d0_0.x; acc0.y += w0 * d0_0.y; acc0.z += w0 * d0_0.z; acc0.w += w0 * d0_0.w;
        acc1.x += w0 * d0_1.x; acc1.y += w0 * d0_1.y; acc1.z += w0 * d0_1.z; acc1.w += w0 * d0_1.w;

        acc0.x += w1 * d1_0.x; acc0.y += w1 * d1_0.y; acc0.z += w1 * d1_0.z; acc0.w += w1 * d1_0.w;
        acc1.x += w1 * d1_1.x; acc1.y += w1 * d1_1.y; acc1.z += w1 * d1_1.z; acc1.w += w1 * d1_1.w;

        acc0.x += w2 * d2_0.x; acc0.y += w2 * d2_0.y; acc0.z += w2 * d2_0.z; acc0.w += w2 * d2_0.w;
        acc1.x += w2 * d2_1.x; acc1.y += w2 * d2_1.y; acc1.z += w2 * d2_1.z; acc1.w += w2 * d2_1.w;

        acc0.x += w3 * d3_0.x; acc0.y += w3 * d3_0.y; acc0.z += w3 * d3_0.z; acc0.w += w3 * d3_0.w;
        acc1.x += w3 * d3_1.x; acc1.y += w3 * d3_1.y; acc1.z += w3 * d3_1.z; acc1.w += w3 * d3_1.w;
    }
    for (; p < end; ++p) {
        const float w0 = val[p];
        const size_t b0 = size_t(ci[p]) * size_t(N);
        const float4 d0 = *reinterpret_cast<const float4*>(B + b0 + j0);
        const float4 d1 = *reinterpret_cast<const float4*>(B + b0 + j1);
        acc0.x += w0 * d0.x; acc0.y += w0 * d0.y; acc0.z += w0 * d0.z; acc0.w += w0 * d0.w;
        acc1.x += w0 * d1.x; acc1.y += w0 * d1.y; acc1.z += w0 * d1.z; acc1.w += w0 * d1.w;
    }
    store_nt(C + row * size_t(N) + j0, acc0);
    store_nt(C + row * size_t(N) + j1, acc1);
}

__global__ void csr_wave64_scalar_dual4(
    int M, int N, const int* __restrict__ rp, const int* __restrict__ ci,
    const float* __restrict__ val, const float* __restrict__ B,
    float* __restrict__ C) {
    const unsigned int cta_x = __builtin_amdgcn_readfirstlane(blockIdx.x);
    const unsigned int wy = __builtin_amdgcn_readfirstlane(threadIdx.y);

    bool use_strided = false;
    if (M >= 64) {
        const int r0 = rp[0], r1 = rp[1];
        const int deg0 = r1 - r0;
        if (deg0 >= 256) {
            const int r2 = rp[2], rM = rp[M];
            const int deg1 = r2 - r1;
            const int total_nnz = rM - r0;
            if (int64_t(deg0) * int64_t(M) >= 4 * int64_t(total_nnz)) {
                const bool head_block = (deg0 == deg1 && deg0 >= 4 && ci[r0] == ci[r1]);
                use_strided = !head_block;
            }
        }
    }

    size_t row;
    if (use_strided) {
        const size_t G_full = size_t(M) / 4u;
        row = (size_t(cta_x) < G_full)
            ? (size_t(wy) * G_full + size_t(cta_x))
            : (4u * G_full + size_t(wy));
    } else {
        row = size_t(cta_x * 4u + wy);
    }
    if (row >= size_t(M)) return;

    const size_t tile_base = size_t(blockIdx.y) * 512;
    const size_t j0 = tile_base + size_t(threadIdx.x) * 4;
    const size_t j1 = j0 + 256;
    if (j0 >= size_t(N)) return;
    const bool valid1 = j1 < size_t(N);
    float4 acc0{0.f, 0.f, 0.f, 0.f};
    float4 acc1{0.f, 0.f, 0.f, 0.f};
    const int end = rp[row + 1];
    int p = rp[row];

    for (; end - p >= 4; p += 4) {
        const float w0 = val[p];
        const float w1 = val[p + 1];
        const float w2 = val[p + 2];
        const float w3 = val[p + 3];

        const size_t b0 = size_t(ci[p]) * size_t(N);
        const float4 d0_0 = *reinterpret_cast<const float4*>(B + b0 + j0);
        acc0.x += w0 * d0_0.x;
        acc0.y += w0 * d0_0.y;
        acc0.z += w0 * d0_0.z;
        acc0.w += w0 * d0_0.w;

        const size_t b1 = size_t(ci[p + 1]) * size_t(N);
        const float4 d1_0 = *reinterpret_cast<const float4*>(B + b1 + j0);
        acc0.x += w1 * d1_0.x;
        acc0.y += w1 * d1_0.y;
        acc0.z += w1 * d1_0.z;
        acc0.w += w1 * d1_0.w;

        const size_t b2 = size_t(ci[p + 2]) * size_t(N);
        const float4 d2_0 = *reinterpret_cast<const float4*>(B + b2 + j0);
        acc0.x += w2 * d2_0.x;
        acc0.y += w2 * d2_0.y;
        acc0.z += w2 * d2_0.z;
        acc0.w += w2 * d2_0.w;

        const size_t b3 = size_t(ci[p + 3]) * size_t(N);
        const float4 d3_0 = *reinterpret_cast<const float4*>(B + b3 + j0);
        acc0.x += w3 * d3_0.x;
        acc0.y += w3 * d3_0.y;
        acc0.z += w3 * d3_0.z;
        acc0.w += w3 * d3_0.w;

        if (valid1) {
            const float4 d0_1 = *reinterpret_cast<const float4*>(B + b0 + j1);
            acc1.x += w0 * d0_1.x;
            acc1.y += w0 * d0_1.y;
            acc1.z += w0 * d0_1.z;
            acc1.w += w0 * d0_1.w;

            const float4 d1_1 = *reinterpret_cast<const float4*>(B + b1 + j1);
            acc1.x += w1 * d1_1.x;
            acc1.y += w1 * d1_1.y;
            acc1.z += w1 * d1_1.z;
            acc1.w += w1 * d1_1.w;

            const float4 d2_1 = *reinterpret_cast<const float4*>(B + b2 + j1);
            acc1.x += w2 * d2_1.x;
            acc1.y += w2 * d2_1.y;
            acc1.z += w2 * d2_1.z;
            acc1.w += w2 * d2_1.w;

            const float4 d3_1 = *reinterpret_cast<const float4*>(B + b3 + j1);
            acc1.x += w3 * d3_1.x;
            acc1.y += w3 * d3_1.y;
            acc1.z += w3 * d3_1.z;
            acc1.w += w3 * d3_1.w;
        }
    }
    for (; p < end; ++p) {
        const float w0 = val[p];
        const size_t b0 = size_t(ci[p]) * size_t(N);
        const float4 d0 = *reinterpret_cast<const float4*>(B + b0 + j0);
        acc0.x += w0 * d0.x;
        acc0.y += w0 * d0.y;
        acc0.z += w0 * d0.z;
        acc0.w += w0 * d0.w;
        if (valid1) {
            const float4 d1 = *reinterpret_cast<const float4*>(B + b0 + j1);
            acc1.x += w0 * d1.x;
            acc1.y += w0 * d1.y;
            acc1.z += w0 * d1.z;
            acc1.w += w0 * d1.w;
        }
    }
    store_nt(C + row * size_t(N) + j0, acc0);
    if (valid1) store_nt(C + row * size_t(N) + j1, acc1);
}

__global__ void csr_wave64_scalar_quad4(
    int M, int N, const int* __restrict__ rp, const int* __restrict__ ci,
    const float* __restrict__ val, const float* __restrict__ B,
    float* __restrict__ C) {
    const unsigned int cta_x = __builtin_amdgcn_readfirstlane(blockIdx.x);
    const unsigned int wy = __builtin_amdgcn_readfirstlane(threadIdx.y);

    bool use_strided = false;
    if (M >= 64) {
        const int r0 = rp[0], r1 = rp[1];
        const int deg0 = r1 - r0;
        if (deg0 >= 256) {
            const int r2 = rp[2], rM = rp[M];
            const int deg1 = r2 - r1;
            const int total_nnz = rM - r0;
            if (int64_t(deg0) * int64_t(M) >= 4 * int64_t(total_nnz)) {
                const bool head_block = (deg0 == deg1 && deg0 >= 4 && ci[r0] == ci[r1]);
                use_strided = !head_block;
            }
        }
    }

    size_t row;
    if (use_strided) {
        const size_t G_full = size_t(M) / 4u;
        row = (size_t(cta_x) < G_full)
            ? (size_t(wy) * G_full + size_t(cta_x))
            : (4u * G_full + size_t(wy));
    } else {
        row = size_t(cta_x * 4u + wy);
    }
    if (row >= size_t(M)) return;

    const size_t tile_base = size_t(blockIdx.y) * 1024;
    const size_t j0 = tile_base + size_t(threadIdx.x) * 4;
    const size_t j1 = j0 + 256;
    const size_t j2 = j0 + 512;
    const size_t j3 = j0 + 768;
    if (j0 >= size_t(N)) return;
    const bool valid1 = j1 < size_t(N);
    const bool valid2 = j2 < size_t(N);
    const bool valid3 = j3 < size_t(N);
    const bool full_tile3 = (tile_base + 1024 <= size_t(N));
    float4 acc0{0.f, 0.f, 0.f, 0.f};
    float4 acc1{0.f, 0.f, 0.f, 0.f};
    float4 acc2{0.f, 0.f, 0.f, 0.f};
    float4 acc3{0.f, 0.f, 0.f, 0.f};
    const int end = rp[row + 1];
    int p = rp[row];

    if (full_tile3) {
        for (; end - p >= 4; p += 4) {
            const float w0 = val[p];
            const float w1 = val[p + 1];
            const float w2 = val[p + 2];
            const float w3 = val[p + 3];

            const size_t b0 = size_t(ci[p]) * size_t(N);
            const float4 d0_0 = *reinterpret_cast<const float4*>(B + b0 + j0);
            const float4 d0_1 = *reinterpret_cast<const float4*>(B + b0 + j1);
            const float4 d0_2 = *reinterpret_cast<const float4*>(B + b0 + j2);
            const float4 d0_3 = *reinterpret_cast<const float4*>(B + b0 + j3);
            acc0.x += w0 * d0_0.x; acc0.y += w0 * d0_0.y; acc0.z += w0 * d0_0.z; acc0.w += w0 * d0_0.w;
            acc1.x += w0 * d0_1.x; acc1.y += w0 * d0_1.y; acc1.z += w0 * d0_1.z; acc1.w += w0 * d0_1.w;
            acc2.x += w0 * d0_2.x; acc2.y += w0 * d0_2.y; acc2.z += w0 * d0_2.z; acc2.w += w0 * d0_2.w;
            acc3.x += w0 * d0_3.x; acc3.y += w0 * d0_3.y; acc3.z += w0 * d0_3.z; acc3.w += w0 * d0_3.w;

            const size_t b1 = size_t(ci[p + 1]) * size_t(N);
            const float4 d1_0 = *reinterpret_cast<const float4*>(B + b1 + j0);
            const float4 d1_1 = *reinterpret_cast<const float4*>(B + b1 + j1);
            const float4 d1_2 = *reinterpret_cast<const float4*>(B + b1 + j2);
            const float4 d1_3 = *reinterpret_cast<const float4*>(B + b1 + j3);
            acc0.x += w1 * d1_0.x; acc0.y += w1 * d1_0.y; acc0.z += w1 * d1_0.z; acc0.w += w1 * d1_0.w;
            acc1.x += w1 * d1_1.x; acc1.y += w1 * d1_1.y; acc1.z += w1 * d1_1.z; acc1.w += w1 * d1_1.w;
            acc2.x += w1 * d1_2.x; acc2.y += w1 * d1_2.y; acc2.z += w1 * d1_2.z; acc2.w += w1 * d1_2.w;
            acc3.x += w1 * d1_3.x; acc3.y += w1 * d1_3.y; acc3.z += w1 * d1_3.z; acc3.w += w1 * d1_3.w;

            const size_t b2 = size_t(ci[p + 2]) * size_t(N);
            const float4 d2_0 = *reinterpret_cast<const float4*>(B + b2 + j0);
            const float4 d2_1 = *reinterpret_cast<const float4*>(B + b2 + j1);
            const float4 d2_2 = *reinterpret_cast<const float4*>(B + b2 + j2);
            const float4 d2_3 = *reinterpret_cast<const float4*>(B + b2 + j3);
            acc0.x += w2 * d2_0.x; acc0.y += w2 * d2_0.y; acc0.z += w2 * d2_0.z; acc0.w += w2 * d2_0.w;
            acc1.x += w2 * d2_1.x; acc1.y += w2 * d2_1.y; acc1.z += w2 * d2_1.z; acc1.w += w2 * d2_1.w;
            acc2.x += w2 * d2_2.x; acc2.y += w2 * d2_2.y; acc2.z += w2 * d2_2.z; acc2.w += w2 * d2_2.w;
            acc3.x += w2 * d2_3.x; acc3.y += w2 * d2_3.y; acc3.z += w2 * d2_3.z; acc3.w += w2 * d2_3.w;

            const size_t b3 = size_t(ci[p + 3]) * size_t(N);
            const float4 d3_0 = *reinterpret_cast<const float4*>(B + b3 + j0);
            const float4 d3_1 = *reinterpret_cast<const float4*>(B + b3 + j1);
            const float4 d3_2 = *reinterpret_cast<const float4*>(B + b3 + j2);
            const float4 d3_3 = *reinterpret_cast<const float4*>(B + b3 + j3);
            acc0.x += w3 * d3_0.x; acc0.y += w3 * d3_0.y; acc0.z += w3 * d3_0.z; acc0.w += w3 * d3_0.w;
            acc1.x += w3 * d3_1.x; acc1.y += w3 * d3_1.y; acc1.z += w3 * d3_1.z; acc1.w += w3 * d3_1.w;
            acc2.x += w3 * d3_2.x; acc2.y += w3 * d3_2.y; acc2.z += w3 * d3_2.z; acc2.w += w3 * d3_2.w;
            acc3.x += w3 * d3_3.x; acc3.y += w3 * d3_3.y; acc3.z += w3 * d3_3.z; acc3.w += w3 * d3_3.w;
        }
        for (; p < end; ++p) {
            const float w0 = val[p];
            const size_t b0 = size_t(ci[p]) * size_t(N);
            const float4 d0 = *reinterpret_cast<const float4*>(B + b0 + j0);
            const float4 d1 = *reinterpret_cast<const float4*>(B + b0 + j1);
            const float4 d2 = *reinterpret_cast<const float4*>(B + b0 + j2);
            const float4 d3 = *reinterpret_cast<const float4*>(B + b0 + j3);
            acc0.x += w0 * d0.x; acc0.y += w0 * d0.y; acc0.z += w0 * d0.z; acc0.w += w0 * d0.w;
            acc1.x += w0 * d1.x; acc1.y += w0 * d1.y; acc1.z += w0 * d1.z; acc1.w += w0 * d1.w;
            acc2.x += w0 * d2.x; acc2.y += w0 * d2.y; acc2.z += w0 * d2.z; acc2.w += w0 * d2.w;
            acc3.x += w0 * d3.x; acc3.y += w0 * d3.y; acc3.z += w0 * d3.z; acc3.w += w0 * d3.w;
        }
    } else {
        #pragma unroll 1
        for (; p < end; ++p) {
            const float w0 = val[p];
            const size_t b0 = size_t(ci[p]) * size_t(N);
            const float4 d0 = *reinterpret_cast<const float4*>(B + b0 + j0);
            acc0.x += w0 * d0.x; acc0.y += w0 * d0.y; acc0.z += w0 * d0.z; acc0.w += w0 * d0.w;
            if (valid1) { const float4 d = *reinterpret_cast<const float4*>(B + b0 + j1); acc1.x += w0 * d.x; acc1.y += w0 * d.y; acc1.z += w0 * d.z; acc1.w += w0 * d.w; }
            if (valid2) { const float4 d = *reinterpret_cast<const float4*>(B + b0 + j2); acc2.x += w0 * d.x; acc2.y += w0 * d.y; acc2.z += w0 * d.z; acc2.w += w0 * d.w; }
            if (valid3) { const float4 d = *reinterpret_cast<const float4*>(B + b0 + j3); acc3.x += w0 * d.x; acc3.y += w0 * d.y; acc3.z += w0 * d.z; acc3.w += w0 * d.w; }
        }
    }
    store_nt(C + row * size_t(N) + j0, acc0);
    if (valid1) store_nt(C + row * size_t(N) + j1, acc1);
    if (valid2) store_nt(C + row * size_t(N) + j2, acc2);
    if (valid3) store_nt(C + row * size_t(N) + j3, acc3);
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

__global__ void csr_wave64_scalar_tile2(
    int M, int N, const int* __restrict__ rp, const int* __restrict__ ci,
    const float* __restrict__ val, const float* __restrict__ B,
    float* __restrict__ C) {
    const unsigned int row_index = blockIdx.x * 4u + threadIdx.y;
    const size_t row = size_t(__builtin_amdgcn_readfirstlane(row_index));
    if (row >= size_t(M)) return;
    const size_t tile_base = size_t(blockIdx.y) * 128;
    const size_t j0 = tile_base + size_t(threadIdx.x);
    const size_t j1 = j0 + 64;
    if (j0 >= size_t(N)) return;
    const bool valid1 = (j1 < size_t(N));
    const bool full_tile1 = (tile_base + 128 <= size_t(N));
    float acc0 = 0.f;
    float acc1 = 0.f;
    const int end = rp[row + 1];
    int p = rp[row];

    if (full_tile1) {
        for (; end - p >= 4; p += 4) {
            const float w0 = val[p];
            const size_t b0 = size_t(ci[p]) * size_t(N);
            acc0 += w0 * B[b0 + j0];
            acc1 += w0 * B[b0 + j1];

            const float w1 = val[p + 1];
            const size_t b1 = size_t(ci[p + 1]) * size_t(N);
            acc0 += w1 * B[b1 + j0];
            acc1 += w1 * B[b1 + j1];

            const float w2 = val[p + 2];
            const size_t b2 = size_t(ci[p + 2]) * size_t(N);
            acc0 += w2 * B[b2 + j0];
            acc1 += w2 * B[b2 + j1];

            const float w3 = val[p + 3];
            const size_t b3 = size_t(ci[p + 3]) * size_t(N);
            acc0 += w3 * B[b3 + j0];
            acc1 += w3 * B[b3 + j1];
        }
        for (; p < end; ++p) {
            const float a = val[p];
            const size_t b = size_t(ci[p]) * size_t(N);
            acc0 += a * B[b + j0];
            acc1 += a * B[b + j1];
        }
    } else {
        for (; end - p >= 4; p += 4) {
            const float w0 = val[p];
            const size_t b0 = size_t(ci[p]) * size_t(N);
            acc0 += w0 * B[b0 + j0];
            if (valid1) acc1 += w0 * B[b0 + j1];

            const float w1 = val[p + 1];
            const size_t b1 = size_t(ci[p + 1]) * size_t(N);
            acc0 += w1 * B[b1 + j0];
            if (valid1) acc1 += w1 * B[b1 + j1];

            const float w2 = val[p + 2];
            const size_t b2 = size_t(ci[p + 2]) * size_t(N);
            acc0 += w2 * B[b2 + j0];
            if (valid1) acc1 += w2 * B[b2 + j1];

            const float w3 = val[p + 3];
            const size_t b3 = size_t(ci[p + 3]) * size_t(N);
            acc0 += w3 * B[b3 + j0];
            if (valid1) acc1 += w3 * B[b3 + j1];
        }
        for (; p < end; ++p) {
            const float a = val[p];
            const size_t b = size_t(ci[p]) * size_t(N);
            acc0 += a * B[b + j0];
            if (valid1) acc1 += a * B[b + j1];
        }
    }
    C[row * size_t(N) + j0] = acc0;
    if (valid1) C[row * size_t(N) + j1] = acc1;
}

void launch_wave64_scalar_tile2(int M, int N, const int* rp, const int* ci,
        const float* val, const float* B, float* C, hipStream_t stream) {
    const dim3 grid((size_t(M) + 3) / 4,
                   (size_t(N) + 127) / 128);
    const dim3 block(64, 4);
    hipLaunchKernelGGL(csr_wave64_scalar_tile2, grid, block, 0, stream,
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
    return;
}
// Wide scalar fallback only; all lanes participate in width-32 CSR broadcasts.
void launch_coop_wide8(int M, int N, const int* rp, const int* ci,
        const float* val, const float* B, float* C, hipStream_t stream) {
    const dim3 grid((size_t(M) + Rows - 1) / Rows,
                   (size_t(N) + Group * 8 - 1) / (Group * 8));
    const dim3 block(Group, Rows);
    hipLaunchKernelGGL((csr_fp64_heavy_wide8<8>), grid, block, 0, stream,
                       M, N, rp, ci, val, B, C);
    return;
}
extern "C" void ns_spmm(int M, int N, int K, const int* rp, const int* ci,
                         const float* val, const float* B, float* C, hipStream_t stream) {
    if (M <= 0 || N <= 0) return;
    const bool aligned4 = (((reinterpret_cast<std::uintptr_t>(B) |
                             reinterpret_cast<std::uintptr_t>(C)) & 15u) |
                           (static_cast<unsigned int>(N) & 3u)) == 0;
    // Midwidth window:
    // 1) For N <= 288 or N >= 384 (when N in (256, 512)), tile256 wave64 vector4 is 1.05x ~ 1.96x faster for all M >= 32.
    // 2) For 288 < N < 384 (e.g. N=320): tile256 is faster for M <= 512; for M > 512 dual4 (tile512) is faster.
    if (aligned4 && M >= 32 && N > 256 && N < 512 && (N <= 288 || N >= 384 || M <= 512)) {
        const dim3 block(64, 4);
        const dim3 grid((size_t(M) + 3) / 4,
                       (size_t(N) + 255) / 256);
        if (M <= 256) {
            hipLaunchKernelGGL(csr_wave64_scalar_vector4_small, grid, block, 0, stream,
                               M, N, rp, ci, val, B, C);
        } else {
            hipLaunchKernelGGL(csr_wave64_scalar_vector4, grid, block, 0, stream,
                               M, N, rp, ci, val, B, C);
        }
        return;
    }
    if (aligned4 && N >= 128 && (N <= 256 || N >= 512)) {
        const dim3 block(64, 4);
        if (N <= 256) {
            const dim3 grid((size_t(M) + 3) / 4,
                           (size_t(N) + 255) / 256);
            if (M <= 256) {
                hipLaunchKernelGGL(csr_wave64_scalar_vector4_small, grid, block, 0, stream,
                                   M, N, rp, ci, val, B, C);
            } else {
                hipLaunchKernelGGL(csr_wave64_scalar_vector4, grid, block, 0, stream,
                                   M, N, rp, ci, val, B, C);
            }
        } else if (N >= 1024) {
            const dim3 grid((size_t(M) + 3) / 4,
                           (size_t(N) + 1023) / 1024);
            hipLaunchKernelGGL(csr_wave64_scalar_quad4, grid, block, 0, stream,
                               M, N, rp, ci, val, B, C);
        } else {
            const dim3 grid((size_t(M) + 3) / 4,
                           (size_t(N) + 511) / 512);
            if ((N & 511) == 0) {
                hipLaunchKernelGGL(csr_wave64_scalar_dual4_full, grid, block, 0, stream,
                                   M, N, rp, ci, val, B, C);
            } else {
                hipLaunchKernelGGL(csr_wave64_scalar_dual4, grid, block, 0, stream,
                                   M, N, rp, ci, val, B, C);
            }
        }
        return;
    }
    if (aligned4 && N <= 256) {
        const dim3 grid((size_t(M) + Rows - 1) / Rows,
                       (size_t(N) + Group * 4 - 1) / (Group * 4));
        const dim3 block(Group, Rows);
        hipLaunchKernelGGL(csr_vector4_tile, grid, block, 0, stream,
                           M, N, rp, ci, val, B, C);
        return;
    }
    if (aligned4 && N > 256) {
        launch_dual4(M, N, rp, ci, val, B, C, stream);
        return;
    }
    // Safe scalar paths: wide Regs8+p1 or small Regs2+p4, without vector alignment assumptions.
    if (N > 256) launch_coop_wide8(M, N, rp, ci, val, B, C, stream);
    else launch_wave64_scalar_tile2(M, N, rp, ci, val, B, C, stream);
    return;
}
// ---------------------------------------------------------------------------
// Fused-Mask GEMM: C[M x N] = sum_{k: mask[k]==1} W[M x K][:, k] * B[k, :]
// ---------------------------------------------------------------------------
__global__ void kernel_fused_mask_vector4(
    int M, int N, int K,
    const float* __restrict__ W,
    const float* __restrict__ B,
    const unsigned int* __restrict__ mask_words,
    float* __restrict__ C) {
    const unsigned int row_index = blockIdx.x * 4u + threadIdx.y;
    const size_t row = size_t(__builtin_amdgcn_readfirstlane(row_index));
    if (row >= size_t(M)) return;
    const size_t j = (size_t(blockIdx.y) * 64 + threadIdx.x) * 4;
    if (j >= size_t(N)) return;

    float4 acc{0.f, 0.f, 0.f, 0.f};
    const int num_words = (K + 31) / 32;
    const size_t w_row = row * size_t(K);
    const bool valid4 = j + 3 < size_t(N);

    if (valid4) {
        for (int w = 0; w < num_words; ++w) {
            unsigned int mask = __builtin_amdgcn_readfirstlane(mask_words[w]);
            if (w == num_words - 1 && (K & 31) != 0) {
                mask &= ((1u << (K & 31)) - 1u);
            }
            if (mask == 0u) continue;
            unsigned int m = mask;
            while (m != 0u) {
                const int bit = __builtin_ctz(m);
                const int k = w * 32 + bit;
                m &= (m - 1u);
                const float w_val = W[w_row + k];
                const size_t b_base = size_t(k) * size_t(N);
                const float4 b_val = *reinterpret_cast<const float4*>(B + b_base + j);
                acc.x += w_val * b_val.x;
                acc.y += w_val * b_val.y;
                acc.z += w_val * b_val.z;
                acc.w += w_val * b_val.w;
            }
        }
        store_nt(C + row * size_t(N) + j, acc);
    } else {
        for (int w = 0; w < num_words; ++w) {
            unsigned int mask = __builtin_amdgcn_readfirstlane(mask_words[w]);
            if (w == num_words - 1 && (K & 31) != 0) {
                mask &= ((1u << (K & 31)) - 1u);
            }
            if (mask == 0u) continue;
            unsigned int m = mask;
            while (m != 0u) {
                const int bit = __builtin_ctz(m);
                const int k = w * 32 + bit;
                m &= (m - 1u);
                const float w_val = W[w_row + k];
                const size_t b_base = size_t(k) * size_t(N);
                for (int q = 0; q < 4 && j + q < size_t(N); ++q) {
                    reinterpret_cast<float*>(&acc)[q] += w_val * B[b_base + j + q];
                }
            }
        }
        for (int q = 0; q < 4 && j + q < size_t(N); ++q) {
            C[row * size_t(N) + j + q] = (reinterpret_cast<const float*>(&acc))[q];
        }
    }
}

__global__ void kernel_fused_mask_scalar(
    int M, int N, int K,
    const float* __restrict__ W,
    const float* __restrict__ B,
    const unsigned int* __restrict__ mask_words,
    float* __restrict__ C) {
    const unsigned int row_index = blockIdx.x * 4u + threadIdx.y;
    const size_t row = size_t(__builtin_amdgcn_readfirstlane(row_index));
    if (row >= size_t(M)) return;
    const size_t tile_base = size_t(blockIdx.y) * 128u;
    const size_t j0 = tile_base + size_t(threadIdx.x);
    const size_t j1 = j0 + 64u;
    if (j0 >= size_t(N)) return;
    const bool valid1 = (j1 < size_t(N));
    const bool full_tile1 = (tile_base + 128u <= size_t(N));

    float acc0 = 0.f;
    float acc1 = 0.f;
    const int num_words = (K + 31) / 32;
    const size_t w_row = row * size_t(K);

    if (full_tile1) {
        for (int w = 0; w < num_words; ++w) {
            unsigned int mask = __builtin_amdgcn_readfirstlane(mask_words[w]);
            if (w == num_words - 1 && (K & 31) != 0) {
                mask &= ((1u << (K & 31)) - 1u);
            }
            if (mask == 0u) continue;
            unsigned int m = mask;
            while (m != 0u) {
                const int bit = __builtin_ctz(m);
                const int k = w * 32 + bit;
                m &= (m - 1u);
                const float w_val = W[w_row + k];
                const size_t b_base = size_t(k) * size_t(N);
                acc0 += w_val * B[b_base + j0];
                acc1 += w_val * B[b_base + j1];
            }
        }
    } else {
        for (int w = 0; w < num_words; ++w) {
            unsigned int mask = __builtin_amdgcn_readfirstlane(mask_words[w]);
            if (w == num_words - 1 && (K & 31) != 0) {
                mask &= ((1u << (K & 31)) - 1u);
            }
            if (mask == 0u) continue;
            unsigned int m = mask;
            while (m != 0u) {
                const int bit = __builtin_ctz(m);
                const int k = w * 32 + bit;
                m &= (m - 1u);
                const float w_val = W[w_row + k];
                const size_t b_base = size_t(k) * size_t(N);
                acc0 += w_val * B[b_base + j0];
                if (valid1) acc1 += w_val * B[b_base + j1];
            }
        }
    }
    C[row * size_t(N) + j0] = acc0;
    if (valid1) C[row * size_t(N) + j1] = acc1;
}

extern "C" void ns_spmm_fused_mask(int M, int N, int K,
                                   const float* W, const float* B,
                                   const unsigned int* mask_words,
                                   float* C, hipStream_t stream) {
    if (M <= 0 || N <= 0 || !C) return;
    if (K == 0) { hipMemsetAsync(C, 0, size_t(M) * size_t(N) * sizeof(float), stream); return; }
    if (K < 0 || !W || !B || !mask_words) return;
    const bool aligned = (((reinterpret_cast<std::uintptr_t>(B) |
                            reinterpret_cast<std::uintptr_t>(C)) & 15u) |
                          (static_cast<unsigned int>(N) & 3u)) == 0;
    if (aligned && N >= 4) {
        const dim3 block(64, 4);
        const dim3 grid((size_t(M) + 3) / 4,
                       (size_t(N) + 255) / 256);
        hipLaunchKernelGGL(kernel_fused_mask_vector4, grid, block, 0, stream,
                           M, N, K, W, B, mask_words, C);
    } else {
        const dim3 block(64, 4);
        const dim3 grid((size_t(M) + 3) / 4,
                       (size_t(N) + 127) / 128);
        hipLaunchKernelGGL(kernel_fused_mask_scalar, grid, block, 0, stream,
                           M, N, K, W, B, mask_words, C);
    }
}
