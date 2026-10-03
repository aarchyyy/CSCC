// probe_device.hip — DCU 硬件参数 + 可达带宽微基准
//
// 分两部分：
//   第一部分  设备参数。warpSize 决定按 32-lane 分组的设计是否要重排；
//             l2CacheSize 决定"B 是否常驻 L2"这个核心假设是否成立。
//   第二部分  微基准。给出这台卡上三类访存各自的天花板：
//             DRAM 流式读、L2 流式读、以及贴近 SpMM 内循环的"按列 gather"。
//             没有这三个数，优化就只是在猜瓶颈。
//
// 注意：hipDeviceProp_t 的字段随 DTK/ROCm 版本变化
//       （DTK 25.04 就没有 regsPerMultiprocessor / sharedMemPerMultiprocessor）。
//       这里用 SFINAE 只在字段存在时才打印，避免探针本身编不过 ——
//       探针编不过等于整轮白跑。
//
// 编译：hipcc -O3 probe_device.hip -o probe
//
// 全部内核一律用可移植的 hipLaunchKernelGGL 而非 <<< >>> 语法糖，
// 这样本文件能直接被 仿真/include/hip/hip_runtime.h 编译过去 ——
// 探针编不过等于整轮白跑（已经发生过一次），本地能过一遍语法是廉价的保险。

#include <hip/hip_runtime.h>

#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <type_traits>
#include <utility>

// ---------------------------------------------------------------------------
// 字段存在性探测
// ---------------------------------------------------------------------------
#define DEFINE_HAS_FIELD(NAME, FIELD)                                          \
    template <typename T, typename = void> struct NAME : std::false_type {};   \
    template <typename T>                                                      \
    struct NAME<T, decltype((void)std::declval<T>().FIELD)> : std::true_type {};

DEFINE_HAS_FIELD(has_regs_per_mp,      regsPerMultiprocessor)
DEFINE_HAS_FIELD(has_shmem_per_mp,     sharedMemPerMultiprocessor)
DEFINE_HAS_FIELD(has_max_shmem_per_mp, maxSharedMemoryPerMultiProcessor)
DEFINE_HAS_FIELD(has_gcn_arch,         gcnArchName)

// 每个可选字段一对重载，靠 tag dispatch 只实例化实际存在的那一个。
// 值统一过一遍 (long long)：这些字段的类型各版本不一致（size_t / int 都有），
// 写死 %zu 或 %d 在别的版本上会静默打印成垃圾。
#define DEFINE_SHOW(NAME, FORMAT, FIELD)                                       \
    template <typename P> void NAME(const P& p, std::true_type) {              \
        printf(FORMAT, (long long)(p.FIELD));                                  \
    }                                                                          \
    template <typename P> void NAME(const P&, std::false_type) {}

DEFINE_SHOW(show_regs,       "  regsPerMultiprocessor       = %lld\n",  regsPerMultiprocessor)
DEFINE_SHOW(show_shmem_mp,   "  sharedMemPerMultiprocessor  = %lld B\n", sharedMemPerMultiprocessor)
DEFINE_SHOW(show_max_shmem,  "  maxSharedMemoryPerMultiProc = %lld B\n", maxSharedMemoryPerMultiProcessor)

template <typename P> void show_arch(const P& p, std::true_type) {
    printf("  gcnArchName                 = %s\n", p.gcnArchName);
}
template <typename P> void show_arch(const P&, std::false_type) {}

// ---------------------------------------------------------------------------
// 1. 纯流式读：顺序读一大段内存并规约。缓冲区远大于 L2 -> 反映 DRAM 读带宽。
// ---------------------------------------------------------------------------
__global__ void stream_read_kernel(const float4* __restrict__ src, size_t n4,
                                   float* __restrict__ sink) {
    float4 acc = make_float4(0.f, 0.f, 0.f, 0.f);
    const size_t stride = (size_t)gridDim.x * blockDim.x;
    for (size_t i = (size_t)blockIdx.x * blockDim.x + threadIdx.x; i < n4; i += stride) {
        const float4 v = src[i];
        acc.x += v.x; acc.y += v.y; acc.z += v.z; acc.w += v.w;
    }
    // 用不可能成立的条件挡住 DCE，同时避免真的写内存
    if (acc.x == 12345.678f) sink[0] = acc.x + acc.y + acc.z + acc.w;
}

// ---------------------------------------------------------------------------
// 2. 按列 gather：贴近 ns_spmm 的内循环
//    每个 warp 处理一行，沿该行的非零元列表取 B4[col_idx[p]*nvec + v]。
//    col_idx 是乱序的，这正是我们真实的访存形态 —— 顺序流式带宽代表不了它。
// ---------------------------------------------------------------------------
__global__ void gather_read_kernel(const float4* __restrict__ B4, int nvec,
                                   const int* __restrict__ colidx, int len,
                                   int M, float* __restrict__ sink) {
    const int lane = (int)(threadIdx.x & 31u);
    const int wid  = (int)(threadIdx.x >> 5);
    const int wrpb = (int)(blockDim.x >> 5);
    const int row  = (int)blockIdx.x * wrpb + wid;
    if (row >= M) return;

    // 与 ns_spmm 的内循环同构：v 在外、非零元在内
    const int* __restrict__ ci = colidx + (size_t)row * (size_t)len;
    float4 acc = make_float4(0.f, 0.f, 0.f, 0.f);
    for (int v = lane; v < nvec; v += 32) {
        for (int p = 0; p < len; ++p) {
            const float4 b = B4[(size_t)ci[p] * (size_t)nvec + (size_t)v];
            acc.x += b.x; acc.y += b.y; acc.z += b.z; acc.w += b.w;
        }
    }
    if (acc.x == 12345.678f) sink[0] = acc.x;
}

// ---------------------------------------------------------------------------
// 2b. 两个受控变量实验 —— 上一轮的 gather 只有"随机 + 未展开"一个点，
//     不足以区分两种截然不同的病因，而它们导向完全不同的 A2 设计：
//
//       病因甲（访存形态）：随机行号本身就让 L2 打不出带宽
//            -> 只能改形态：块内按列重排，让取数变成顺序的
//       病因乙（并发不足）：在飞的请求数不够，延迟没被掩盖
//            -> 改并发：加深展开 / 提占用率就够，不必动数据布局
//
//     两个实验各自只改一个变量，其余与 gather_read_kernel 逐字节相同：
//       UNROLL 模板参数：随机行号，但 4 路展开（对上真实内核的展开深度）
//       seq 内核       ：同样多次载入，但行号顺序递增
// ---------------------------------------------------------------------------
template <int UNROLL>
__global__ void gather_unroll_kernel(const float4* __restrict__ B4, int nvec,
                                     const int* __restrict__ colidx, int len,
                                     int M, float* __restrict__ sink) {
    const int lane = (int)(threadIdx.x & 31u);
    const int wid  = (int)(threadIdx.x >> 5);
    const int wrpb = (int)(blockDim.x >> 5);
    const int row  = (int)blockIdx.x * wrpb + wid;
    if (row >= M) return;

    const int* __restrict__ ci = colidx + (size_t)row * (size_t)len;
    float4 acc = make_float4(0.f, 0.f, 0.f, 0.f);
    for (int v = lane; v < nvec; v += 32) {
        int p = 0;
        for (; len - p >= UNROLL; p += UNROLL) {
            float4 t[UNROLL];
#pragma unroll
            for (int u = 0; u < UNROLL; ++u)
                t[u] = B4[(size_t)ci[p + u] * (size_t)nvec + (size_t)v];
#pragma unroll
            for (int u = 0; u < UNROLL; ++u) {
                acc.x += t[u].x; acc.y += t[u].y; acc.z += t[u].z; acc.w += t[u].w;
            }
        }
        for (; p < len; ++p) {
            const float4 b = B4[(size_t)ci[p] * (size_t)nvec + (size_t)v];
            acc.x += b.x; acc.y += b.y; acc.z += b.z; acc.w += b.w;
        }
    }
    if (acc.x == 12345.678f) sink[0] = acc.x;
}

// 行号 = p（递增），载入次数与上面完全相同。len <= K 保证不越界。
__global__ void gather_seq_kernel(const float4* __restrict__ B4, int nvec,
                                  int len, int M, float* __restrict__ sink) {
    const int lane = (int)(threadIdx.x & 31u);
    const int wid  = (int)(threadIdx.x >> 5);
    const int wrpb = (int)(blockDim.x >> 5);
    const int row  = (int)blockIdx.x * wrpb + wid;
    if (row >= M) return;

    float4 acc = make_float4(0.f, 0.f, 0.f, 0.f);
    for (int v = lane; v < nvec; v += 32) {
        for (int p = 0; p < len; ++p) {
            const float4 b = B4[(size_t)p * (size_t)nvec + (size_t)v];
            acc.x += b.x; acc.y += b.y; acc.z += b.z; acc.w += b.w;
        }
    }
    if (acc.x == 12345.678f) sink[0] = acc.x;
}

// ---------------------------------------------------------------------------
static double bench_stream(const float4* d_src, size_t n4, float* d_sink,
                           int iters, int blocks, int threads) {
    hipEvent_t t0, t1;
    hipEventCreate(&t0); hipEventCreate(&t1);
    hipLaunchKernelGGL(HIP_KERNEL_NAME(stream_read_kernel), blocks, threads, 0, 0,
                       (const float4*)d_src, n4, d_sink);          // 预热
    hipDeviceSynchronize();
    hipEventRecord(t0);
    for (int i = 0; i < iters; ++i)
        hipLaunchKernelGGL(HIP_KERNEL_NAME(stream_read_kernel), blocks, threads, 0, 0,
                           (const float4*)d_src, n4, d_sink);
    hipEventRecord(t1);
    hipEventSynchronize(t1);
    float ms = 0.f;
    hipEventElapsedTime(&ms, t0, t1);
    hipEventDestroy(t0); hipEventDestroy(t1);
    return (double)ms / iters;
}

// 通用计时：把"发一次内核"包成可调用对象，三个 gather 变体共用同一套计时与预热
template <typename Launch>
static double bench_launch(Launch launch, int iters) {
    hipEvent_t t0, t1;
    hipEventCreate(&t0); hipEventCreate(&t1);
    launch();                       // 预热：第一次会把页表和 L2 填好
    hipDeviceSynchronize();
    hipEventRecord(t0);
    for (int i = 0; i < iters; ++i) launch();
    hipEventRecord(t1);
    hipEventSynchronize(t1);
    float ms = 0.f;
    hipEventElapsedTime(&ms, t0, t1);
    hipEventDestroy(t0); hipEventDestroy(t1);
    return (double)ms / iters;
}

// ---------------------------------------------------------------------------
int main() {
    int devs = 0;
    if (hipGetDeviceCount(&devs) != hipSuccess) { printf("hipGetDeviceCount 失败\n"); return 1; }
    printf("hipGetDeviceCount = %d\n", devs);
    if (devs <= 0) return 1;

    int l2 = 0;
    for (int d = 0; d < devs; ++d) {
        hipDeviceProp_t p;
        if (hipGetDeviceProperties(&p, d) != hipSuccess) { printf("  dev %d: 取属性失败\n", d); continue; }
        printf("\n[dev %d] %s\n", d, p.name);
        show_arch(p, has_gcn_arch<hipDeviceProp_t>());
        printf("  warpSize                    = %d\n", p.warpSize);
        printf("  multiProcessorCount (CU 数) = %d\n", p.multiProcessorCount);
        printf("  maxThreadsPerBlock          = %d\n", p.maxThreadsPerBlock);
        printf("  maxThreadsPerMultiProcessor = %d\n", p.maxThreadsPerMultiProcessor);
        printf("  sharedMemPerBlock           = %zu B\n", (size_t)p.sharedMemPerBlock);
        show_shmem_mp(p, has_shmem_per_mp<hipDeviceProp_t>());
        show_max_shmem(p, has_max_shmem_per_mp<hipDeviceProp_t>());
        show_regs(p, has_regs_per_mp<hipDeviceProp_t>());
        printf("  l2CacheSize                 = %d B (%.2f MB)\n", p.l2CacheSize, p.l2CacheSize / 1048576.0);
        printf("  totalGlobalMem              = %.2f GB\n", p.totalGlobalMem / 1073741824.0);
        printf("  clockRate                   = %d kHz (%.2f GHz)\n", p.clockRate, p.clockRate / 1e6);
        printf("  memoryClockRate             = %d kHz\n", p.memoryClockRate);
        printf("  memoryBusWidth              = %d bit\n", p.memoryBusWidth);
        // 理论 DRAM 带宽 = 显存频率 * 位宽 / 8 * 2 (DDR)
        if (p.memoryClockRate > 0 && p.memoryBusWidth > 0) {
            const double tb = (double)p.memoryClockRate * 1e3 * (p.memoryBusWidth / 8.0) * 2.0;
            printf("  >> 理论 DRAM 带宽上界         = %.1f GB/s\n", tb / 1e9);
        }
        if (l2 == 0) l2 = p.l2CacheSize;
        if (p.warpSize > 0)
            printf("  >> 常驻 warp 上界估计        = %d\n",
                   p.multiProcessorCount * (p.maxThreadsPerMultiProcessor / p.warpSize));
    }

    hipSetDevice(0);
    hipDeviceProp_t prop;
    hipGetDeviceProperties(&prop, 0);

    const int threads = 256;
    const int blocks  = prop.multiProcessorCount * 8;
    float* d_sink = nullptr;
    if (hipMalloc(&d_sink, 4) != hipSuccess) { printf("\n[WARN] 微基准显存分配失败，跳过\n"); return 0; }

    printf("\n################ 可达带宽微基准 ################\n");

    // ---- DRAM 流式读：缓冲区 256 MB，远超 L2 ----
    {
        const size_t bytes = 256u * 1024u * 1024u;
        const size_t n4    = bytes / sizeof(float4);
        float4* d_src = nullptr;
        if (hipMalloc(&d_src, bytes) == hipSuccess) {
            hipMemset(d_src, 1, bytes);
            const double ms = bench_stream(d_src, n4, d_sink, 10, blocks, threads);
            printf("  DRAM 流式读   : %8.3f ms  ->  %8.1f GB/s   (256 MB)\n",
                   ms, bytes / (ms * 1e-3) / 1e9);
            hipFree(d_src);
        } else {
            printf("  DRAM 流式读   : 分配 256 MB 失败，跳过\n");
        }
    }

    // ---- L2 流式读：缓冲区取 L2 的一半（上限 4 MB），反复读 ----
    {
        size_t bytes = (size_t)(l2 > 0 ? l2 / 2 : 2 * 1024 * 1024);
        if (bytes > 4u * 1024u * 1024u) bytes = 4u * 1024u * 1024u;
        if (bytes < 256u * 1024u)       bytes = 256u * 1024u;
        const size_t n4 = bytes / sizeof(float4);
        float4* d_src = nullptr;
        if (hipMalloc(&d_src, bytes) == hipSuccess) {
            hipMemset(d_src, 1, bytes);
            const int iters = (int)(512u * 1024u * 1024u / bytes);   // 每次基准共读约 512 MB
            const double ms = bench_stream(d_src, n4, d_sink, iters > 0 ? iters : 1, blocks, threads);
            printf("  L2   流式读   : %8.3f ms  ->  %8.1f GB/s   (%.2f MB 缓冲区 x%d)\n",
                   ms, (double)bytes * (iters > 0 ? iters : 1) / (ms * 1e-3) / 1e9,
                   bytes / 1048576.0, iters > 0 ? iters : 1);
            hipFree(d_src);
        } else {
            printf("  L2   流式读   : 显存分配失败，跳过\n");
        }
    }

    // ---- 按列 gather：贴近 SpMM 的真实访存形态 ----
    // 两组参数：(K=1024,N=256) 与 (K=2048,N=512)，正好是公开数据集的形状
    printf("\n  按列 gather（随机列索引，float4）:\n");
    const int shapes[][2] = { {1024, 256}, {2048, 512} };
    for (int s = 0; s < 2; ++s) {
        const int K = shapes[s][0], N = shapes[s][1];
        const int nvec = N / 4;
        const int rows = 1024;          // 模拟 1024 行
        const int len  = 512;           // 每行 512 个非零元
        const size_t b_bytes  = (size_t)K * nvec * sizeof(float4);
        const size_t ci_bytes = (size_t)rows * len * sizeof(int);

        float4* d_B  = nullptr;
        int*    d_ci = nullptr;
        if (hipMalloc(&d_B, b_bytes) != hipSuccess || hipMalloc(&d_ci, ci_bytes) != hipSuccess) {
            printf("    K=%-5d N=%-4d : 显存分配失败，跳过\n", K, N);
            if (d_B) hipFree(d_B);
            if (d_ci) hipFree(d_ci);
            continue;
        }
        hipMemset(d_B, 1, b_bytes);

        // 主机侧生成随机列索引（确定性 LCG），再拷上去
        int* h_ci = (int*)malloc(ci_bytes);
        unsigned long long seed = 12345ULL;
        for (size_t t = 0; t < (size_t)rows * len; ++t) {
            seed = seed * 6364136223846793005ULL + 1442695040888963407ULL;
            h_ci[t] = (int)((seed >> 33) % (unsigned)K);
        }
        hipMemcpy(d_ci, h_ci, ci_bytes, hipMemcpyHostToDevice);
        free(h_ci);

        const int gx = (rows + 7) / 8;      // 每 block 8 个 warp，每 warp 一行

        // 每次调用搬运的数据量 = 非零元数 * N * 4 字节
        const double bytes = (double)rows * len * N * sizeof(float);
        const int iters = 20;
        printf("  K=%-5d N=%-4d  (nnz=%d, 表 %.2f MB)\n",
               K, N, rows * len, b_bytes / 1048576.0);

        double ms[3];
        ms[0] = bench_launch([&]{
            hipLaunchKernelGGL(HIP_KERNEL_NAME(gather_read_kernel), gx, threads, 0, 0,
                               (const float4*)d_B, nvec, (const int*)d_ci, len, rows, d_sink);
        }, iters);
        ms[1] = bench_launch([&]{
            hipLaunchKernelGGL(HIP_KERNEL_NAME(gather_unroll_kernel<4>), gx, threads, 0, 0,
                               (const float4*)d_B, nvec, (const int*)d_ci, len, rows, d_sink);
        }, iters);
        ms[2] = bench_launch([&]{
            hipLaunchKernelGGL(HIP_KERNEL_NAME(gather_seq_kernel), gx, threads, 0, 0,
                               (const float4*)d_B, nvec, len, rows, d_sink);
        }, iters);

        const char* names[3] = { "随机行号, 未展开", "随机行号, 4 路展开", "顺序行号, 未展开" };
        for (int r = 0; r < 3; ++r) {
            printf("    %-20s : %7.3f ms  ->  %8.1f GB/s", names[r], ms[r],
                   bytes / (ms[r] * 1e-3) / 1e9);
            if (r > 0) printf("   (%.2fx)", ms[0] / ms[r]);
            printf("\n");
        }
        // 判读：第 3 行远高于第 1 行 => 病因是"随机"本身，只能改访存形态；
        //       第 2 行远高于第 1 行 => 病因是并发不足，加深展开就够了。
        printf("    >> 顺序/随机 = %.1fx    4 路展开收益 = %.2fx\n",
               ms[0] > 0.0 ? ms[2] / ms[0] : 0.0,
               ms[1] > 0.0 ? ms[0] / ms[1] : 0.0);

        hipFree(d_B); hipFree(d_ci);
    }

    hipFree(d_sink);
    printf("\n注：gather 三行合起来指认瓶颈 —— 只有第 1 行高，问题在访存形态；\n");
    printf("    只有第 2 行高，问题在并发。两个都不高，说明这一档已经贴顶。\n");
    return 0;
}
