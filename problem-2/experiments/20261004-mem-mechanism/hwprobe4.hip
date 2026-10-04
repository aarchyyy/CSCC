// hwprobe4.hip — 把两个方向从「推算」变成「实测」
//   D1. 行→块映射：连续 Rows 行/块（=现状） vs 跨步行/块
//   D2. csr_dual4_p1 的展开：p1（=现状） vs p4
// 全部为独立内核副本，**不修改 solution_template.hip**；
// ns_spmm 只作为对照与正确性基准。
#include <hip/hip_runtime.h>
#include <cstdio>
#include <cstdlib>
#include <cstdint>
#include <cstring>
#include <cmath>
#include <vector>
#include <string>
#include <algorithm>

#include "ns_spmm.h"

#define CK(x) do{ hipError_t _e=(x); if(_e!=hipSuccess){ \
    printf("!! %s:%d  %s -> %s\n", __FILE__, __LINE__, #x, hipGetErrorString(_e)); exit(1);} }while(0)

static constexpr int Group = 32;
static constexpr int Rows  = 8;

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

// ============================================================ 数据集读取
struct Case {
    int M=0,K=0,N=0; long long nnz=0;
    std::vector<int> rp, ci; std::vector<float> val, B;
};
static bool load_bin(const char* path, Case& c) {
    FILE* f = fopen(path, "rb");
    if (!f) { printf("!! 打不开 %s\n", path); return false; }
    int32_t magic=0, ver=0;
    int64_t M=0,K=0,N=0,nnz=0;
    if (fread(&magic,4,1,f)!=1 || fread(&ver,4,1,f)!=1) { fclose(f); return false; }
    if (magic != 0x5053534E) { printf("!! magic 不对 0x%08X\n", magic); fclose(f); return false; }
    if (fread(&M,8,1,f)!=1||fread(&K,8,1,f)!=1||fread(&N,8,1,f)!=1||fread(&nnz,8,1,f)!=1) { fclose(f); return false; }
    c.M=(int)M; c.K=(int)K; c.N=(int)N; c.nnz=nnz;
    c.rp.resize(M+1); c.ci.resize(nnz); c.val.resize(nnz); c.B.resize((size_t)K*N);
    bool ok = fread(c.rp.data(),4,M+1,f)==(size_t)(M+1)
           && fread(c.ci.data(),4,nnz,f)==(size_t)nnz
           && fread(c.val.data(),4,nnz,f)==(size_t)nnz
           && fread(c.B.data(),4,(size_t)K*N,f)==(size_t)K*N;
    fclose(f);
    return ok;
}

// ============================================================ D1: vector4 行映射
// 与 solution_template.hip:134-186 逐字一致，只改 row 的取法
__global__ void k_v4_contig(int M, int N, const int* __restrict__ rp, const int* __restrict__ ci,
                            const float* __restrict__ val, const float* __restrict__ B,
                            float* __restrict__ C) {
    const size_t row = size_t(blockIdx.x) * Rows + threadIdx.y;        // ← 现状
    const size_t j = (size_t(blockIdx.y) * Group + threadIdx.x) * 4;
    if (row >= size_t(M) || j >= size_t(N)) return;
    float4 acc{0.f,0.f,0.f,0.f};
    const int end = rp[row + 1];
    int p = rp[row];
    for (; end - p >= 4; p += 4) {
        const float w0 = val[p], w1 = val[p+1], w2 = val[p+2], w3 = val[p+3];
        const size_t b0 = size_t(ci[p  ]) * size_t(N) + j;
        const size_t b1 = size_t(ci[p+1]) * size_t(N) + j;
        const size_t b2 = size_t(ci[p+2]) * size_t(N) + j;
        const size_t b3 = size_t(ci[p+3]) * size_t(N) + j;
        const float4 d0 = *reinterpret_cast<const float4*>(B + b0);
        const float4 d1 = *reinterpret_cast<const float4*>(B + b1);
        const float4 d2 = *reinterpret_cast<const float4*>(B + b2);
        const float4 d3 = *reinterpret_cast<const float4*>(B + b3);
        acc.x+=w0*d0.x; acc.y+=w0*d0.y; acc.z+=w0*d0.z; acc.w+=w0*d0.w;
        acc.x+=w1*d1.x; acc.y+=w1*d1.y; acc.z+=w1*d1.z; acc.w+=w1*d1.w;
        acc.x+=w2*d2.x; acc.y+=w2*d2.y; acc.z+=w2*d2.z; acc.w+=w2*d2.w;
        acc.x+=w3*d3.x; acc.y+=w3*d3.y; acc.z+=w3*d3.z; acc.w+=w3*d3.w;
    }
    for (; p < end; ++p) {
        const float a = val[p];
        const size_t b = size_t(ci[p]) * size_t(N) + j;
        const float4 d = *reinterpret_cast<const float4*>(B + b);
        acc.x+=a*d.x; acc.y+=a*d.y; acc.z+=a*d.z; acc.w+=a*d.w;
    }
    *reinterpret_cast<float4*>(C + row * size_t(N) + j) = acc;
}

// 跨步映射：块 b 处理行 {b, b+gx, b+2gx, ...}
__global__ void k_v4_strided(int M, int N, const int* __restrict__ rp, const int* __restrict__ ci,
                             const float* __restrict__ val, const float* __restrict__ B,
                             float* __restrict__ C) {
    const size_t row = size_t(threadIdx.y) * gridDim.x + blockIdx.x;   // ← 唯一改动
    const size_t j = (size_t(blockIdx.y) * Group + threadIdx.x) * 4;
    if (row >= size_t(M) || j >= size_t(N)) return;
    float4 acc{0.f,0.f,0.f,0.f};
    const int end = rp[row + 1];
    int p = rp[row];
    for (; end - p >= 4; p += 4) {
        const float w0 = val[p], w1 = val[p+1], w2 = val[p+2], w3 = val[p+3];
        const size_t b0 = size_t(ci[p  ]) * size_t(N) + j;
        const size_t b1 = size_t(ci[p+1]) * size_t(N) + j;
        const size_t b2 = size_t(ci[p+2]) * size_t(N) + j;
        const size_t b3 = size_t(ci[p+3]) * size_t(N) + j;
        const float4 d0 = *reinterpret_cast<const float4*>(B + b0);
        const float4 d1 = *reinterpret_cast<const float4*>(B + b1);
        const float4 d2 = *reinterpret_cast<const float4*>(B + b2);
        const float4 d3 = *reinterpret_cast<const float4*>(B + b3);
        acc.x+=w0*d0.x; acc.y+=w0*d0.y; acc.z+=w0*d0.z; acc.w+=w0*d0.w;
        acc.x+=w1*d1.x; acc.y+=w1*d1.y; acc.z+=w1*d1.z; acc.w+=w1*d1.w;
        acc.x+=w2*d2.x; acc.y+=w2*d2.y; acc.z+=w2*d2.z; acc.w+=w2*d2.w;
        acc.x+=w3*d3.x; acc.y+=w3*d3.y; acc.z+=w3*d3.z; acc.w+=w3*d3.w;
    }
    for (; p < end; ++p) {
        const float a = val[p];
        const size_t b = size_t(ci[p]) * size_t(N) + j;
        const float4 d = *reinterpret_cast<const float4*>(B + b);
        acc.x+=a*d.x; acc.y+=a*d.y; acc.z+=a*d.z; acc.w+=a*d.w;
    }
    *reinterpret_cast<float4*>(C + row * size_t(N) + j) = acc;
}

// ============================================================ D3: 把 dual4 用在 N<=256
// 与 solution_template.hip:190-228 逐字一致（csr_dual4_p1 的副本）
__global__ void k_dual4_p1(int M, int N, const int* __restrict__ rp, const int* __restrict__ ci,
                           const float* __restrict__ val, const float* __restrict__ B,
                           float* __restrict__ C) {
    const size_t row = size_t(blockIdx.x) * Rows + threadIdx.y;
    const size_t j0 = size_t(blockIdx.y) * (Group * 8) + size_t(threadIdx.x) * 4;
    const size_t j1 = j0 + Group * 4;
    if (row >= size_t(M) || j0 >= size_t(N)) return;
    const bool valid1 = j1 < size_t(N);
    float4 acc0{0.f,0.f,0.f,0.f}, acc1{0.f,0.f,0.f,0.f};
    const int end = rp[row + 1];
    for (int p = rp[row]; p < end; ++p) {
        const float w0 = val[p];
        const size_t b0 = size_t(ci[p]) * size_t(N);
        const float4 d0 = *reinterpret_cast<const float4*>(B + b0 + j0);
        if (valid1) {
            const float4 d1 = *reinterpret_cast<const float4*>(B + b0 + j1);
            acc0.x += w0 * d0.x; acc0.y += w0 * d0.y; acc0.z += w0 * d0.z; acc0.w += w0 * d0.w;
            acc1.x += w0 * d1.x; acc1.y += w0 * d1.y; acc1.z += w0 * d1.z; acc1.w += w0 * d1.w;
        } else {
            acc0.x += w0 * d0.x; acc0.y += w0 * d0.y; acc0.z += w0 * d0.z; acc0.w += w0 * d0.w;
        }
    }
    *reinterpret_cast<float4*>(C + row * size_t(N) + j0) = acc0;
    if (valid1) *reinterpret_cast<float4*>(C + row * size_t(N) + j1) = acc1;
}

// ============================================================ D2: dual4 展开
// p2：每次迭代 2 个 CSR 项，两个列块共 4 个 float4 在飞（p1 是 2 个）
__global__ void k_dual4_p2(int M, int N, const int* __restrict__ rp, const int* __restrict__ ci,
                           const float* __restrict__ val, const float* __restrict__ B,
                           float* __restrict__ C) {
    const size_t row = size_t(blockIdx.x) * Rows + threadIdx.y;
    const size_t j0 = size_t(blockIdx.y) * (Group * 8) + size_t(threadIdx.x) * 4;
    const size_t j1 = j0 + Group * 4;
    if (row >= size_t(M) || j0 >= size_t(N)) return;
    const bool valid1 = j1 < size_t(N);
    float4 acc0{0.f,0.f,0.f,0.f}, acc1{0.f,0.f,0.f,0.f};
    const int end = rp[row + 1];
    int p = rp[row];
    for (; end - p >= 2; p += 2) {
        const float w0=val[p], w1=val[p+1];
        const size_t b0=size_t(ci[p])*size_t(N);
        const size_t b1=size_t(ci[p+1])*size_t(N);
        const float4 a0=*reinterpret_cast<const float4*>(B+b0+j0);
        const float4 a1=*reinterpret_cast<const float4*>(B+b1+j0);
        float4 c0{0.f,0.f,0.f,0.f},c1{0.f,0.f,0.f,0.f};
        if (valid1) {
            c0=*reinterpret_cast<const float4*>(B+b0+j1);
            c1=*reinterpret_cast<const float4*>(B+b1+j1);
        }
        acc0.x+=w0*a0.x; acc0.y+=w0*a0.y; acc0.z+=w0*a0.z; acc0.w+=w0*a0.w;
        acc0.x+=w1*a1.x; acc0.y+=w1*a1.y; acc0.z+=w1*a1.z; acc0.w+=w1*a1.w;
        acc1.x+=w0*c0.x; acc1.y+=w0*c0.y; acc1.z+=w0*c0.z; acc1.w+=w0*c0.w;
        acc1.x+=w1*c1.x; acc1.y+=w1*c1.y; acc1.z+=w1*c1.z; acc1.w+=w1*c1.w;
    }
    for (; p < end; ++p) {
        const float w0 = val[p];
        const size_t b0 = size_t(ci[p]) * size_t(N);
        const float4 d0 = *reinterpret_cast<const float4*>(B + b0 + j0);
        const float4 d1 = valid1 ? *reinterpret_cast<const float4*>(B + b0 + j1)
                                 : float4{0.f,0.f,0.f,0.f};
        acc0.x+=w0*d0.x; acc0.y+=w0*d0.y; acc0.z+=w0*d0.z; acc0.w+=w0*d0.w;
        if (valid1) { acc1.x+=w0*d1.x; acc1.y+=w0*d1.y; acc1.z+=w0*d1.z; acc1.w+=w0*d1.w; }
    }
    *reinterpret_cast<float4*>(C + row * size_t(N) + j0) = acc0;
    if (valid1) *reinterpret_cast<float4*>(C + row * size_t(N) + j1) = acc1;
}


__global__ void k_dual4_p4(int M, int N, const int* __restrict__ rp, const int* __restrict__ ci,
                           const float* __restrict__ val, const float* __restrict__ B,
                           float* __restrict__ C) {
    const size_t row = size_t(blockIdx.x) * Rows + threadIdx.y;
    const size_t j0 = size_t(blockIdx.y) * (Group * 8) + size_t(threadIdx.x) * 4;
    const size_t j1 = j0 + Group * 4;
    if (row >= size_t(M) || j0 >= size_t(N)) return;
    const bool valid1 = j1 < size_t(N);
    float4 acc0{0.f,0.f,0.f,0.f}, acc1{0.f,0.f,0.f,0.f};
    const int end = rp[row + 1];
    int p = rp[row];
    for (; end - p >= 4; p += 4) {
        const float w0=val[p], w1=val[p+1], w2=val[p+2], w3=val[p+3];
        const size_t b0=size_t(ci[p  ])*size_t(N);
        const size_t b1=size_t(ci[p+1])*size_t(N);
        const size_t b2=size_t(ci[p+2])*size_t(N);
        const size_t b3=size_t(ci[p+3])*size_t(N);
        const float4 a0=*reinterpret_cast<const float4*>(B+b0+j0);
        const float4 a1=*reinterpret_cast<const float4*>(B+b1+j0);
        const float4 a2=*reinterpret_cast<const float4*>(B+b2+j0);
        const float4 a3=*reinterpret_cast<const float4*>(B+b3+j0);
        float4 c0{0.f,0.f,0.f,0.f},c1{0.f,0.f,0.f,0.f},c2{0.f,0.f,0.f,0.f},c3{0.f,0.f,0.f,0.f};
        if (valid1) {
            c0=*reinterpret_cast<const float4*>(B+b0+j1);
            c1=*reinterpret_cast<const float4*>(B+b1+j1);
            c2=*reinterpret_cast<const float4*>(B+b2+j1);
            c3=*reinterpret_cast<const float4*>(B+b3+j1);
        }
        acc0.x+=w0*a0.x; acc0.y+=w0*a0.y; acc0.z+=w0*a0.z; acc0.w+=w0*a0.w;
        acc0.x+=w1*a1.x; acc0.y+=w1*a1.y; acc0.z+=w1*a1.z; acc0.w+=w1*a1.w;
        acc0.x+=w2*a2.x; acc0.y+=w2*a2.y; acc0.z+=w2*a2.z; acc0.w+=w2*a2.w;
        acc0.x+=w3*a3.x; acc0.y+=w3*a3.y; acc0.z+=w3*a3.z; acc0.w+=w3*a3.w;
        acc1.x+=w0*c0.x; acc1.y+=w0*c0.y; acc1.z+=w0*c0.z; acc1.w+=w0*c0.w;
        acc1.x+=w1*c1.x; acc1.y+=w1*c1.y; acc1.z+=w1*c1.z; acc1.w+=w1*c1.w;
        acc1.x+=w2*c2.x; acc1.y+=w2*c2.y; acc1.z+=w2*c2.z; acc1.w+=w2*c2.w;
        acc1.x+=w3*c3.x; acc1.y+=w3*c3.y; acc1.z+=w3*c3.z; acc1.w+=w3*c3.w;
    }
    for (; p < end; ++p) {
        const float w0 = val[p];
        const size_t b0 = size_t(ci[p]) * size_t(N);
        const float4 d0 = *reinterpret_cast<const float4*>(B + b0 + j0);
        const float4 d1 = valid1 ? *reinterpret_cast<const float4*>(B + b0 + j1)
                                 : float4{0.f,0.f,0.f,0.f};
        acc0.x+=w0*d0.x; acc0.y+=w0*d0.y; acc0.z+=w0*d0.z; acc0.w+=w0*d0.w;
        if (valid1) { acc1.x+=w0*d1.x; acc1.y+=w0*d1.y; acc1.z+=w0*d1.z; acc1.w+=w0*d1.w; }
    }
    *reinterpret_cast<float4*>(C + row * size_t(N) + j0) = acc0;
    if (valid1) *reinterpret_cast<float4*>(C + row * size_t(N) + j1) = acc1;
}

// ============================================================ 工具
static double maxdiff(const std::vector<float>& a, const std::vector<float>& b) {
    double m = 0.0; const size_t n = std::min(a.size(), b.size());
    for (size_t i = 0; i < n; ++i) { const double d = std::fabs((double)a[i] - (double)b[i]); if (d > m) m = d; }
    return m;
}
static void rowstats(const Case& c, int& hot, long long& hotnnz) {
    std::vector<int> L(c.M);
    for (int i = 0; i < c.M; ++i) L[i] = c.rp[i+1] - c.rp[i];
    std::vector<int> s(L); std::sort(s.begin(), s.end());
    const int med = s[c.M/2];
    hot = 0; hotnnz = 0;
    for (int i = 0; i < c.M; ++i) if (L[i] > 4*med) { ++hot; hotnnz += L[i]; }
    // 顺便报告分位数
    printf("  行长: min=%d p50=%d p90=%d p99=%d max=%d  (>4*p50 的「热行」=%d 行, 占 nnz %.1f%%)\n",
           s[0], med, s[(int)(c.M*0.90)], s[(int)(c.M*0.99)], s[c.M-1],
           hot, 100.0*(double)hotnnz/(double)c.nnz);
}

struct Dev {
    int *rp=nullptr,*ci=nullptr; float *val=nullptr,*B=nullptr,*C=nullptr,*Ref=nullptr;
    void up(const Case& c) {
        CK(hipMalloc(&rp,4*c.rp.size())); CK(hipMalloc(&ci,4*c.ci.size()));
        CK(hipMalloc(&val,4*c.val.size())); CK(hipMalloc(&B,4*c.B.size()));
        CK(hipMalloc(&C,4*(size_t)c.M*c.N)); CK(hipMalloc(&Ref,4*(size_t)c.M*c.N));
        CK(hipMemcpy(rp,c.rp.data(),4*c.rp.size(),hipMemcpyHostToDevice));
        CK(hipMemcpy(ci,c.ci.data(),4*c.ci.size(),hipMemcpyHostToDevice));
        CK(hipMemcpy(val,c.val.data(),4*c.val.size(),hipMemcpyHostToDevice));
        CK(hipMemcpy(B,c.B.data(),4*c.B.size(),hipMemcpyHostToDevice));
        CK(hipMemset(C,0,4*(size_t)c.M*c.N)); CK(hipMemset(Ref,0,4*(size_t)c.M*c.N));
    }
    void down(){ hipFree(rp);hipFree(ci);hipFree(val);hipFree(B);hipFree(C);hipFree(Ref); }
};

static int ITERS = 200;

// ============================================================ D1
static void run_D1(const char* path) {
    printf("############### D1. 行→块映射：连续 vs 跨步 ###############\n");
    Case c;
    if (!load_bin(path, c)) { printf("  (跳过)\n\n"); return; }
    printf("  %s\n  M=%d K=%d N=%d nnz=%lld\n", path, c.M, c.K, c.N, c.nnz);
    if (c.N > 256)
        printf("  ⚠ ns_spmm 在本用例走 dual4，不走 vector4；"
               "下面「连续 vs 跨步」仍是同一内核的 A/B，ns_spmm 那一行仅供参考。\n");
    int hot = 0; long long hotnnz = 0; rowstats(c, hot, hotnnz);

    Dev d; d.up(c);
    const dim3 blk(Group, Rows);
    const dim3 g((c.M + Rows - 1)/Rows, (c.N + Group*4 - 1)/(Group*4));

    const double bBytes = (double)c.nnz * c.N * 4.0;

    // 基准：ns_spmm
    const double t_ns = timeit([&]{ ns_spmm(c.M,c.N,c.K,d.rp,d.ci,d.val,d.B,d.Ref,0); }, ITERS);
    CK(hipDeviceSynchronize());
    std::vector<float> ref((size_t)c.M*c.N);
    CK(hipMemcpy(ref.data(), d.Ref, 4*ref.size(), hipMemcpyDeviceToHost));

    auto check = [&](const char* tag) {
        std::vector<float> got((size_t)c.M*c.N);
        CK(hipMemcpy(got.data(), d.C, 4*got.size(), hipMemcpyDeviceToHost));
        const double md = maxdiff(ref, got);
        printf("      %-12s 与 ns_spmm 最大绝对差 = %.3e  %s\n", tag, md, md == 0.0 ? "(逐位一致)" : "");
        return md;
    };

    const double t_contig = timeit([&]{ k_v4_contig <<<g,blk>>>(c.M,c.N,d.rp,d.ci,d.val,d.B,d.C); }, ITERS);
    const double md1 = check("连续");
    const double t_str    = timeit([&]{ k_v4_strided<<<g,blk>>>(c.M,c.N,d.rp,d.ci,d.val,d.B,d.C); }, ITERS);
    const double md2 = check("跨步");

    // ---- D3：同一份数据，dual4（256 列/块-列块，每线程 2 个 float4）vs vector4（128 列）
    double t_d4 = -1.0, md4 = -1.0;
    if (c.N >= 256 && c.N % 4 == 0) {
        const dim3 g4((c.M + Rows - 1)/Rows, (c.N + 256 - 1)/256);
        t_d4 = timeit([&]{ k_dual4_p1<<<g4,blk>>>(c.M,c.N,d.rp,d.ci,d.val,d.B,d.C); }, ITERS);
        std::vector<float> g2((size_t)c.M*c.N);
        CK(hipMemcpy(g2.data(), d.C, 4*g2.size(), hipMemcpyDeviceToHost));
        md4 = maxdiff(ref, g2);
    }
    if (t_d4 > 0)
        printf("      dual4 同数据对比 : %8.4f ms (%7.1f GB/s)  相对 vector4 = %.3fx  (差 %.1e)\n",
               t_d4, bBytes/(t_d4*1e-3)/1e9, t_contig/t_d4, md4);

    printf("\n  %-16s %10s %12s %10s\n", "映射", "耗时(ms)", "B等效(GB/s)", "相对 ns_spmm");
    printf("  %-16s %10.4f %12.1f %10s\n", "ns_spmm",      t_ns,     bBytes/(t_ns*1e-3)/1e9,     "1.000x");
    printf("  %-16s %10.4f %12.1f %9.3fx\n", "连续(副本)",  t_contig, bBytes/(t_contig*1e-3)/1e9, t_ns/t_contig);
    printf("  %-16s %10.4f %12.1f %9.3fx\n", "跨步",        t_str,    bBytes/(t_str*1e-3)/1e9,    t_ns/t_str);
    printf("\n  (最大绝对差: %.2e / %.2e)\n\n", md1, md2);
    d.down();
}

// ============================================================ D2
static void run_D2(const char* path) {
    printf("############### D2. csr_dual4_p1 → p4 展开 ###############\n");
    Case c;
    if (!load_bin(path, c)) { printf("  (跳过)\n\n"); return; }
    printf("  %s\n  M=%d K=%d N=%d nnz=%lld\n", path, c.M, c.K, c.N, c.nnz);

    Dev d; d.up(c);
    const dim3 blk(Group, Rows);
    const dim3 g((c.M + Rows - 1)/Rows, (c.N + 256 - 1)/256);
    const double bBytes = (double)c.nnz * c.N * 4.0;

    const double t_ns = timeit([&]{ ns_spmm(c.M,c.N,c.K,d.rp,d.ci,d.val,d.B,d.Ref,0); }, ITERS);
    CK(hipDeviceSynchronize());
    std::vector<float> ref((size_t)c.M*c.N);
    CK(hipMemcpy(ref.data(), d.Ref, 4*ref.size(), hipMemcpyDeviceToHost));

    const double t_p4 = timeit([&]{ k_dual4_p4<<<g,blk>>>(c.M,c.N,d.rp,d.ci,d.val,d.B,d.C); }, ITERS);
    std::vector<float> got((size_t)c.M*c.N);
    CK(hipMemcpy(got.data(), d.C, 4*got.size(), hipMemcpyDeviceToHost));
    const double md_p4 = maxdiff(ref, got);
    const double t_p2 = timeit([&]{ k_dual4_p2<<<g,blk>>>(c.M,c.N,d.rp,d.ci,d.val,d.B,d.C); }, ITERS);
    CK(hipMemcpy(got.data(), d.C, 4*got.size(), hipMemcpyDeviceToHost));
    const double md_p2 = maxdiff(ref, got);

    printf("\n  %-20s %10s %12s %12s\n", "内核", "耗时(ms)", "B等效(GB/s)", "相对 ns_spmm");
    printf("  %-20s %10.4f %12.1f %11s\n", "ns_spmm(dual4_p1)", t_ns, bBytes/(t_ns*1e-3)/1e9, "1.000x");
    printf("  %-20s %10.4f %12.1f %10.3fx\n", "dual4_p2",      t_p2, bBytes/(t_p2*1e-3)/1e9, t_ns/t_p2);
    printf("  %-20s %10.4f %12.1f %10.3fx\n", "dual4_p4",      t_p4, bBytes/(t_p4*1e-3)/1e9, t_ns/t_p4);
    printf("\n  与 ns_spmm 最大绝对差: p2=%.2e  p4=%.2e\n\n", md_p2, md_p4);
    d.down();
}

int main(int argc, char** argv) {
    hipDeviceProp_t p{}; CK(hipGetDeviceProperties(&p, 0));
    printf("设备 %s  CU=%d  L2=%.1f MB\n\n", p.name, p.multiProcessorCount, p.l2CacheSize/1048576.0);
    const char* base = (argc > 1) ? argv[1] : ".";
    char p1[1024], p2[1024];
    snprintf(p2, sizeof p2, "%s/uniform_2048x2048x512_d10.bin", base);
    run_D2(p2);
    // D1 覆盖全部 6 个静态用例：跨步映射不能只在 longtail 上赚、在别的用例上亏
    static const char* cases[] = {
        "longtail_1024x1024x256_d5.bin",
        "uniform_1024x1024x256_d50.bin",
        "uniform_2048x2048x512_d10.bin",
        "extreme_2048x2048x512_d1pct.bin",
        "block_1024x1024x256_d25.bin",
        "misaligned_250x130x40_d30.bin",
    };
    for (const char* c : cases) {
        snprintf(p1, sizeof p1, "%s/%s", base, c);
        run_D1(p1);
    }
    return 0;
}
