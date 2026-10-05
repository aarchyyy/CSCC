// hwprobe2.hip — 第二轮：瓶颈归因
//   A. B 驻留体积扫描（固定 nnz/M/N，只改 K）→ 分离「带宽瓶颈」与「缓存容量瓶颈」
//   B. 行长分布扫描（固定 nnz/M/N/K，只改行长 CV）→ 分离「负载不均」
//   C. 网格形状扫描 → 检验波量化 (wave quantization)
// 与未修改的 solution_template.hip 一起链接。
#include <hip/hip_runtime.h>
#include <cstdio>
#include <cstdlib>
#include <cstdint>
#include <cmath>
#include <vector>
#include <string>
#include <fstream>

#include "ns_spmm.h"

#define CK(x) do{ hipError_t _e=(x); if(_e!=hipSuccess){ \
    printf("!! %s:%d  %s -> %s\n", __FILE__, __LINE__, #x, hipGetErrorString(_e)); exit(1);} }while(0)

template<class F>
static double timeit(F&& launch, int iters) {
    hipEvent_t s, e;
    CK(hipEventCreate(&s)); CK(hipEventCreate(&e));
    launch(); CK(hipDeviceSynchronize());
    CK(hipEventRecord(s, 0));
    for (int i = 0; i < iters; ++i) launch();
    CK(hipEventRecord(e, 0)); CK(hipEventSynchronize(e));
    float ms = 0.f; CK(hipEventElapsedTime(&ms, s, e));
    CK(hipEventDestroy(s)); CK(hipEventDestroy(e));
    return double(ms) / iters;
}

// ------------------------------------------------------------------ RNG
static inline uint64_t xs(uint64_t& s) { s ^= s << 13; s ^= s >> 7; s ^= s << 17; return s; }
static inline double rnd01(uint64_t& s) { return double(xs(s) >> 11) * (1.0 / 9007199254740992.0); }

// ------------------------------------------------------------------ 访存下界内核
// 行数/块由 blockDim.y 决定 → 可扫网格形状
__global__ void k_floor_v4(int M, int N, const int* __restrict__ rp,
                           const int* __restrict__ ci, const float* __restrict__ B,
                           float* __restrict__ C) {
    const size_t row = (size_t)blockIdx.x * blockDim.y + threadIdx.y;
    const size_t j   = ((size_t)blockIdx.y * 32 + threadIdx.x) * 4;
    if (row >= (size_t)M || j >= (size_t)N) return;
    float4 acc = make_float4(0.f, 0.f, 0.f, 0.f);
    const int end = rp[row + 1];
    for (int p = rp[row]; p < end; ++p) {
        const float4 d = *reinterpret_cast<const float4*>(B + (size_t)ci[p] * (size_t)N + j);
        acc.x += d.x; acc.y += d.y; acc.z += d.z; acc.w += d.w;
    }
    C[row * (size_t)N + j] = acc.x + acc.y + acc.z + acc.w;
}

__global__ void k_floor_dual4(int M, int N, const int* __restrict__ rp,
                              const int* __restrict__ ci, const float* __restrict__ B,
                              float* __restrict__ C) {
    const size_t row = (size_t)blockIdx.x * blockDim.y + threadIdx.y;
    const size_t j0  = ((size_t)blockIdx.y * 32 + threadIdx.x) * 4;
    const size_t j1  = j0 + 128;
    if (row >= (size_t)M || j0 >= (size_t)N) return;
    const bool v1 = j1 < (size_t)N;
    float4 a0 = make_float4(0.f,0.f,0.f,0.f), a1 = make_float4(0.f,0.f,0.f,0.f);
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

// ------------------------------------------------------------------ 合成数据集
struct Synth {
    int M = 0, K = 0, N = 0;
    long long nnz = 0;
    std::vector<int> rp; std::vector<int> ci; std::vector<float> val; std::vector<float> B;
};

// 每行长度表按给定方式生成，列在 [0,K) 内不重复、**不排序**（与 np.choice(replace=False) 一致）
static Synth make_synth(int M, int K, int N, const std::vector<int>& rowlen, uint64_t seed) {
    Synth s; s.M = M; s.K = K; s.N = N;
    s.rp.assign(M + 1, 0);
    std::vector<int> idx(K);
    for (int i = 0; i < M; ++i) {
        int per = rowlen[i]; if (per > K) per = K;
        for (int t = 0; t < K; ++t) idx[t] = t;
        for (int t = 0; t < per; ++t) {           // Fisher-Yates 前 per 步
            const int u = t + int(rnd01(seed) * double(K - t));
            const int tmp = idx[t]; idx[t] = idx[u]; idx[u] = tmp;
            s.ci.push_back(idx[t]);
            s.val.push_back(float(rnd01(seed) - 0.5));
        }
        s.rp[i + 1] = (int)s.ci.size();
    }
    s.nnz = (long long)s.ci.size();
    s.B.resize((size_t)K * N);
    for (size_t t = 0; t < s.B.size(); ++t) s.B[t] = float(rnd01(seed) - 0.5);
    return s;
}

static std::vector<int> len_uniform(int M, long long nnz) {
    std::vector<int> L(M, (int)(nnz / M));
    for (long long t = 0; t < nnz % M; ++t) L[t]++;
    return L;
}
// 头 5% 行占 60% 非零（复刻 test_spmm.hip 的 gen_longtail）
static std::vector<int> len_longtail(int M, long long nnz) {
    const int head = std::max(1, M / 20);
    std::vector<int> L(M, 0);
    const long long hn = (long long)(nnz * 0.6), tn = nnz - hn;
    for (int i = 0; i < head; ++i) L[i] = (int)(hn / head + (i < hn % head ? 1 : 0));
    for (int i = head; i < M; ++i)
        L[i] = (int)(tn / (M - head) + ((i - head) < tn % (M - head) ? 1 : 0));
    return L;
}

// ------------------------------------------------------------------ 运行一个用例
struct Run {
    double real_ms, floor_ms; long long nnz; int M, K, N; bool dual;
};

static Run run_case(const Synth& s, bool allow_dual, const char* tag) {
    Run r{}; r.nnz = s.nnz; r.M = s.M; r.K = s.K; r.N = s.N;
    int *d_rp=nullptr,*d_ci=nullptr; float *d_val=nullptr,*d_B=nullptr,*d_C=nullptr;
    CK(hipMalloc(&d_rp, 4*s.rp.size()));
    CK(hipMalloc(&d_ci, 4*s.ci.size()));
    CK(hipMalloc(&d_val, 4*s.val.size()));
    CK(hipMalloc(&d_B, 4*s.B.size()));
    CK(hipMalloc(&d_C, 4*(size_t)s.M*s.N));
    CK(hipMemcpy(d_rp, s.rp.data(), 4*s.rp.size(), hipMemcpyHostToDevice));
    CK(hipMemcpy(d_ci, s.ci.data(), 4*s.ci.size(), hipMemcpyHostToDevice));
    CK(hipMemcpy(d_val, s.val.data(), 4*s.val.size(), hipMemcpyHostToDevice));
    CK(hipMemcpy(d_B, s.B.data(), 4*s.B.size(), hipMemcpyHostToDevice));
    CK(hipMemset(d_C, 0, 4*(size_t)s.M*s.N));

    r.real_ms = timeit([&]{ ns_spmm(s.M, s.N, s.K, d_rp, d_ci, d_val, d_B, d_C, 0); }, 100);

    const dim3 blk(32, 8);
    const bool aligned = ((reinterpret_cast<uintptr_t>(d_B) & 15u) == 0) && (s.N % 4 == 0);
    r.dual = false; r.floor_ms = -1;
    if (aligned) {
        if (allow_dual && s.N > 256) {
            dim3 g((s.M + 7) / 8, (s.N + 255) / 256);
            r.floor_ms = timeit([&]{ k_floor_dual4<<<g, blk>>>(s.M, s.N, d_rp, d_ci, d_B, d_C); }, 100);
            r.dual = true;
        } else {
            dim3 g((s.M + 7) / 8, (s.N + 127) / 128);
            r.floor_ms = timeit([&]{ k_floor_v4<<<g, blk>>>(s.M, s.N, d_rp, d_ci, d_B, d_C); }, 100);
        }
    }
    CK(hipFree(d_rp)); CK(hipFree(d_ci)); CK(hipFree(d_val)); CK(hipFree(d_B)); CK(hipFree(d_C));
    (void)tag;
    return r;
}

static void report(const char* name, const Run& r, double l2MB) {
    const double flops = 2.0 * (double)r.nnz * r.N;
    const double bBytes = (double)r.nnz * r.N * 4.0;
    // ns_spmm 实际走的路（N<=256 → v4）与下界内核一致时才有可比性；
    // 此处若下界用的路与 ns_spmm 不同，则标注。
    printf("  %-26s nnz=%8lld  B体积=%7.2fMB(%4.2f×L2)  "
           "ns_spmm=%8.3fms (%7.1f GB/s, %6.1f GF/s)",
           name, r.nnz, (double)r.K*r.N*4/1048576.0, (double)r.K*r.N*4/1048576.0/l2MB,
           r.real_ms, bBytes/(r.real_ms*1e-3)/1e9, flops/(r.real_ms*1e-3)/1e9);
    if (r.floor_ms > 0)
        printf("  下界=%8.3fms (%7.1f GB/s)  比=%.2fx\n", r.floor_ms,
               bBytes/(r.floor_ms*1e-3)/1e9, r.real_ms/r.floor_ms);
    else
        printf("  下界=n/a\n");
}

// ------------------------------------------------------------------ main
int main(int argc, char** argv) {
    double l2MB = 8.0;
    {
        hipDeviceProp_t p{}; CK(hipGetDeviceProperties(&p, 0));
        l2MB = p.l2CacheSize / 1048576.0;
        printf("设备 %s  L2=%.2f MB  纯读实测峰值=683 GB/s  显存理论=819 GB/s\n\n", p.name, l2MB);
    }
    const int iters = 100;
    (void)iters;

    // ---------------- A. B 驻留体积扫描 ----------------
    printf("############### A. B 驻留体积扫描 ###############\n");
    printf("固定 M=1024 N=256 nnz=524288 (每行 512 个非零)，只改 K。\n");
    printf("若为带宽瓶颈 → 耗时基本不变；若为缓存容量瓶颈 → 耗时随 B 体积上升。\n\n");
    {
        const int M = 1024, N = 256;
        const long long nnz = 524288;
        const int Ks[] = {1024, 2048, 4096, 8192, 16384, 32768};
        for (int K : Ks) {
            uint64_t seed = 0x9E3779B97F4A7C15ull ^ (uint64_t)K;
            Synth s = make_synth(M, K, N, len_uniform(M, nnz), seed);
            Run r = run_case(s, false, "A");
            char nm[64]; snprintf(nm, sizeof nm, "K=%d 密度=%.3f%%", K, 100.0*nnz/((double)M*K));
            report(nm, r, l2MB);
        }
        printf("\n");
    }

    // ---------------- B. 行长分布扫描 ----------------
    printf("############### B. 行长分布扫描 ###############\n");
    printf("固定 M=1024 K=1024 N=256 nnz=524288，只改行长分布。\n");
    printf("若为负载不均 → 长尾分布的耗时显著高于均匀分布。\n\n");
    {
        const int M = 1024, K = 1024, N = 256;
        const long long nnz = 524288;
        { Synth s = make_synth(M, K, N, len_uniform(M, nnz), 0x1234); report("行长均匀 (CV=0)", run_case(s,false,"B"), l2MB); }
        { Synth s = make_synth(M, K, N, len_longtail(M, nnz), 0x5678); report("行长长尾 (头5%占60%)", run_case(s,false,"B"), l2MB); }
        printf("\n");
    }

    // ---------------- C. 网格形状扫描 ----------------
    printf("############### C. 网格形状扫描（波量化检验） ###############\n");
    printf("用同一份数据、同一份算术，只改每块行数 R（块大小 32×R，网格相应缩放）。\n");
    printf("若某 R 明显更快 → 说明当前网格存在波量化/尾部浪费。\n\n");
    {
        const int M = 2048, K = 2048, N = 512;
        const long long nnz = 419430;
        Synth s = make_synth(M, K, N, len_uniform(M, nnz), 0xABCD);
        int *d_rp,*d_ci; float *d_val,*d_B,*d_C;
        CK(hipMalloc(&d_rp,4*s.rp.size())); CK(hipMalloc(&d_ci,4*s.ci.size()));
        CK(hipMalloc(&d_val,4*s.val.size())); CK(hipMalloc(&d_B,4*s.B.size()));
        CK(hipMalloc(&d_C,4*(size_t)M*N));
        CK(hipMemcpy(d_rp,s.rp.data(),4*s.rp.size(),hipMemcpyHostToDevice));
        CK(hipMemcpy(d_ci,s.ci.data(),4*s.ci.size(),hipMemcpyHostToDevice));
        CK(hipMemcpy(d_val,s.val.data(),4*s.val.size(),hipMemcpyHostToDevice));
        CK(hipMemcpy(d_B,s.B.data(),4*s.B.size(),hipMemcpyHostToDevice));
        CK(hipMemset(d_C,0,4*(size_t)M*N));
        const double bBytes = (double)nnz*N*4;
        printf("  用例 M=%d K=%d N=%d nnz=%lld（dual4 模式，每线程 2 个 float4）\n", M,K,N,nnz);
        for (int R : {2, 4, 8, 16}) {
            for (int CT : {128, 256}) {            // 每块列覆盖
                dim3 blk(32, R);
                const int tiles = (N + CT - 1)/CT;
                dim3 g((M + R - 1)/R, tiles);
                auto lam = [&]{
                    if (CT == 128) k_floor_dual4<<<g, blk>>>(M, N, d_rp, d_ci, d_B, d_C);
                    else           k_floor_dual4<<<g, blk>>>(M, N, d_rp, d_ci, d_B, d_C);
                };
                const double ms = timeit(lam, 100);
                printf("    R=%2d 列/块=%3d  网格=(%4d,%d)=%5u 块  块大小=%4d 线程  %8.3f ms  %7.1f GB/s\n",
                       R, CT, g.x, g.y, g.x*g.y, 32*R, ms, bBytes/(ms*1e-3)/1e9);
            }
        }
        CK(hipFree(d_rp)); CK(hipFree(d_ci)); CK(hipFree(d_val)); CK(hipFree(d_B)); CK(hipFree(d_C));
        printf("\n");
    }

    // ---------------- D. 真实数据集上的 ns_spmm 重复性 ----------------
    printf("############### D. 真实数据集复核（与第一轮对照） ###############\n");
    (void)argc; (void)argv;
    printf("(见第一轮 hwprobe 输出)\n");
    return 0;
}
