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

// ---------------------------------------------------------------------------
// AddrMode:
//   2 = Pow2 shift (K*N < 2^29 AND N is power of 2): `uint32_t(col) << shift_or_stride` (1-cycle s_lshl_b32)
//   1 = Idx32 mul  (K*N < 2^29, general N):          `uint32_t(col) * shift_or_stride`  (32-bit s_mul_i32)
//   0 = 64-bit fallback (B >= 2 GB):                 `size_t(col) * size_t(N) + j`
// ---------------------------------------------------------------------------
template<int AddrMode>
__device__ __forceinline__ const float4* dense_f4_ptr(
    const char* __restrict__ Bj_bytes, const float* __restrict__ B,
    int col, int N, unsigned int shift_or_stride, size_t j) {
    if constexpr (AddrMode == 2) {
        const unsigned int off = static_cast<unsigned int>(col) << shift_or_stride;
        return reinterpret_cast<const float4*>(Bj_bytes + off);
    } else if constexpr (AddrMode == 1) {
        const unsigned int off = static_cast<unsigned int>(col) * shift_or_stride;
        return reinterpret_cast<const float4*>(Bj_bytes + off);
    } else {
        return reinterpret_cast<const float4*>(B + size_t(col) * size_t(N) + j);
    }
}

template<int AddrMode>
__device__ __forceinline__ float4 vector4_fast_p4(
    int N, unsigned int shift_or_stride, int begin, int end, size_t j,
    const int* __restrict__ ci, const float* __restrict__ val,
    const float* __restrict__ B, float4 acc) {
    const char* __restrict__ Bj_bytes = reinterpret_cast<const char*>(B + j);
    int p = begin;
    for (; end - p >= 16; p += 16) {
        const float w0 = val[p],      w1 = val[p + 1],  w2 = val[p + 2],  w3 = val[p + 3];
        const float w4 = val[p + 4],  w5 = val[p + 5],  w6 = val[p + 6],  w7 = val[p + 7];
        const float w8 = val[p + 8],  w9 = val[p + 9],  w10 = val[p + 10], w11 = val[p + 11];
        const float w12 = val[p + 12], w13 = val[p + 13], w14 = val[p + 14], w15 = val[p + 15];

        const float4 d0  = *dense_f4_ptr<AddrMode>(Bj_bytes, B, ci[p + 0],  N, shift_or_stride, j);
        const float4 d1  = *dense_f4_ptr<AddrMode>(Bj_bytes, B, ci[p + 1],  N, shift_or_stride, j);
        const float4 d2  = *dense_f4_ptr<AddrMode>(Bj_bytes, B, ci[p + 2],  N, shift_or_stride, j);
        const float4 d3  = *dense_f4_ptr<AddrMode>(Bj_bytes, B, ci[p + 3],  N, shift_or_stride, j);
        const float4 d4  = *dense_f4_ptr<AddrMode>(Bj_bytes, B, ci[p + 4],  N, shift_or_stride, j);
        const float4 d5  = *dense_f4_ptr<AddrMode>(Bj_bytes, B, ci[p + 5],  N, shift_or_stride, j);
        const float4 d6  = *dense_f4_ptr<AddrMode>(Bj_bytes, B, ci[p + 6],  N, shift_or_stride, j);
        const float4 d7  = *dense_f4_ptr<AddrMode>(Bj_bytes, B, ci[p + 7],  N, shift_or_stride, j);
        const float4 d8  = *dense_f4_ptr<AddrMode>(Bj_bytes, B, ci[p + 8],  N, shift_or_stride, j);
        const float4 d9  = *dense_f4_ptr<AddrMode>(Bj_bytes, B, ci[p + 9],  N, shift_or_stride, j);
        const float4 d10 = *dense_f4_ptr<AddrMode>(Bj_bytes, B, ci[p + 10], N, shift_or_stride, j);
        const float4 d11 = *dense_f4_ptr<AddrMode>(Bj_bytes, B, ci[p + 11], N, shift_or_stride, j);
        const float4 d12 = *dense_f4_ptr<AddrMode>(Bj_bytes, B, ci[p + 12], N, shift_or_stride, j);
        const float4 d13 = *dense_f4_ptr<AddrMode>(Bj_bytes, B, ci[p + 13], N, shift_or_stride, j);
        const float4 d14 = *dense_f4_ptr<AddrMode>(Bj_bytes, B, ci[p + 14], N, shift_or_stride, j);
        const float4 d15 = *dense_f4_ptr<AddrMode>(Bj_bytes, B, ci[p + 15], N, shift_or_stride, j);

        acc.x += w0 * d0.x;   acc.y += w0 * d0.y;   acc.z += w0 * d0.z;   acc.w += w0 * d0.w;
        acc.x += w1 * d1.x;   acc.y += w1 * d1.y;   acc.z += w1 * d1.z;   acc.w += w1 * d1.w;
        acc.x += w2 * d2.x;   acc.y += w2 * d2.y;   acc.z += w2 * d2.z;   acc.w += w2 * d2.w;
        acc.x += w3 * d3.x;   acc.y += w3 * d3.y;   acc.z += w3 * d3.z;   acc.w += w3 * d3.w;
        acc.x += w4 * d4.x;   acc.y += w4 * d4.y;   acc.z += w4 * d4.z;   acc.w += w4 * d4.w;
        acc.x += w5 * d5.x;   acc.y += w5 * d5.y;   acc.z += w5 * d5.z;   acc.w += w5 * d5.w;
        acc.x += w6 * d6.x;   acc.y += w6 * d6.y;   acc.z += w6 * d6.z;   acc.w += w6 * d6.w;
        acc.x += w7 * d7.x;   acc.y += w7 * d7.y;   acc.z += w7 * d7.z;   acc.w += w7 * d7.w;
        acc.x += w8 * d8.x;   acc.y += w8 * d8.y;   acc.z += w8 * d8.z;   acc.w += w8 * d8.w;
        acc.x += w9 * d9.x;   acc.y += w9 * d9.y;   acc.z += w9 * d9.z;   acc.w += w9 * d9.w;
        acc.x += w10 * d10.x; acc.y += w10 * d10.y; acc.z += w10 * d10.z; acc.w += w10 * d10.w;
        acc.x += w11 * d11.x; acc.y += w11 * d11.y; acc.z += w11 * d11.z; acc.w += w11 * d11.w;
        acc.x += w12 * d12.x; acc.y += w12 * d12.y; acc.z += w12 * d12.z; acc.w += w12 * d12.w;
        acc.x += w13 * d13.x; acc.y += w13 * d13.y; acc.z += w13 * d13.z; acc.w += w13 * d13.w;
        acc.x += w14 * d14.x; acc.y += w14 * d14.y; acc.z += w14 * d14.z; acc.w += w14 * d14.w;
        acc.x += w15 * d15.x; acc.y += w15 * d15.y; acc.z += w15 * d15.z; acc.w += w15 * d15.w;
    }
    for (; end - p >= 4; p += 4) {
        const float w0 = val[p], w1 = val[p + 1], w2 = val[p + 2], w3 = val[p + 3];
        const float4 d0 = *dense_f4_ptr<AddrMode>(Bj_bytes, B, ci[p + 0], N, shift_or_stride, j);
        const float4 d1 = *dense_f4_ptr<AddrMode>(Bj_bytes, B, ci[p + 1], N, shift_or_stride, j);
        const float4 d2 = *dense_f4_ptr<AddrMode>(Bj_bytes, B, ci[p + 2], N, shift_or_stride, j);
        const float4 d3 = *dense_f4_ptr<AddrMode>(Bj_bytes, B, ci[p + 3], N, shift_or_stride, j);
        acc.x += w0 * d0.x; acc.y += w0 * d0.y; acc.z += w0 * d0.z; acc.w += w0 * d0.w;
        acc.x += w1 * d1.x; acc.y += w1 * d1.y; acc.z += w1 * d1.z; acc.w += w1 * d1.w;
        acc.x += w2 * d2.x; acc.y += w2 * d2.y; acc.z += w2 * d2.z; acc.w += w2 * d2.w;
        acc.x += w3 * d3.x; acc.y += w3 * d3.y; acc.z += w3 * d3.z; acc.w += w3 * d3.w;
    }
    for (; p < end; ++p) {
        const float a = val[p];
        const float4 dense = *dense_f4_ptr<AddrMode>(Bj_bytes, B, ci[p], N, shift_or_stride, j);
        acc.x += a * dense.x; acc.y += a * dense.y;
        acc.z += a * dense.z; acc.w += a * dense.w;
    }
    return acc;
}

template<int AddrMode>
__device__ __forceinline__ void accum_fp64_p4(
    int b, int e, int N, unsigned int shift_or_stride, size_t j,
    const char* __restrict__ Bj_bytes, const int* __restrict__ ci,
    const float* __restrict__ val, const float* __restrict__ B,
    double& x, double& y, double& z, double& w) {
    int p = b;
    for (; e - p >= 4; p += 4) {
        const float wf0 = val[p + 0], wf1 = val[p + 1], wf2 = val[p + 2], wf3 = val[p + 3];
        const float4 d0 = *dense_f4_ptr<AddrMode>(Bj_bytes, B, ci[p + 0], N, shift_or_stride, j);
        const float4 d1 = *dense_f4_ptr<AddrMode>(Bj_bytes, B, ci[p + 1], N, shift_or_stride, j);
        const float4 d2 = *dense_f4_ptr<AddrMode>(Bj_bytes, B, ci[p + 2], N, shift_or_stride, j);
        const float4 d3 = *dense_f4_ptr<AddrMode>(Bj_bytes, B, ci[p + 3], N, shift_or_stride, j);
        const double v0 = double(wf0); x += v0 * double(d0.x); y += v0 * double(d0.y); z += v0 * double(d0.z); w += v0 * double(d0.w);
        const double v1 = double(wf1); x += v1 * double(d1.x); y += v1 * double(d1.y); z += v1 * double(d1.z); w += v1 * double(d1.w);
        const double v2 = double(wf2); x += v2 * double(d2.x); y += v2 * double(d2.y); z += v2 * double(d2.z); w += v2 * double(d2.w);
        const double v3 = double(wf3); x += v3 * double(d3.x); y += v3 * double(d3.y); z += v3 * double(d3.z); w += v3 * double(d3.w);
    }
    for (; p < e; ++p) {
        const double v = double(val[p]);
        const float4 d = *dense_f4_ptr<AddrMode>(Bj_bytes, B, ci[p], N, shift_or_stride, j);
        x += v * double(d.x); y += v * double(d.y); z += v * double(d.z); w += v * double(d.w);
    }
    return;
}

__device__ __forceinline__ bool check_strided_heavy(
    int M, const int* __restrict__ rp, const int* __restrict__ ci, int& total_nnz) {
    const int r0 = __builtin_amdgcn_readfirstlane(rp[0]);
    const int rM = (M > 0) ? __builtin_amdgcn_readfirstlane(rp[M]) : r0;
    total_nnz = rM - r0;
    if (M < 64) return false;
    const int r1 = __builtin_amdgcn_readfirstlane(rp[1]);
    const int deg0 = r1 - r0;
    if (deg0 < 256) return false;
    if (int64_t(deg0) * int64_t(M) < 4 * int64_t(total_nnz)) return false;
    const int r2 = __builtin_amdgcn_readfirstlane(rp[2]);
    const bool head_block = (deg0 == (r2 - r1) && deg0 >= 4 &&
        __builtin_amdgcn_readfirstlane(ci[r0]) == __builtin_amdgcn_readfirstlane(ci[r1]));
    return !head_block;
}


__device__ __forceinline__ bool check_range_local_heavy(
    size_t r_begin, size_t r_end, int M, int total_nnz, const int* __restrict__ rp) {
    if (r_begin >= r_end) return false;
    const int span = __builtin_amdgcn_readfirstlane(rp[r_end]) - __builtin_amdgcn_readfirstlane(rp[r_begin]);
    if (span < 512) return false;
    if (M >= 8 && int64_t(span) * int64_t(M) < 4 * int64_t(total_nnz)) return false;
    int max_d = 0;
    for (size_t rr = r_begin; rr < r_end; ++rr) {
        const int d = __builtin_amdgcn_readfirstlane(rp[rr + 1u]) - __builtin_amdgcn_readfirstlane(rp[rr]);
        if (d > max_d) max_d = d;
    }
    return (max_d >= 512) && (M < 8 || int64_t(max_d) * int64_t(M) >= 4 * int64_t(total_nnz));
}

// ---------------------------------------------------------------------------
// 1. Narrow N <= 64 (aligned4): 2-Wave/CTA (125 CTAs on M=250) + s_load_dwordx8 + AddrMode
// ---------------------------------------------------------------------------
template<int AddrMode>
__global__ void csr_wave64_narrow64_fast(
    int M, int N, unsigned int shift_or_stride,
    const int* __restrict__ rp, const int* __restrict__ ci,
    const float* __restrict__ val, const float* __restrict__ B,
    float* __restrict__ C) {
    const unsigned int row_idx = blockIdx.x * 2u + threadIdx.y;
    const size_t row = size_t(__builtin_amdgcn_readfirstlane(row_idx));
    if (row >= size_t(M)) return;
    const size_t j = size_t(blockIdx.y) * 64u + size_t(threadIdx.x);
    if (j >= size_t(N)) return;

    int p = __builtin_amdgcn_readfirstlane(rp[row]);
    const int end = __builtin_amdgcn_readfirstlane(rp[row + 1u]);
    const char* __restrict__ Bj_bytes = reinterpret_cast<const char*>(B + j);
    float acc = 0.f;

    for (; end - p >= 8; p += 8) {
        const float w0 = val[p+0], w1 = val[p+1], w2 = val[p+2], w3 = val[p+3];
        const float w4 = val[p+4], w5 = val[p+5], w6 = val[p+6], w7 = val[p+7];
        #define LOAD_NARROW_B(idx) ( \
            (AddrMode == 2) ? (*reinterpret_cast<const float*>(Bj_bytes + (static_cast<unsigned int>(ci[p+(idx)]) << shift_or_stride))) : \
            ((AddrMode == 1) ? (*reinterpret_cast<const float*>(Bj_bytes + (static_cast<unsigned int>(ci[p+(idx)]) * shift_or_stride))) : \
                               B[size_t(ci[p+(idx)]) * size_t(N) + j]) )
        acc += w0 * LOAD_NARROW_B(0) + w1 * LOAD_NARROW_B(1) + w2 * LOAD_NARROW_B(2) + w3 * LOAD_NARROW_B(3)
             + w4 * LOAD_NARROW_B(4) + w5 * LOAD_NARROW_B(5) + w6 * LOAD_NARROW_B(6) + w7 * LOAD_NARROW_B(7);
        #undef LOAD_NARROW_B
    }
    for (; p < end; ++p) {
        const float w = val[p];
        if constexpr (AddrMode == 2) acc += w * (*reinterpret_cast<const float*>(Bj_bytes + (static_cast<unsigned int>(ci[p]) << shift_or_stride)));
        else if constexpr (AddrMode == 1) acc += w * (*reinterpret_cast<const float*>(Bj_bytes + (static_cast<unsigned int>(ci[p]) * shift_or_stride)));
        else acc += w * B[size_t(ci[p]) * size_t(N) + j];
    }
    C[row * size_t(N) + j] = acc;
}

// ---------------------------------------------------------------------------
// 2. Mid-M (256 < M < 640, e.g. frame_00..07 & M=511..513):
//    SINGLE unified heavy block -> preserves VGPR=47 AND dual s_load_dwordx16 == 2!
//    Constant-trip `for (unsigned r = 0; r < 4u; ++r)` -> preserves pipe5 FP64 VMEM overlap!
// ---------------------------------------------------------------------------
template<int AddrMode>
__global__ void csr_mid_4wave_2row_vector4(
    int M, int N, unsigned int shift_or_stride,
    const int* __restrict__ rp, const int* __restrict__ ci,
    const float* __restrict__ val, const float* __restrict__ B,
    float* __restrict__ C) {
    const size_t j = (size_t(blockIdx.y) * 64u + size_t(threadIdx.x)) * 4u;
    const bool active_col = (j < size_t(N));

    const unsigned int cta_x = __builtin_amdgcn_readfirstlane(blockIdx.x);
    const unsigned int wy = __builtin_amdgcn_readfirstlane(threadIdx.y); // 0..3
    const unsigned int lx = threadIdx.x;
    const size_t cta_base = size_t(cta_x) * 2u;
    const size_t cta_end  = (cta_base + 2u < size_t(M)) ? (cta_base + 2u) : size_t(M);
    const char* __restrict__ Bj_bytes = reinterpret_cast<const char*>(B + j);

    int total_nnz = 0;
    const bool use_strided = check_strided_heavy(M, rp, ci, total_nnz);
    const bool local_heavy = (!use_strided) && check_range_local_heavy(cta_base, cta_end, M, total_nnz, rp);

    if (use_strided || local_heavy) {
        if (use_strided && size_t(cta_x) >= (size_t(M) + 3u) / 4u) return;
        __shared__ double parts[4][64][4];
        const size_t groups = size_t(M) / 4u;
        const size_t row_lim = use_strided ? size_t(M) : cta_end;
        const size_t own_row = use_strided
            ? (size_t(cta_x) < groups ? size_t(wy) * groups + cta_x : 4u * groups + wy)
            : (cta_base + wy);
        if (active_col && own_row < row_lim) {
            const int ob = __builtin_amdgcn_readfirstlane(rp[own_row]);
            const int oe = __builtin_amdgcn_readfirstlane(rp[own_row + 1u]);
            if (oe - ob < 256) {
                double x = 0, y = 0, z = 0, w = 0;
                accum_fp64_p4<AddrMode>(ob, oe, N, shift_or_stride, j, Bj_bytes, ci, val, B, x, y, z, w);
                store_nt(C + own_row * size_t(N) + j, float4{float(x), float(y), float(z), float(w)});
            }
        }
        for (unsigned r = 0; r < 4u; ++r) {
            const size_t row = use_strided
                ? (size_t(cta_x) < groups ? size_t(r) * groups + cta_x : 4u * groups + r)
                : (cta_base + r);
            if (row >= row_lim) continue;
            const int begin = __builtin_amdgcn_readfirstlane(rp[row]);
            const int end   = __builtin_amdgcn_readfirstlane(rp[row + 1u]);
            if (end - begin < 256) continue;
            const int b = __builtin_amdgcn_readfirstlane(begin + int(int64_t(end - begin) * wy / 4));
            const int e = __builtin_amdgcn_readfirstlane(begin + int(int64_t(end - begin) * (wy + 1u) / 4));
            double x = 0, y = 0, z = 0, w = 0;
            if (active_col) {
                int p = b;
                for (; e - p >= 5; p += 5) {
                    const float wf0=val[p+0], wf1=val[p+1], wf2=val[p+2], wf3=val[p+3], wf4=val[p+4];
                    const float4 d0 = *dense_f4_ptr<AddrMode>(Bj_bytes, B, ci[p+0], N, shift_or_stride, j);
                    const float4 d1 = *dense_f4_ptr<AddrMode>(Bj_bytes, B, ci[p+1], N, shift_or_stride, j);
                    const float4 d2 = *dense_f4_ptr<AddrMode>(Bj_bytes, B, ci[p+2], N, shift_or_stride, j);
                    const float4 d3 = *dense_f4_ptr<AddrMode>(Bj_bytes, B, ci[p+3], N, shift_or_stride, j);
                    const float4 d4 = *dense_f4_ptr<AddrMode>(Bj_bytes, B, ci[p+4], N, shift_or_stride, j);
                    const double v0=double(wf0), v1=double(wf1), v2=double(wf2), v3=double(wf3), v4=double(wf4);
                    x += v0*double(d0.x) + v1*double(d1.x) + v2*double(d2.x) + v3*double(d3.x) + v4*double(d4.x);
                    y += v0*double(d0.y) + v1*double(d1.y) + v2*double(d2.y) + v3*double(d3.y) + v4*double(d4.y);
                    z += v0*double(d0.z) + v1*double(d1.z) + v2*double(d2.z) + v3*double(d3.z) + v4*double(d4.z);
                    w += v0*double(d0.w) + v1*double(d1.w) + v2*double(d2.w) + v3*double(d3.w) + v4*double(d4.w);
                }
                for (; p < e; ++p) {
                    const double v = double(val[p]);
                    const float4 d = *dense_f4_ptr<AddrMode>(Bj_bytes, B, ci[p], N, shift_or_stride, j);
                    x+=v*double(d.x); y+=v*double(d.y); z+=v*double(d.z); w+=v*double(d.w);
                }
            }
            parts[wy][lx][0]=x; parts[wy][lx][1]=y; parts[wy][lx][2]=z; parts[wy][lx][3]=w;
            __syncthreads();
            if (wy == 0u && active_col) {
                store_nt(C + row * size_t(N) + j, float4{
                    float(parts[0][lx][0]+parts[1][lx][0]+parts[2][lx][0]+parts[3][lx][0]),
                    float(parts[0][lx][1]+parts[1][lx][1]+parts[2][lx][1]+parts[3][lx][1]),
                    float(parts[0][lx][2]+parts[1][lx][2]+parts[2][lx][2]+parts[3][lx][2]),
                    float(parts[0][lx][3]+parts[1][lx][3]+parts[2][lx][3]+parts[3][lx][3])});
            }
            __syncthreads();
        }
        return;
    }

    if (!active_col || wy >= 2u) return;
    const size_t row = cta_base + wy;
    if (row >= size_t(M)) return;
    const int row_begin = __builtin_amdgcn_readfirstlane(rp[row]);
    const int row_end   = __builtin_amdgcn_readfirstlane(rp[row + 1u]);
    float4 acc{0.f, 0.f, 0.f, 0.f};
    acc = vector4_fast_p4<AddrMode>(N, shift_or_stride, row_begin, row_end, j, ci, val, B, acc);
    store_nt(C + row * size_t(N) + j, acc);
}

// ---------------------------------------------------------------------------
// 3. Small-M (M <= 256, N < 512): 4-Wave + pipe5 FP64 Heavy Split
// ---------------------------------------------------------------------------
template<int AddrMode>
__global__ void csr_small_4wave_vector4(
    int M, int N, unsigned int shift_or_stride,
    const int* __restrict__ rp, const int* __restrict__ ci,
    const float* __restrict__ val, const float* __restrict__ B,
    float* __restrict__ C) {
    const size_t j = (size_t(blockIdx.y) * 64u + size_t(threadIdx.x)) * 4u;
    const bool active_col = (j < size_t(N));

    const unsigned int cta_x = __builtin_amdgcn_readfirstlane(blockIdx.x);
    const unsigned int wy = __builtin_amdgcn_readfirstlane(threadIdx.y); // 0..3
    const unsigned int lx = threadIdx.x;
    const size_t cta_base = size_t(cta_x) * 4u;
    const size_t cta_end  = (cta_base + 4u < size_t(M)) ? (cta_base + 4u) : size_t(M);
    const char* __restrict__ Bj_bytes = reinterpret_cast<const char*>(B + j);

    int total_nnz = 0;
    const bool use_strided = check_strided_heavy(M, rp, ci, total_nnz);
    const bool local_heavy = (!use_strided) && check_range_local_heavy(cta_base, cta_end, M, total_nnz, rp);

    if (use_strided || local_heavy) {
        __shared__ double parts[4][64][4];
        const size_t groups = size_t(M) / 4u;
        const size_t own_row = use_strided
            ? (size_t(cta_x) < groups ? size_t(wy) * groups + cta_x : 4u * groups + wy)
            : (cta_base + wy);
        if (active_col && own_row < size_t(M)) {
            const int ob = __builtin_amdgcn_readfirstlane(rp[own_row]);
            const int oe = __builtin_amdgcn_readfirstlane(rp[own_row + 1u]);
            if (oe - ob < 256) {
                double x=0, y=0, z=0, w=0;
                accum_fp64_p4<AddrMode>(ob, oe, N, shift_or_stride, j, Bj_bytes, ci, val, B, x, y, z, w);
                store_nt(C + own_row * size_t(N) + j, float4{float(x),float(y),float(z),float(w)});
            }
        }
        for (unsigned r = 0; r < 4u; ++r) {
            const size_t row = use_strided
                ? (size_t(cta_x) < groups ? size_t(r) * groups + cta_x : 4u * groups + r)
                : (cta_base + r);
            if (row >= size_t(M)) continue;
            const int begin = __builtin_amdgcn_readfirstlane(rp[row]);
            const int end   = __builtin_amdgcn_readfirstlane(rp[row + 1u]);
            if (end - begin < 256) continue;
            const int b = __builtin_amdgcn_readfirstlane(begin + int(int64_t(end - begin) * wy / 4));
            const int e = __builtin_amdgcn_readfirstlane(begin + int(int64_t(end - begin) * (wy + 1u) / 4));
            double x=0, y=0, z=0, w=0;
            if (active_col) {
                int p = b;
                for (; e - p >= 5; p += 5) {
                    const float wf0=val[p+0], wf1=val[p+1], wf2=val[p+2], wf3=val[p+3], wf4=val[p+4];
                    const float4 d0 = *dense_f4_ptr<AddrMode>(Bj_bytes, B, ci[p+0], N, shift_or_stride, j);
                    const float4 d1 = *dense_f4_ptr<AddrMode>(Bj_bytes, B, ci[p+1], N, shift_or_stride, j);
                    const float4 d2 = *dense_f4_ptr<AddrMode>(Bj_bytes, B, ci[p+2], N, shift_or_stride, j);
                    const float4 d3 = *dense_f4_ptr<AddrMode>(Bj_bytes, B, ci[p+3], N, shift_or_stride, j);
                    const float4 d4 = *dense_f4_ptr<AddrMode>(Bj_bytes, B, ci[p+4], N, shift_or_stride, j);
                    const double v0=double(wf0), v1=double(wf1), v2=double(wf2), v3=double(wf3), v4=double(wf4);
                    x += v0*double(d0.x) + v1*double(d1.x) + v2*double(d2.x) + v3*double(d3.x) + v4*double(d4.x);
                    y += v0*double(d0.y) + v1*double(d1.y) + v2*double(d2.y) + v3*double(d3.y) + v4*double(d4.y);
                    z += v0*double(d0.z) + v1*double(d1.z) + v2*double(d2.z) + v3*double(d3.z) + v4*double(d4.z);
                    w += v0*double(d0.w) + v1*double(d1.w) + v2*double(d2.w) + v3*double(d3.w) + v4*double(d4.w);
                }
                for (; p < e; ++p) {
                    const double v = double(val[p]);
                    const float4 d = *dense_f4_ptr<AddrMode>(Bj_bytes, B, ci[p], N, shift_or_stride, j);
                    x+=v*double(d.x); y+=v*double(d.y); z+=v*double(d.z); w+=v*double(d.w);
                }
            }
            parts[wy][lx][0]=x; parts[wy][lx][1]=y; parts[wy][lx][2]=z; parts[wy][lx][3]=w;
            __syncthreads();
            if (wy == 0u && active_col) {
                store_nt(C + row * size_t(N) + j, float4{
                    float(parts[0][lx][0]+parts[1][lx][0]+parts[2][lx][0]+parts[3][lx][0]),
                    float(parts[0][lx][1]+parts[1][lx][1]+parts[2][lx][1]+parts[3][lx][1]),
                    float(parts[0][lx][2]+parts[1][lx][2]+parts[2][lx][2]+parts[3][lx][2]),
                    float(parts[0][lx][3]+parts[1][lx][3]+parts[2][lx][3]+parts[3][lx][3])});
            }
            __syncthreads();
        }
        return;
    }

    if (!active_col) return;
    const size_t row = cta_base + wy;
    if (row >= size_t(M)) return;
    const int row_begin = __builtin_amdgcn_readfirstlane(rp[row]);
    const int row_end   = __builtin_amdgcn_readfirstlane(rp[row + 1u]);
    float4 acc{0.f, 0.f, 0.f, 0.f};
    acc = vector4_fast_p4<AddrMode>(N, shift_or_stride, row_begin, row_end, j, ci, val, B, acc);
    store_nt(C + row * size_t(N) + j, acc);
}

// ---------------------------------------------------------------------------
// 4. Small-M N%512==0: 8-Wave (__launch_bounds__(512)) FP64 Heavy Split + Dual4
// ---------------------------------------------------------------------------
template<int AddrMode>
__global__ __launch_bounds__(512) void csr_small_8wave_dual4_full(
    int M, int N, unsigned int shift_or_stride,
    const int* __restrict__ rp, const int* __restrict__ ci,
    const float* __restrict__ val, const float* __restrict__ B,
    float* __restrict__ C) {
    const unsigned int cta_x = __builtin_amdgcn_readfirstlane(blockIdx.x);
    const unsigned int wy = __builtin_amdgcn_readfirstlane(threadIdx.y); // 0..7
    const unsigned int lx = threadIdx.x;
    const size_t cta_base = size_t(cta_x) * 8u;
    const size_t cta_end  = (cta_base + 8u < size_t(M)) ? (cta_base + 8u) : size_t(M);
    const size_t tile_base = size_t(blockIdx.y) * 512u;
    const size_t j0 = tile_base + size_t(lx) * 4u;
    const size_t j1 = j0 + 256u;
    const char* __restrict__ Bj0_bytes = reinterpret_cast<const char*>(B + j0);

    int total_nnz = 0;
    const bool use_strided = check_strided_heavy(M, rp, ci, total_nnz);
    const bool local_heavy = (!use_strided) && check_range_local_heavy(cta_base, cta_end, M, total_nnz, rp);

    if (use_strided || local_heavy) {
        __shared__ double parts[8][64][4];
        const size_t groups = size_t(M) / 8u;
        const size_t own_row = use_strided
            ? (size_t(cta_x) < groups ? size_t(wy) * groups + cta_x : 8u * groups + wy)
            : (cta_base + wy);
        if (own_row < size_t(M)) {
            const int ob = __builtin_amdgcn_readfirstlane(rp[own_row]);
            const int oe = __builtin_amdgcn_readfirstlane(rp[own_row + 1u]);
            if (oe - ob < 256) {
                double x0=0,y0=0,z0=0,w0=0, x1=0,y1=0,z1=0,w1=0;
                for (int p = ob; p < oe; ++p) {
                    const double v = double(val[p]);
                    const float4* pd = dense_f4_ptr<AddrMode>(Bj0_bytes, B, ci[p], N, shift_or_stride, j0);
                    const float4 d0 = *pd, d1 = *(pd + 64);
                    x0+=v*double(d0.x);y0+=v*double(d0.y);z0+=v*double(d0.z);w0+=v*double(d0.w);
                    x1+=v*double(d1.x);y1+=v*double(d1.y);z1+=v*double(d1.z);w1+=v*double(d1.w);
                }
                store_nt(C + own_row*size_t(N) + j0, float4{float(x0),float(y0),float(z0),float(w0)});
                store_nt(C + own_row*size_t(N) + j1, float4{float(x1),float(y1),float(z1),float(w1)});
            }
        }
        for (unsigned r = 0; r < 8u; ++r) {
            const size_t row = use_strided
                ? (size_t(cta_x) < groups ? size_t(r) * groups + cta_x : 8u * groups + r)
                : (cta_base + r);
            if (row >= size_t(M)) continue;
            const int begin = __builtin_amdgcn_readfirstlane(rp[row]);
            const int end   = __builtin_amdgcn_readfirstlane(rp[row + 1u]);
            if (end - begin < 256) continue;
            const int b = __builtin_amdgcn_readfirstlane(begin + int(int64_t(end - begin) * wy / 8));
            const int e = __builtin_amdgcn_readfirstlane(begin + int(int64_t(end - begin) * (wy + 1u) / 8));
            double x0=0,y0=0,z0=0,w0=0, x1=0,y1=0,z1=0,w1=0;
            int p = b;
            for (; e - p >= 4; p += 4) {
                const float wf0=val[p+0], wf1=val[p+1], wf2=val[p+2], wf3=val[p+3];
                const float4* pd0 = dense_f4_ptr<AddrMode>(Bj0_bytes, B, ci[p+0], N, shift_or_stride, j0);
                const float4* pd1 = dense_f4_ptr<AddrMode>(Bj0_bytes, B, ci[p+1], N, shift_or_stride, j0);
                const float4* pd2 = dense_f4_ptr<AddrMode>(Bj0_bytes, B, ci[p+2], N, shift_or_stride, j0);
                const float4* pd3 = dense_f4_ptr<AddrMode>(Bj0_bytes, B, ci[p+3], N, shift_or_stride, j0);
                const float4 d00=*pd0, d01=*(pd0+64), d10=*pd1, d11=*(pd1+64);
                const float4 d20=*pd2, d21=*(pd2+64), d30=*pd3, d31=*(pd3+64);
                const double v0=double(wf0), v1=double(wf1), v2=double(wf2), v3=double(wf3);
                x0 += v0*double(d00.x) + v1*double(d10.x) + v2*double(d20.x) + v3*double(d30.x);
                y0 += v0*double(d00.y) + v1*double(d10.y) + v2*double(d20.y) + v3*double(d30.y);
                z0 += v0*double(d00.z) + v1*double(d10.z) + v2*double(d20.z) + v3*double(d30.z);
                w0 += v0*double(d00.w) + v1*double(d10.w) + v2*double(d20.w) + v3*double(d30.w);
                x1 += v0*double(d01.x) + v1*double(d11.x) + v2*double(d21.x) + v3*double(d31.x);
                y1 += v0*double(d01.y) + v1*double(d11.y) + v2*double(d21.y) + v3*double(d31.y);
                z1 += v0*double(d01.z) + v1*double(d11.z) + v2*double(d21.z) + v3*double(d31.z);
                w1 += v0*double(d01.w) + v1*double(d11.w) + v2*double(d21.w) + v3*double(d31.w);
            }
            for (; p < e; ++p) {
                const double v = double(val[p]);
                const float4* pd = dense_f4_ptr<AddrMode>(Bj0_bytes, B, ci[p], N, shift_or_stride, j0);
                const float4 d0 = *pd, d1 = *(pd + 64);
                x0+=v*double(d0.x);y0+=v*double(d0.y);z0+=v*double(d0.z);w0+=v*double(d0.w);
                x1+=v*double(d1.x);y1+=v*double(d1.y);z1+=v*double(d1.z);w1+=v*double(d1.w);
            }
            parts[wy][lx][0]=x0; parts[wy][lx][1]=y0; parts[wy][lx][2]=z0; parts[wy][lx][3]=w0;
            __syncthreads();
            if (wy < 4u) {
                parts[wy][lx][0]+=parts[wy+4u][lx][0]; parts[wy][lx][1]+=parts[wy+4u][lx][1];
                parts[wy][lx][2]+=parts[wy+4u][lx][2]; parts[wy][lx][3]+=parts[wy+4u][lx][3];
            }
            __syncthreads();
            if (wy == 0u) {
                store_nt(C + row*size_t(N) + j0, float4{
                    float(parts[0][lx][0]+parts[1][lx][0]+parts[2][lx][0]+parts[3][lx][0]),
                    float(parts[0][lx][1]+parts[1][lx][1]+parts[2][lx][1]+parts[3][lx][1]),
                    float(parts[0][lx][2]+parts[1][lx][2]+parts[2][lx][2]+parts[3][lx][2]),
                    float(parts[0][lx][3]+parts[1][lx][3]+parts[2][lx][3]+parts[3][lx][3])});
            }
            __syncthreads();
            parts[wy][lx][0]=x1; parts[wy][lx][1]=y1; parts[wy][lx][2]=z1; parts[wy][lx][3]=w1;
            __syncthreads();
            if (wy < 4u) {
                parts[wy][lx][0]+=parts[wy+4u][lx][0]; parts[wy][lx][1]+=parts[wy+4u][lx][1];
                parts[wy][lx][2]+=parts[wy+4u][lx][2]; parts[wy][lx][3]+=parts[wy+4u][lx][3];
            }
            __syncthreads();
            if (wy == 0u) {
                store_nt(C + row*size_t(N) + j1, float4{
                    float(parts[0][lx][0]+parts[1][lx][0]+parts[2][lx][0]+parts[3][lx][0]),
                    float(parts[0][lx][1]+parts[1][lx][1]+parts[2][lx][1]+parts[3][lx][1]),
                    float(parts[0][lx][2]+parts[1][lx][2]+parts[2][lx][2]+parts[3][lx][2]),
                    float(parts[0][lx][3]+parts[1][lx][3]+parts[2][lx][3]+parts[3][lx][3])});
            }
            __syncthreads();
        }
        return;
    }

    const size_t row = cta_base + wy;
    if (row >= size_t(M)) return;
    float4 acc0{0.f,0.f,0.f,0.f}, acc1{0.f,0.f,0.f,0.f};
    int p = __builtin_amdgcn_readfirstlane(rp[row]);
    const int end = __builtin_amdgcn_readfirstlane(rp[row + 1u]);
    for (; end - p >= 4; p += 4) {
        const float w0=val[p], w1=val[p+1], w2=val[p+2], w3=val[p+3];
        const float4* pd0 = dense_f4_ptr<AddrMode>(Bj0_bytes, B, ci[p+0], N, shift_or_stride, j0);
        const float4* pd1 = dense_f4_ptr<AddrMode>(Bj0_bytes, B, ci[p+1], N, shift_or_stride, j0);
        const float4* pd2 = dense_f4_ptr<AddrMode>(Bj0_bytes, B, ci[p+2], N, shift_or_stride, j0);
        const float4* pd3 = dense_f4_ptr<AddrMode>(Bj0_bytes, B, ci[p+3], N, shift_or_stride, j0);
        const float4 d00=*pd0, d01=*(pd0+64), d10=*pd1, d11=*(pd1+64);
        const float4 d20=*pd2, d21=*(pd2+64), d30=*pd3, d31=*(pd3+64);
        acc0.x+=w0*d00.x;acc0.y+=w0*d00.y;acc0.z+=w0*d00.z;acc0.w+=w0*d00.w; acc1.x+=w0*d01.x;acc1.y+=w0*d01.y;acc1.z+=w0*d01.z;acc1.w+=w0*d01.w;
        acc0.x+=w1*d10.x;acc0.y+=w1*d10.y;acc0.z+=w1*d10.z;acc0.w+=w1*d10.w; acc1.x+=w1*d11.x;acc1.y+=w1*d11.y;acc1.z+=w1*d11.z;acc1.w+=w1*d11.w;
        acc0.x+=w2*d20.x;acc0.y+=w2*d20.y;acc0.z+=w2*d20.z;acc0.w+=w2*d20.w; acc1.x+=w2*d21.x;acc1.y+=w2*d21.y;acc1.z+=w2*d21.z;acc1.w+=w2*d21.w;
        acc0.x+=w3*d30.x;acc0.y+=w3*d30.y;acc0.z+=w3*d30.z;acc0.w+=w3*d30.w; acc1.x+=w3*d31.x;acc1.y+=w3*d31.y;acc1.z+=w3*d31.z;acc1.w+=w3*d31.w;
    }
    for (; p < end; ++p) {
        const float w0 = val[p];
        const float4* pd = dense_f4_ptr<AddrMode>(Bj0_bytes, B, ci[p], N, shift_or_stride, j0);
        const float4 d0 = *pd, d1 = *(pd + 64);
        acc0.x+=w0*d0.x;acc0.y+=w0*d0.y;acc0.z+=w0*d0.z;acc0.w+=w0*d0.w; acc1.x+=w0*d1.x;acc1.y+=w0*d1.y;acc1.z+=w0*d1.z;acc1.w+=w0*d1.w;
    }
    store_nt(C + row*size_t(N) + j0, acc0);
    store_nt(C + row*size_t(N) + j1, acc1);
}

// ---------------------------------------------------------------------------
// 5A. Large-M N%512==0: 2-Wave/CTA CU-Balanced dual4_full with Pow2 Shift + +1024B Immediate
// ---------------------------------------------------------------------------
template<int AddrMode, int Unroll>
__global__ void csr_dual4_full_b2_fast(
    int M, int N, unsigned int shift_or_stride,
    const int* __restrict__ rp, const int* __restrict__ ci,
    const float* __restrict__ val, const float* __restrict__ B,
    float* __restrict__ C) {
    const unsigned int cta_x = __builtin_amdgcn_readfirstlane(blockIdx.x);
    const unsigned int wy = __builtin_amdgcn_readfirstlane(threadIdx.y); // 0..1

    int total_nnz = 0;
    const bool use_strided = check_strided_heavy(M, rp, ci, total_nnz);
    const size_t G_full = size_t(M) / 2u;
    const size_t row = use_strided
        ? (size_t(cta_x) < G_full ? size_t(wy) * G_full + size_t(cta_x) : 2u * G_full + size_t(wy))
        : (size_t(cta_x) * 2u + size_t(wy));
    if (row >= size_t(M)) return;

    const size_t tile_base = size_t(blockIdx.y) * 512u;
    const size_t j0 = tile_base + size_t(threadIdx.x) * 4u;
    const size_t j1 = j0 + 256u;
    const char* __restrict__ Bj0_bytes = reinterpret_cast<const char*>(B + j0);

    float4 acc0{0.f,0.f,0.f,0.f}, acc1{0.f,0.f,0.f,0.f};
    int p = __builtin_amdgcn_readfirstlane(rp[row]);
    const int end = __builtin_amdgcn_readfirstlane(rp[row + 1u]);

    if constexpr (Unroll == 8) {
        for (; end - p >= 8; p += 8) {
            const float w0=val[p+0], w1=val[p+1], w2=val[p+2], w3=val[p+3];
            const float w4=val[p+4], w5=val[p+5], w6=val[p+6], w7=val[p+7];
            const float4* pd0 = dense_f4_ptr<AddrMode>(Bj0_bytes, B, ci[p+0], N, shift_or_stride, j0);
            const float4* pd1 = dense_f4_ptr<AddrMode>(Bj0_bytes, B, ci[p+1], N, shift_or_stride, j0);
            const float4* pd2 = dense_f4_ptr<AddrMode>(Bj0_bytes, B, ci[p+2], N, shift_or_stride, j0);
            const float4* pd3 = dense_f4_ptr<AddrMode>(Bj0_bytes, B, ci[p+3], N, shift_or_stride, j0);
            const float4* pd4 = dense_f4_ptr<AddrMode>(Bj0_bytes, B, ci[p+4], N, shift_or_stride, j0);
            const float4* pd5 = dense_f4_ptr<AddrMode>(Bj0_bytes, B, ci[p+5], N, shift_or_stride, j0);
            const float4* pd6 = dense_f4_ptr<AddrMode>(Bj0_bytes, B, ci[p+6], N, shift_or_stride, j0);
            const float4* pd7 = dense_f4_ptr<AddrMode>(Bj0_bytes, B, ci[p+7], N, shift_or_stride, j0);
            const float4 d00=*pd0, d01=*(pd0+64), d10=*pd1, d11=*(pd1+64);
            const float4 d20=*pd2, d21=*(pd2+64), d30=*pd3, d31=*(pd3+64);
            const float4 d40=*pd4, d41=*(pd4+64), d50=*pd5, d51=*(pd5+64);
            const float4 d60=*pd6, d61=*(pd6+64), d70=*pd7, d71=*(pd7+64);
            acc0.x+=w0*d00.x;acc0.y+=w0*d00.y;acc0.z+=w0*d00.z;acc0.w+=w0*d00.w; acc1.x+=w0*d01.x;acc1.y+=w0*d01.y;acc1.z+=w0*d01.z;acc1.w+=w0*d01.w;
            acc0.x+=w1*d10.x;acc0.y+=w1*d10.y;acc0.z+=w1*d10.z;acc0.w+=w1*d10.w; acc1.x+=w1*d11.x;acc1.y+=w1*d11.y;acc1.z+=w1*d11.z;acc1.w+=w1*d11.w;
            acc0.x+=w2*d20.x;acc0.y+=w2*d20.y;acc0.z+=w2*d20.z;acc0.w+=w2*d20.w; acc1.x+=w2*d21.x;acc1.y+=w2*d21.y;acc1.z+=w2*d21.z;acc1.w+=w2*d21.w;
            acc0.x+=w3*d30.x;acc0.y+=w3*d30.y;acc0.z+=w3*d30.z;acc0.w+=w3*d30.w; acc1.x+=w3*d31.x;acc1.y+=w3*d31.y;acc1.z+=w3*d31.z;acc1.w+=w3*d31.w;
            acc0.x+=w4*d40.x;acc0.y+=w4*d40.y;acc0.z+=w4*d40.z;acc0.w+=w4*d40.w; acc1.x+=w4*d41.x;acc1.y+=w4*d41.y;acc1.z+=w4*d41.z;acc1.w+=w4*d41.w;
            acc0.x+=w5*d50.x;acc0.y+=w5*d50.y;acc0.z+=w5*d50.z;acc0.w+=w5*d50.w; acc1.x+=w5*d51.x;acc1.y+=w5*d51.y;acc1.z+=w5*d51.z;acc1.w+=w5*d51.w;
            acc0.x+=w6*d60.x;acc0.y+=w6*d60.y;acc0.z+=w6*d60.z;acc0.w+=w6*d60.w; acc1.x+=w6*d61.x;acc1.y+=w6*d61.y;acc1.z+=w6*d61.z;acc1.w+=w6*d61.w;
            acc0.x+=w7*d70.x;acc0.y+=w7*d70.y;acc0.z+=w7*d70.z;acc0.w+=w7*d70.w; acc1.x+=w7*d71.x;acc1.y+=w7*d71.y;acc1.z+=w7*d71.z;acc1.w+=w7*d71.w;
        }
    }
    for (; end - p >= 4; p += 4) {
        const float w0=val[p], w1=val[p+1], w2=val[p+2], w3=val[p+3];
        const float4* pd0 = dense_f4_ptr<AddrMode>(Bj0_bytes, B, ci[p+0], N, shift_or_stride, j0);
        const float4* pd1 = dense_f4_ptr<AddrMode>(Bj0_bytes, B, ci[p+1], N, shift_or_stride, j0);
        const float4* pd2 = dense_f4_ptr<AddrMode>(Bj0_bytes, B, ci[p+2], N, shift_or_stride, j0);
        const float4* pd3 = dense_f4_ptr<AddrMode>(Bj0_bytes, B, ci[p+3], N, shift_or_stride, j0);
        const float4 d00=*pd0, d01=*(pd0+64), d10=*pd1, d11=*(pd1+64);
        const float4 d20=*pd2, d21=*(pd2+64), d30=*pd3, d31=*(pd3+64);
        acc0.x+=w0*d00.x;acc0.y+=w0*d00.y;acc0.z+=w0*d00.z;acc0.w+=w0*d00.w; acc1.x+=w0*d01.x;acc1.y+=w0*d01.y;acc1.z+=w0*d01.z;acc1.w+=w0*d01.w;
        acc0.x+=w1*d10.x;acc0.y+=w1*d10.y;acc0.z+=w1*d10.z;acc0.w+=w1*d10.w; acc1.x+=w1*d11.x;acc1.y+=w1*d11.y;acc1.z+=w1*d11.z;acc1.w+=w1*d11.w;
        acc0.x+=w2*d20.x;acc0.y+=w2*d20.y;acc0.z+=w2*d20.z;acc0.w+=w2*d20.w; acc1.x+=w2*d21.x;acc1.y+=w2*d21.y;acc1.z+=w2*d21.z;acc1.w+=w2*d21.w;
        acc0.x+=w3*d30.x;acc0.y+=w3*d30.y;acc0.z+=w3*d30.z;acc0.w+=w3*d30.w; acc1.x+=w3*d31.x;acc1.y+=w3*d31.y;acc1.z+=w3*d31.z;acc1.w+=w3*d31.w;
    }
    for (; p < end; ++p) {
        const float w0 = val[p];
        const float4* pd = dense_f4_ptr<AddrMode>(Bj0_bytes, B, ci[p], N, shift_or_stride, j0);
        const float4 d0 = *pd, d1 = *(pd + 64);
        acc0.x+=w0*d0.x;acc0.y+=w0*d0.y;acc0.z+=w0*d0.z;acc0.w+=w0*d0.w; acc1.x+=w0*d1.x;acc1.y+=w0*d1.y;acc1.z+=w0*d1.z;acc1.w+=w0*d1.w;
    }
    store_nt(C + row*size_t(N) + j0, acc0);
    store_nt(C + row*size_t(N) + j1, acc1);
}

// ---------------------------------------------------------------------------
// 5B. Partial Dual4 (aligned4, N in (288,384) M>512 OR 512<N<1024 N%512!=0):
//     Unroll-8 s_load_dwordx8 + AddrMode + +1024B immediate + 4-Wave FP64 Heavy Split!
// ---------------------------------------------------------------------------
template<int AddrMode>
__global__ void csr_dual4_partial_fast(
    int M, int N, unsigned int shift_or_stride,
    const int* __restrict__ rp, const int* __restrict__ ci,
    const float* __restrict__ val, const float* __restrict__ B,
    float* __restrict__ C) {
    const unsigned int cta_x = __builtin_amdgcn_readfirstlane(blockIdx.x);
    const unsigned int wy = __builtin_amdgcn_readfirstlane(threadIdx.y); // 0..3
    const unsigned int lx = threadIdx.x;
    const size_t cta_base = size_t(cta_x) * 4u;
    const size_t cta_end  = (cta_base + 4u < size_t(M)) ? (cta_base + 4u) : size_t(M);

    const size_t tile_base = size_t(blockIdx.y) * 512u;
    const size_t j0 = tile_base + size_t(lx) * 4u;
    const size_t j1 = j0 + 256u;
    const bool valid0 = (j0 < size_t(N));
    const bool valid1 = (j1 < size_t(N));
    const char* __restrict__ Bj0_bytes = reinterpret_cast<const char*>(B + j0);

    int total_nnz = 0;
    const bool use_strided = check_strided_heavy(M, rp, ci, total_nnz);
    const bool local_heavy = (!use_strided) && check_range_local_heavy(cta_base, cta_end, M, total_nnz, rp);

    if (use_strided || local_heavy) {
        __shared__ double parts[4][64][4];
        const size_t groups = size_t(M) / 4u;
        const size_t own_row = use_strided
            ? (size_t(cta_x) < groups ? size_t(wy) * groups + cta_x : 4u * groups + wy)
            : (cta_base + wy);
        if (valid0 && own_row < size_t(M)) {
            const int ob = __builtin_amdgcn_readfirstlane(rp[own_row]);
            const int oe = __builtin_amdgcn_readfirstlane(rp[own_row + 1u]);
            if (oe - ob < 256) {
                double x0=0,y0=0,z0=0,w0=0, x1=0,y1=0,z1=0,w1=0;
                for (int p = ob; p < oe; ++p) {
                    const double v = double(val[p]);
                    const float4* pd = dense_f4_ptr<AddrMode>(Bj0_bytes, B, ci[p], N, shift_or_stride, j0);
                    const float4 d0 = *pd;
                    x0+=v*double(d0.x);y0+=v*double(d0.y);z0+=v*double(d0.z);w0+=v*double(d0.w);
                    if (valid1) {
                        const float4 d1 = *(pd + 64);
                        x1+=v*double(d1.x);y1+=v*double(d1.y);z1+=v*double(d1.z);w1+=v*double(d1.w);
                    }
                }
                store_nt(C + own_row*size_t(N) + j0, float4{float(x0),float(y0),float(z0),float(w0)});
                if (valid1) store_nt(C + own_row*size_t(N) + j1, float4{float(x1),float(y1),float(z1),float(w1)});
            }
        }
        for (unsigned r = 0; r < 4u; ++r) {
            const size_t row = use_strided
                ? (size_t(cta_x) < groups ? size_t(r) * groups + cta_x : 4u * groups + r)
                : (cta_base + r);
            if (row >= size_t(M)) continue;
            const int begin = __builtin_amdgcn_readfirstlane(rp[row]);
            const int end   = __builtin_amdgcn_readfirstlane(rp[row + 1u]);
            if (end - begin < 256) continue;
            const int b = __builtin_amdgcn_readfirstlane(begin + int(int64_t(end - begin) * wy / 4));
            const int e = __builtin_amdgcn_readfirstlane(begin + int(int64_t(end - begin) * (wy + 1u) / 4));
            double x0=0,y0=0,z0=0,w0=0, x1=0,y1=0,z1=0,w1=0;
            if (valid0) {
                int p = b;
                for (; e - p >= 4; p += 4) {
                    const float wf0=val[p+0], wf1=val[p+1], wf2=val[p+2], wf3=val[p+3];
                    const float4* pd0 = dense_f4_ptr<AddrMode>(Bj0_bytes, B, ci[p+0], N, shift_or_stride, j0);
                    const float4* pd1 = dense_f4_ptr<AddrMode>(Bj0_bytes, B, ci[p+1], N, shift_or_stride, j0);
                    const float4* pd2 = dense_f4_ptr<AddrMode>(Bj0_bytes, B, ci[p+2], N, shift_or_stride, j0);
                    const float4* pd3 = dense_f4_ptr<AddrMode>(Bj0_bytes, B, ci[p+3], N, shift_or_stride, j0);
                    const float4 d00=*pd0, d10=*pd1, d20=*pd2, d30=*pd3;
                    const double v0=double(wf0), v1=double(wf1), v2=double(wf2), v3=double(wf3);
                    x0 += v0*double(d00.x) + v1*double(d10.x) + v2*double(d20.x) + v3*double(d30.x);
                    y0 += v0*double(d00.y) + v1*double(d10.y) + v2*double(d20.y) + v3*double(d30.y);
                    z0 += v0*double(d00.z) + v1*double(d10.z) + v2*double(d20.z) + v3*double(d30.z);
                    w0 += v0*double(d00.w) + v1*double(d10.w) + v2*double(d20.w) + v3*double(d30.w);
                    if (valid1) {
                        const float4 d01=*(pd0+64), d11=*(pd1+64), d21=*(pd2+64), d31=*(pd3+64);
                        x1 += v0*double(d01.x) + v1*double(d11.x) + v2*double(d21.x) + v3*double(d31.x);
                        y1 += v0*double(d01.y) + v1*double(d11.y) + v2*double(d21.y) + v3*double(d31.y);
                        z1 += v0*double(d01.z) + v1*double(d11.z) + v2*double(d21.z) + v3*double(d31.z);
                        w1 += v0*double(d01.w) + v1*double(d11.w) + v2*double(d21.w) + v3*double(d31.w);
                    }
                }
                for (; p < e; ++p) {
                    const double v = double(val[p]);
                    const float4* pd = dense_f4_ptr<AddrMode>(Bj0_bytes, B, ci[p], N, shift_or_stride, j0);
                    const float4 d0 = *pd;
                    x0+=v*double(d0.x);y0+=v*double(d0.y);z0+=v*double(d0.z);w0+=v*double(d0.w);
                    if (valid1) {
                        const float4 d1 = *(pd + 64);
                        x1+=v*double(d1.x);y1+=v*double(d1.y);z1+=v*double(d1.z);w1+=v*double(d1.w);
                    }
                }
            }
            parts[wy][lx][0]=x0; parts[wy][lx][1]=y0; parts[wy][lx][2]=z0; parts[wy][lx][3]=w0;
            __syncthreads();
            if (wy == 0u && valid0) {
                store_nt(C + row*size_t(N) + j0, float4{
                    float(parts[0][lx][0]+parts[1][lx][0]+parts[2][lx][0]+parts[3][lx][0]),
                    float(parts[0][lx][1]+parts[1][lx][1]+parts[2][lx][1]+parts[3][lx][1]),
                    float(parts[0][lx][2]+parts[1][lx][2]+parts[2][lx][2]+parts[3][lx][2]),
                    float(parts[0][lx][3]+parts[1][lx][3]+parts[2][lx][3]+parts[3][lx][3])});
            }
            __syncthreads();
            parts[wy][lx][0]=x1; parts[wy][lx][1]=y1; parts[wy][lx][2]=z1; parts[wy][lx][3]=w1;
            __syncthreads();
            if (wy == 0u && valid1) {
                store_nt(C + row*size_t(N) + j1, float4{
                    float(parts[0][lx][0]+parts[1][lx][0]+parts[2][lx][0]+parts[3][lx][0]),
                    float(parts[0][lx][1]+parts[1][lx][1]+parts[2][lx][1]+parts[3][lx][1]),
                    float(parts[0][lx][2]+parts[1][lx][2]+parts[2][lx][2]+parts[3][lx][2]),
                    float(parts[0][lx][3]+parts[1][lx][3]+parts[2][lx][3]+parts[3][lx][3])});
            }
            __syncthreads();
        }
        return;
    }

    if (!valid0) return;
    const size_t row = cta_base + wy;
    if (row >= size_t(M)) return;

    float4 acc0{0.f,0.f,0.f,0.f}, acc1{0.f,0.f,0.f,0.f};
    int p = __builtin_amdgcn_readfirstlane(rp[row]);
    const int end = __builtin_amdgcn_readfirstlane(rp[row + 1u]);
    if (valid1) {
        for (; end - p >= 8; p += 8) {
            const float w0=val[p+0], w1=val[p+1], w2=val[p+2], w3=val[p+3];
            const float w4=val[p+4], w5=val[p+5], w6=val[p+6], w7=val[p+7];
            const float4* pd0 = dense_f4_ptr<AddrMode>(Bj0_bytes, B, ci[p+0], N, shift_or_stride, j0);
            const float4* pd1 = dense_f4_ptr<AddrMode>(Bj0_bytes, B, ci[p+1], N, shift_or_stride, j0);
            const float4* pd2 = dense_f4_ptr<AddrMode>(Bj0_bytes, B, ci[p+2], N, shift_or_stride, j0);
            const float4* pd3 = dense_f4_ptr<AddrMode>(Bj0_bytes, B, ci[p+3], N, shift_or_stride, j0);
            const float4* pd4 = dense_f4_ptr<AddrMode>(Bj0_bytes, B, ci[p+4], N, shift_or_stride, j0);
            const float4* pd5 = dense_f4_ptr<AddrMode>(Bj0_bytes, B, ci[p+5], N, shift_or_stride, j0);
            const float4* pd6 = dense_f4_ptr<AddrMode>(Bj0_bytes, B, ci[p+6], N, shift_or_stride, j0);
            const float4* pd7 = dense_f4_ptr<AddrMode>(Bj0_bytes, B, ci[p+7], N, shift_or_stride, j0);
            const float4 d00=*pd0, d01=*(pd0+64), d10=*pd1, d11=*(pd1+64);
            const float4 d20=*pd2, d21=*(pd2+64), d30=*pd3, d31=*(pd3+64);
            const float4 d40=*pd4, d41=*(pd4+64), d50=*pd5, d51=*(pd5+64);
            const float4 d60=*pd6, d61=*(pd6+64), d70=*pd7, d71=*(pd7+64);
            acc0.x+=w0*d00.x;acc0.y+=w0*d00.y;acc0.z+=w0*d00.z;acc0.w+=w0*d00.w; acc1.x+=w0*d01.x;acc1.y+=w0*d01.y;acc1.z+=w0*d01.z;acc1.w+=w0*d01.w;
            acc0.x+=w1*d10.x;acc0.y+=w1*d10.y;acc0.z+=w1*d10.z;acc0.w+=w1*d10.w; acc1.x+=w1*d11.x;acc1.y+=w1*d11.y;acc1.z+=w1*d11.z;acc1.w+=w1*d11.w;
            acc0.x+=w2*d20.x;acc0.y+=w2*d20.y;acc0.z+=w2*d20.z;acc0.w+=w2*d20.w; acc1.x+=w2*d21.x;acc1.y+=w2*d21.y;acc1.z+=w2*d21.z;acc1.w+=w2*d21.w;
            acc0.x+=w3*d30.x;acc0.y+=w3*d30.y;acc0.z+=w3*d30.z;acc0.w+=w3*d30.w; acc1.x+=w3*d31.x;acc1.y+=w3*d31.y;acc1.z+=w3*d31.z;acc1.w+=w3*d31.w;
            acc0.x+=w4*d40.x;acc0.y+=w4*d40.y;acc0.z+=w4*d40.z;acc0.w+=w4*d40.w; acc1.x+=w4*d41.x;acc1.y+=w4*d41.y;acc1.z+=w4*d41.z;acc1.w+=w4*d41.w;
            acc0.x+=w5*d50.x;acc0.y+=w5*d50.y;acc0.z+=w5*d50.z;acc0.w+=w5*d50.w; acc1.x+=w5*d51.x;acc1.y+=w5*d51.y;acc1.z+=w5*d51.z;acc1.w+=w5*d51.w;
            acc0.x+=w6*d60.x;acc0.y+=w6*d60.y;acc0.z+=w6*d60.z;acc0.w+=w6*d60.w; acc1.x+=w6*d61.x;acc1.y+=w6*d61.y;acc1.z+=w6*d61.z;acc1.w+=w6*d61.w;
            acc0.x+=w7*d70.x;acc0.y+=w7*d70.y;acc0.z+=w7*d70.z;acc0.w+=w7*d70.w; acc1.x+=w7*d71.x;acc1.y+=w7*d71.y;acc1.z+=w7*d71.z;acc1.w+=w7*d71.w;
        }
    } else {
        for (; end - p >= 8; p += 8) {
            const float w0=val[p+0], w1=val[p+1], w2=val[p+2], w3=val[p+3];
            const float w4=val[p+4], w5=val[p+5], w6=val[p+6], w7=val[p+7];
            const float4 d0 = *dense_f4_ptr<AddrMode>(Bj0_bytes, B, ci[p+0], N, shift_or_stride, j0);
            const float4 d1 = *dense_f4_ptr<AddrMode>(Bj0_bytes, B, ci[p+1], N, shift_or_stride, j0);
            const float4 d2 = *dense_f4_ptr<AddrMode>(Bj0_bytes, B, ci[p+2], N, shift_or_stride, j0);
            const float4 d3 = *dense_f4_ptr<AddrMode>(Bj0_bytes, B, ci[p+3], N, shift_or_stride, j0);
            const float4 d4 = *dense_f4_ptr<AddrMode>(Bj0_bytes, B, ci[p+4], N, shift_or_stride, j0);
            const float4 d5 = *dense_f4_ptr<AddrMode>(Bj0_bytes, B, ci[p+5], N, shift_or_stride, j0);
            const float4 d6 = *dense_f4_ptr<AddrMode>(Bj0_bytes, B, ci[p+6], N, shift_or_stride, j0);
            const float4 d7 = *dense_f4_ptr<AddrMode>(Bj0_bytes, B, ci[p+7], N, shift_or_stride, j0);
            acc0.x+=w0*d0.x;acc0.y+=w0*d0.y;acc0.z+=w0*d0.z;acc0.w+=w0*d0.w;
            acc0.x+=w1*d1.x;acc0.y+=w1*d1.y;acc0.z+=w1*d1.z;acc0.w+=w1*d1.w;
            acc0.x+=w2*d2.x;acc0.y+=w2*d2.y;acc0.z+=w2*d2.z;acc0.w+=w2*d2.w;
            acc0.x+=w3*d3.x;acc0.y+=w3*d3.y;acc0.z+=w3*d3.z;acc0.w+=w3*d3.w;
            acc0.x+=w4*d4.x;acc0.y+=w4*d4.y;acc0.z+=w4*d4.z;acc0.w+=w4*d4.w;
            acc0.x+=w5*d5.x;acc0.y+=w5*d5.y;acc0.z+=w5*d5.z;acc0.w+=w5*d5.w;
            acc0.x+=w6*d6.x;acc0.y+=w6*d6.y;acc0.z+=w6*d6.z;acc0.w+=w6*d6.w;
            acc0.x+=w7*d7.x;acc0.y+=w7*d7.y;acc0.z+=w7*d7.z;acc0.w+=w7*d7.w;
        }
    }
    for (; p < end; ++p) {
        const float w0 = val[p];
        const float4* pd = dense_f4_ptr<AddrMode>(Bj0_bytes, B, ci[p], N, shift_or_stride, j0);
        const float4 d0 = *pd;
        acc0.x+=w0*d0.x;acc0.y+=w0*d0.y;acc0.z+=w0*d0.z;acc0.w+=w0*d0.w;
        if (valid1) {
            const float4 d1 = *(pd + 64);
            acc1.x+=w0*d1.x;acc1.y+=w0*d1.y;acc1.z+=w0*d1.z;acc1.w+=w0*d1.w;
        }
    }
    store_nt(C + row*size_t(N) + j0, acc0);
    if (valid1) store_nt(C + row*size_t(N) + j1, acc1);
}


// ---------------------------------------------------------------------------
// 5C. Quad4 (aligned4, N >= 1024): 2-Wave/CTA CU-Balanced + AddrMode + +1024/2048/3072B Immediate!
// ---------------------------------------------------------------------------
template<int AddrMode>
__global__ void csr_quad4_b2_fast(
    int M, int N, unsigned int shift_or_stride,
    const int* __restrict__ rp, const int* __restrict__ ci,
    const float* __restrict__ val, const float* __restrict__ B,
    float* __restrict__ C) {
    const unsigned int cta_x = __builtin_amdgcn_readfirstlane(blockIdx.x);
    const unsigned int wy = __builtin_amdgcn_readfirstlane(threadIdx.y); // 0..1

    int total_nnz = 0;
    const bool use_strided = check_strided_heavy(M, rp, ci, total_nnz);
    const size_t G_full = size_t(M) / 2u;
    const size_t row = use_strided
        ? (size_t(cta_x) < G_full ? size_t(wy) * G_full + size_t(cta_x) : 2u * G_full + size_t(wy))
        : (size_t(cta_x) * 2u + size_t(wy));
    if (row >= size_t(M)) return;

    const size_t tile_base = size_t(blockIdx.y) * 1024u;
    const size_t j0 = tile_base + size_t(threadIdx.x) * 4u;
    const size_t j1 = j0 + 256u;
    const size_t j2 = j0 + 512u;
    const size_t j3 = j0 + 768u;
    if (j0 >= size_t(N)) return;
    const bool valid1 = (j1 < size_t(N));
    const bool valid2 = (j2 < size_t(N));
    const bool valid3 = (j3 < size_t(N));
    const bool full_tile = (tile_base + 1024u <= size_t(N));
    const char* __restrict__ Bj0_bytes = reinterpret_cast<const char*>(B + j0);

    float4 acc0{0,0,0,0}, acc1{0,0,0,0}, acc2{0,0,0,0}, acc3{0,0,0,0};
    int p = __builtin_amdgcn_readfirstlane(rp[row]);
    const int end = __builtin_amdgcn_readfirstlane(rp[row + 1u]);

    if (full_tile) {
        for (; end - p >= 4; p += 4) {
            const float w0=val[p], w1=val[p+1], w2=val[p+2], w3=val[p+3];
            const float4* pd0 = dense_f4_ptr<AddrMode>(Bj0_bytes, B, ci[p+0], N, shift_or_stride, j0);
            const float4* pd1 = dense_f4_ptr<AddrMode>(Bj0_bytes, B, ci[p+1], N, shift_or_stride, j0);
            const float4* pd2 = dense_f4_ptr<AddrMode>(Bj0_bytes, B, ci[p+2], N, shift_or_stride, j0);
            const float4* pd3 = dense_f4_ptr<AddrMode>(Bj0_bytes, B, ci[p+3], N, shift_or_stride, j0);
            #define ACC_Q4(wt, pd) do { \
                const float4 d0=*(pd), d1=*((pd)+64), d2=*((pd)+128), d3=*((pd)+192); \
                acc0.x+=(wt)*d0.x;acc0.y+=(wt)*d0.y;acc0.z+=(wt)*d0.z;acc0.w+=(wt)*d0.w; \
                acc1.x+=(wt)*d1.x;acc1.y+=(wt)*d1.y;acc1.z+=(wt)*d1.z;acc1.w+=(wt)*d1.w; \
                acc2.x+=(wt)*d2.x;acc2.y+=(wt)*d2.y;acc2.z+=(wt)*d2.z;acc2.w+=(wt)*d2.w; \
                acc3.x+=(wt)*d3.x;acc3.y+=(wt)*d3.y;acc3.z+=(wt)*d3.z;acc3.w+=(wt)*d3.w; \
            } while (0)
            ACC_Q4(w0, pd0); ACC_Q4(w1, pd1); ACC_Q4(w2, pd2); ACC_Q4(w3, pd3);
            #undef ACC_Q4
        }
        for (; p < end; ++p) {
            const float w0 = val[p];
            const float4* pd = dense_f4_ptr<AddrMode>(Bj0_bytes, B, ci[p], N, shift_or_stride, j0);
            const float4 d0=*pd, d1=*(pd+64), d2=*(pd+128), d3=*(pd+192);
            acc0.x+=w0*d0.x;acc0.y+=w0*d0.y;acc0.z+=w0*d0.z;acc0.w+=w0*d0.w;
            acc1.x+=w0*d1.x;acc1.y+=w0*d1.y;acc1.z+=w0*d1.z;acc1.w+=w0*d1.w;
            acc2.x+=w0*d2.x;acc2.y+=w0*d2.y;acc2.z+=w0*d2.z;acc2.w+=w0*d2.w;
            acc3.x+=w0*d3.x;acc3.y+=w0*d3.y;acc3.z+=w0*d3.z;acc3.w+=w0*d3.w;
        }
    } else {
        #pragma unroll 1
        for (; p < end; ++p) {
            const float w0 = val[p];
            const float4* pd = dense_f4_ptr<AddrMode>(Bj0_bytes, B, ci[p], N, shift_or_stride, j0);
            const float4 d0 = *pd;
            acc0.x+=w0*d0.x;acc0.y+=w0*d0.y;acc0.z+=w0*d0.z;acc0.w+=w0*d0.w;
            if (valid1) { const float4 d=*(pd+64);  acc1.x+=w0*d.x;acc1.y+=w0*d.y;acc1.z+=w0*d.z;acc1.w+=w0*d.w; }
            if (valid2) { const float4 d=*(pd+128); acc2.x+=w0*d.x;acc2.y+=w0*d.y;acc2.z+=w0*d.z;acc2.w+=w0*d.w; }
            if (valid3) { const float4 d=*(pd+192); acc3.x+=w0*d.x;acc3.y+=w0*d.y;acc3.z+=w0*d.z;acc3.w+=w0*d.w; }
        }
    }
    store_nt(C + row*size_t(N) + j0, acc0);
    if (valid1) store_nt(C + row*size_t(N) + j1, acc1);
    if (valid2) store_nt(C + row*size_t(N) + j2, acc2);
    if (valid3) store_nt(C + row*size_t(N) + j3, acc3);
}

// ---------------------------------------------------------------------------
// 6B. Large-M 128-CTA Clean Kernel (pure cta_base, zero dummy CTAs, s16=2, VGPR=47!)
// ---------------------------------------------------------------------------
template<int AddrMode, bool FullTile>
__global__ __launch_bounds__(512) void csr_large_final(
    int M, int N, unsigned int shift_or_stride,
    const int* __restrict__ rp, const int* __restrict__ ci,
    const float* __restrict__ val, const float* __restrict__ B,
    float* __restrict__ C) {
    const size_t j = (size_t(blockIdx.y) * 64u + size_t(threadIdx.x)) * 4u;
    const bool full_n256 = FullTile || (size_t(blockIdx.y) * 256u + 256u <= size_t(N));
    const bool active_col = FullTile || full_n256 || (j < size_t(N));

    const unsigned int cta_x = __builtin_amdgcn_readfirstlane(blockIdx.x);
    const unsigned int wy    = __builtin_amdgcn_readfirstlane(threadIdx.y);
    const unsigned int lx    = threadIdx.x;
    const size_t cta_base    = size_t(cta_x) * 8u;
    const size_t cta_end     = (cta_base + 8u < size_t(M)) ? (cta_base + 8u) : size_t(M);
    const char* __restrict__ Bj_bytes = reinterpret_cast<const char*>(B + j);

    __shared__ union {
        double parts[8][64][4];
        float qparts[2][2][4][64][4];
    } smem;

    int total_nnz = 0;
    const bool use_strided = check_strided_heavy(M, rp, ci, total_nnz);
    const bool local_heavy = (!use_strided) && check_range_local_heavy(cta_base, cta_end, M, total_nnz, rp);

    if (use_strided || local_heavy) {
        const size_t groups = size_t(M) / 8u;
        const size_t own_row = use_strided
            ? (size_t(cta_x) < groups ? size_t(wy) * groups + cta_x : 8u * groups + wy)
            : (cta_base + size_t(wy));
        if (active_col && own_row < size_t(M)) {
            const int ob = __builtin_amdgcn_readfirstlane(rp[own_row]);
            const int oe = __builtin_amdgcn_readfirstlane(rp[own_row + 1u]);
            if (oe - ob < 256) {
                double x = 0, y = 0, z = 0, w = 0;
                accum_fp64_p4<AddrMode>(ob, oe, N, shift_or_stride, j, Bj_bytes, ci, val, B, x, y, z, w);
                store_nt(C + own_row * size_t(N) + j, float4{float(x), float(y), float(z), float(w)});
            }
        }
        for (unsigned r = 0; r < 8u; ++r) {
            const size_t row = use_strided
                ? (size_t(cta_x) < groups ? size_t(r) * groups + cta_x : 8u * groups + r)
                : (cta_base + size_t(r));
            if (row >= size_t(M)) continue;
            const int begin = __builtin_amdgcn_readfirstlane(rp[row]);
            const int end   = __builtin_amdgcn_readfirstlane(rp[row + 1u]);
            if (end - begin < 256) continue;
            const int b = __builtin_amdgcn_readfirstlane(begin + int(int64_t(end - begin) * wy / 8));
            const int e = __builtin_amdgcn_readfirstlane(begin + int(int64_t(end - begin) * (wy + 1u) / 8));
            double x = 0, y = 0, z = 0, w = 0;
            if (active_col) {
                accum_fp64_p4<AddrMode>(b, e, N, shift_or_stride, j, Bj_bytes, ci, val, B, x, y, z, w);
            }
            smem.parts[wy][lx][0]=x; smem.parts[wy][lx][1]=y; smem.parts[wy][lx][2]=z; smem.parts[wy][lx][3]=w;
            __syncthreads();
            if (wy < 4u) {
                smem.parts[wy][lx][0]+=smem.parts[wy+4u][lx][0]; smem.parts[wy][lx][1]+=smem.parts[wy+4u][lx][1];
                smem.parts[wy][lx][2]+=smem.parts[wy+4u][lx][2]; smem.parts[wy][lx][3]+=smem.parts[wy+4u][lx][3];
            }
            __syncthreads();
            if (wy == 0u && active_col) {
                store_nt(C + row * size_t(N) + j, float4{
                    float(smem.parts[0][lx][0]+smem.parts[1][lx][0]+smem.parts[2][lx][0]+smem.parts[3][lx][0]),
                    float(smem.parts[0][lx][1]+smem.parts[1][lx][1]+smem.parts[2][lx][1]+smem.parts[3][lx][1]),
                    float(smem.parts[0][lx][2]+smem.parts[1][lx][2]+smem.parts[2][lx][2]+smem.parts[3][lx][2]),
                    float(smem.parts[0][lx][3]+smem.parts[1][lx][3]+smem.parts[2][lx][3]+smem.parts[3][lx][3])});
            }
            __syncthreads();
        }
        return;
    }

    if (full_n256 && cta_base + 8u <= size_t(M)) {
        const int r0 = __builtin_amdgcn_readfirstlane(rp[cta_base + 0u]);
        const int r1 = __builtin_amdgcn_readfirstlane(rp[cta_base + 1u]);
        const int r4 = __builtin_amdgcn_readfirstlane(rp[cta_base + 4u]);
        const int r5 = __builtin_amdgcn_readfirstlane(rp[cta_base + 5u]);
        const int da = r1 - r0, db = r5 - r4;
        if (da >= 32 && db >= 32) {
            const int r2 = __builtin_amdgcn_readfirstlane(rp[cta_base + 2u]);
            const int r3 = __builtin_amdgcn_readfirstlane(rp[cta_base + 3u]);
            const int r6 = __builtin_amdgcn_readfirstlane(rp[cta_base + 6u]);
            const int r7 = __builtin_amdgcn_readfirstlane(rp[cta_base + 7u]);
            const int r8 = __builtin_amdgcn_readfirstlane(rp[cta_base + 8u]);
            if (da == r2-r1 && da == r3-r2 && da == r4-r3 &&
                db == r6-r5 && db == r7-r6 && db == r8-r7 &&
                __builtin_amdgcn_readfirstlane(ci[r0]) == __builtin_amdgcn_readfirstlane(ci[r1]) &&
                __builtin_amdgcn_readfirstlane(ci[r0]) == __builtin_amdgcn_readfirstlane(ci[r2]) &&
                __builtin_amdgcn_readfirstlane(ci[r0]) == __builtin_amdgcn_readfirstlane(ci[r3]) &&
                __builtin_amdgcn_readfirstlane(ci[r4]) == __builtin_amdgcn_readfirstlane(ci[r5]) &&
                __builtin_amdgcn_readfirstlane(ci[r4]) == __builtin_amdgcn_readfirstlane(ci[r6]) &&
                __builtin_amdgcn_readfirstlane(ci[r4]) == __builtin_amdgcn_readfirstlane(ci[r7])) {
                const unsigned int half = wy >> 2;
                const unsigned int sub_wy = wy & 3u;
                const size_t q_base = cta_base + size_t(half) * 4u;
                const int q0 = (half == 0u) ? r0 : r4;
                const int q1 = (half == 0u) ? r1 : r5;
                const int q2 = (half == 0u) ? r2 : r6;
                const int q3 = (half == 0u) ? r3 : r7;
                const int d0 = (half == 0u) ? da : db;
                const int sb = __builtin_amdgcn_readfirstlane(int(int64_t(d0) * sub_wy / 4));
                const int se = __builtin_amdgcn_readfirstlane(int(int64_t(d0) * (sub_wy + 1u) / 4));
                int p0 = q0 + sb, p1 = q1 + sb, p2 = q2 + sb, p3 = q3 + sb;
                const int lim0 = q0 + se;
                float4 acc0{0,0,0,0}, acc1{0,0,0,0}, acc2{0,0,0,0}, acc3{0,0,0,0};
                for (; lim0 - p0 >= 4; p0+=4, p1+=4, p2+=4, p3+=4) {
                    const int k0=ci[p0+0], k1=ci[p0+1], k2=ci[p0+2], k3=ci[p0+3];
                    if (k0!=ci[p1+0]||k1!=ci[p1+1]||k2!=ci[p1+2]||k3!=ci[p1+3]||
                        k0!=ci[p2+0]||k1!=ci[p2+1]||k2!=ci[p2+2]||k3!=ci[p2+3]||
                        k0!=ci[p3+0]||k1!=ci[p3+1]||k2!=ci[p3+2]||k3!=ci[p3+3]) break;
                    const float4 v0 = *dense_f4_ptr<AddrMode>(Bj_bytes, B, k0, N, shift_or_stride, j);
                    const float4 v1 = *dense_f4_ptr<AddrMode>(Bj_bytes, B, k1, N, shift_or_stride, j);
                    const float4 v2 = *dense_f4_ptr<AddrMode>(Bj_bytes, B, k2, N, shift_or_stride, j);
                    const float4 v3 = *dense_f4_ptr<AddrMode>(Bj_bytes, B, k3, N, shift_or_stride, j);
                    const float w00=val[p0+0],w10=val[p1+0],w20=val[p2+0],w30=val[p3+0];
                    const float w01=val[p0+1],w11=val[p1+1],w21=val[p2+1],w31=val[p3+1];
                    const float w02=val[p0+2],w12=val[p1+2],w22=val[p2+2],w32=val[p3+2];
                    const float w03=val[p0+3],w13=val[p1+3],w23=val[p2+3],w33=val[p3+3];
                    acc0.x+=w00*v0.x+w01*v1.x+w02*v2.x+w03*v3.x; acc0.y+=w00*v0.y+w01*v1.y+w02*v2.y+w03*v3.y;
                    acc0.z+=w00*v0.z+w01*v1.z+w02*v2.z+w03*v3.z; acc0.w+=w00*v0.w+w01*v1.w+w02*v2.w+w03*v3.w;
                    acc1.x+=w10*v0.x+w11*v1.x+w12*v2.x+w13*v3.x; acc1.y+=w10*v0.y+w11*v1.y+w12*v2.y+w13*v3.y;
                    acc1.z+=w10*v0.z+w11*v1.z+w12*v2.z+w13*v3.z; acc1.w+=w10*v0.w+w11*v1.w+w12*v2.w+w13*v3.w;
                    acc2.x+=w20*v0.x+w21*v1.x+w22*v2.x+w23*v3.x; acc2.y+=w20*v0.y+w21*v1.y+w22*v2.y+w23*v3.y;
                    acc2.z+=w20*v0.z+w21*v1.z+w22*v2.z+w23*v3.z; acc2.w+=w20*v0.w+w21*v1.w+w22*v2.w+w23*v3.w;
                    acc3.x+=w30*v0.x+w31*v1.x+w32*v2.x+w33*v3.x; acc3.y+=w30*v0.y+w31*v1.y+w32*v2.y+w33*v3.y;
                    acc3.z+=w30*v0.z+w31*v1.z+w32*v2.z+w33*v3.z; acc3.w+=w30*v0.w+w31*v1.w+w32*v2.w+w33*v3.w;
                }
                for (; p0 < lim0; ++p0, ++p1, ++p2, ++p3) {
                    const int col0=ci[p0], col1=ci[p1], col2=ci[p2], col3=ci[p3];
                    const float w0=val[p0], w1=val[p1], w2=val[p2], w3=val[p3];
                    if (col0==col1 && col0==col2 && col0==col3) {
                        const float4 d = *dense_f4_ptr<AddrMode>(Bj_bytes, B, col0, N, shift_or_stride, j);
                        acc0.x+=w0*d.x;acc0.y+=w0*d.y;acc0.z+=w0*d.z;acc0.w+=w0*d.w;
                        acc1.x+=w1*d.x;acc1.y+=w1*d.y;acc1.z+=w1*d.z;acc1.w+=w1*d.w;
                        acc2.x+=w2*d.x;acc2.y+=w2*d.y;acc2.z+=w2*d.z;acc2.w+=w2*d.w;
                        acc3.x+=w3*d.x;acc3.y+=w3*d.y;acc3.z+=w3*d.z;acc3.w+=w3*d.w;
                    } else {
                        const float4 d0v=*dense_f4_ptr<AddrMode>(Bj_bytes,B,col0,N,shift_or_stride,j);
                        const float4 d1v=*dense_f4_ptr<AddrMode>(Bj_bytes,B,col1,N,shift_or_stride,j);
                        const float4 d2v=*dense_f4_ptr<AddrMode>(Bj_bytes,B,col2,N,shift_or_stride,j);
                        const float4 d3v=*dense_f4_ptr<AddrMode>(Bj_bytes,B,col3,N,shift_or_stride,j);
                        acc0.x+=w0*d0v.x;acc0.y+=w0*d0v.y;acc0.z+=w0*d0v.z;acc0.w+=w0*d0v.w;
                        acc1.x+=w1*d1v.x;acc1.y+=w1*d1v.y;acc1.z+=w1*d1v.z;acc1.w+=w1*d1v.w;
                        acc2.x+=w2*d2v.x;acc2.y+=w2*d2v.y;acc2.z+=w2*d2v.z;acc2.w+=w2*d2v.w;
                        acc3.x+=w3*d3v.x;acc3.y+=w3*d3v.y;acc3.z+=w3*d3v.z;acc3.w+=w3*d3v.w;
                    }
                }
                smem.qparts[half][0][sub_wy][lx][0]=acc0.x; smem.qparts[half][0][sub_wy][lx][1]=acc0.y; smem.qparts[half][0][sub_wy][lx][2]=acc0.z; smem.qparts[half][0][sub_wy][lx][3]=acc0.w;
                smem.qparts[half][1][sub_wy][lx][0]=acc1.x; smem.qparts[half][1][sub_wy][lx][1]=acc1.y; smem.qparts[half][1][sub_wy][lx][2]=acc1.z; smem.qparts[half][1][sub_wy][lx][3]=acc1.w;
                __syncthreads();
                if (sub_wy < 2u) {
                    store_nt(C + (q_base + size_t(sub_wy)) * size_t(N) + j, float4{
                        smem.qparts[half][sub_wy][0][lx][0]+smem.qparts[half][sub_wy][1][lx][0]+smem.qparts[half][sub_wy][2][lx][0]+smem.qparts[half][sub_wy][3][lx][0],
                        smem.qparts[half][sub_wy][0][lx][1]+smem.qparts[half][sub_wy][1][lx][1]+smem.qparts[half][sub_wy][2][lx][1]+smem.qparts[half][sub_wy][3][lx][1],
                        smem.qparts[half][sub_wy][0][lx][2]+smem.qparts[half][sub_wy][1][lx][2]+smem.qparts[half][sub_wy][2][lx][2]+smem.qparts[half][sub_wy][3][lx][2],
                        smem.qparts[half][sub_wy][0][lx][3]+smem.qparts[half][sub_wy][1][lx][3]+smem.qparts[half][sub_wy][2][lx][3]+smem.qparts[half][sub_wy][3][lx][3]});
                }
                __syncthreads();
                smem.qparts[half][0][sub_wy][lx][0]=acc2.x; smem.qparts[half][0][sub_wy][lx][1]=acc2.y; smem.qparts[half][0][sub_wy][lx][2]=acc2.z; smem.qparts[half][0][sub_wy][lx][3]=acc2.w;
                smem.qparts[half][1][sub_wy][lx][0]=acc3.x; smem.qparts[half][1][sub_wy][lx][1]=acc3.y; smem.qparts[half][1][sub_wy][lx][2]=acc3.z; smem.qparts[half][1][sub_wy][lx][3]=acc3.w;
                __syncthreads();
                if (sub_wy >= 2u) {
                    const unsigned idx = sub_wy - 2u;
                    store_nt(C + (q_base + size_t(sub_wy)) * size_t(N) + j, float4{
                        smem.qparts[half][idx][0][lx][0]+smem.qparts[half][idx][1][lx][0]+smem.qparts[half][idx][2][lx][0]+smem.qparts[half][idx][3][lx][0],
                        smem.qparts[half][idx][0][lx][1]+smem.qparts[half][idx][1][lx][1]+smem.qparts[half][idx][2][lx][1]+smem.qparts[half][idx][3][lx][1],
                        smem.qparts[half][idx][0][lx][2]+smem.qparts[half][idx][1][lx][2]+smem.qparts[half][idx][2][lx][2]+smem.qparts[half][idx][3][lx][2],
                        smem.qparts[half][idx][0][lx][3]+smem.qparts[half][idx][1][lx][3]+smem.qparts[half][idx][2][lx][3]+smem.qparts[half][idx][3][lx][3]});
                }
                return;
            }
        }
    }

    if (!active_col) return;
    const size_t row = cta_base + size_t(wy);
    if (row >= size_t(M)) return;
    const int row_begin = __builtin_amdgcn_readfirstlane(rp[row]);
    const int row_end   = __builtin_amdgcn_readfirstlane(rp[row + 1u]);
    float4 acc{0.f, 0.f, 0.f, 0.f};
    acc = vector4_fast_p4<AddrMode>(N, shift_or_stride, row_begin, row_end, j, ci, val, B, acc);
    store_nt(C + row * size_t(N) + j, acc);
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
    double acc0 = 0.0;
    double acc1 = 0.0;
    const int end = rp[row + 1];
    int p = rp[row];

    if (full_tile1) {
        for (; end - p >= 4; p += 4) {
            const double w0 = double(val[p]);
            const size_t b0 = size_t(ci[p]) * size_t(N);
            acc0 += w0 * double(B[b0 + j0]);
            acc1 += w0 * double(B[b0 + j1]);

            const double w1 = double(val[p + 1]);
            const size_t b1 = size_t(ci[p + 1]) * size_t(N);
            acc0 += w1 * double(B[b1 + j0]);
            acc1 += w1 * double(B[b1 + j1]);

            const double w2 = double(val[p + 2]);
            const size_t b2 = size_t(ci[p + 2]) * size_t(N);
            acc0 += w2 * double(B[b2 + j0]);
            acc1 += w2 * double(B[b2 + j1]);

            const double w3 = double(val[p + 3]);
            const size_t b3 = size_t(ci[p + 3]) * size_t(N);
            acc0 += w3 * double(B[b3 + j0]);
            acc1 += w3 * double(B[b3 + j1]);
        }
        for (; p < end; ++p) {
            const double a = double(val[p]);
            const size_t b = size_t(ci[p]) * size_t(N);
            acc0 += a * double(B[b + j0]);
            acc1 += a * double(B[b + j1]);
        }
    } else {
        for (; end - p >= 4; p += 4) {
            const double w0 = double(val[p]);
            const size_t b0 = size_t(ci[p]) * size_t(N);
            acc0 += w0 * double(B[b0 + j0]);
            if (valid1) acc1 += w0 * double(B[b0 + j1]);

            const double w1 = double(val[p + 1]);
            const size_t b1 = size_t(ci[p + 1]) * size_t(N);
            acc0 += w1 * double(B[b1 + j0]);
            if (valid1) acc1 += w1 * double(B[b1 + j1]);

            const double w2 = double(val[p + 2]);
            const size_t b2 = size_t(ci[p + 2]) * size_t(N);
            acc0 += w2 * double(B[b2 + j0]);
            if (valid1) acc1 += w2 * double(B[b2 + j1]);

            const double w3 = double(val[p + 3]);
            const size_t b3 = size_t(ci[p + 3]) * size_t(N);
            acc0 += w3 * double(B[b3 + j0]);
            if (valid1) acc1 += w3 * double(B[b3 + j1]);
        }
        for (; p < end; ++p) {
            const double a = double(val[p]);
            const size_t b = size_t(ci[p]) * size_t(N);
            acc0 += a * double(B[b + j0]);
            if (valid1) acc1 += a * double(B[b + j1]);
        }
    }
    C[row * size_t(N) + j0] = float(acc0);
    if (valid1) C[row * size_t(N) + j1] = float(acc1);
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

static void ns_spmm_chunk(int M, int N, int K, const int* rp, const int* ci,
                          const float* val, const float* B, float* C, hipStream_t stream) {
    if (M <= 0 || N <= 0) return;
    const unsigned int uN = static_cast<unsigned int>(N);
    const bool aligned4 = (((reinterpret_cast<std::uintptr_t>(B) |
                             reinterpret_cast<std::uintptr_t>(C)) & 15u) |
                           (uN & 3u)) == 0;
    const bool idx32 = (K >= 0) && (uint64_t(K) * uint64_t(uN) < (1ULL << 29));
    const bool pow2  = idx32 && ((uN & (uN - 1u)) == 0u);
    const unsigned int shift_or_stride = pow2 ? (static_cast<unsigned int>(__builtin_ctz(uN)) + 2u) : (uN * 4u);

    #define DISPATCH_ADDR(KERN, GRID, BLOCK, ...) do { \
        if (pow2)       hipLaunchKernelGGL((KERN<2, ##__VA_ARGS__>), GRID, BLOCK, 0, stream, M, N, shift_or_stride, rp, ci, val, B, C); \
        else if (idx32) hipLaunchKernelGGL((KERN<1, ##__VA_ARGS__>), GRID, BLOCK, 0, stream, M, N, shift_or_stride, rp, ci, val, B, C); \
        else            hipLaunchKernelGGL((KERN<0, ##__VA_ARGS__>), GRID, BLOCK, 0, stream, M, N, shift_or_stride, rp, ci, val, B, C); \
    } while (0)

    if (aligned4 && M >= 32 && N > 256 && N < 512) {
        if (N > 288 && N < 384 && M > 512) {
            const dim3 block(64, 4);
            const dim3 grid((size_t(M) + 3) / 4, (size_t(N) + 511) / 512);
            DISPATCH_ADDR(csr_dual4_partial_fast, grid, block);
            return;
        }
        if (M <= 256 || M >= 640) {
            const dim3 block(64, 4);
            const dim3 grid((size_t(M) + 3) / 4, (size_t(N) + 255) / 256);
            DISPATCH_ADDR(csr_small_4wave_vector4, grid, block);
        } else {
            const dim3 block(64, 4);
            const dim3 grid((size_t(M) + 1) / 2, (size_t(N) + 255) / 256);
            DISPATCH_ADDR(csr_mid_4wave_2row_vector4, grid, block);
        }
        return;
    }

    if (aligned4 && N >= 128 && (N <= 256 || N >= 512)) {
        if (N <= 256) {
            if (M <= 256) {
                const dim3 block(64, 4);
                const dim3 grid((size_t(M) + 3) / 4, (size_t(N) + 255) / 256);
                DISPATCH_ADDR(csr_small_4wave_vector4, grid, block);
            } else if (M < 640) {
                const dim3 block(64, 4);
                const dim3 grid((size_t(M) + 1) / 2, (size_t(N) + 255) / 256);
                DISPATCH_ADDR(csr_mid_4wave_2row_vector4, grid, block);
            } else {
                const dim3 block(64, 8);
                const dim3 grid((size_t(M) + 7) / 8, (size_t(N) + 255) / 256);
                DISPATCH_ADDR(csr_large_final, grid, block, false);
            }
        } else if (N >= 1024) {
            const dim3 block(64, 2);
            const dim3 grid((size_t(M) + 1) / 2, (size_t(N) + 1023) / 1024);
            DISPATCH_ADDR(csr_quad4_b2_fast, grid, block);
        } else {
            if ((uN & 511u) == 0u) {
                if (M <= 256) {
                    const dim3 block(64, 8);
                    const dim3 grid((size_t(M) + 7) / 8, (size_t(N) + 511) / 512);
                    DISPATCH_ADDR(csr_small_8wave_dual4_full, grid, block);
                } else {
                    const dim3 block(64, 2);
                    const dim3 grid((size_t(M) + 1) / 2, (size_t(N) + 511) / 512);
                    DISPATCH_ADDR(csr_dual4_full_b2_fast, grid, block, 8);
                }
            } else {
                const dim3 block(64, 4);
                const dim3 grid((size_t(M) + 3) / 4, (size_t(N) + 511) / 512);
                DISPATCH_ADDR(csr_dual4_partial_fast, grid, block);
            }
        }
        return;
    }

    if (aligned4 && N <= 64) {
        const dim3 grid((size_t(M) + 1) / 2, 1);
        const dim3 block(64, 2);
        DISPATCH_ADDR(csr_wave64_narrow64_fast, grid, block);
        return;
    }

    #undef DISPATCH_ADDR

    if (aligned4 && N <= 256) {
        const dim3 grid((size_t(M) + Rows - 1) / Rows, (size_t(N) + Group * 4 - 1) / (Group * 4));
        const dim3 block(Group, Rows);
        hipLaunchKernelGGL(csr_vector4_tile, grid, block, 0, stream, M, N, rp, ci, val, B, C);
        return;
    }
    if (aligned4 && N > 256) {
        launch_dual4(M, N, rp, ci, val, B, C, stream);
        return;
    }
    if (N > 256) launch_coop_wide8(M, N, rp, ci, val, B, C, stream);
    else launch_wave64_scalar_tile2(M, N, rp, ci, val, B, C, stream);
    return;
}

extern "C" void ns_spmm(int M, int N, int K, const int* rp, const int* ci,
                         const float* val, const float* B, float* C, hipStream_t stream) {
    if (M <= 0 || N <= 0) return;
    constexpr size_t MAX_M_CHUNK = 1u << 24;
    if (size_t(M) <= MAX_M_CHUNK) {
        ns_spmm_chunk(M, N, K, rp, ci, val, B, C, stream);
        return;
    }
    for (size_t row_off = 0; row_off < size_t(M); ) {
        const size_t rem = size_t(M) - row_off;
        const int chunk_m = int(rem > MAX_M_CHUNK ? MAX_M_CHUNK : rem);
        ns_spmm_chunk(chunk_m, N, K, rp + row_off, ci, val, B,
                      C + row_off * size_t(N), stream);
        row_off += size_t(chunk_m);
    }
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
    const int num_words = int((size_t(K) + 31u) / 32u);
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
                const size_t k = size_t(w) * 32u + size_t(bit);
                m &= (m - 1u);
                const float w_val = W[w_row + k];
                const size_t b_base = k * size_t(N);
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
                const size_t k = size_t(w) * 32u + size_t(bit);
                m &= (m - 1u);
                const float w_val = W[w_row + k];
                const size_t b_base = k * size_t(N);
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
    const int num_words = int((size_t(K) + 31u) / 32u);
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
                const size_t k = size_t(w) * 32u + size_t(bit);
                m &= (m - 1u);
                const float w_val = W[w_row + k];
                const size_t b_base = k * size_t(N);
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
                const size_t k = size_t(w) * 32u + size_t(bit);
                m &= (m - 1u);
                const float w_val = W[w_row + k];
                const size_t b_base = k * size_t(N);
                acc0 += w_val * B[b_base + j0];
                if (valid1) acc1 += w_val * B[b_base + j1];
            }
        }
    }
    C[row * size_t(N) + j0] = acc0;
    if (valid1) C[row * size_t(N) + j1] = acc1;
}

static void ns_spmm_fused_mask_chunk(int M, int N, int K,
                                     const float* W, const float* B,
                                     const unsigned int* mask_words,
                                     float* C, hipStream_t stream) {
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
    return;
}

extern "C" void ns_spmm_fused_mask(int M, int N, int K,
                                   const float* W, const float* B,
                                   const unsigned int* mask_words,
                                   float* C, hipStream_t stream) {
    if (M <= 0 || N <= 0 || !C) return;
    if (K == 0) { (void)hipMemsetAsync(C, 0, size_t(M) * size_t(N) * sizeof(float), stream); return; }
    if (K < 0 || !W || !B || !mask_words) return;
    constexpr size_t MAX_M_CHUNK = 1u << 24;
    if (size_t(M) <= MAX_M_CHUNK) {
        ns_spmm_fused_mask_chunk(M, N, K, W, B, mask_words, C, stream);
        return;
    }
    for (size_t row_off = 0; row_off < size_t(M); ) {
        const size_t rem = size_t(M) - row_off;
        const int chunk_m = int(rem > MAX_M_CHUNK ? MAX_M_CHUNK : rem);
        ns_spmm_fused_mask_chunk(chunk_m, N, K, W + row_off * size_t(K), B, mask_words,
                                 C + row_off * size_t(N), stream);
        row_off += size_t(chunk_m);
    }
    return;
}
