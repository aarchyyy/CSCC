#include <hip/hip_runtime.h>
#include <hip/hip_fp16.h>
#include <stdint.h>
#include <limits.h>
#include <math.h>

// Exact comparisons and Boolean reductions: no floating sum.
// DCU wave64. Scratch arrays contain B * ceil(N/1024) (vec4) or B * ceil(N/256) entries.
namespace {
constexpr int WG = 256;
constexpr int WAVE = 64;
struct State { float value; int index; int finite; };
__device__ __forceinline__ State identity() {
    return {-INFINITY, INT_MAX, 1};
}
__device__ __forceinline__ State merge(State a, State b) {
    const int all_finite = a.finite & b.finite;
    // Equal values include +0/-0: preserve the smallest original index.
    if (b.value > a.value || (b.value == a.value && b.index < a.index)) a = b;
    a.finite = all_finite;
    return a;
}
__device__ __forceinline__ State wave_reduce(State a) {
    for (int distance = 32; distance > 0; distance >>= 1) {
        State b {__shfl_down(a.value, distance, WAVE),
                 __shfl_down(a.index, distance, WAVE),
                 __shfl_down(a.finite, distance, WAVE)};
        a = merge(a, b);
    }
    return a;
}
// Only lane0's result is consumed; the other lanes' return values are unspecified.
__device__ __forceinline__ State block_reduce(State a, float* sv, int* si, int* sf) {
    a = wave_reduce(a);
    const int lane = threadIdx.x & 63;
    const int wave = threadIdx.x >> 6;
    if (lane == 0) { sv[wave] = a.value; si[wave] = a.index; sf[wave] = a.finite; }
    __syncthreads();
    if (wave == 0) {
        a = lane < WG / WAVE ? State{sv[lane], si[lane], sf[lane]} : identity();
        a = wave_reduce(a);
    }
    return a;
}

__global__ __launch_bounds__(WG) void stage1_batch(
    const __half* __restrict__ logits, int n, int partials,
    float* __restrict__ values, int* __restrict__ indices, int* __restrict__ finite) {
    __shared__ float sv[WG/WAVE];
    __shared__ int si[WG/WAVE], sf[WG/WAVE];
    const int b = static_cast<int>(blockIdx.y);
    const int64_t offset = static_cast<int64_t>(blockIdx.x) * WG + threadIdx.x;
    State a = identity();
    if (offset < n) {
        const float value = __half2float(logits[static_cast<int64_t>(b) * n + offset]);
        const bool good = isfinite(value);
        a = {isnan(value) ? -INFINITY : value, static_cast<int>(offset), good ? 1 : 0};
    }
    a = block_reduce(a, sv, si, sf);
    if (threadIdx.x == 0) {
        const int64_t out_idx = static_cast<int64_t>(b) * partials + blockIdx.x;
        values[out_idx] = a.value;
        indices[out_idx] = a.index;
        finite[out_idx] = a.finite;
    }
    return;
}

__global__ __launch_bounds__(WG) void stage1_vec4_batch(
    const uint2* __restrict__ logits4, int n_vec4, int partials,
    float* __restrict__ values, int* __restrict__ indices, int* __restrict__ finite) {
    __shared__ float sv[WG/WAVE];
    __shared__ int si[WG/WAVE], sf[WG/WAVE];
    const int b = static_cast<int>(blockIdx.y);
    const int64_t offset4 = static_cast<int64_t>(blockIdx.x) * WG + threadIdx.x;
    State a = identity();
    if (offset4 < n_vec4) {
        uint2 raw = logits4[static_cast<int64_t>(b) * n_vec4 + offset4];
        const __half* h = reinterpret_cast<const __half*>(&raw);
        const int base_idx = static_cast<int>(offset4 << 2);
        #pragma unroll
        for (int k = 0; k < 4; ++k) {
            const float v = __half2float(h[k]);
            const bool good = isfinite(v);
            State cur = {isnan(v) ? -INFINITY : v, base_idx + k, good ? 1 : 0};
            a = merge(a, cur);
        }
    }
    a = block_reduce(a, sv, si, sf);
    if (threadIdx.x == 0) {
        const int64_t out_idx = static_cast<int64_t>(b) * partials + blockIdx.x;
        values[out_idx] = a.value;
        indices[out_idx] = a.index;
        finite[out_idx] = a.finite;
    }
    return;
}

__global__ __launch_bounds__(WG) void stage2_batch(
    const float* __restrict__ values, const int* __restrict__ indices,
    const int* __restrict__ finite, int partials,
    int64_t* __restrict__ tokens, int64_t* __restrict__ results,
    int64_t* __restrict__ host_results, int64_t* __restrict__ positions,
    int position_mode, int64_t new_position) {
    __shared__ float sv[WG/WAVE];
    __shared__ int si[WG/WAVE], sf[WG/WAVE];
    const int b = static_cast<int>(blockIdx.x);
    const int64_t base = static_cast<int64_t>(b) * partials;
    State a = identity();
    for (int i = threadIdx.x; i < partials; i += WG)
        a = merge(a, State{values[base + i], indices[base + i], finite[base + i]});
    a = block_reduce(a, sv, si, sf);
    if (threadIdx.x == 0) {
        const int64_t tok = static_cast<int64_t>(a.index);
        const int64_t fin = static_cast<int64_t>(a.finite);
        tokens[b] = tok;
        results[b * 2 + 0] = tok;
        results[b * 2 + 1] = fin;
        if (position_mode == 0) positions[b] += 1;
        else if (position_mode == 1) positions[b] = new_position;
        if (host_results != nullptr) {
            __hip_atomic_store(&host_results[b * 2 + 0], tok, __ATOMIC_RELEASE, __HIP_MEMORY_SCOPE_SYSTEM);
            __hip_atomic_store(&host_results[b * 2 + 1], fin, __ATOMIC_RELEASE, __HIP_MEMORY_SCOPE_SYSTEM);
        }
    }
    return;
}
} // namespace

extern "C" int run_logits_reduce_batch_uva(
    const void* logits, int batch, int n, void* values, void* indices, void* finite,
    void* tokens, void* results, void* host_results, void* positions,
    int position_mode, int64_t new_position, hipStream_t stream) {
    if (!logits || batch <= 0 || n <= 0 || !values || !indices || !finite || !tokens || !results ||
        !positions || position_mode < 0 || position_mode > 2)
        return static_cast<int>(hipErrorInvalidValue);
    int partials;
    if ((n & 3) == 0 && (reinterpret_cast<uintptr_t>(logits) & 7) == 0) {
        const int n_vec4 = n >> 2;
        partials = (n_vec4 - 1) / WG + 1;
        hipLaunchKernelGGL(stage1_vec4_batch, dim3(partials, batch), dim3(WG), 0, stream,
                          static_cast<const uint2*>(logits), n_vec4, partials,
                          static_cast<float*>(values), static_cast<int*>(indices), static_cast<int*>(finite));
    } else {
        partials = (n - 1) / WG + 1;
        hipLaunchKernelGGL(stage1_batch, dim3(partials, batch), dim3(WG), 0, stream,
                          static_cast<const __half*>(logits), n, partials,
                          static_cast<float*>(values), static_cast<int*>(indices), static_cast<int*>(finite));
    }
    hipError_t error = hipGetLastError();
    if (error != hipSuccess) return static_cast<int>(error);
    hipLaunchKernelGGL(stage2_batch, dim3(batch), dim3(WG), 0, stream,
                      static_cast<const float*>(values), static_cast<const int*>(indices),
                      static_cast<const int*>(finite), partials,
                      static_cast<int64_t*>(tokens), static_cast<int64_t*>(results),
                      static_cast<int64_t*>(host_results),
                      static_cast<int64_t*>(positions), position_mode, new_position);
    return static_cast<int>(hipGetLastError());
}

extern "C" int run_logits_reduce_batch(
    const void* logits, int batch, int n, void* values, void* indices, void* finite,
    void* tokens, void* results, void* positions,
    int position_mode, int64_t new_position, hipStream_t stream) {
    return run_logits_reduce_batch_uva(
        logits, batch, n, values, indices, finite, tokens, results, nullptr, positions,
        position_mode, new_position, stream);
}

extern "C" int run_logits_reduce_uva(
    const void* logits, int n, void* values, void* indices, void* finite,
    void* token, void* result, void* host_result, void* position,
    int position_mode, int64_t new_position, hipStream_t stream) {
    return run_logits_reduce_batch_uva(
        logits, 1, n, values, indices, finite, token, result, host_result, position,
        position_mode, new_position, stream);
}

extern "C" int run_logits_reduce(
    const void* logits, int n, void* values, void* indices, void* finite,
    void* token, void* result, void* position,
    int position_mode, int64_t new_position, hipStream_t stream) {
    return run_logits_reduce_batch_uva(
        logits, 1, n, values, indices, finite, token, result, nullptr, position,
        position_mode, new_position, stream);
}
