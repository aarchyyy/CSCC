// Independent RoPE experiment. Qwen split-half rotation, with the same
// intermediate fp16 rounding as (q * cos) + (rotate_half(q) * sin).
// Inputs and outputs use physical [batch, sequence, heads, 128] storage,
// exposed to Python as [batch, heads, sequence, 128]. Never modify inputs.
#include <hip/hip_runtime.h>
#include <hip/hip_fp16.h>
#include <cstdint>

__global__ void rope_exact_kernel(
    const __half* __restrict__ q, const __half* __restrict__ k,
    const __half* __restrict__ cs, const __half* __restrict__ sn,
    __half* __restrict__ oq, __half* __restrict__ ok,
    int q_count, int total, int q_heads, int k_heads) {
    const int i = int(blockIdx.x) * int(blockDim.x) + int(threadIdx.x);
    if (i >= total) return;
    const bool is_q = (i < q_count);
    const int j = is_q ? i : (i - q_count);
    const int heads = is_q ? q_heads : k_heads;
    const __half* __restrict__ input = is_q ? q : k;
    __half* __restrict__ output = is_q ? oq : ok;
    const int d = j & 127;
    const int bs = (j >> 7) / heads;
    const int partner = j ^ 64;
    const float x = __half2float(input[j]);
    const float rotated = (d < 64) ? -__half2float(input[partner])
                                   :  __half2float(input[partner]);
    const int cs_sn_idx = (bs << 7) | d;
    const __half left = __float2half_rn(x * __half2float(cs[cs_sn_idx]));
    const __half right = __float2half_rn(rotated * __half2float(sn[cs_sn_idx]));
    // Both products are rounded before addition. No float multiply-add.
    output[j] = __float2half_rn(__half2float(left) + __half2float(right));
}

extern "C" int rope_exact_f16(
    const void* q, const void* k, const void* cs, const void* sn,
    void* oq, void* ok, int64_t batch, int64_t q_heads,
    int64_t k_heads, int64_t sequence, void* stream) {
    const int64_t q_count64 = batch * sequence * q_heads * 128;
    const int64_t total64 = q_count64 + batch * sequence * k_heads * 128;
    if (total64 <= 0 || total64 > INT32_MAX) return int(hipErrorInvalidValue);
    const int q_count = int(q_count64);
    const int total = int(total64);
    constexpr int threads = 256;
    const int blocks = (total + threads - 1) / threads;
    hipLaunchKernelGGL(rope_exact_kernel, dim3(blocks), dim3(threads), 0,
        reinterpret_cast<hipStream_t>(stream),
        static_cast<const __half*>(q), static_cast<const __half*>(k),
        static_cast<const __half*>(cs), static_cast<const __half*>(sn),
        static_cast<__half*>(oq), static_cast<__half*>(ok), q_count, total,
        int(q_heads), int(k_heads));
    return int(hipGetLastError());
}
