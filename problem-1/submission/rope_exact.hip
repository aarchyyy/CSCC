// Independent RoPE experiment. Qwen split-half rotation, with the same
// intermediate fp16 rounding as (q * cos) + (rotate_half(q) * sin).
// Inputs and outputs use physical [batch, sequence, heads, 128] storage,
// exposed to Python as [batch, heads, sequence, 128]. Never modify inputs.
#include <hip/hip_runtime.h>
#include <hip/hip_fp16.h>
#include <cstdint>

__global__ void rope_exact_kernel(
    const __half* q, const __half* k, const __half* cs, const __half* sn,
    __half* oq, __half* ok, int64_t q_count, int64_t total,
    int64_t q_heads, int64_t k_heads) {
    const int64_t i = int64_t(blockIdx.x) * blockDim.x + threadIdx.x;
    if (i >= total) return;
    const bool is_q = i < q_count;
    const int64_t j = is_q ? i : i - q_count;
    const int64_t heads = is_q ? q_heads : k_heads;
    const __half* input = is_q ? q : k;
    __half* output = is_q ? oq : ok;
    const int64_t d = j % 128;
    const int64_t bs = j / (heads * 128);
    const int64_t partner = j - d + ((d + 64) % 128);
    const float x = __half2float(input[j]);
    const float rotated = d < 64 ? -__half2float(input[partner])
                                 : __half2float(input[partner]);
    const __half left = __float2half_rn(x * __half2float(cs[bs * 128 + d]));
    const __half right = __float2half_rn(rotated * __half2float(sn[bs * 128 + d]));
    // Both products are rounded before addition. No float multiply-add.
    output[j] = __float2half_rn(__half2float(left) + __half2float(right));
}

extern "C" int rope_exact_f16(
    const void* q, const void* k, const void* cs, const void* sn,
    void* oq, void* ok, int64_t batch, int64_t q_heads,
    int64_t k_heads, int64_t sequence, void* stream) {
    const int64_t q_count = batch * sequence * q_heads * 128;
    const int64_t total = q_count + batch * sequence * k_heads * 128;
    if (total <= 0) return int(hipErrorInvalidValue);
    constexpr int threads = 256;
    const int blocks = int((total + threads - 1) / threads);
    hipLaunchKernelGGL(rope_exact_kernel, dim3(blocks), dim3(threads), 0,
        reinterpret_cast<hipStream_t>(stream),
        static_cast<const __half*>(q), static_cast<const __half*>(k),
        static_cast<const __half*>(cs), static_cast<const __half*>(sn),
        static_cast<__half*>(oq), static_cast<__half*>(ok), q_count, total,
        q_heads, k_heads);
    return int(hipGetLastError());
}
