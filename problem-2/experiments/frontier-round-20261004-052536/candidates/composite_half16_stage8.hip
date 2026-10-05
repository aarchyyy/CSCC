// Original implementation for this competition; register tiling, fp32.
// Shape/alignment dispatch combines independently measured paths:
// small aligned multiples-of-four: original vector4+p4;
// small scalar fallback: original 32-strided Regs2+p4;
// wide aligned multiples-of-four: two float4 accumulators, p1;
// other wide inputs: 32-lane cooperative CSR reads, strided Regs8, original p order.
// Each output consumes CSR terms in the original p order; no input caching.
// Experimental: exact ordered CSR identity permits per-call shared-B reuse.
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

// Current row lengths determine a CTA-local exceptional row; no content cache.
// This is the old split geometry predicate, used here only to schedule raw reads.
__device__ __forceinline__ bool select_numeric_long_row(
    const int* lengths, int& owner) {
    owner = 0;
    int maximum = lengths[0];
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

// Identical output arithmetic and width-32 broadcasts to the current wide path.
template<int Regs>
__device__ __forceinline__ void accumulate_numeric_normal_row(
    int N, int begin, int end, int lane, size_t first,
    const int* __restrict__ ci, const float* __restrict__ val,
    const float* __restrict__ B, float (&acc)[Regs]) {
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
            for (int q = 0; q < Regs; ++q) {
                const size_t j = first + size_t(q) * Group;
                if (j < size_t(N)) acc[q] += weight * B[b + j];
            }
        }
        base += count;
    }
}

// The CTA cooperatively loads consecutive raw terms, never partial sums.
// Only the owner accumulates them, retaining the original p order and fp32 FMA.
template<int Regs, int Items>
__global__ void csr_numeric_long_stage(
    int M, int N, const int* __restrict__ rp, const int* __restrict__ ci,
    const float* __restrict__ val, const float* __restrict__ B,
    float* __restrict__ C) {
    static_assert(Regs == 8, "numeric long staging uses Regs8");
    static_assert(Items == 4 || Items == 8, "only independently screened sizes");
    const int lane = int(threadIdx.x);
    const int group = int(threadIdx.y);
    const size_t row = size_t(blockIdx.x) * Rows + size_t(group);
    const size_t first = size_t(blockIdx.y) * (Group * Regs) + size_t(lane);
    const bool valid_row = row < size_t(M);
    const int begin = valid_row ? rp[row] : 0;
    const int end = valid_row ? rp[row + 1] : 0;
    __shared__ int lengths[Rows];
    // Contiguous lane indexes at fixed (output, term) avoid stride-Regs LDS reads.
    __shared__ float dense[Regs][Items][Group];
    __shared__ float weights[Items];
    if (lane == 0) lengths[group] = end - begin;
    __syncthreads();
    int owner = 0;
    const bool stage = select_numeric_long_row(lengths, owner);
    float acc[Regs] = {};
    if (valid_row && (!stage || group != owner)) {
        accumulate_numeric_normal_row<Regs>(N, begin, end, lane, first, ci, val, B, acc);
        #pragma unroll
        for (int q = 0; q < Regs; ++q) {
            const size_t j = first + size_t(q) * Group;
            if (j < size_t(N)) C[row * size_t(N) + j] = acc[q];
        }
    }
    // Uniform CTA decision. There are no barriers after this non-staging return.
    if (!stage) return;
    const size_t long_row = size_t(blockIdx.x) * Rows + size_t(owner);
    // A selected positive length proves this owner is a valid nonempty row.
    const int long_begin = rp[long_row];
    const int long_end = rp[long_row + 1];
    // The owner skipped normal work above, so its accumulator is still +0.
    // Every CTA thread enters every iteration, including invalid M/N lanes.
    for (int base = long_begin; base < long_end; ) {
        const int count = long_end - base < Items ? long_end - base : Items;
        if (group < Items) {
            const bool valid_term = group < count;
            int column = 0;
            float weight = 0.f;
            if (lane == 0 && valid_term) {
                // Only form base+group when it is <=long_end-1; no signed overflow.
                const int p = base + group;
                column = ci[p];
                weight = val[p];
            }
            // All 32 lanes in this loading group participate, including N tails.
            column = __shfl(column, 0, Group);
            if (lane == 0) weights[group] = weight;
            const size_t b = size_t(column) * size_t(N);
            #pragma unroll
            for (int q = 0; q < Regs; ++q) {
                const size_t j = first + size_t(q) * Group;
                dense[q][group][lane] = valid_term && j < size_t(N) ? B[b + j] : 0.f;
            }
        }
        __syncthreads();
        if (group == owner) {
            // Keep the source CSR addition sequence. Raw B and weight retain
            // their fp32 bits across LDS; there is no rounded intermediate product.
            for (int k = 0; k < count; ++k) {
                const float weight = weights[k];
                #pragma unroll
                for (int q = 0; q < Regs; ++q) {
                    const size_t j = first + size_t(q) * Group;
                    if (j < size_t(N)) acc[q] += weight * dense[q][k][lane];
                }
            }
        }
        // The next batch cannot overwrite any value before the owner consumes it.
        __syncthreads();
        // Adding count rather than Items keeps base<=long_end<=INT_MAX.
        base += count;
    }
    if (group == owner) {
        #pragma unroll
        for (int q = 0; q < Regs; ++q) {
            const size_t j = first + size_t(q) * Group;
            if (j < size_t(N)) C[long_row * size_t(N) + j] = acc[q];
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
// Exact online cross-row B reuse. Every block owns the same R8/tile128
// outputs as csr_vector4_tile. A prefix can reject a match, never establish it.
// All participating rows must pass the full ordered ci comparison before B
// is shared; values remain independent and each output retains original p order.
__global__ void csr_sharedB_exact8(
    int M, int N, const int* __restrict__ rp, const int* __restrict__ ci,
    const float* __restrict__ val, const float* __restrict__ B,
    float* __restrict__ C) {
    constexpr int SparseChunk = 16;
    __shared__ float2 shared_dense[SparseChunk][Group];
    __shared__ int shared_rows[SparseChunk];
    const size_t first_row = size_t(blockIdx.x) * Rows;
    const size_t row = first_row + threadIdx.y;
    const int lane = int(threadIdx.x);
    const size_t column_tile = size_t(blockIdx.y) * (Group * 4);
    const size_t j = column_tile + size_t(lane) * 4;
    const bool valid_row = row < size_t(M);
    // The grid guarantees first_row < M. Invalid final-block rows do not read rp.
    const int reference_begin = rp[first_row];
    const int reference_end = rp[first_row + 1];
    const int reference_length = reference_end - reference_begin;
    const int begin = valid_row ? rp[row] : 0;
    const int end = valid_row ? rp[row + 1] : 0;
    const int length = end - begin;
    const size_t remaining_rows = size_t(M) - first_row;
    const int participating_rows = remaining_rows < size_t(Rows)
        ? int(remaining_rows) : Rows;

    bool exact_match = false;
    // Below four complete sparse chunks, skip online comparison and CTA votes.
    // The reference length is CTA-uniform; it is freshly read each invocation.
    if (reference_length >= 64 && participating_rows >= 2) {
        int mismatch = participating_rows < 2;
        if (valid_row && length != reference_length) mismatch = 1;
        // Mismatched lengths cannot issue a speculative read beyond this row.
        if (valid_row && length == reference_length && lane < 4 && lane < length) {
            if (ci[size_t(begin) + size_t(lane)] !=
                ci[size_t(reference_begin) + size_t(lane)]) mismatch = 1;
        }
        const bool prefix_rejected = __syncthreads_or(mismatch) != 0;
        exact_match = !prefix_rejected;
        if (!prefix_rejected) {
            mismatch = 0;
            // size_t offsets protect the final stride near the int32 CSR limit.
            if (valid_row) {
                for (size_t offset = size_t(4 + lane);
                     offset < size_t(reference_length); offset += Group) {
                    if (ci[size_t(begin) + offset] !=
                        ci[size_t(reference_begin) + offset]) mismatch = 1;
                }
            }
            exact_match = __syncthreads_or(mismatch) == 0;
        }

    }

    // exact_match is uniform across the entire block. The unchanged fallback
    // has no block barrier; its original row/column returns are now safe.
    if (!exact_match) {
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
        return;
    }

    float4 acc{0.f, 0.f, 0.f, 0.f};
    const bool valid_output = valid_row && j < size_t(N);
    const int tid = int(threadIdx.y) * Group + lane;
    // All threads execute every barrier, including incomplete M/N tails.
    for (int offset = 0; offset < reference_length; ) {
        const int count = reference_length - offset < SparseChunk
            ? reference_length - offset : SparseChunk;
        for (int vector_index = tid; vector_index < SparseChunk * Group;
             vector_index += Rows * Group) {
            const int sparse_index = vector_index / Group;
            const int vector_column = vector_index % Group;
            const size_t dense_column = column_tile + size_t(vector_column) * 4;
            if (sparse_index < count && dense_column < size_t(N)) {
                const int input_row = ci[reference_begin + offset + sparse_index];
                const size_t b = size_t(input_row) * size_t(N) + dense_column;
                shared_dense[sparse_index][vector_column] =
                    *reinterpret_cast<const float2*>(B + b);
                if (vector_column == 0) shared_rows[sparse_index] = input_row;
            }
        }
        __syncthreads();
        if (valid_output) {
            // An absent CSR term never performs arithmetic, including 0*Inf.
            for (int q = 0; q < count; ++q) {
                const float weight = val[begin + offset + q];
                const float2 lower = shared_dense[q][lane];
                const size_t b = size_t(shared_rows[q]) * size_t(N) + j;
                const float2 upper = *reinterpret_cast<const float2*>(B + b + 2);
                acc.x += weight * lower.x;
                acc.y += weight * lower.y;
                acc.z += weight * upper.x;
                acc.w += weight * upper.y;
            }
        }
        // Consumers finish before any producer overwrites the shared tile.
        __syncthreads();
        offset += count;
    }
    if (valid_output) {
        *reinterpret_cast<float4*>(C + row * size_t(N) + j) = acc;
    }
}

// Host dispatch guarantees aligned B/C and an N stride divisible by four.
// Each group is tested separately: every issued float4 is complete and aligned.
__global__ void csr_vector4_saved(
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
    hipLaunchKernelGGL((csr_numeric_long_stage<8, 8>), grid, block, 0, stream,
                       M, N, rp, ci, val, B, C);
}
extern "C" void ns_spmm(int M, int N, int K, const int* rp, const int* ci,
                         const float* val, const float* B, float* C, hipStream_t stream) {
    if (M <= 0 || N <= 0) return;
    const bool aligned = (reinterpret_cast<std::uintptr_t>(B) & 15u) == 0 &&
                         (reinterpret_cast<std::uintptr_t>(C) & 15u) == 0;
    if (N >= Group * 4 && N <= 256 && N % (Group * 4) == 0 && aligned) {
        const dim3 grid((size_t(M) + Rows - 1) / Rows,
                       (size_t(N) + Group * 4 - 1) / (Group * 4));
        const dim3 block(Group, Rows);
        hipLaunchKernelGGL(csr_sharedB_exact8, grid, block, 0, stream,
                           M, N, rp, ci, val, B, C);
        return;
    }
    if (N <= 256 && N % 4 == 0 && aligned) {
        const dim3 grid((size_t(M) + Rows - 1) / Rows,
                       (size_t(N) + Group * 4 - 1) / (Group * 4));
        const dim3 block(Group, Rows);
        hipLaunchKernelGGL(csr_vector4_saved, grid, block, 0, stream,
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
