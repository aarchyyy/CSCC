// test_spmm.hip — 正确性校验 + 性能基准
//
// 用法：
//   ./test_spmm                    运行内置合成用例（正确性 + 性能）
//   ./test_spmm <dataset.bin>      加载外部数据集二进制文件进行评测
//   ./test_spmm --correctness-only <dataset.bin>  仅正确性
//   ./test_spmm --bench <dataset.bin> --iters 200 仅性能
//
// 数据集二进制格式（小端）：
//   int32 magic = 0x5053534E ("NSSP")
//   int32 version = 1
//   int64 M, K, N
//   int64 nnz
//   int32  row_ptr[M+1]
//   int32  col_idx[nnz]
//   float  values[nnz]
//   float  B[K*N]
//
// 判定标准：||C - C_ref||_inf <= atol + rtol * ||C_ref||_inf
//           fp32 默认 atol=1e-3, rtol=1e-4

#include <hip/hip_runtime.h>
#include "ns_spmm.h"

#include <cstdio>
#include <cstdlib>
#include <cstdint>
#include <cmath>
#include <cstring>
#include <string>
#include <vector>
#include <istream>
#include <fstream>
#include <chrono>

#define WARP 32
#define WARPS_PER_BLOCK 8

// ---------------------------------------------------------------------------
// 朴素基线（与参考答案中的 naive 一致，用于加速比对比）
// ---------------------------------------------------------------------------
__global__ void baseline_naive_kernel(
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

static void check(hipError_t e, const char* msg) {
    if (e != hipSuccess) { fprintf(stderr, "%s: %s\n", msg, hipGetErrorString(e)); exit(1); }
}

// ---------------------------------------------------------------------------
// CPU 稠密参考（double 高精度）
// ---------------------------------------------------------------------------
static void cpu_ref(int M, int N, int K,
                    const std::vector<int>& row_ptr,
                    const std::vector<int>& col_idx,
                    const std::vector<float>& values,
                    const std::vector<float>& B,
                    std::vector<float>& C_ref)
{
    std::vector<double> acc((size_t)M * N, 0.0);
    for (int i = 0; i < M; ++i)
        for (int p = row_ptr[i]; p < row_ptr[i + 1]; ++p) {
            int k = col_idx[p];
            double v = values[p];
            const float* brow = &B[(size_t)k * N];
            double* arow = &acc[(size_t)i * N];
            for (int j = 0; j < N; ++j) arow[j] += v * (double)brow[j];
        }
    C_ref.resize((size_t)M * N);
    for (size_t t = 0; t < (size_t)M * N; ++t) C_ref[t] = (float)acc[t];
    return;
}

// ---------------------------------------------------------------------------
// 数据集结构体 + 加载器
// ---------------------------------------------------------------------------
struct Dataset {
    int M, K, N;
    long long nnz;
    std::vector<int>   row_ptr;
    std::vector<int>   col_idx;
    std::vector<float> values;
    std::vector<float> B;
};

static uint32_t read_u32(std::istream& s) { uint32_t v; s.read((char*)&v, 4); return v; }
static int64_t read_i64(std::istream& s) { int64_t v; s.read((char*)&v, 8); return v; }

static bool load_dataset(const std::string& path, Dataset& ds) {
    std::ifstream f(path, std::ios::binary);
    if (!f) return false;
    uint32_t magic = read_u32(f);
    uint32_t ver   = read_u32(f);
    if (magic != 0x5053534Eu || ver != 1) { f.close(); return false; }
    int64_t M = read_i64(f), K = read_i64(f), N = read_i64(f), nnz = read_i64(f);
    ds.M = (int)M; ds.K = (int)K; ds.N = (int)N; ds.nnz = nnz;
    ds.row_ptr.resize((size_t)M + 1);
    ds.col_idx.resize((size_t)nnz);
    ds.values.resize((size_t)nnz);
    ds.B.resize((size_t)K * N);
    f.read((char*)ds.row_ptr.data(), sizeof(int32_t) * (M + 1));
    f.read((char*)ds.col_idx.data(), sizeof(int32_t) * nnz);
    f.read((char*)ds.values.data(), sizeof(float) * nnz);
    f.read((char*)ds.B.data(),      sizeof(float) * K * N);
    f.close();
    return f.good();
}

// ---------------------------------------------------------------------------
// 正确性评测
// ---------------------------------------------------------------------------
struct CorrectResult { bool pass; double max_err; };

static CorrectResult run_correct(const Dataset& ds) {
    int M = ds.M, N = ds.N, K = ds.K;
    std::vector<float> C_ref;
    cpu_ref(M, N, K, ds.row_ptr, ds.col_idx, ds.values, ds.B, C_ref);

    int *d_rp, *d_ci; float *d_val, *d_B, *d_C;
    check(hipMalloc(&d_rp, sizeof(int) * ds.row_ptr.size()), "malloc rp");
    check(hipMalloc(&d_ci, sizeof(int) * ds.col_idx.size()), "malloc ci");
    check(hipMalloc(&d_val, sizeof(float) * ds.values.size()), "malloc val");
    check(hipMalloc(&d_B, sizeof(float) * ds.B.size()), "malloc B");
    check(hipMalloc(&d_C, sizeof(float) * C_ref.size()), "malloc C");
    check(hipMemcpy(d_rp, ds.row_ptr.data(), sizeof(int) * ds.row_ptr.size(), hipMemcpyHostToDevice), "cpy rp");
    check(hipMemcpy(d_ci, ds.col_idx.data(), sizeof(int) * ds.col_idx.size(), hipMemcpyHostToDevice), "cpy ci");
    check(hipMemcpy(d_val, ds.values.data(), sizeof(float) * ds.values.size(), hipMemcpyHostToDevice), "cpy val");
    check(hipMemcpy(d_B, ds.B.data(), sizeof(float) * ds.B.size(), hipMemcpyHostToDevice), "cpy B");
    check(hipMemset(d_C, 0, sizeof(float) * C_ref.size()), "memset C");

    ns_spmm(M, N, K, d_rp, d_ci, d_val, d_B, d_C, 0);
    check(hipDeviceSynchronize(), "sync");

    std::vector<float> C(C_ref.size());
    check(hipMemcpy(C.data(), d_C, sizeof(float) * C.size(), hipMemcpyDeviceToHost), "cpy C");

    double inf_norm = 0.0, inf_err = 0.0;
    for (size_t t = 0; t < C.size(); ++t) {
        double e = std::fabs((double)C[t] - (double)C_ref[t]);
        double r = std::fabs((double)C_ref[t]);
        if (e > inf_err) inf_err = e;
        if (r > inf_norm) inf_norm = r;
    }
    double atol = 1e-3, rtol = 1e-4;
    bool pass = inf_err <= atol + rtol * inf_norm;

    check(hipFree(d_rp), "free rp");
    check(hipFree(d_ci), "free ci");
    check(hipFree(d_val), "free val");
    check(hipFree(d_B), "free B");
    check(hipFree(d_C), "free C");
    CorrectResult r; r.pass = pass; r.max_err = inf_err; return r;
}

// ---------------------------------------------------------------------------
// 性能基准（ns_spmm 与朴素基线对比）
// ---------------------------------------------------------------------------
struct BenchResult { double spmm_ms; double baseline_ms; double gflops; double speedup; };

static double time_ms(void (*launch)(int,int,int,const int*,const int*,const float*,const float*,float*,hipStream_t),
                      int M, int N, int K,
                      const int* rp, const int* ci, const float* val, const float* B, float* C,
                      int iters)
{
    hipEvent_t s, e;
    check(hipEventCreate(&s), "event s");
    check(hipEventCreate(&e), "event e");
    for (int i = 0; i < 5; ++i) launch(M, N, K, rp, ci, val, B, C, 0);  // warmup
    check(hipDeviceSynchronize(), "warm sync");
    check(hipEventRecord(s, 0), "rec s");
    for (int i = 0; i < iters; ++i) launch(M, N, K, rp, ci, val, B, C, 0);
    check(hipEventRecord(e, 0), "rec e");
    check(hipEventSynchronize(e), "sync e");
    float ms = 0;
    check(hipEventElapsedTime(&ms, s, e), "elapsed");
    check(hipEventDestroy(s), "destroy event s");
    check(hipEventDestroy(e), "destroy event e");
    return ms / iters;
}

static void launch_ns(int M, int N, int K, const int* rp, const int* ci, const float* val, const float* B, float* C, hipStream_t s) {
    ns_spmm(M, N, K, rp, ci, val, B, C, s);
    return;
}

static void launch_baseline(int M, int N, int K, const int* rp, const int* ci, const float* val, const float* B, float* C, hipStream_t s) {
    int rows_per_block = WARPS_PER_BLOCK;
    dim3 grid((M + rows_per_block - 1) / rows_per_block);
    dim3 blk(WARP, rows_per_block);
    hipLaunchKernelGGL(baseline_naive_kernel, grid, blk, 0, s, M, N, rp, ci, val, B, C);
    return;
}

static BenchResult run_bench(const Dataset& ds, int iters) {
    int M = ds.M, N = ds.N, K = ds.K;
    int *d_rp, *d_ci; float *d_val, *d_B, *d_C;
    check(hipMalloc(&d_rp, sizeof(int) * ds.row_ptr.size()), "malloc rp");
    check(hipMalloc(&d_ci, sizeof(int) * ds.col_idx.size()), "malloc ci");
    check(hipMalloc(&d_val, sizeof(float) * ds.values.size()), "malloc val");
    check(hipMalloc(&d_B, sizeof(float) * ds.B.size()), "malloc B");
    check(hipMalloc(&d_C, sizeof(float) * (size_t)M * N), "malloc C");
    check(hipMemcpy(d_rp, ds.row_ptr.data(), sizeof(int) * ds.row_ptr.size(), hipMemcpyHostToDevice), "cpy rp");
    check(hipMemcpy(d_ci, ds.col_idx.data(), sizeof(int) * ds.col_idx.size(), hipMemcpyHostToDevice), "cpy ci");
    check(hipMemcpy(d_val, ds.values.data(), sizeof(float) * ds.values.size(), hipMemcpyHostToDevice), "cpy val");
    check(hipMemcpy(d_B, ds.B.data(), sizeof(float) * ds.B.size(), hipMemcpyHostToDevice), "cpy B");

    double spmm_ms = time_ms(launch_ns, M, N, K, d_rp, d_ci, d_val, d_B, d_C, iters);
    double base_ms = time_ms(launch_baseline, M, N, K, d_rp, d_ci, d_val, d_B, d_C, iters);

    double flops = 2.0 * (double)ds.nnz * (double)N;
    BenchResult r;
    r.spmm_ms = spmm_ms; r.baseline_ms = base_ms;
    r.gflops = flops / (spmm_ms * 1e-3) / 1e9;
    r.speedup = base_ms / spmm_ms;

    check(hipFree(d_rp), "free rp");
    check(hipFree(d_ci), "free ci");
    check(hipFree(d_val), "free val");
    check(hipFree(d_B), "free B");
    check(hipFree(d_C), "free C");
    return r;
}

// ---------------------------------------------------------------------------
// 内置合成用例生成（无外部数据集时使用）
// ---------------------------------------------------------------------------
static void gen_uniform(Dataset& ds, int M, int K, int N, double density, unsigned seed) {
    srand(seed);
    ds.M = M; ds.K = K; ds.N = N;
    ds.row_ptr.assign(M + 1, 0);
    ds.col_idx.clear(); ds.values.clear();
    for (int i = 0; i < M; ++i) {
        for (int k = 0; k < K; ++k)
            if ((rand() / (double)RAND_MAX) < density) {
                ds.col_idx.push_back(k);
                ds.values.push_back((float)((rand() / (double)RAND_MAX) - 0.5));
            }
        ds.row_ptr[i + 1] = (int)ds.col_idx.size();
    }
    ds.nnz = ds.col_idx.size();
    ds.B.resize((size_t)K * N);
    for (size_t t = 0; t < (size_t)K * N; ++t)
        ds.B[t] = (float)((rand() / (double)RAND_MAX) - 0.5);
    return;
}

static void gen_longtail(Dataset& ds, int M, int K, int N, double density, unsigned seed) {
    srand(seed);
    ds.M = M; ds.K = K; ds.N = N;
    ds.row_ptr.assign(M + 1, 0);
    ds.col_idx.clear(); ds.values.clear();
    long long total_nnz = (long long)((double)M * K * density);
    for (int i = 0; i < M; ++i) {
        // 幂律行长度：少数行极长
        int len = 0;
        if (i < M / 20) len = (int)(total_nnz * 0.6 / (M / 20));      // 头部 5% 行占 60% 非零
        else len = (int)(total_nnz * 0.4 / (M - M / 20));
        for (int p = 0; p < len; ++p) {
            ds.col_idx.push_back(rand() % K);
            ds.values.push_back((float)((rand() / (double)RAND_MAX) - 0.5));
        }
        ds.row_ptr[i + 1] = (int)ds.col_idx.size();
    }
    ds.nnz = ds.col_idx.size();
    ds.B.resize((size_t)K * N);
    for (size_t t = 0; t < (size_t)K * N; ++t)
        ds.B[t] = (float)((rand() / (double)RAND_MAX) - 0.5);
    return;
}

// ---------------------------------------------------------------------------
// main
// ---------------------------------------------------------------------------
int main(int argc, char** argv) {
    std::string file;
    bool bench_only = false;
    bool correctness_only = false;
    int iters = 100;

    for (int i = 1; i < argc; ++i) {
        std::string a = argv[i];
        if (a == "--bench") { bench_only = true; continue; }
        if (a == "--correctness-only") { correctness_only = true; continue; }
        if (a == "--iters" && i + 1 < argc) { iters = atoi(argv[++i]); continue; }
        file = a;
    }

    if (bench_only && correctness_only) {
        fprintf(stderr, "--bench 与 --correctness-only 不能同时使用\n");
        return 2;
    }
    if (iters <= 0) {
        fprintf(stderr, "--iters 必须大于 0\n");
        return 2;
    }

    // 组装待测用例
    struct Case { std::string name; Dataset ds; };
    std::vector<Case> cases;

    if (!file.empty()) {
        Dataset ds;
        if (!load_dataset(file, ds)) { fprintf(stderr, "加载数据集失败: %s\n", file.c_str()); return 1; }
        cases.push_back({ file, ds });
    } else {
        Dataset d1, d2, d3, d4;
        gen_uniform(d1, 1024, 1024, 256, 0.5, 1);
        gen_uniform(d2, 2048, 2048, 512, 0.01, 2);   // 99% 稀疏
        gen_longtail(d3, 1024, 1024, 256, 0.05, 3);  // 长尾
        gen_uniform(d4, 250, 130, 40, 0.3, 4);        // 边界非对齐
        cases.push_back({ "uniform_50pct", d1 });
        cases.push_back({ "extreme_99pct", d2 });
        cases.push_back({ "longtail", d3 });
        cases.push_back({ "misaligned", d4 });
    }

    int pass_cnt = 0, total = 0;
    for (auto& c : cases) {
        int M = c.ds.M, N = c.ds.N, K = c.ds.K;
        printf("\n[case] %s  M=%d K=%d N=%d nnz=%lld (密度=%.4f%%)\n",
               c.name.c_str(), M, K, N, c.ds.nnz,
               100.0 * c.ds.nnz / ((double)M * K));

        if (!bench_only) {
            CorrectResult cr = run_correct(c.ds);
            ++total;
            if (cr.pass) ++pass_cnt;
            printf("  正确性: %s  (max_abs_err=%.6e)\n", cr.pass ? "PASS" : "FAIL", cr.max_err);
        }

        if (!correctness_only) {
            BenchResult br = run_bench(c.ds, iters);
            printf("  性能: ns_spmm=%.12f ms  baseline=%.12f ms  加速比=%.2fx  吞吐=%.2f GFLOP/s\n",
                   br.spmm_ms, br.baseline_ms, br.speedup, br.gflops);
        }
    }

    if (!bench_only) {
        printf("\n正确性汇总: %d/%d 通过\n", pass_cnt, total);
        return pass_cnt == total ? 0 : 1;
    }
    return 0;
}
