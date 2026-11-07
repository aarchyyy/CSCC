// silu_mul_fused.hip
// SwiGLU 前馈网络中的 (silu(gate) * up) 融合内核。
// 原始实现会产生两个中间张量（silu(gate) 和 gate*up），各一次显存往返；
// 本内核一次完成：out = (gate / (1 + exp(-gate))) * up。
//
// 注意：更优做法是将其融合进 GEMM 的 epilogue（如 AOTriton/MIOpen epilogue），
// 本内核作为教学示例展示「算子融合消除显存往返」的核心思想。

#include <hip/hip_runtime.h>
#include <math.h>

__global__ void silu_mul_fwd_kernel(
        const __half* __restrict__ gate,
        const __half* __restrict__ up,
        __half* __restrict__ out,
        int n) {
    int i = blockIdx.x * blockDim.x + threadIdx.x;
    if (i >= n) return;
    float g = __half2float(gate[i]);
    float u = __half2float(up[i]);
    float s = g / (1.0f + expf(-g));   // silu(g)
    out[i] = __float2half(s * u);
}

extern "C" void silu_mul_fwd(
        const void* gate,
        const void* up,
        void* out,
        int n,
        hipStream_t stream) {
    int threads = 256;
    int blocks = (n + threads - 1) / threads;
    silu_mul_fwd_kernel<<<blocks, threads, 0, stream>>>(
        (const __half*)gate, (const __half*)up, (__half*)out, n);
}
