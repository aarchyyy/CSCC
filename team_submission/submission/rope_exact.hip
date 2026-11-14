#include <hip/hip_fp16.h>
#include <hip/hip_runtime.h>
#include <stdint.h>
#include <math.h>

// 1. 原有 0-ULP RoPE 算子（保持不变）
__global__ void rope_exact_f16_kernel(
    const __half* __restrict__ q,
    const __half* __restrict__ k,
    const __half* __restrict__ cos,
    const __half* __restrict__ sin,
    __half* __restrict__ out_q,
    __half* __restrict__ out_k,
    int64_t batch,
    int64_t q_heads,
    int64_t k_heads,
    int64_t seq)
{
    constexpr int64_t dim = 128;
    constexpr int64_t half_dim = 64;
    const int64_t q_total = batch * q_heads * seq * dim;
    const int64_t k_total = batch * k_heads * seq * dim;
    const int64_t idx = static_cast<int64_t>(blockIdx.x) * blockDim.x + threadIdx.x;
    if (idx >= q_total + k_total) return;

    if (idx < q_total) {
        const int64_t d = idx & 127;
        const int64_t h = (idx >> 7) % q_heads;
        const int64_t t = idx / (q_heads * dim);
        const int64_t s = t % seq;
        const int64_t b = t / seq;
        const int64_t base = ((b * seq + s) * q_heads + h) * dim;
        const int64_t cs_idx = (b * seq + s) * dim + d;
        const float x = __half2float(q[base + d]);
        const float rx = (d < half_dim)
            ? -__half2float(q[base + d + half_dim])
            :  __half2float(q[base + d - half_dim]);
        const float c = __half2float(cos[cs_idx]);
        const float sn = __half2float(sin[cs_idx]);
        const __half term1 = __float2half_rn(x * c);
        const __half term2 = __float2half_rn(rx * sn);
        out_q[base + d] = __float2half_rn(__half2float(term1) + __half2float(term2));
    } else {
        const int64_t k_idx = idx - q_total;
        const int64_t d = k_idx & 127;
        const int64_t h = (k_idx >> 7) % k_heads;
        const int64_t t = k_idx / (k_heads * dim);
        const int64_t s = t % seq;
        const int64_t b = t / seq;
        const int64_t base = ((b * seq + s) * k_heads + h) * dim;
        const int64_t cs_idx = (b * seq + s) * dim + d;
        const float x = __half2float(k[base + d]);
        const float rx = (d < half_dim)
            ? -__half2float(k[base + d + half_dim])
            :  __half2float(k[base + d - half_dim]);
        const float c = __half2float(cos[cs_idx]);
        const float sn = __half2float(sin[cs_idx]);
        const __half term1 = __float2half_rn(x * c);
        const __half term2 = __float2half_rn(rx * sn);
        out_k[base + d] = __float2half_rn(__half2float(term1) + __half2float(term2));
    }
}

// 2. 【P1-Opt-1】ATen 归约树 0-ULP 精确匹配 RMSNorm (N = 1536)
template <int BW>
__global__ __launch_bounds__(BW) void rmsnorm_exact_1536_kernel(
    const __half* __restrict__ x,
    const __half* __restrict__ w,
    __half* __restrict__ out,
    float eps)
{
    const int64_t row = blockIdx.x;
    const int tid = threadIdx.x;
    const __half* row_x = x + row * 1536;
    __half* row_out = out + row * 1536;

    // 严格复刻 ATen thread_reduce_impl (vt0 = 4, input_vec_size = 4)
    float v0 = 0.0f, v1 = 0.0f, v2 = 0.0f, v3 = 0.0f;
    const uint2* row_x4 = reinterpret_cast<const uint2*>(row_x);
    for (int idx = tid; idx < 384; idx += BW) {
        uint2 raw = row_x4[idx];
        const __half* h = reinterpret_cast<const __half*>(&raw);
        float f0 = __half2float(h[0]);
        float f1 = __half2float(h[1]);
        float f2 = __half2float(h[2]);
        float f3 = __half2float(h[3]);
        v0 += f0 * f0;
        v1 += f1 * f1;
        v2 += f2 * f2;
        v3 += f3 * f3;
    }
    float sum = ((v0 + v1) + v2) + v3;

    __shared__ float shared[BW];
    shared[tid] = sum;
    __syncthreads();

    if (BW >= 256) {
        if (tid < 128) shared[tid] += shared[tid + 128];
        __syncthreads();
    }
    if (BW >= 128) {
        if (tid < 64) shared[tid] += shared[tid + 64];
        __syncthreads();
    }

    __shared__ float s_inv;
    if (tid < 64) {
        float wsum = shared[tid];
        #pragma unroll
        for (int offset = 1; offset < 64; offset <<= 1) {
            wsum += __shfl_down(wsum, offset, 64);
        }
        if (tid == 0) {
            const float factor = 1.0f / 1536.0f;
            const float mean = wsum * factor;
            s_inv = (float)(1.0 / sqrt((double)(mean + eps)));
        }
    }
    __syncthreads();
    const float inv = s_inv;

    for (int i = tid; i < 1536; i += BW) {
        float xi = __half2float(row_x[i]);
        __half x_norm = __float2half_rn(xi * inv);
        row_out[i] = __float2half_rn(__half2float(w[i]) * __half2float(x_norm));
    }
    return;
}

// 3. 【P1-Opt-2】0-ULP 精确匹配 F.silu(gate) * up
__global__ void silu_mul_exact_f16_kernel(
    const __half* __restrict__ gate,
    const __half* __restrict__ up,
    __half* __restrict__ out,
    int64_t n)
{
    const int64_t i = static_cast<int64_t>(blockIdx.x) * blockDim.x + threadIdx.x;
    if (i >= n) return;
    const float g = __half2float(gate[i]);
    const float s = g / (1.0f + expf(-g));
    const __half sh = __float2half_rn(s);
    out[i] = __float2half_rn(__half2float(sh) * __half2float(up[i]));
}

// 3b. 【P1-Opt-2b】0-ULP 精确匹配 Packed Gate-Up (2*inter) 向量读取 + F.silu(gate) * up (支持任意 Batch/Seq)
__global__ void packed_gate_up_silu_mul_exact_f16_kernel(
    const __half* __restrict__ gu,
    __half* __restrict__ out,
    int64_t rows,
    int64_t inter)
{
    const int64_t total = rows * inter;
    const int64_t idx = static_cast<int64_t>(blockIdx.x) * blockDim.x + threadIdx.x;
    if (idx >= total) return;

    const int64_t r = idx / inter;
    const int64_t i = idx % inter;
    const int64_t stride = inter * 2;
    const float g = __half2float(gu[r * stride + i]);
    const float u = __half2float(gu[r * stride + inter + i]);
    const float s = g / (1.0f + expf(-g));
    const __half sh = __float2half_rn(s);
    out[idx] = __float2half_rn(__half2float(sh) * u);
}

// 4. 【P1-Opt-3】0-ULP 融合 K/V Cache 写入 + 2->12 头 GQA 广播（支持任意步幅）
__global__ void kv_update_repeat6_f16_kernel(
    const __half* __restrict__ k_in,
    const __half* __restrict__ v_in,
    __half* __restrict__ k_cache12,
    __half* __restrict__ v_cache12,
    int64_t past_len,
    int64_t q_len,
    int64_t max_cache_len,
    int64_t k_stride_h,
    int64_t k_stride_s,
    int64_t v_stride_h,
    int64_t v_stride_s)
{
    const int64_t total = 2 * q_len * 128;
    const int64_t idx = static_cast<int64_t>(blockIdx.x) * blockDim.x + threadIdx.x;
    if (idx >= total) return;

    const int64_t d = idx & 127;
    const int64_t s = (idx >> 7) % q_len;
    const int64_t h2 = idx / (q_len * 128); // 0 or 1

    const __half kv = k_in[h2 * k_stride_h + s * k_stride_s + d];
    const __half vv = v_in[h2 * v_stride_h + s * v_stride_s + d];
    const int64_t dst_s = past_len + s;
    const int64_t stride_h = max_cache_len * 128;

    #pragma unroll
    for (int r = 0; r < 6; ++r) {
        const int64_t h12 = h2 * 6 + r;
        const int64_t out_idx = h12 * stride_h + dst_s * 128 + d;
        k_cache12[out_idx] = kv;
        v_cache12[out_idx] = vv;
    }
}

// 5. 【P1-Opt-4】0-ULP 融合残差相加 + RMSNorm (N = 1536)
template <int BW>
__global__ __launch_bounds__(BW) void add_rmsnorm_exact_1536_kernel(
    const __half* __restrict__ residual,
    const __half* __restrict__ hidden_states,
    const __half* __restrict__ w,
    __half* __restrict__ residual_out,
    __half* __restrict__ norm_out,
    float eps)
{
    const int64_t row = blockIdx.x;
    const int tid = threadIdx.x;
    const __half* row_res = residual + row * 1536;
    const __half* row_h = hidden_states + row * 1536;
    __half* row_res_out = residual_out + row * 1536;
    __half* row_norm_out = norm_out + row * 1536;

    float v0 = 0.0f, v1 = 0.0f, v2 = 0.0f, v3 = 0.0f;
    const uint2* row_res4 = reinterpret_cast<const uint2*>(row_res);
    const uint2* row_h4 = reinterpret_cast<const uint2*>(row_h);
    uint2* row_res_out4 = reinterpret_cast<uint2*>(row_res_out);

    for (int idx = tid; idx < 384; idx += BW) {
        uint2 raw_res = row_res4[idx];
        uint2 raw_h = row_h4[idx];
        const __half* hr = reinterpret_cast<const __half*>(&raw_res);
        const __half* hh = reinterpret_cast<const __half*>(&raw_h);

        __half sum_h[4];
        #pragma unroll
        for (int k = 0; k < 4; ++k) {
            sum_h[k] = __hadd(hr[k], hh[k]);
        }
        row_res_out4[idx] = *reinterpret_cast<const uint2*>(sum_h);

        float f0 = __half2float(sum_h[0]);
        float f1 = __half2float(sum_h[1]);
        float f2 = __half2float(sum_h[2]);
        float f3 = __half2float(sum_h[3]);
        v0 += f0 * f0;
        v1 += f1 * f1;
        v2 += f2 * f2;
        v3 += f3 * f3;
    }
    float sum = ((v0 + v1) + v2) + v3;

    __shared__ float shared[BW];
    shared[tid] = sum;
    __syncthreads();

    if (BW >= 256) {
        if (tid < 128) shared[tid] += shared[tid + 128];
        __syncthreads();
    }
    if (BW >= 128) {
        if (tid < 64) shared[tid] += shared[tid + 64];
        __syncthreads();
    }

    __shared__ float s_inv;
    if (tid < 64) {
        float wsum = shared[tid];
        #pragma unroll
        for (int offset = 1; offset < 64; offset <<= 1) {
            wsum += __shfl_down(wsum, offset, 64);
        }
        if (tid == 0) {
            const float factor = 1.0f / 1536.0f;
            const float mean = wsum * factor;
            s_inv = (float)(1.0 / sqrt((double)(mean + eps)));
        }
    }
    __syncthreads();
    const float inv = s_inv;

    for (int i = tid; i < 1536; i += BW) {
        float ri = __half2float(row_res_out[i]);
        __half x_norm = __float2half_rn(ri * inv);
        row_norm_out[i] = __float2half_rn(__half2float(w[i]) * __half2float(x_norm));
    }
    return;
}

// 6. 【P1-Opt-5】0-ULP 融合 Single-Token Q/K RoPE + KV Cache 写入与 2->12 头 GQA 广播
__global__ __launch_bounds__(256) void rope_kv_update_repeat6_f16_kernel(
    const __half* __restrict__ qkv,
    const __half* __restrict__ cos,
    const __half* __restrict__ sin,
    __half* __restrict__ out_q,
    __half* __restrict__ k_cache12,
    __half* __restrict__ v_cache12,
    int64_t past_len,
    int64_t max_cache_len)
{
    constexpr int64_t half_dim = 64;
    if (blockIdx.x < 6) {
        const int64_t idx = static_cast<int64_t>(blockIdx.x) * 256 + threadIdx.x;
        const int64_t d = idx & 127;
        const int64_t partner = (d < half_dim) ? (idx + half_dim) : (idx - half_dim);
        const float x = __half2float(qkv[idx]);
        const float rx = (d < half_dim) ? -__half2float(qkv[partner]) : __half2float(qkv[partner]);
        const float c = __half2float(cos[d]);
        const float sn = __half2float(sin[d]);
        const __half term1 = __float2half_rn(x * c);
        const __half term2 = __float2half_rn(rx * sn);
        out_q[idx] = __float2half_rn(__half2float(term1) + __half2float(term2));
    } else {
        const int64_t k_idx = static_cast<int64_t>(threadIdx.x);
        const int64_t d = k_idx & 127;
        const int64_t h2 = k_idx >> 7;
        const int64_t k_base = 1536 + (h2 << 7);
        const int64_t partner = (d < half_dim) ? (k_base + d + half_dim) : (k_base + d - half_dim);
        const float x = __half2float(qkv[k_base + d]);
        const float rx = (d < half_dim) ? -__half2float(qkv[partner]) : __half2float(qkv[partner]);
        const float c = __half2float(cos[d]);
        const float sn = __half2float(sin[d]);
        const __half term1 = __float2half_rn(x * c);
        const __half term2 = __float2half_rn(rx * sn);
        const __half k_rot = __float2half_rn(__half2float(term1) + __half2float(term2));
        const __half v_val = qkv[1792 + k_idx];
        const int64_t stride_h = max_cache_len * 128;

        #pragma unroll
        for (int r = 0; r < 6; ++r) {
            const int64_t h12 = h2 * 6 + r;
            const int64_t out_idx = h12 * stride_h + past_len * 128 + d;
            k_cache12[out_idx] = k_rot;
            v_cache12[out_idx] = v_val;
        }
    }
    return;
}

extern "C" {

int rope_exact_f16(
    const void* q, const void* k, const void* cos, const void* sin,
    void* out_q, void* out_k, int64_t batch, int64_t q_heads,
    int64_t k_heads, int64_t seq, hipStream_t stream)
{
    const int64_t total = batch * (q_heads + k_heads) * seq * 128;
    if (total <= 0) return 0;
    const unsigned int threads = 256;
    const unsigned int blocks = static_cast<unsigned int>((total + threads - 1) / threads);
    hipLaunchKernelGGL(
        rope_exact_f16_kernel, dim3(blocks), dim3(threads), 0, stream,
        static_cast<const __half*>(q), static_cast<const __half*>(k),
        static_cast<const __half*>(cos), static_cast<const __half*>(sin),
        static_cast<__half*>(out_q), static_cast<__half*>(out_k),
        batch, q_heads, k_heads, seq);
    return static_cast<int>(hipGetLastError());
}

int rmsnorm_exact_1536_f16(
    const void* x, const void* w, void* out,
    int64_t rows, float eps, hipStream_t stream)
{
    if (rows <= 0) return 0;
    if (rows <= 2) {
        hipLaunchKernelGGL((rmsnorm_exact_1536_kernel<256>), dim3(rows), dim3(256), 0, stream,
            static_cast<const __half*>(x), static_cast<const __half*>(w),
            static_cast<__half*>(out), eps);
    } else if (rows <= 4) {
        hipLaunchKernelGGL((rmsnorm_exact_1536_kernel<128>), dim3(rows), dim3(128), 0, stream,
            static_cast<const __half*>(x), static_cast<const __half*>(w),
            static_cast<__half*>(out), eps);
    } else {
        hipLaunchKernelGGL((rmsnorm_exact_1536_kernel<64>), dim3(rows), dim3(64), 0, stream,
            static_cast<const __half*>(x), static_cast<const __half*>(w),
            static_cast<__half*>(out), eps);
    }
    return static_cast<int>(hipGetLastError());
}

int silu_mul_exact_f16(
    const void* gate, const void* up, void* out,
    int64_t n, hipStream_t stream)
{
    if (n <= 0) return 0;
    const unsigned int threads = 256;
    const unsigned int blocks = static_cast<unsigned int>((n + threads - 1) / threads);
    hipLaunchKernelGGL(
        silu_mul_exact_f16_kernel, dim3(blocks), dim3(threads), 0, stream,
        static_cast<const __half*>(gate), static_cast<const __half*>(up),
        static_cast<__half*>(out), n);
    return static_cast<int>(hipGetLastError());
}

int packed_gate_up_silu_mul_exact_f16(
    const void* gu, void* out,
    int64_t rows, int64_t inter,
    hipStream_t stream)
{
    const int64_t total = rows * inter;
    if (total <= 0) return 0;
    const unsigned int threads = 256;
    const unsigned int blocks = static_cast<unsigned int>((total + threads - 1) / threads);
    hipLaunchKernelGGL(
        packed_gate_up_silu_mul_exact_f16_kernel, dim3(blocks), dim3(threads), 0, stream,
        static_cast<const __half*>(gu), static_cast<__half*>(out),
        rows, inter);
    return static_cast<int>(hipGetLastError());
}

int kv_update_repeat6_f16(
    const void* k_in, const void* v_in,
    void* k_cache12, void* v_cache12,
    int64_t past_len, int64_t q_len, int64_t max_cache_len,
    int64_t k_stride_h, int64_t k_stride_s,
    int64_t v_stride_h, int64_t v_stride_s,
    hipStream_t stream)
{
    const int64_t total = 2 * q_len * 128;
    if (total <= 0) return 0;
    const unsigned int threads = 256;
    const unsigned int blocks = static_cast<unsigned int>((total + threads - 1) / threads);
    hipLaunchKernelGGL(
        kv_update_repeat6_f16_kernel, dim3(blocks), dim3(threads), 0, stream,
        static_cast<const __half*>(k_in), static_cast<const __half*>(v_in),
        static_cast<__half*>(k_cache12), static_cast<__half*>(v_cache12),
        past_len, q_len, max_cache_len,
        k_stride_h, k_stride_s, v_stride_h, v_stride_s);
    return static_cast<int>(hipGetLastError());
}

int add_rmsnorm_exact_1536_f16(
    const void* residual, const void* hidden_states, const void* w,
    void* residual_out, void* norm_out,
    int64_t rows, float eps, hipStream_t stream)
{
    if (rows <= 0) return 0;
    if (rows <= 2) {
        hipLaunchKernelGGL((add_rmsnorm_exact_1536_kernel<256>), dim3(rows), dim3(256), 0, stream,
            static_cast<const __half*>(residual), static_cast<const __half*>(hidden_states),
            static_cast<const __half*>(w), static_cast<__half*>(residual_out),
            static_cast<__half*>(norm_out), eps);
    } else if (rows <= 4) {
        hipLaunchKernelGGL((add_rmsnorm_exact_1536_kernel<128>), dim3(rows), dim3(128), 0, stream,
            static_cast<const __half*>(residual), static_cast<const __half*>(hidden_states),
            static_cast<const __half*>(w), static_cast<__half*>(residual_out),
            static_cast<__half*>(norm_out), eps);
    } else {
        hipLaunchKernelGGL((add_rmsnorm_exact_1536_kernel<64>), dim3(rows), dim3(64), 0, stream,
            static_cast<const __half*>(residual), static_cast<const __half*>(hidden_states),
            static_cast<const __half*>(w), static_cast<__half*>(residual_out),
            static_cast<__half*>(norm_out), eps);
    }
    return static_cast<int>(hipGetLastError());
}

int rope_kv_update_repeat6_f16(
    const void* qkv, const void* cos, const void* sin,
    void* out_q, void* k_cache12, void* v_cache12,
    int64_t past_len, int64_t max_cache_len,
    hipStream_t stream)
{
    hipLaunchKernelGGL(
        rope_kv_update_repeat6_f16_kernel, dim3(7), dim3(256), 0, stream,
        static_cast<const __half*>(qkv), static_cast<const __half*>(cos),
        static_cast<const __half*>(sin), static_cast<__half*>(out_q),
        static_cast<__half*>(k_cache12), static_cast<__half*>(v_cache12),
        past_len, max_cache_len);
    return static_cast<int>(hipGetLastError());
}

} // extern "C"
