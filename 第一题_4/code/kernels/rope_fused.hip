// rope_fused.hip
// 融合 RoPE（旋转位置编码）内核，用于 prefill 阶段对整段 Q/K 做原地旋转。
// 支持 GQA：kv_head 数可小于 q_head 数（Qwen2.5-7B 为 28 q_head / 4 kv_head）。
//
// 布局假设（与 HuggingFace 转置后一致）：
//   Q: [seq, nhead, dim]   K: [seq, nkv_head, dim]
//   dim 为偶数，按相邻 (x0, x1) 对旋转：
//     x0' = x0*cos - x1*sin
//     x1' = x0*sin + x1*cos
//   theta = pos / theta_base^(2*d2/dim)

#include <hip/hip_runtime.h>
#include <math.h>

__global__ void rope_fwd_kernel(
        __half* __restrict__ q,
        __half* __restrict__ k,
        const int* __restrict__ pos,   // [seq]
        int seq,
        int nhead,
        int nkv_head,
        int dim,
        float theta_base) {
    // 每个线程处理一对元素（2*d2）
    int pair = blockIdx.x * blockDim.x + threadIdx.x;
    int half_dim = dim / 2;
    int total_q = seq * nhead * half_dim;
    if (pair >= total_q) return;

    int p = pair / (nhead * half_dim);
    int h = (pair / half_dim) % nhead;
    int d2 = pair % half_dim;

    float theta = (float)pos[p] / powf(theta_base, (float)(2 * d2) / (float)dim);
    float cs = cosf(theta);
    float sn = sinf(theta);

    // 旋转 Q
    size_t q_idx = (size_t)pair * 2;
    float q0 = __half2float(q[q_idx]);
    float q1 = __half2float(q[q_idx + 1]);
    q[q_idx]     = __float2half(q0 * cs - q1 * sn);
    q[q_idx + 1] = __float2half(q0 * sn + q1 * cs);

    // 旋转 K（GQA：kv head 复用）
    int kv_h = (nkv_head == nhead) ? h : (h / (nhead / nkv_head));
    size_t k_idx = ((size_t)p * nkv_head + kv_h) * dim + 2 * d2;
    float k0 = __half2float(k[k_idx]);
    float k1 = __half2float(k[k_idx + 1]);
    k[k_idx]     = __float2half(k0 * cs - k1 * sn);
    k[k_idx + 1] = __float2half(k0 * sn + k1 * cs);
}

extern "C" void rope_fwd(
        void* q,
        void* k,
        const void* pos,
        int seq,
        int nhead,
        int nkv_head,
        int dim,
        float theta_base,
        hipStream_t stream) {
    int total_q = seq * nhead * (dim / 2);
    int threads = 256;
    int blocks = (total_q + threads - 1) / threads;
    rope_fwd_kernel<<<blocks, threads, 0, stream>>>(
        (__half*)q, (__half*)k, (const int*)pos,
        seq, nhead, nkv_head, dim, theta_base);
}
