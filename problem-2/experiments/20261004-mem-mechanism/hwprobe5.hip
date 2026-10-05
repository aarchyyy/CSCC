// hwprobe5.hip — 检验「列局部性」这一条：让每行按列号顺序访问 B，值多少、花多少
//   背景：probe3 已证明「同体积、同 footprint、同 kernel，只把列下标从随机换成顺序，
//         快 2.37×」（0.578 → 0.244 ms）。本探针问三个问题：
//   A. 把每行的列排序后，真实 kernel 能拿到多少（排序成本不计，测上界）
//   B. 在 GPU 上按 k 切片分桶的代价是多少（真实要付的钱）
//   C. A + B 的净值
// **不修改 solution_template.hip**，ns_spmm 仅作对照与正确性基准。
#include <hip/hip_runtime.h>
#include <cstdio>
#include <cstdlib>
#include <cstdint>
#include <cmath>
#include <vector>
#include <string>
#include <algorithm>
#include <numeric>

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

struct Case {
    int M=0,K=0,N=0; long long nnz=0;
    std::vector<int> rp, ci; std::vector<float> val, B;
};
static bool load_bin(const char* path, Case& c) {
    FILE* f = fopen(path, "rb");
    if (!f) { printf("!! 打不开 %s\n", path); return false; }
    int32_t magic=0, ver=0; int64_t M=0,K=0,N=0,nnz=0;
    if (fread(&magic,4,1,f)!=1 || fread(&ver,4,1,f)!=1) { fclose(f); return false; }
    if (magic != 0x5053534E) { printf("!! magic 不对\n"); fclose(f); return false; }
    if (fread(&M,8,1,f)!=1||fread(&K,8,1,f)!=1||fread(&N,8,1,f)!=1||fread(&nnz,8,1,f)!=1) { fclose(f); return false; }
    c.M=(int)M; c.K=(int)K; c.N=(int)N; c.nnz=nnz;
    c.rp.resize(M+1); c.ci.resize(nnz); c.val.resize(nnz); c.B.resize((size_t)K*N);
    bool ok = fread(c.rp.data(),4,M+1,f)==(size_t)(M+1)
           && fread(c.ci.data(),4,nnz,f)==(size_t)nnz
           && fread(c.val.data(),4,nnz,f)==(size_t)nnz
           && fread(c.B.data(),4,(size_t)K*N,f)==(size_t)K*N;
    fclose(f); return ok;
}

// 与 solution_template.hip:134-186 逐字一致的 vector4 内核（作为受测对象）
__global__ void k_v4(int M, int N, const int* __restrict__ rp, const int* __restrict__ ci,
                     const float* __restrict__ val, const float* __restrict__ B,
                     float* __restrict__ C) {
    const size_t row = size_t(blockIdx.x) * Rows + threadIdx.y;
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

// ---------------- 每行按 k 切片分桶（counting sort 的一趟，块内原子，非稳定）
// 一个块处理一行，256 线程。每行重排后，同一桶内的列号落在连续的 K/W 区间里。
template<int MaxB>
__global__ void k_bucket(int M, int K, int shift, const int* __restrict__ rp,
                         const int* __restrict__ ci, const float* __restrict__ val,
                         int* __restrict__ oci, float* __restrict__ oval) {
    const int row = blockIdx.x;
    if (row >= M) return;
    const int beg = rp[row], end = rp[row + 1];
    __shared__ int cur[MaxB];
    __shared__ int cnt[MaxB];
    for (int t = threadIdx.x; t < MaxB; t += blockDim.x) { cur[t] = 0; cnt[t] = 0; }
    __syncthreads();
    for (int p = beg + threadIdx.x; p < end; p += blockDim.x) {
        const int c = ci[p];
        if (c >= 0 && c < K) atomicAdd(&cnt[c >> shift], 1);
    }
    __syncthreads();
    // 独占前缀和（串行，MaxB 最多 1024）
    if (threadIdx.x == 0) {
        int s = beg;
        for (int t = 0; t < MaxB; ++t) { cur[t] = s; s += cnt[t]; }
    }
    __syncthreads();
    for (int p = beg + threadIdx.x; p < end; p += blockDim.x) {
        const int c = ci[p];
        if (c < 0 || c >= K) { oci[p] = c; oval[p] = val[p]; continue; }
        const int slot = atomicAdd(&cur[c >> shift], 1);
        oci[slot] = c; oval[slot] = val[p];
    }
}

static double maxdiff(const std::vector<float>& a, const std::vector<float>& b) {
    double m = 0.0; const size_t n = std::min(a.size(), b.size());
    for (size_t i = 0; i < n; ++i) { const double d = std::fabs((double)a[i] - (double)b[i]); if (d > m) m = d; }
    return m;
}

static int ITERS = 200;

static void run(const char* path) {
    Case c;
    if (!load_bin(path, c)) { printf("  (跳过)\n\n"); return; }
    printf("############### %s ###############\n", path);
    printf("  M=%d K=%d N=%d nnz=%lld  B体积=%.2f MB  每行 avg=%.1f\n\n",
           c.M, c.K, c.N, c.nnz, (double)c.K*c.N*4/1048576.0, (double)c.nnz/c.M);
    if (c.N % 4 != 0) { printf("  (N 不是 4 的倍数，跳过)\n\n"); return; }

    int *d_rp,*d_ci,*d_oni,*d_oci; float *d_val,*d_oval,*d_B,*d_C,*d_Ref;
    CK(hipMalloc(&d_rp,4*c.rp.size())); CK(hipMalloc(&d_ci,4*c.ci.size()));
    CK(hipMalloc(&d_oni,4*c.ci.size()));
    CK(hipMalloc(&d_oci,4*c.ci.size()));
    CK(hipMalloc(&d_val,4*c.val.size())); CK(hipMalloc(&d_oval,4*c.val.size()));
    CK(hipMalloc(&d_B,4*c.B.size()));
    CK(hipMalloc(&d_C,4*(size_t)c.M*c.N)); CK(hipMalloc(&d_Ref,4*(size_t)c.M*c.N));
    CK(hipMemcpy(d_rp,c.rp.data(),4*c.rp.size(),hipMemcpyHostToDevice));
    CK(hipMemcpy(d_ci,c.ci.data(),4*c.ci.size(),hipMemcpyHostToDevice));
    CK(hipMemcpy(d_val,c.val.data(),4*c.val.size(),hipMemcpyHostToDevice));
    CK(hipMemcpy(d_B,c.B.data(),4*c.B.size(),hipMemcpyHostToDevice));
    CK(hipMemset(d_C,0,4*(size_t)c.M*c.N)); CK(hipMemset(d_Ref,0,4*(size_t)c.M*c.N));

    const dim3 blk(Group, Rows);
    const dim3 g((c.M + Rows - 1)/Rows, (c.N + Group*4 - 1)/(Group*4));
    const double bBytes = (double)c.nnz * c.N * 4.0;

    // 基准
    const double t_ns = timeit([&]{ ns_spmm(c.M,c.N,c.K,d_rp,d_ci,d_val,d_B,d_Ref,0); }, ITERS);
    CK(hipDeviceSynchronize());
    std::vector<float> ref((size_t)c.M*c.N);
    CK(hipMemcpy(ref.data(), d_Ref, 4*ref.size(), hipMemcpyDeviceToHost));

    // ---- A. 上界：把每行的 (ci,val) 按 ci 升序排好（主机端，不计时）
    std::vector<int> sci(c.ci.size()); std::vector<float> sval(c.val.size());
    {
        std::vector<int> ord;
        for (int i = 0; i < c.M; ++i) {
            const int b = c.rp[i], e = c.rp[i+1];
            ord.resize(e - b);
            std::iota(ord.begin(), ord.end(), 0);
            std::sort(ord.begin(), ord.end(),
                      [&](int x, int y){ return c.ci[b+x] < c.ci[b+y]; });
            for (int t = 0; t < e - b; ++t) { sci[b+t] = c.ci[b+ord[t]]; sval[b+t] = c.val[b+ord[t]]; }
        }
    }
    int *d_sci; float *d_sval;
    CK(hipMalloc(&d_sci,4*sci.size())); CK(hipMalloc(&d_sval,4*sval.size()));
    CK(hipMemcpy(d_sci,sci.data(),4*sci.size(),hipMemcpyHostToDevice));
    CK(hipMemcpy(d_sval,sval.data(),4*sval.size(),hipMemcpyHostToDevice));
    const double t_sorted = timeit([&]{ k_v4<<<g,blk>>>(c.M,c.N,d_rp,d_sci,d_sval,d_B,d_C); }, ITERS);
    std::vector<float> got((size_t)c.M*c.N);
    CK(hipMemcpy(got.data(), d_C, 4*got.size(), hipMemcpyDeviceToHost));
    const double md_sorted = maxdiff(ref, got);

    const double t_orig = timeit([&]{ k_v4<<<g,blk>>>(c.M,c.N,d_rp,d_ci,d_val,d_B,d_C); }, ITERS);

    printf("  A. 列局部性的**上界**（排序成本不计）\n");
    printf("     %-28s %9.4f ms  %8.1f GB/s\n", "原始列序（乱序）", t_orig, bBytes/(t_orig*1e-3)/1e9);
    printf("     %-28s %9.4f ms  %8.1f GB/s   ↑ %.2fx\n\n",
           "每行按列号升序（不计成本）", t_sorted, bBytes/(t_sorted*1e-3)/1e9, t_orig/t_sorted);
    printf("     (排序后与 ns_spmm 最大绝对差 = %.2e —— 求和顺序变了，非逐位一致)\n\n", md_sorted);

    // ---- B. 代价：GPU 上按 k 切片分桶
    printf("  B. GPU 上分桶的代价（一个块处理一行，256 线程）\n");
    printf("     %-14s %9s %10s %12s\n", "桶数", "分桶(ms)", "内核(ms)", "合计(ms)");
    double best_total = 1e9; int best_bits = -1;
    int log2K = 0; while ((1 << log2K) < c.K) ++log2K;
    for (int bits : {2, 4, 6, 8, 10}) {
        const int B_ = 1 << bits;
        const int shift = log2K - bits;           // 切片宽度 = 2^shift
        if (shift < 0) continue;
        const dim3 bgrid(c.M), bblk(256);
        auto launch = [&]{
            k_bucket<1024><<<bgrid,bblk>>>(c.M,c.K,shift,d_rp,d_ci,d_val,d_oci,d_oval);
        };
        const double tb = timeit(launch, 50);
        const double tk = timeit([&]{ k_v4<<<g,blk>>>(c.M,c.N,d_rp,d_oci,d_oval,d_B,d_C); }, ITERS);
        printf("     %-14d %9.4f %10.4f %12.4f   (%s%.2fx)\n", B_, tb, tk, tb+tk,
               (tb+tk) < t_orig ? "+" : "", t_orig/(tb+tk));
        if (tb + tk < best_total) { best_total = tb + tk; best_bits = bits; }
    }
    printf("\n     最好：%d 个桶，合计 %.4f ms（原 %.4f ms）→ 净值 %.3fx\n",
           best_bits, best_total, t_orig, t_orig/best_total);
    printf("     ns_spmm 基准 = %.4f ms\n\n", t_ns);

    hipFree(d_rp);hipFree(d_ci);hipFree(d_oni);hipFree(d_oci);hipFree(d_val);hipFree(d_oval);
    hipFree(d_B);hipFree(d_C);hipFree(d_Ref);hipFree(d_sci);hipFree(d_sval);
}

int main(int argc, char** argv) {
    hipDeviceProp_t p{}; CK(hipGetDeviceProperties(&p, 0));
    printf("设备 %s  CU=%d  L2=%.1f MB\n\n", p.name, p.multiProcessorCount, p.l2CacheSize/1048576.0);
    const char* base = (argc > 1) ? argv[1] : ".";
    char path[1024];
    for (const char* c : {"uniform_1024x1024x256_d50.bin", "uniform_2048x2048x512_d10.bin"}) {
        snprintf(path, sizeof path, "%s/%s", base, c);
        run(path);
    }
    return 0;
}
