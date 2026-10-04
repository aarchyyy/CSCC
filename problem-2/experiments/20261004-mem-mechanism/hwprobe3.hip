// hwprobe3.hip — 第三轮：把「访存模式」与「指令开销」当自变量
//   A. 只改 ci 的取值分布（不改 kernel、不改体积）→ 分离「缓存命中」与「模式本身」
//   B. 32 位 vs 64 位下标算术
//   C. 展开深度 1/2/4/8
// 与未修改的 solution_template.hip 一起链接。
#include <hip/hip_runtime.h>
#include <cstdio>
#include <cstdlib>
#include <cstdint>
#include <cmath>
#include <vector>
#include <string>
#include <algorithm>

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

static inline uint64_t xs(uint64_t& s) { s ^= s << 13; s ^= s >> 7; s ^= s << 17; return s; }
static inline double rnd01(uint64_t& s) { return double(xs(s) >> 11) * (1.0 / 9007199254740992.0); }

// -------- 下界内核：64 位下标（与 solution_template.hip 一致）
__global__ void k_v4_sz(int M, int N, const int* __restrict__ rp, const int* __restrict__ ci,
                        const float* __restrict__ B, float* __restrict__ C) {
    const size_t row = (size_t)blockIdx.x * 8 + threadIdx.y;
    const size_t j   = ((size_t)blockIdx.y * 32 + threadIdx.x) * 4;
    if (row >= (size_t)M || j >= (size_t)N) return;
    float4 acc = make_float4(0.f,0.f,0.f,0.f);
    const size_t end = rp[row + 1];
    for (size_t p = rp[row]; p < end; ++p) {
        const float4 d = *reinterpret_cast<const float4*>(B + (size_t)ci[p] * (size_t)N + j);
        acc.x += d.x; acc.y += d.y; acc.z += d.z; acc.w += d.w;
    }
    C[row * (size_t)N + j] = acc.x + acc.y + acc.z + acc.w;
}

// -------- 同一内核，32 位下标（索引上界 M*K*N 远小于 2^31）
__global__ void k_v4_i32(int M, int N, const int* __restrict__ rp, const int* __restrict__ ci,
                         const float* __restrict__ B, float* __restrict__ C) {
    const int row = blockIdx.x * 8 + (int)threadIdx.y;
    const int j   = (blockIdx.y * 32 + (int)threadIdx.x) * 4;
    if (row >= M || j >= N) return;
    float4 acc = make_float4(0.f,0.f,0.f,0.f);
    const int end = rp[row + 1];
    for (int p = rp[row]; p < end; ++p) {
        const int b = ci[p] * N + j;
        const float4 d = *reinterpret_cast<const float4*>(B + b);
        acc.x += d.x; acc.y += d.y; acc.z += d.z; acc.w += d.w;
    }
    C[row * N + j] = acc.x + acc.y + acc.z + acc.w;
}

// -------- 手动展开 U 路
template<int U>
__global__ void k_v4_u(int M, int N, const int* __restrict__ rp, const int* __restrict__ ci,
                       const float* __restrict__ B, float* __restrict__ C) {
    const size_t row = (size_t)blockIdx.x * 8 + threadIdx.y;
    const size_t j   = ((size_t)blockIdx.y * 32 + threadIdx.x) * 4;
    if (row >= (size_t)M || j >= (size_t)N) return;
    float4 acc = make_float4(0.f,0.f,0.f,0.f);
    const int end = rp[row + 1];
    int p = rp[row];
    for (; end - p >= U; p += U) {
        float4 d[U];
        #pragma unroll
        for (int t = 0; t < U; ++t)
            d[t] = *reinterpret_cast<const float4*>(B + (size_t)ci[p+t] * (size_t)N + j);
        #pragma unroll
        for (int t = 0; t < U; ++t) {
            acc.x += d[t].x; acc.y += d[t].y; acc.z += d[t].z; acc.w += d[t].w;
        }
    }
    for (; p < end; ++p) {
        const float4 d = *reinterpret_cast<const float4*>(B + (size_t)ci[p] * (size_t)N + j);
        acc.x += d.x; acc.y += d.y; acc.z += d.z; acc.w += d.w;
    }
    C[row * (size_t)N + j] = acc.x + acc.y + acc.z + acc.w;
}

struct Synth {
    int M = 0, K = 0, N = 0; long long nnz = 0;
    std::vector<int> rp, ci; std::vector<float> val, B;
};

static Synth make_synth(int M, int K, int N, int per, uint64_t seed) {
    Synth s; s.M = M; s.K = K; s.N = N; s.rp.assign(M + 1, 0);
    std::vector<int> idx(K);
    for (int i = 0; i < M; ++i) {
        for (int t = 0; t < K; ++t) idx[t] = t;
        for (int t = 0; t < per; ++t) {
            const int u = t + int(rnd01(seed) * double(K - t));
            std::swap(idx[t], idx[u]);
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

struct H { int *d_rp,*d_ci; float *d_val,*d_B,*d_C; size_t n;
           void up(const Synth& s) {
               CK(hipMalloc(&d_rp,4*s.rp.size())); CK(hipMalloc(&d_ci,4*s.ci.size()));
               CK(hipMalloc(&d_val,4*s.val.size())); CK(hipMalloc(&d_B,4*s.B.size()));
               CK(hipMalloc(&d_C,4*(size_t)s.M*s.N));
               CK(hipMemcpy(d_rp,s.rp.data(),4*s.rp.size(),hipMemcpyHostToDevice));
               CK(hipMemcpy(d_ci,s.ci.data(),4*s.ci.size(),hipMemcpyHostToDevice));
               CK(hipMemcpy(d_val,s.val.data(),4*s.val.size(),hipMemcpyHostToDevice));
               CK(hipMemcpy(d_B,s.B.data(),4*s.B.size(),hipMemcpyHostToDevice));
               CK(hipMemset(d_C,0,4*(size_t)s.M*s.N));
           }
           void down() { CK(hipFree(d_rp));CK(hipFree(d_ci));CK(hipFree(d_val));CK(hipFree(d_B));CK(hipFree(d_C)); } };

int main() {
    hipDeviceProp_t p{}; CK(hipGetDeviceProperties(&p, 0));
    printf("设备 %s  L2=%.1f MB  纯读: 显存 683 GB/s, L2(1MB工作集) 2228 GB/s\n\n",
           p.name, p.l2CacheSize / 1048576.0);

    const int M = 1024, K = 1024, N = 256, per = 512;
    Synth base = make_synth(M, K, N, per, 0xC0FFEE);
    const double bBytes = (double)base.nnz * N * 4;
    const dim3 blk(32, 8);
    const dim3 g((M + 7) / 8, (N + 127) / 128);

    // ---------------- A. ci 取值模式 ----------------
    printf("############### A. 只改 ci 的取值模式 ###############\n");
    printf("nnz/M/N/K 与算术完全不变，仅替换 col_idx 数组内容。\n\n");
    printf("%-30s %10s %10s %10s %10s\n", "ci 模式", "唯一B行数", "ns_spmm", "下界(v4)", "下界GB/s");
    printf("%-30s %10s %10s %10s %10s\n", "", "", "(ms)", "(ms)", "");
    printf("--------------------------------------------------------------------------------\n");

    struct Mode { const char* name; int kind; };
    const Mode modes[] = {
        {"真实均匀随机(distinct)", 0},
        {"全 0 (单行, 完全复用)",   1},
        {"p % 64 (64KB, L1常驻)",   2},
        {"哈希 % 1024 (同体积随机)", 3},
        {"p % 1024 (同体积顺序)",    4},
        {"读取原始 ci 但 p%128",     5},
    };
    for (const Mode& m : modes) {
        Synth s = base;
        const long long nn = (long long)s.ci.size();
        for (long long t = 0; t < nn; ++t) {
            switch (m.kind) {
                case 0: break;
                case 1: s.ci[t] = 0; break;
                case 2: s.ci[t] = (int)(t & 63); break;
                case 3: s.ci[t] = (int)(((uint64_t)t * 2654435761ull) >> 8) & 1023; break;
                case 4: s.ci[t] = (int)(t % 1024); break;
                case 5: s.ci[t] = s.ci[t] & 127; break;
            }
        }
        std::vector<int> uniq(s.ci);
        std::sort(uniq.begin(), uniq.end());
        uniq.erase(std::unique(uniq.begin(), uniq.end()), uniq.end());

        H h; h.up(s);
        const double real = timeit([&]{ ns_spmm(M,N,K,h.d_rp,h.d_ci,h.d_val,h.d_B,h.d_C,0); }, 100);
        const double flo  = timeit([&]{ k_v4_sz<<<g,blk>>>(M,N,h.d_rp,h.d_ci,h.d_B,h.d_C); }, 100);
        printf("%-30s %10zu %10.3f %10.3f %10.1f\n",
               m.name, uniq.size(), real, flo, bBytes/(flo*1e-3)/1e9);
        h.down();
    }
    printf("\n");
    printf("解读：若“全0”与“真实随机”同速 → 访存模式无关，瓶颈在指令/发射；\n");
    printf("      若“全0”显著更快 → 瓶颈在访存层级，且复用是被访存延迟而非带宽限制。\n\n");

    // ---------------- B. 32 位 vs 64 位下标 ----------------
    printf("############### B. 下标算术宽度 ###############\n");
    {
        H h; h.up(base);
        const double f64 = timeit([&]{ k_v4_sz <<<g,blk>>>(M,N,h.d_rp,h.d_ci,h.d_B,h.d_C); }, 100);
        const double f32 = timeit([&]{ k_v4_i32<<<g,blk>>>(M,N,h.d_rp,h.d_ci,h.d_B,h.d_C); }, 100);
        printf("  64 位下标 : %8.3f ms  (%7.1f GB/s)\n", f64, bBytes/(f64*1e-3)/1e9);
        printf("  32 位下标 : %8.3f ms  (%7.1f GB/s)  相对 64 位加速 %.2fx\n",
               f32, bBytes/(f32*1e-3)/1e9, f64/f32);
        h.down();
    }
    printf("\n");

    // ---------------- C. 展开深度 ----------------
    printf("############### C. 展开深度 ###############\n");
    {
        H h; h.up(base);
        printf("  U=1 : %8.3f ms  (%7.1f GB/s)\n",
               timeit([&]{ k_v4_u<1><<<g,blk>>>(M,N,h.d_rp,h.d_ci,h.d_B,h.d_C); }, 100),
               bBytes/(timeit([&]{ k_v4_u<1><<<g,blk>>>(M,N,h.d_rp,h.d_ci,h.d_B,h.d_C); }, 100)*1e-3)/1e9);
        for (int u : {2, 4, 8}) {
            double ms;
            if (u == 2) ms = timeit([&]{ k_v4_u<2><<<g,blk>>>(M,N,h.d_rp,h.d_ci,h.d_B,h.d_C); }, 100);
            else if (u == 4) ms = timeit([&]{ k_v4_u<4><<<g,blk>>>(M,N,h.d_rp,h.d_ci,h.d_B,h.d_C); }, 100);
            else ms = timeit([&]{ k_v4_u<8><<<g,blk>>>(M,N,h.d_rp,h.d_ci,h.d_B,h.d_C); }, 100);
            printf("  U=%d : %8.3f ms  (%7.1f GB/s)\n", u, ms, bBytes/(ms*1e-3)/1e9);
        }
        h.down();
    }
    return 0;
}
