// rmsnorm_fused.hip
// 高性能 RMSNorm 前向内核：y = rmsnorm(x + residual) * weight
// 关键优化：
//   1. 融合残差加法（HAS_RESIDUAL 模板参数），省一次显存往返；
//   2. 每 block 处理一行（一个 token 的 hidden 向量），block 内共享内存归约求均方根；
//   3. 一次 kernel 内完成「求和 -> 归一化 -> 乘权重 -> 写回」，无中间张量。
//
// 编译：hipcc（DTK 提供），由 torch.utils.cpp_extension 自动调用。

#include <hip/hip_runtime.h>
#include <math.h>

// T: 数据类型（__half）；HAS_RESIDUAL: 是否融合残差相加
template <typename T, int HAS_RESIDUAL>
__global__ void rmsnorm_fwd_kernel(
        T* __restrict__ out,
        const T* __restrict__ inp,
        const T* __restrict__ residual,
        const T* __restrict__ weight,
        int cols,
        float eps) {
    extern __shared__ float ssum[];       // block 内归约缓存（大小 = blockDim.x）
    const int row = blockIdx.x;
    const int tid = threadIdx.x;
    const size_t off = (size_t)row * cols;

    const T* x = inp + off;
    const T* r = residual ? (residual + off) : nullptr;
    T* y = out + off;

    // 第一步：并行累加平方和
    float acc = 0.0f;
    for (int i = tid; i < cols; i += blockDim.x) {
        float v = (float)x[i] + (HAS_RESIDUAL ? (float)r[i] : 0.0f);
        acc += v * v;
    }
    ssum[tid] = acc;
    __syncthreads();

    // 第二步：block 内规约（树形）
    for (int s = blockDim.x >> 1; s > 0; s >>= 1) {
        if (tid < s) ssum[tid] += ssum[tid + s];
        __syncthreads();
    }

    // 第三步：rsqrt 得到归一化系数
    const float rstd = rsqrtf(ssum[0] / (float)cols + eps);

    // 第四步：归一化 + 乘权重 + 写回
    for (int i = tid; i < cols; i += blockDim.x) {
        float v = (float)x[i] + (HAS_RESIDUAL ? (float)r[i] : 0.0f);
        y[i] = (T)(v * rstd * (float)weight[i]);
    }
}

// 对外 C 接口（供 bindings.cpp 调用）
extern "C" void rmsnorm_fwd(
        void* out,
        const void* inp,
        const void* residual,
        const void* weight,
        int rows,
        int cols,
        float eps,
        int has_residual,
        hipStream_t stream) {
    dim3 grid(rows);
    int threads = (cols < 512) ? cols : 512;
    size_t shmem = (size_t)threads * sizeof(float);

    if (has_residual) {
        rmsnorm_fwd_kernel<__half, 1><<<grid, threads, shmem, stream>>>(
            (__half*)out, (const __half*)inp, (const __half*)residual,
            (const __half*)weight, cols, eps);
    } else {
        rmsnorm_fwd_kernel<__half, 0><<<grid, threads, shmem, stream>>>(
            (__half*)out, (const __half*)inp, (const __half*)residual,
            (const __half*)weight, cols, eps);
    }
}
