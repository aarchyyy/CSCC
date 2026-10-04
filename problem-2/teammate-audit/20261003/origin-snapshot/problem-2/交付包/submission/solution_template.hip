// solution_template.hip — ns_spmm / ns_spmm_fused_mask 实现（A1）
//
// 目标平台：海光 DCU（ROCm/DTK，HIP 编程模型）
//
// ---------------------------------------------------------------------------
// 设计要点（对照朴素基线的三处硬伤）
// ---------------------------------------------------------------------------
// 基线内核：
//     for (j = lane; j < N; j += 32)              // 列在外
//         for (p = r0; p < r1; ++p)               // 非零元在内
//             acc += values[p] * B[col_idx[p]*N + j];
// 硬伤一：列在外、非零元在内 —— col_idx[p] / values[p] 被重复读取 N/32 次，
//         地址计算 col_idx[p]*N+j 也重复 N/32 次，指令数是必要量的 N/32 倍。
// 硬伤二：标量访存 —— 每个 lane 一次只搬 4 字节，同样带宽下指令数是 float4 的 4 倍。
// 硬伤三：1 warp/行且不做负载均衡 —— longtail 数据集头部 5% 的行占 60% 非零
//         （617 vs 21 非零/行），临界路径由最长的行决定，其余 warp 空转。
//
// 本实现：
//   · 非零元在外的循环顺序：每个 values[p] / col_idx[p] 只读一次，
//     用 4 路展开制造 4 个独立的 B 访存以隐藏延迟。
//   · float4 向量化：N%4==0 时每个 lane 一次搬 16 字节并做 4 个 MAC；
//     否则退化为标量路径（仍保留循环顺序与 4 路展开的收益）。
//   · 行切分：行内非零元按 SPLIT_CHUNK 切块，块 c 固定分给槽 (c + row) % SPLIT_SLOTS。
//     旋转分配让"只有 1 块的行"（短行）均匀落到各槽上，从而同时化解
//     "长尾行拖慢临界路径"与"短行集中在同一槽"两个问题。
//     行长 <= SPLIT_CHUNK 的行天然只有 1 块 -> 只被一个槽处理 -> 走普通 store，
//     既不需要 memset 也不需要原子加；只有真正被切分的行才付这份代价。
//
// 数值：累加顺序与基线不同（4 路归约 + 跨块原子加），但评测判据是
//       ||C-C_ref||_inf <= atol + rtol*||C_ref||_inf（1e-3 + 1e-4*||C_ref||_inf），
//       实测余量充足。
// ---------------------------------------------------------------------------

#include <hip/hip_runtime.h>
#include "ns_spmm.h"

// ---------------------------------------------------------------------------
// 可调参数
// ---------------------------------------------------------------------------
// 下列开关可在命令行覆盖，专供 A/B 实测（交付默认值即"未定义时"的取值）
//   -DNS_SPMM_WPB=4 / 16
//   -DNS_SPMM_SPLIT_MODE=1   强制整体路径（永不切分）
//   -DNS_SPMM_SPLIT_MODE=2   强制切分路径（无视 M）
//   -DNS_SPMM_WARP=64        逻辑 lane 分组宽度
#ifndef NS_SPMM_WARP
#define NS_SPMM_WARP     32    // 逻辑 warp 宽度。探针实测本卡 warpSize=64，
#endif                         // 故 64 是候选（见 实验台账 §3.5）
#define WARP             NS_SPMM_WARP

#ifndef NS_SPMM_WPB
#define NS_SPMM_WPB      8     // 每 block 的 warp 数
#endif
#define WARPS_PER_BLOCK  NS_SPMM_WPB
#define BLOCK_THREADS    (WARP * WARPS_PER_BLOCK)

#ifndef NS_SPMM_SPLIT_MODE
#define NS_SPMM_SPLIT_MODE 0   // 0=按 M 启发式；1=强制不切分；2=强制切分
#endif

#ifndef NS_SPMM_UNROLL
#define NS_SPMM_UNROLL   4     // 内循环展开深度（4 或 8）：制造独立的 B 载入以掩盖延迟
#endif

#define SPLIT_CHUNK      64    // 行切分粒度（非零元 / 块）
#define SPLIT_SLOTS      8     // 每行最多分给多少个槽
#define SPLIT_MIN_ROWS   2048  // M >= 此值时不做行切分（行并行度已足够，省掉 memset）

// ===========================================================================
// 1. 向量宽度抽象
//    VEC=4 -> float4；VEC=1 -> float
//    用显式特化而非 if constexpr，兼容仅支持 C++11 的 hipcc 配置。
// ===========================================================================
template <int VEC> struct VecOp;

// --- float4 路径 -----------------------------------------------------------
template <> struct VecOp<4> {
    typedef float4 Acc;

    static __device__ __forceinline__ Acc zero() {
        return make_float4(0.f, 0.f, 0.f, 0.f);
    }

    // 列向量 v（含 4 列）在非零元区间 [p0, p1) 上的部分和
    static __device__ __forceinline__ Acc accum(
        int v, int p0, int p1, int nvec,
        const int*   __restrict__ col_idx,
        const float* __restrict__ values,
        const float* __restrict__ B)
    {
        const float4* __restrict__ B4 = reinterpret_cast<const float4*>(B);
        float4 acc = make_float4(0.f, 0.f, 0.f, 0.f);

        int p = p0;
#if NS_SPMM_UNROLL >= 8
        // 8 路展开：8 个互不依赖的 B4 载入同时在飞。
        // 远端 gather 是乱序行，单个载入的延迟无法靠相邻迭代重叠 ——
        // 只能靠"同时发出更多"来填满 MLP，这正是展开深度的作用点。
        for (; p1 - p >= 8; p += 8) {
            const float w0 = values[p],     w1 = values[p + 1];
            const float w2 = values[p + 2], w3 = values[p + 3];
            const float w4 = values[p + 4], w5 = values[p + 5];
            const float w6 = values[p + 6], w7 = values[p + 7];
            const float4 b0 = B4[(size_t)col_idx[p]     * (size_t)nvec + (size_t)v];
            const float4 b1 = B4[(size_t)col_idx[p + 1] * (size_t)nvec + (size_t)v];
            const float4 b2 = B4[(size_t)col_idx[p + 2] * (size_t)nvec + (size_t)v];
            const float4 b3 = B4[(size_t)col_idx[p + 3] * (size_t)nvec + (size_t)v];
            const float4 b4 = B4[(size_t)col_idx[p + 4] * (size_t)nvec + (size_t)v];
            const float4 b5 = B4[(size_t)col_idx[p + 5] * (size_t)nvec + (size_t)v];
            const float4 b6 = B4[(size_t)col_idx[p + 6] * (size_t)nvec + (size_t)v];
            const float4 b7 = B4[(size_t)col_idx[p + 7] * (size_t)nvec + (size_t)v];
            acc.x += w0*b0.x + w1*b1.x + w2*b2.x + w3*b3.x + w4*b4.x + w5*b5.x + w6*b6.x + w7*b7.x;
            acc.y += w0*b0.y + w1*b1.y + w2*b2.y + w3*b3.y + w4*b4.y + w5*b5.y + w6*b6.y + w7*b7.y;
            acc.z += w0*b0.z + w1*b1.z + w2*b2.z + w3*b3.z + w4*b4.z + w5*b5.z + w6*b6.z + w7*b7.z;
            acc.w += w0*b0.w + w1*b1.w + w2*b2.w + w3*b3.w + w4*b4.w + w5*b5.w + w6*b6.w + w7*b7.w;
        }
#endif
        // 4 路展开：同一次迭代里发出 4 个互不依赖的 B4 载入，靠硬件做 MLP
        for (; p1 - p >= 4; p += 4) {
            const float w0 = values[p];
            const float w1 = values[p + 1];
            const float w2 = values[p + 2];
            const float w3 = values[p + 3];
            const float4 b0 = B4[(size_t)col_idx[p]     * (size_t)nvec + (size_t)v];
            const float4 b1 = B4[(size_t)col_idx[p + 1] * (size_t)nvec + (size_t)v];
            const float4 b2 = B4[(size_t)col_idx[p + 2] * (size_t)nvec + (size_t)v];
            const float4 b3 = B4[(size_t)col_idx[p + 3] * (size_t)nvec + (size_t)v];
            acc.x += w0 * b0.x + w1 * b1.x + w2 * b2.x + w3 * b3.x;
            acc.y += w0 * b0.y + w1 * b1.y + w2 * b2.y + w3 * b3.y;
            acc.z += w0 * b0.z + w1 * b1.z + w2 * b2.z + w3 * b3.z;
            acc.w += w0 * b0.w + w1 * b1.w + w2 * b2.w + w3 * b3.w;
        }
        for (; p < p1; ++p) {
            const float w = values[p];
            const float4 b = B4[(size_t)col_idx[p] * (size_t)nvec + (size_t)v];
            acc.x += w * b.x;
            acc.y += w * b.y;
            acc.z += w * b.z;
            acc.w += w * b.w;
        }
        return acc;
    }

    static __device__ __forceinline__ void store(float* __restrict__ dst, const Acc a) {
        *reinterpret_cast<float4*>(dst) = a;
    }
    static __device__ __forceinline__ void addto(float* __restrict__ dst, const Acc a) {
        atomicAdd(dst + 0, a.x);
        atomicAdd(dst + 1, a.y);
        atomicAdd(dst + 2, a.z);
        atomicAdd(dst + 3, a.w);
    }

    // 掩码融合：sum_{k in mask} wrow[k] * B[k, v]
    static __device__ __forceinline__ Acc accum_mask(
        int v, int nvec, const float* __restrict__ wrow,
        const float* __restrict__ B,
        const unsigned int* __restrict__ mw, int nwords)
    {
        const float4* __restrict__ B4 = reinterpret_cast<const float4*>(B);
        float4 acc = make_float4(0.f, 0.f, 0.f, 0.f);
        for (int w = 0; w < nwords; ++w) {
            unsigned int bits = mw[w];          // warp 内所有 lane 读同一地址 -> 广播
            while (bits) {
                const int b = __ffs((int)bits) - 1;
                bits &= bits - 1;
                const int k = (w << 5) + b;
                const float wv = wrow[k];
                const float4 bb = B4[(size_t)k * (size_t)nvec + (size_t)v];
                acc.x += wv * bb.x;
                acc.y += wv * bb.y;
                acc.z += wv * bb.z;
                acc.w += wv * bb.w;
            }
        }
        return acc;
    }
};

// --- 标量路径（N 不是 4 的倍数时）------------------------------------------
template <> struct VecOp<1> {
    typedef float Acc;

    static __device__ __forceinline__ Acc zero() { return 0.f; }

    static __device__ __forceinline__ Acc accum(
        int v, int p0, int p1, int nvec,
        const int*   __restrict__ col_idx,
        const float* __restrict__ values,
        const float* __restrict__ B)
    {
        // 标量每个 lane 只有一个 MAC，靠多个独立累加器补 ILP
        float a0 = 0.f, a1 = 0.f, a2 = 0.f, a3 = 0.f;
        float a4 = 0.f, a5 = 0.f, a6 = 0.f, a7 = 0.f;
        int p = p0;
#if NS_SPMM_UNROLL >= 8
        for (; p1 - p >= 8; p += 8) {
            a0 += values[p]     * B[(size_t)col_idx[p]     * (size_t)nvec + (size_t)v];
            a1 += values[p + 1] * B[(size_t)col_idx[p + 1] * (size_t)nvec + (size_t)v];
            a2 += values[p + 2] * B[(size_t)col_idx[p + 2] * (size_t)nvec + (size_t)v];
            a3 += values[p + 3] * B[(size_t)col_idx[p + 3] * (size_t)nvec + (size_t)v];
            a4 += values[p + 4] * B[(size_t)col_idx[p + 4] * (size_t)nvec + (size_t)v];
            a5 += values[p + 5] * B[(size_t)col_idx[p + 5] * (size_t)nvec + (size_t)v];
            a6 += values[p + 6] * B[(size_t)col_idx[p + 6] * (size_t)nvec + (size_t)v];
            a7 += values[p + 7] * B[(size_t)col_idx[p + 7] * (size_t)nvec + (size_t)v];
        }
#endif
        for (; p1 - p >= 4; p += 4) {
            a0 += values[p]     * B[(size_t)col_idx[p]     * (size_t)nvec + (size_t)v];
            a1 += values[p + 1] * B[(size_t)col_idx[p + 1] * (size_t)nvec + (size_t)v];
            a2 += values[p + 2] * B[(size_t)col_idx[p + 2] * (size_t)nvec + (size_t)v];
            a3 += values[p + 3] * B[(size_t)col_idx[p + 3] * (size_t)nvec + (size_t)v];
        }
        for (; p < p1; ++p)
            a0 += values[p] * B[(size_t)col_idx[p] * (size_t)nvec + (size_t)v];
        return (a0 + a1) + (a2 + a3) + (a4 + a5) + (a6 + a7);
    }

    static __device__ __forceinline__ void store(float* __restrict__ dst, const Acc a) {
        *dst = a;
    }
    static __device__ __forceinline__ void addto(float* __restrict__ dst, const Acc a) {
        atomicAdd(dst, a);
    }

    static __device__ __forceinline__ Acc accum_mask(
        int v, int nvec, const float* __restrict__ wrow,
        const float* __restrict__ B,
        const unsigned int* __restrict__ mw, int nwords)
    {
        float a0 = 0.f, a1 = 0.f;
        int cnt = 0;
        for (int w = 0; w < nwords; ++w) {
            unsigned int bits = mw[w];
            while (bits) {
                const int b = __ffs((int)bits) - 1;
                bits &= bits - 1;
                const int k = (w << 5) + b;
                const float t = wrow[k] * B[(size_t)k * (size_t)nvec + (size_t)v];
                if (cnt & 1) a1 += t; else a0 += t;
                ++cnt;
            }
        }
        return a0 + a1;
    }
};

// ===========================================================================
// 2. SpMM 主体
//    SPLIT <= 1：一槽到底（不做 memset、不做原子加，空行自行写零）
//    SPLIT  > 1：块 c 归槽 (c + row) % SPLIT
// ===========================================================================
template <int VEC, int SPLIT>
__device__ __forceinline__ void csr_spmm_body(
    int M, int N, int nvec,
    const int*   __restrict__ row_ptr,
    const int*   __restrict__ col_idx,
    const float* __restrict__ values,
    const float* __restrict__ B,
    float*       __restrict__ C)
{
    typedef VecOp<VEC> VK;

    // 用除/模而非写死的 >>5/&31：WARP 改成 64 时这两处必须跟着变，
    // 写成 WARP 的表达式才能保证不漏改（WARP 是编译期 2 的幂，编译器照旧出移位）。
    const int lane = (int)(threadIdx.x % (unsigned)WARP);
    const int wid  = (int)(threadIdx.x / (unsigned)WARP);
    const int wrpb = (int)(blockDim.x / (unsigned)WARP);
    const int row  = (int)blockIdx.x * wrpb + wid;
    if (row >= M) return;

    float* __restrict__ crow = C + (size_t)row * (size_t)N;

    const int r0  = row_ptr[row];
    const int len = row_ptr[row + 1] - r0;

    if (len <= 0) {
        // 空行必须输出 0。SPLIT>1 时 C 已被 memset 清过，这里跳过以省带宽。
        if (SPLIT <= 1) {
            const typename VK::Acc z = VK::zero();
            for (int v = lane; v < nvec; v += WARP)
                VK::store(crow + (size_t)v * VEC, z);
        }
        return;
    }

    int nchunk, c, chunk;
    if (SPLIT <= 1) {
        nchunk = 1;
        c      = 0;
        chunk  = len;              // 整行一块，不能被 SPLIT_CHUNK 截断
    } else {
        nchunk = (len + SPLIT_CHUNK - 1) / SPLIT_CHUNK;
        // 块 c 归槽 (c + row) % SPLIT；本块的槽号 = blockIdx.y
        c     = ((int)blockIdx.y - (row % SPLIT) + SPLIT) % SPLIT;
        chunk = SPLIT_CHUNK;
    }

    // 只有"确实被切成多块"的行才需要跨块累加（此时 C 已 memset 清零）
    const bool need_reduce = (SPLIT > 1) && (nchunk > 1);

    for (; c < nchunk; c += SPLIT) {
        const int q0 = r0 + c * chunk;
        const int q1 = (q0 + chunk < r0 + len) ? (q0 + chunk) : (r0 + len);
        for (int v = lane; v < nvec; v += WARP) {
            const typename VK::Acc a =
                VK::accum(v, q0, q1, nvec, col_idx, values, B);
            float* __restrict__ dst = crow + (size_t)v * VEC;
            if (need_reduce) VK::addto(dst, a);
            else             VK::store(dst, a);
        }
    }
}

// ===========================================================================
// 3. 内核包装（显式实例化，避免 hipLaunchKernelGGL 处理模板实参列表里的逗号）
// ===========================================================================
#define NS_SPMM_DEFINE_KERNEL(NAME, VEC, SPLIT)                                  \
    __global__ void NAME(int M, int N, int nvec,                                 \
                         const int*   __restrict__ row_ptr,                      \
                         const int*   __restrict__ col_idx,                      \
                         const float* __restrict__ values,                       \
                         const float* __restrict__ B,                            \
                         float*       __restrict__ C) {                          \
        csr_spmm_body<VEC, SPLIT>(M, N, nvec, row_ptr, col_idx, values, B, C);   \
    }

NS_SPMM_DEFINE_KERNEL(k_spmm_v4_s1, 4, 1)
NS_SPMM_DEFINE_KERNEL(k_spmm_v1_s1, 1, 1)
NS_SPMM_DEFINE_KERNEL(k_spmm_v4_sn, 4, SPLIT_SLOTS)
NS_SPMM_DEFINE_KERNEL(k_spmm_v1_sn, 1, SPLIT_SLOTS)

#undef NS_SPMM_DEFINE_KERNEL

// ===========================================================================
// 4. 掩码融合内核
//    所有行共用同一张掩码 -> 行长恒等 -> 天然负载均衡，无需切分。
// ===========================================================================
template <int VEC>
__global__ void mask_spmm_kernel(
    int M, int N, int K, int nvec, int nwords,
    const float*         __restrict__ W,
    const float*         __restrict__ B,
    const unsigned int*  __restrict__ mask_words,
    float*               __restrict__ C)
{
    typedef VecOp<VEC> VK;

    // 用除/模而非写死的 >>5/&31：WARP 改成 64 时这两处必须跟着变，
    // 写成 WARP 的表达式才能保证不漏改（WARP 是编译期 2 的幂，编译器照旧出移位）。
    const int lane = (int)(threadIdx.x % (unsigned)WARP);
    const int wid  = (int)(threadIdx.x / (unsigned)WARP);
    const int wrpb = (int)(blockDim.x / (unsigned)WARP);
    const int row  = (int)blockIdx.x * wrpb + wid;
    if (row >= M) return;

    const float* __restrict__ wrow = W + (size_t)row * (size_t)K;
    float*       __restrict__ crow = C + (size_t)row * (size_t)N;

    for (int v = lane; v < nvec; v += WARP) {
        const typename VK::Acc a =
            VK::accum_mask(v, nvec, wrow, B, mask_words, nwords);
        VK::store(crow + (size_t)v * VEC, a);
    }
}

// ===========================================================================
// 5. Host 侧接口
// ===========================================================================
extern "C" void ns_spmm(int M, int N, int K,
                        const int*   row_ptr,
                        const int*   col_idx,
                        const float* values,
                        const float* B,
                        float*       C,
                        hipStream_t  stream)
{
    (void)K;   // K 只通过 col_idx 间接参与寻址，这里不需要
    if (M <= 0 || N <= 0) return;

    const bool use_vec4 = ((N & 3) == 0);
    const int  nvec     = use_vec4 ? (N >> 2) : N;
    const int  gx       = (M + WARPS_PER_BLOCK - 1) / WARPS_PER_BLOCK;
    const dim3 blk((unsigned)BLOCK_THREADS);

    // M 足够大时行并行度已足够，不必付行切分的代价（memset + 原子加）
    const bool split = (NS_SPMM_SPLIT_MODE == 2) ? true
                     : (NS_SPMM_SPLIT_MODE == 1) ? false
                     : (M < SPLIT_MIN_ROWS);

    if (!split) {
        if (use_vec4)
            hipLaunchKernelGGL(k_spmm_v4_s1, dim3((unsigned)gx), blk, 0, stream,
                               M, N, nvec, row_ptr, col_idx, values, B, C);
        else
            hipLaunchKernelGGL(k_spmm_v1_s1, dim3((unsigned)gx), blk, 0, stream,
                               M, N, nvec, row_ptr, col_idx, values, B, C);
        return;
    }

    // 切分路径需要 C 预先清零（被切分的行由多个槽原子累加）
    hipMemsetAsync(C, 0, sizeof(float) * (size_t)M * (size_t)N, stream);

    const dim3 grid((unsigned)gx, (unsigned)SPLIT_SLOTS);
    if (use_vec4)
        hipLaunchKernelGGL(k_spmm_v4_sn, grid, blk, 0, stream,
                           M, N, nvec, row_ptr, col_idx, values, B, C);
    else
        hipLaunchKernelGGL(k_spmm_v1_sn, grid, blk, 0, stream,
                           M, N, nvec, row_ptr, col_idx, values, B, C);
}

extern "C" void ns_spmm_fused_mask(int M, int N, int K,
                                   const float*        W,
                                   const float*        B,
                                   const unsigned int* mask_words,
                                   float*              C,
                                   hipStream_t         stream)
{
    if (M <= 0 || N <= 0 || K <= 0) return;

    const bool use_vec4 = ((N & 3) == 0);
    const int  nvec     = use_vec4 ? (N >> 2) : N;
    const int  nwords   = (K + 31) >> 5;
    const int  gx       = (M + WARPS_PER_BLOCK - 1) / WARPS_PER_BLOCK;
    const dim3 blk((unsigned)BLOCK_THREADS);

    if (use_vec4)
        hipLaunchKernelGGL(mask_spmm_kernel<4>, dim3((unsigned)gx), blk, 0, stream,
                           M, N, K, nvec, nwords, W, B, mask_words, C);
    else
        hipLaunchKernelGGL(mask_spmm_kernel<1>, dim3((unsigned)gx), blk, 0, stream,
                           M, N, K, nvec, nwords, W, B, mask_words, C);
}
