#pragma once
// ns_spmm.h — 面向神经-符号融合大模型的动态稀疏矩阵乘算子公开接口
//
// 目标平台：海光 DCU（ROCm/DTK 软件栈，HIP 编程模型）
// 约定：矩阵采用行主序（Row-Major）；A 为 CSR 稀疏矩阵，B/C 为稠密矩阵。
//
// 该头文件仅包含 host 侧接口，供参赛者/评测程序调用。

#include <hip/hip_runtime.h>

#ifdef __cplusplus
extern "C" {
#endif

// 核心接口：C[M x N] = A[M x K] * B[K x N]
//   row_ptr : 长度 M+1，CSR 行偏移
//   col_idx : 长度 nnz，CSR 列索引（即 A 的非零元列号，对应 B 的行号）
//   values  : 长度 nnz，非零元数值
//   B       : 行主序 K x N
//   C       : 行主序 M x N（输出，须已分配并清零或由算子覆盖）
// 注意：动态稀疏要求——稀疏模式每次调用都可能不同，算子不得依赖一次性全局预处理。
void ns_spmm(int M, int N, int K,
             const int*   row_ptr,
             const int*   col_idx,
             const float* values,
             const float* B,
             float*       C,
             hipStream_t  stream);

// 掩码融合接口（对应神经-符号场景的"动态激活/路由稀疏"）：
//   C[M x N] = sum_{k: mask[k]==1} W[M x K][:, k] * B[k, :]
//   W        : 行主序 M x K 稠密权重
//   mask_words: 长度 ceil(K/32) 的位图，bit(k) = 1 表示第 k 维参与计算
// 该接口无需将稀疏矩阵物化为 CSR，省去动态转换开销。
void ns_spmm_fused_mask(int M, int N, int K,
                        const float*        W,
                        const float*        B,
                        const unsigned int* mask_words,
                        float*              C,
                        hipStream_t         stream);

#ifdef __cplusplus
}
#endif
