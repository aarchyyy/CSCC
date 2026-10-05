// hwprobe.hip — 独立硬件标定 + 数据集 roofline 测量
// 不属于提交物。只用于给下一轮优化提供实测依据。
// 编译时与未修改的 solution_template.hip 一起链接，保证同口径。
#include <hip/hip_runtime.h>
#include <cstdio>
#include <cstdlib>
#include <cstdint>
#include <cstring>
#include <cmath>
#include <vector>
#include <string>
#include <fstream>

#include "ns_spmm.h"

#define CK(x) do{ hipError_t _e=(x); if(_e!=hipSuccess){ \
    printf("!! %s:%d  %s -> %s\n", __FILE__, __LINE__, #x, hipGetErrorString(_e)); exit(1);} }while(0)

// ---------------------------------------------------------------- 计时工具
template<class F>
static double timeit(F&& launch, int iters) {
    hipEvent_t s, e;
    CK(hipEventCreate(&s)); CK(hipEventCreate(&e));
    launch(); CK(hipDeviceSynchronize());
    CK(hipEventRecord(s, 0));
    for (int i = 0; i < iters; ++i) launch();
    CK(hipEventRecord(e, 0));
    CK(hipEventSynchronize(e));
    float ms = 0.f;
    CK(hipEventElapsedTime(&ms, s, e));
    CK(hipEventDestroy(s)); CK(hipEventDestroy(e));
    return double(ms) / iters;
}

// ---------------------------------------------------------------- 微内核
__global__ void k_empty() {}

__global__ void k_read_passes(const float4* __restrict__ a, size_t n4, int passes,
                              float* __restrict__ sink) {
    float acc = 0.f;
    const size_t stride = (size_t)gridDim.x * blockDim.x;
    for (int r = 0; r < passes; ++r)
        for (size_t i = (size_t)blockIdx.x * blockDim.x + threadIdx.x; i < n4; i += stride) {
            const float4 v = a[i];
            acc += v.x + v.y + v.z + v.w;
        }
    if (acc == 12345.678f) sink[0] = acc;   // 永假，防止被 DCE
}

__global__ void k_copy(const float4* __restrict__ a, float4* __restrict__ b, size_t n4) {
    const size_t stride = (size_t)gridDim.x * blockDim.x;
    for (size_t i = (size_t)blockIdx.x * blockDim.x + threadIdx.x; i < n4; i += stride)
        b[i] = a[i];
}

__global__ void k_fma(float* __restrict__ out, int iters, float seed) {
    const float m = seed;
    float a0=seed+1.f, a1=seed+2.f, a2=seed+3.f, a3=seed+4.f;
    float a4=seed+5.f, a5=seed+6.f, a6=seed+7.f, a7=seed+8.f;
    #pragma unroll 1
    for (int i = 0; i < iters; ++i) {
        a0=fmaf(a0,m,1.f); a1=fmaf(a1,m,1.f); a2=fmaf(a2,m,1.f); a3=fmaf(a3,m,1.f);
        a4=fmaf(a4,m,1.f); a5=fmaf(a5,m,1.f); a6=fmaf(a6,m,1.f); a7=fmaf(a7,m,1.f);
    }
    out[(size_t)blockIdx.x * blockDim.x + threadIdx.x] = a0+a1+a2+a3+a4+a5+a6+a7;
}

// ---- 访问模式下界：只读 B，无 val[] 载入、无 FMA 顺序约束，量出该模式的存储下界 ----
// 模式 A：对应 csr_vector4_tile（N<=256 走的路）：1 warp/行, 每 lane 一个 float4
__global__ void k_floor_v4(int M, int N, const int* __restrict__ rp, const int* __restrict__ ci,
                           const float* __restrict__ B, float* __restrict__ C) {
    const size_t row = (size_t)blockIdx.x * 8 + threadIdx.y;
    const size_t j   = ((size_t)blockIdx.y * 32 + threadIdx.x) * 4;
    if (row >= (size_t)M || j >= (size_t)N) return;
    float4 acc = make_float4(0.f, 0.f, 0.f, 0.f);
    const int end = rp[row + 1];
    for (int p = rp[row]; p < end; ++p) {
        const size_t b = (size_t)ci[p] * (size_t)N + j;
        const float4 d = *reinterpret_cast<const float4*>(B + b);
        acc.x += d.x; acc.y += d.y; acc.z += d.z; acc.w += d.w;
    }
    C[row * (size_t)N + j] = acc.x + acc.y + acc.z + acc.w;
}

// 模式 B：对应 csr_dual4_p1（N>256 走的路）：两个 float4 累加器, 每个 nnz 读两个 float4
__global__ void k_floor_dual4(int M, int N, const int* __restrict__ rp, const int* __restrict__ ci,
                              const float* __restrict__ B, float* __restrict__ C) {
    const size_t row = (size_t)blockIdx.x * 8 + threadIdx.y;
    const size_t j0  = ((size_t)blockIdx.y * 32 + threadIdx.x) * 4;
    const size_t j1  = j0 + 32 * 4;
    if (row >= (size_t)M || j0 >= (size_t)N) return;
    const bool v1 = j1 < (size_t)N;
    float4 a0 = make_float4(0.f, 0.f, 0.f, 0.f);
    float4 a1 = make_float4(0.f, 0.f, 0.f, 0.f);
    const int end = rp[row + 1];
    for (int p = rp[row]; p < end; ++p) {
        const size_t b = (size_t)ci[p] * (size_t)N;
        const float4 d0 = *reinterpret_cast<const float4*>(B + b + j0);
        a0.x += d0.x; a0.y += d0.y; a0.z += d0.z; a0.w += d0.w;
        if (v1) {
            const float4 d1 = *reinterpret_cast<const float4*>(B + b + j1);
            a1.x += d1.x; a1.y += d1.y; a1.z += d1.z; a1.w += d1.w;
        }
    }
    C[row * (size_t)N + j0] = a0.x + a0.y + a0.z + a0.w;
    if (v1) C[row * (size_t)N + j1] = a1.x + a1.y + a1.z + a1.w;
}

// ---------------------------------------------------------------- 数据集加载
struct Dataset {
    int M = 0, K = 0, N = 0;
    long long nnz = 0;
    std::vector<int>   rp;
    std::vector<int>   ci;
    std::vector<float> val;
    std::vector<float> B;
};

static uint32_t rd_u32(std::istream& s){ uint32_t v; s.read((char*)&v,4); return v; }
static int64_t  rd_i64(std::istream& s){ int64_t  v; s.read((char*)&v,8); return v; }

static bool load_ds(const std::string& path, Dataset& ds) {
    std::ifstream f(path, std::ios::binary);
    if (!f) return false;
    if (rd_u32(f) != 0x5053534Eu || rd_u32(f) != 1u) return false;
    const int64_t M = rd_i64(f), K = rd_i64(f), N = rd_i64(f), nnz = rd_i64(f);
    ds.M = (int)M; ds.K = (int)K; ds.N = (int)N; ds.nnz = nnz;
    ds.rp.resize((size_t)M + 1);
    ds.ci.resize((size_t)nnz);
    ds.val.resize((size_t)nnz);
    ds.B.resize((size_t)K * N);
    f.read((char*)ds.rp.data(),  4 * ((size_t)M + 1));
    f.read((char*)ds.ci.data(),  4 * (size_t)nnz);
    f.read((char*)ds.val.data(), 4 * (size_t)nnz);
    f.read((char*)ds.B.data(),   4 * (size_t)K * (size_t)N);
    return (bool)f;
}

// ---------------------------------------------------------------- main
int main(int argc, char** argv) {
    hipDeviceProp_t prop{};
    CK(hipGetDeviceProperties(&prop, 0));

    const int    cu        = prop.multiProcessorCount;
    const int    warpSize  = prop.warpSize;
    const double clkGHz    = prop.clockRate / 1e6;            // kHz -> GHz
    const double memClkGHz = prop.memoryClockRate / 1e6;
    const double busBits   = (double)prop.memoryBusWidth;
    const double l2MB      = prop.l2CacheSize / 1048576.0;
    const double memGBs    = memClkGHz * 2.0 * busBits / 8.0;  // DDR 等效
    const double fmaTF     = cu * 64.0 * 2.0 * clkGHz / 1000.0;

    printf("############### 设备属性 ###############\n");
    printf("name              : %s\n", prop.name);
    printf("gcnArchName       : %s\n", prop.gcnArchName);
    printf("CU 数量           : %d\n", cu);
    printf("warpSize          : %d\n", warpSize);
    printf("maxThreadsPerCU   : %d\n", prop.maxThreadsPerMultiProcessor);
    printf("时钟 (sclk)       : %.3f GHz\n", clkGHz);
    printf("显存时钟 (mclk)   : %.3f GHz\n", memClkGHz);
    printf("显存位宽          : %.0f bit\n", busBits);
    printf("L2 Cache          : %.2f MB (%d bytes)\n", l2MB, prop.l2CacheSize);
    printf("共享内存/块       : %zu\n", prop.sharedMemPerBlock);
    printf("\n");
    printf("  理论 FP32 峰值  : %.2f TFLOP/s   (CU*64*2*sclk)\n", fmaTF);
    printf("  理论显存带宽    : %.1f GB/s      (mclk*2*bus/8)\n", memGBs);
    printf("  理论带宽比      : %.1f FLOP/byte\n", fmaTF * 1000.0 / memGBs);
    printf("\n");

    const int GRID  = cu * 24;
    const int BLK   = 256;
    const size_t NTH = (size_t)GRID * BLK;

    float* sink = nullptr;
    CK(hipMalloc(&sink, sizeof(float)));

    // ---------------- 1. launch 开销 ----------------
    printf("############### 1. 启动开销 ###############\n");
    {
        const int it = 2000;
        const double ms = timeit([&]{ k_empty<<<GRID, BLK>>>(); }, it);
        printf("空 kernel        : %.3f us / 次\n", ms * 1000.0);
        printf("\n");
    }

    // ---------------- 2. 显存读 / 拷贝带宽 ----------------
    printf("############### 2. 显存带宽 ###############\n");
    {
        const size_t bytes = 1ull << 30;                 // 1 GB
        const size_t n4 = bytes / 16;
        float4* a = nullptr; float4* b = nullptr;
        CK(hipMalloc(&a, bytes));
        CK(hipMalloc(&b, bytes));
        CK(hipMemset(a, 0x3f, bytes));

        const double msRead = timeit([&]{ k_read_passes<<<GRID, BLK>>>(a, n4, 1, sink); }, 20);
        printf("纯读             : %8.1f GB/s   (%.3f ms / 1GB)\n",
               (double)bytes / (msRead * 1e-3) / 1e9, msRead);

        const double msCopy = timeit([&]{ k_copy<<<GRID, BLK>>>(a, b, n4); }, 20);
        printf("拷贝(读+写)      : %8.1f GB/s   (%.3f ms, 计 %.1f GB 流量)\n",
               (double)bytes * 2.0 / (msCopy * 1e-3) / 1e9, msCopy,
               (double)bytes * 2.0 / 1e9);
        CK(hipFree(a)); CK(hipFree(b));
        printf("\n");
    }

    // ---------------- 3. L2 拐点扫描 ----------------
    printf("############### 3. L2 容量/BW 扫描 ###############\n");
    printf("%12s %12s %12s\n", "工作集", "GB/s", "% 纯读峰值");
    {
        const size_t big = 64ull << 20;
        float4* buf = nullptr;
        CK(hipMalloc(&buf, big));
        CK(hipMemset(buf, 0x3f, big));
        const size_t target = 256ull << 20;               // 每次测量跑 256MB 流量
        const size_t sizes[] = {128ull<<10, 256ull<<10, 512ull<<10, 1ull<<20, 2ull<<20,
                                3ull<<20, 4ull<<20, 6ull<<20, 8ull<<20, 16ull<<20, 32ull<<20, 64ull<<20};
        double base = 0.0;
        for (size_t s : sizes) {
            const size_t n4 = s / 16;
            int passes = (int)(target / s);
            if (passes < 1) passes = 1;
            const double ms = timeit([&]{ k_read_passes<<<GRID, BLK>>>(buf, n4, passes, sink); }, 5);
            const double gbs = (double)s * passes / (ms * 1e-3) / 1e9;
            if (s == (1ull<<20)) base = gbs;
            printf("%9zu KB %12.1f %12s\n", s/1024, gbs, base > 0 ? "" : "");
        }
        CK(hipFree(buf));
        printf("(注意：需与第 2 节纯读对比。工作集小于 L2 时显著高于纯读即为 L2 命中)\n");
        printf("\n");
    }

    // ---------------- 4. FP32 峰值 ----------------
    printf("############### 4. FP32 FMA 峰值 ###############\n");
    {
        float* o = nullptr;
        CK(hipMalloc(&o, NTH * sizeof(float)));
        const int iters = 4000;
        const double ms = timeit([&]{ k_fma<<<GRID, BLK>>>(o, iters, 1.0000001f); }, 3);
        const double flops = (double)NTH * iters * 8.0 * 2.0;
        printf("实测 FMA 峰值    : %.2f TFLOP/s  (%.1f%% of 理论)\n",
               flops / (ms * 1e-3) / 1e12, 100.0 * flops / (ms * 1e-3) / 1e12 / fmaTF);
        CK(hipFree(o));
        printf("\n");
    }

    // ---------------- 5. 每个数据集的 roofline ----------------
    if (argc < 2) { printf("(未给出数据集，跳过 roofline)\n"); return 0; }
    printf("############### 5. 数据集 roofline ###############\n");
    for (int ai = 1; ai < argc; ++ai) {
        Dataset ds;
        if (!load_ds(argv[ai], ds)) { printf("跳过 %s\n", argv[ai]); continue; }

        int *d_rp=nullptr, *d_ci=nullptr;
        float *d_val=nullptr, *d_B=nullptr, *d_C=nullptr;
        CK(hipMalloc(&d_rp, 4 * ds.rp.size()));
        CK(hipMalloc(&d_ci, 4 * ds.ci.size()));
        CK(hipMalloc(&d_val, 4 * ds.val.size()));
        CK(hipMalloc(&d_B, 4 * ds.B.size()));
        CK(hipMalloc(&d_C, 4 * (size_t)ds.M * ds.N));
        CK(hipMemcpy(d_rp, ds.rp.data(), 4*ds.rp.size(), hipMemcpyHostToDevice));
        CK(hipMemcpy(d_ci, ds.ci.data(), 4*ds.ci.size(), hipMemcpyHostToDevice));
        CK(hipMemcpy(d_val, ds.val.data(), 4*ds.val.size(), hipMemcpyHostToDevice));
        CK(hipMemcpy(d_B, ds.B.data(), 4*ds.B.size(), hipMemcpyHostToDevice));
        CK(hipMemset(d_C, 0, 4*(size_t)ds.M*ds.N));

        // 真实实现耗时
        const double msReal = timeit([&]{
            ns_spmm(ds.M, ds.N, ds.K, d_rp, d_ci, d_val, d_B, d_C, 0); }, 200);

        // 访问模式下界
        const bool addAligned = ((reinterpret_cast<uintptr_t>(d_B) & 15u) == 0);
        const bool wideN = ds.N > 256;
        const dim3 blk(32, 8);
        double msFloor;
        const char* label;
        if (wideN && ds.N % 4 == 0 && addAligned) {
            dim3 g((ds.M + 7) / 8, (ds.N + 255) / 256);
            msFloor = timeit([&]{ k_floor_dual4<<<g, blk>>>(ds.M, ds.N, d_rp, d_ci, d_B, d_C); }, 200);
            label = "dual4";
        } else if (ds.N % 4 == 0 && addAligned) {
            dim3 g((ds.M + 7) / 8, (ds.N + 127) / 128);
            msFloor = timeit([&]{ k_floor_v4<<<g, blk>>>(ds.M, ds.N, d_rp, d_ci, d_B, d_C); }, 200);
            label = "v4";
        } else {
            msFloor = -1; label = "n/a";
        }

        const double bBytes   = (double)ds.nnz * ds.N * 4.0;   // 零复用时的 B 流量
        const double bFoot    = (double)ds.K * ds.N * 4.0;     // B 常驻体积
        const double anBytes  = (double)ds.nnz * 8.0;
        const double cBytes   = 2.0 * (double)ds.M * ds.N * 4.0;
        const double flops    = 2.0 * (double)ds.nnz * ds.N;
        const double gbsReal  = bBytes / (msReal * 1e-3) / 1e9;
        const double gbsFloor = msFloor > 0 ? bBytes / (msFloor * 1e-3) / 1e9 : 0.0;

        printf("\n---- %s ----\n", argv[ai]);
        printf("  M=%d K=%d N=%d nnz=%lld  密度=%.3f%%\n",
               ds.M, ds.K, ds.N, ds.nnz, 100.0*ds.nnz/((double)ds.M*ds.K));
        printf("  B 体积 %8.2f MB   (L2 的 %.2f 倍)\n", bFoot/1048576.0, bFoot/1048576.0/l2MB);
        printf("  B 零复用流量 %.1f MB   A流量 %.2f MB   C流量 %.2f MB\n",
               bBytes/1048576.0, anBytes/1048576.0, cBytes/1048576.0);
        printf("  每列平均 nnz（=B 行最大复用度）: %.1f\n", (double)ds.nnz/ds.K);
        printf("  ns_spmm 实测  : %9.3f ms   %8.1f GFLOP/s   B等效 %7.1f GB/s\n",
               msReal, flops/(msReal*1e-3)/1e9, gbsReal);
        if (msFloor > 0) {
            printf("  模式下界[%s] : %9.3f ms   B等效 %7.1f GB/s   实测/下界 = %.2fx\n",
                   label, msFloor, gbsFloor, msReal/msFloor);
        } else {
            printf("  模式下界      : 无对齐下界（走标量路）\n");
        }

        CK(hipFree(d_rp)); CK(hipFree(d_ci)); CK(hipFree(d_val));
        CK(hipFree(d_B));  CK(hipFree(d_C));
    }
    CK(hipFree(sink));
    printf("\n完成。\n");
    return 0;
}
