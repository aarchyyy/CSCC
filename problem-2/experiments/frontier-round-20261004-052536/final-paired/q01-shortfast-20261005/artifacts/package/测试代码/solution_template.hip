// solution_template.hip — 参赛者实现模板（起始代码）
//
// 请在此文件中实现 ns_spmm / ns_spmm_fused_mask 两个接口。
// 当前提供的是一个"朴素基线"实现（1 warp / 行），保证可编译、可运行、
// 正确但性能一般。你的任务是在此基础上进行深度优化。
//
// 优化方向提示（详见赛题说明）：
//   - 数据布局与格式（CSR/BSR/ELL/bitmap、在线转换）
//   - 访存优化（float4 向量化、共享内存分块缓存稠密矩阵）
//   - 负载均衡（row-splitting / merge-path 应对长尾行）
//   - 寄存器分块、warp 级规约、避免 divergence
//   - 混合精度（fp16/bf16 + fp32 累加）
//   - 动态稀疏特化（结构化+非结构化混合稀疏的自适应分派、与激活/路由融合）

#include <hip/hip_runtime.h>
#include "ns_spmm.h"

#define WARP 32
#define WARPS_PER_BLOCK 8

// ---------------------------------------------------------------------------
// 朴素基线：1 warp / 行（可删除或保留作对比）
// ---------------------------------------------------------------------------
__global__ void csr_spmm_naive_kernel(
    int M, int N,
    const int* __restrict__ row_ptr,
    const int* __restrict__ col_idx,
    const float* __restrict__ values,
    const float* __restrict__ B,
    float* __restrict__ C)
{
    int row = blockIdx.x * blockDim.y + threadIdx.y;
    if (row >= M) return;
    int lane = threadIdx.x;
    int r0 = row_ptr[row], r1 = row_ptr[row + 1];
    for (int j = lane; j < N; j += WARP) {
        float acc = 0.f;
        for (int p = r0; p < r1; ++p)
            acc += values[p] * B[col_idx[p] * N + j];
        C[row * N + j] = acc;
    }
}

// ---------------------------------------------------------------------------
// 接口实现（请在此处实现/分派你的优化内核）
// ---------------------------------------------------------------------------
extern "C" void ns_spmm(int M, int N, int K,
                        const int* row_ptr, const int* col_idx, const float* values,
                        const float* B, float* C, hipStream_t stream)
{
    // TODO: 用你自己的优化内核替换下面的朴素实现
    int rows_per_block = WARPS_PER_BLOCK;
    dim3 grid((M + rows_per_block - 1) / rows_per_block);
    dim3 blk(WARP, rows_per_block);
    hipLaunchKernelGGL(csr_spmm_naive_kernel, grid, blk, 0, stream,
                       M, N, row_ptr, col_idx, values, B, C);
    return;
}

extern "C" void ns_spmm_fused_mask(int M, int N, int K,
                                   const float* W, const float* B,
                                   const unsigned int* mask_words, float* C,
                                   hipStream_t stream)
{
    // TODO: 实现位图掩码融合 SpMM（选做加分项）
    return;
}
