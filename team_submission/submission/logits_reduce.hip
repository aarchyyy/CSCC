#include <hip/hip_runtime.h>
#include <hip/hip_fp16.h>
#include <stdint.h>
#include <limits.h>
#include <math.h>

// Experiment only. Only comparisons and Boolean reductions: no floating sum.
// DCU wave64. Scratch arrays contain ceil(N/256) float/int32/int32 entries.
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

__global__ __launch_bounds__(WG) void stage1(
    const __half* __restrict__ logits, int n,
    float* __restrict__ values, int* __restrict__ indices, int* __restrict__ finite) {
    __shared__ float sv[WG/WAVE];
    __shared__ int si[WG/WAVE], sf[WG/WAVE];
    const int64_t offset = static_cast<int64_t>(blockIdx.x) * WG + threadIdx.x;
    State a = identity();
    if (offset < n) {
        const float value = __half2float(logits[offset]);
        const bool good = isfinite(value);
        // A nonfinite token is never returned by an accepted inference request.
        // NaN is replaced ONLY in this internal maximum reduction; finite=false
        // is retained across every merge, and the caller MUST raise on false.
        a = {isnan(value) ? -INFINITY : value, static_cast<int>(offset), good ? 1 : 0};
    }
    a = block_reduce(a, sv, si, sf);
    if (threadIdx.x == 0) {
        values[blockIdx.x] = a.value;
        indices[blockIdx.x] = a.index;
        finite[blockIdx.x] = a.finite;
    }
}

__global__ __launch_bounds__(WG) void stage2(
    const float* __restrict__ values, const int* __restrict__ indices,
    const int* __restrict__ finite, int partials,
    int64_t* token, int64_t* result, int64_t* position,
    int position_mode, int64_t new_position) {
    __shared__ float sv[WG/WAVE];
    __shared__ int si[WG/WAVE], sf[WG/WAVE];
    State a = identity();
    for (int i = threadIdx.x; i < partials; i += WG)
        a = merge(a, State{values[i], indices[i], finite[i]});
    a = block_reduce(a, sv, si, sf);
    if (threadIdx.x == 0) {
        token[0] = static_cast<int64_t>(a.index);
        result[0] = static_cast<int64_t>(a.index);
        result[1] = static_cast<int64_t>(a.finite);
        if (position_mode == 0) position[0] += 1;
        else if (position_mode == 1) position[0] = new_position;
    }
}
} // namespace

extern "C" int run_logits_reduce(
    const void* logits, int n, void* values, void* indices, void* finite,
    void* token, void* result, void* position,
    int position_mode, int64_t new_position, hipStream_t stream) {
    if (!logits || n <= 0 || !values || !indices || !finite || !token || !result ||
        !position || position_mode < 0 || position_mode > 2)
        return static_cast<int>(hipErrorInvalidValue);
    const int partials = (n - 1) / WG + 1;
    hipLaunchKernelGGL(stage1, dim3(partials), dim3(WG), 0, stream,
                      static_cast<const __half*>(logits), n,
                      static_cast<float*>(values), static_cast<int*>(indices), static_cast<int*>(finite));
    hipError_t error = hipGetLastError();
    if (error != hipSuccess) return static_cast<int>(error);
    hipLaunchKernelGGL(stage2, dim3(1), dim3(WG), 0, stream,
                      static_cast<const float*>(values), static_cast<const int*>(indices),
                      static_cast<const int*>(finite), partials,
                      static_cast<int64_t*>(token), static_cast<int64_t*>(result),
                      static_cast<int64_t*>(position), position_mode, new_position);
    return static_cast<int>(hipGetLastError());
}
