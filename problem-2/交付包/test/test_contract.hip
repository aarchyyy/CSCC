// test_contract.hip — 两个接口的契约与正确性测试（官方测试未覆盖的部分）
//
// 官方 test_spmm.hip 有两处盲区，本地 CPU 仿真也继承了它们：
//
//   盲区一：完全不调用 ns_spmm_fused_mask —— 掩码融合接口没有任何官方测试。
//
//   盲区二：run_correct 在调用 ns_spmm 之前做了 hipMemset(d_C, 0, ...)，
//           而 run_bench 没有（d_C 是刚 hipMalloc 出来的脏内存，且基准循环
//           会把同一个 d_C 反复复用）。于是"依赖调用方把 C 清零"的实现
//           能在正确性测试里蒙混过关，却在基准路径下产出垃圾。
//           ns_spmm.h 的契约是"须已分配并清零**或由算子覆盖**"，
//           本实现选择"覆盖"，所以必须专门验证它在脏 C 上也正确。
//
// 判据与官方一致：||C - C_ref||_inf <= atol + rtol * ||C_ref||_inf  (1e-3, 1e-4)
// 参考值用 double 精度 CPU 实现。
//
// 编译（DCU）：
//     hipcc test_contract.hip <实现文件> -o test_contract
// 编译（本地 CPU 仿真）：
//     g++ -std=c++17 -O2 -x c++ -I仿真/include -I测试代码 test_contract.hip <实现> -o t

#include <hip/hip_runtime.h>
#include "ns_spmm.h"

#include <cstdio>
#include <cstdlib>
#include <cmath>
#include <string>
#include <vector>

static int g_fail = 0;

static void check(hipError_t e, const char* msg) {
    if (e != hipSuccess) {
        fprintf(stderr, "%s: %s\n", msg, hipGetErrorString(e));
        exit(1);
    }
}

// 确定性 LCG，保证本地与远程输入完全一致
struct Lcg {
    unsigned long long s;
    explicit Lcg(unsigned long long seed) : s(seed) {}
    unsigned next() { s = s * 6364136223846793005ULL + 1442695040888963407ULL; return (unsigned)(s >> 33); }
    float  uni()   { return (float)((double)(next() >> 8) / (double)(1u << 24)); }   // [0,1)
    float  sym()   { return uni() - 0.5f; }                                          // [-0.5,0.5)
};

struct Case {
    std::string  name;
    int          M, K, N;
    double       density;   // 掩码中 1 的比例；>=1.0 表示全 1，<=0.0 表示全 0
    unsigned long long seed;
};

// CPU double 参考：C[i,j] = sum_{k in mask} W[i,k] * B[k,j]
static void cpu_ref(const Case& c,
                    const std::vector<float>& W,
                    const std::vector<float>& B,
                    const std::vector<unsigned int>& mask,
                    std::vector<float>& C_ref)
{
    std::vector<double> acc((size_t)c.M * c.N, 0.0);
    for (int i = 0; i < c.M; ++i) {
        double* arow = &acc[(size_t)i * c.N];
        for (int k = 0; k < c.K; ++k) {
            if (!((mask[k >> 5] >> (k & 31)) & 1u)) continue;
            const double w = W[(size_t)i * c.K + k];
            const float* brow = &B[(size_t)k * c.N];
            for (int j = 0; j < c.N; ++j) arow[j] += w * (double)brow[j];
        }
    }
    C_ref.resize((size_t)c.M * c.N);
    for (size_t t = 0; t < C_ref.size(); ++t) C_ref[t] = (float)acc[t];
}

static bool run_case(const Case& c) {
    Lcg rng(c.seed);

    const int nwords = (c.K + 31) >> 5;
    std::vector<unsigned int> mask(nwords, 0u);
    for (int k = 0; k < c.K; ++k) {
        bool on;
        if (c.density >= 1.0)      on = true;
        else if (c.density <= 0.0) on = false;
        else                       on = (rng.uni() < (float)c.density);
        if (on) mask[k >> 5] |= (1u << (k & 31));
    }

    std::vector<float> W((size_t)c.M * c.K), B((size_t)c.K * c.N);
    for (size_t t = 0; t < W.size(); ++t) W[t] = rng.sym();
    for (size_t t = 0; t < B.size(); ++t) B[t] = rng.sym();

    std::vector<float> C_ref;
    cpu_ref(c, W, B, mask, C_ref);

    float *d_W, *d_B, *d_C;
    unsigned int* d_mask;
    check(hipMalloc(&d_W,    sizeof(float) * W.size()),    "malloc W");
    check(hipMalloc(&d_B,    sizeof(float) * B.size()),    "malloc B");
    check(hipMalloc(&d_C,    sizeof(float) * C_ref.size()), "malloc C");
    check(hipMalloc(&d_mask, sizeof(unsigned int) * (size_t)nwords), "malloc mask");
    check(hipMemcpy(d_W,    W.data(),    sizeof(float) * W.size(), hipMemcpyHostToDevice), "cpy W");
    check(hipMemcpy(d_B,    B.data(),    sizeof(float) * B.size(), hipMemcpyHostToDevice), "cpy B");
    check(hipMemcpy(d_mask, mask.data(), sizeof(unsigned int) * (size_t)nwords, hipMemcpyHostToDevice), "cpy mask");
    // 故意用脏数据填 C：接口只承诺"覆盖"，不依赖调用方清零
    check(hipMemset(d_C, 0xAB, sizeof(float) * C_ref.size()), "dirty C");

    ns_spmm_fused_mask(c.M, c.N, c.K, d_W, d_B, d_mask, d_C, 0);
    check(hipDeviceSynchronize(), "sync");

    std::vector<float> C(C_ref.size());
    check(hipMemcpy(C.data(), d_C, sizeof(float) * C.size(), hipMemcpyDeviceToHost), "cpy C");

    double inf_norm = 0.0, inf_err = 0.0;
    for (size_t t = 0; t < C.size(); ++t) {
        const double e = std::fabs((double)C[t] - (double)C_ref[t]);
        const double r = std::fabs((double)C_ref[t]);
        if (e > inf_err)  inf_err  = e;
        if (r > inf_norm) inf_norm = r;
    }
    const double atol = 1e-3, rtol = 1e-4;
    const bool pass = inf_err <= atol + rtol * inf_norm;

    int nset = 0;
    for (int w = 0; w < nwords; ++w) nset += __builtin_popcount(mask[w]);

    printf("  [%s] %-22s M=%-5d K=%-5d N=%-5d mask=%-5d/%d  密度=%.3f  max_abs_err=%.4e\n",
           pass ? " ok " : "FAIL", c.name.c_str(), c.M, c.K, c.N, nset, c.K,
           (double)nset / (c.K ? c.K : 1), inf_err);
    if (!pass) ++g_fail;

    check(hipFree(d_W), "free"); check(hipFree(d_B), "free");
    check(hipFree(d_C), "free"); check(hipFree(d_mask), "free");
    return pass;
}

// ===========================================================================
// 第 1 节：ns_spmm 的输出契约
//   把 C 预先填成"脏"值（全 3.0f），调用一次 ns_spmm，结果必须正确。
//   若实现依赖"调用方已把 C 清零"，这里会立刻暴露。
// ===========================================================================

// 合成 CSR：uniform 或长尾
static void gen_csr(int M, int K, double density, bool longtail, unsigned long long seed,
                    std::vector<int>& row_ptr, std::vector<int>& col_idx,
                    std::vector<float>& values)
{
    Lcg rng(seed);
    row_ptr.assign((size_t)M + 1, 0);
    col_idx.clear();
    values.clear();
    const long long total = (long long)((double)M * K * density);
    for (int i = 0; i < M; ++i) {
        int len;
        if (!longtail)        len = (int)((double)K * density);
        else if (i < M / 20)  len = (int)(total * 0.6 / (M / 20));   // 头部 5% 行吃掉 60% 非零
        else                  len = (int)(total * 0.4 / (M - M / 20));
        if (len > K) len = K;
        for (int p = 0; p < len; ++p) {
            col_idx.push_back((int)(rng.next() % (unsigned)K));
            values.push_back(rng.sym());
        }
        row_ptr[i + 1] = (int)col_idx.size();
    }
}

static void csr_ref(int M, int N, const std::vector<int>& row_ptr,
                    const std::vector<int>& col_idx, const std::vector<float>& values,
                    const std::vector<float>& B, std::vector<float>& C_ref)
{
    std::vector<double> acc((size_t)M * N, 0.0);
    for (int i = 0; i < M; ++i) {
        double* arow = &acc[(size_t)i * N];
        for (int p = row_ptr[i]; p < row_ptr[i + 1]; ++p) {
            const double v = values[p];
            const float* brow = &B[(size_t)col_idx[p] * N];
            for (int j = 0; j < N; ++j) arow[j] += v * (double)brow[j];
        }
    }
    C_ref.resize((size_t)M * N);
    for (size_t t = 0; t < C_ref.size(); ++t) C_ref[t] = (float)acc[t];
}

struct CsrCase { std::string name; int M, K, N; double density; bool longtail; };

static bool run_csr_case(const CsrCase& c) {
    std::vector<int>   row_ptr, col_idx;
    std::vector<float> values;
    gen_csr(c.M, c.K, c.density, c.longtail, 900 + (unsigned long long)c.M, row_ptr, col_idx, values);

    Lcg rng(5000 + (unsigned long long)c.N);
    std::vector<float> B((size_t)c.K * c.N);
    for (size_t t = 0; t < B.size(); ++t) B[t] = rng.sym();

    std::vector<float> C_ref;
    csr_ref(c.M, c.N, row_ptr, col_idx, values, B, C_ref);

    int *d_rp, *d_ci; float *d_val, *d_B, *d_C;
    check(hipMalloc(&d_rp,  sizeof(int)   * row_ptr.size()), "malloc rp");
    check(hipMalloc(&d_ci,  sizeof(int)   * col_idx.size()), "malloc ci");
    check(hipMalloc(&d_val, sizeof(float) * values.size()),  "malloc val");
    check(hipMalloc(&d_B,   sizeof(float) * B.size()),       "malloc B");
    check(hipMalloc(&d_C,   sizeof(float) * C_ref.size()),   "malloc C");
    check(hipMemcpy(d_rp,  row_ptr.data(), sizeof(int)   * row_ptr.size(), hipMemcpyHostToDevice), "cpy rp");
    check(hipMemcpy(d_ci,  col_idx.data(), sizeof(int)   * col_idx.size(), hipMemcpyHostToDevice), "cpy ci");
    check(hipMemcpy(d_val, values.data(),  sizeof(float) * values.size(),  hipMemcpyHostToDevice), "cpy val");
    check(hipMemcpy(d_B,   B.data(),       sizeof(float) * B.size(),       hipMemcpyHostToDevice), "cpy B");

    // 关键：C 填成 3.0f 的脏值，绝不提前清零
    std::vector<float> dirty(C_ref.size(), 3.0f);
    check(hipMemcpy(d_C, dirty.data(), sizeof(float) * dirty.size(), hipMemcpyHostToDevice), "dirty C");

    ns_spmm(c.M, c.N, c.K, d_rp, d_ci, d_val, d_B, d_C, 0);
    check(hipDeviceSynchronize(), "sync");

    std::vector<float> C(C_ref.size());
    check(hipMemcpy(C.data(), d_C, sizeof(float) * C.size(), hipMemcpyDeviceToHost), "cpy C");

    double inf_norm = 0.0, inf_err = 0.0;
    for (size_t t = 0; t < C.size(); ++t) {
        const double e = std::fabs((double)C[t] - (double)C_ref[t]);
        const double r = std::fabs((double)C_ref[t]);
        if (e > inf_err)  inf_err  = e;
        if (r > inf_norm) inf_norm = r;
    }
    const double atol = 1e-3, rtol = 1e-4;
    const bool pass = inf_err <= atol + rtol * inf_norm;

    printf("  [%s] %-24s M=%-5d K=%-5d N=%-5d nnz=%-7d 路径=%-6s max_abs_err=%.4e\n",
           pass ? " ok " : "FAIL", c.name.c_str(), c.M, c.K, c.N, (int)col_idx.size(),
           (c.M < 2048) ? "切分" : "整体", inf_err);
    if (!pass) ++g_fail;

    check(hipFree(d_rp), "free"); check(hipFree(d_ci), "free");
    check(hipFree(d_val), "free"); check(hipFree(d_B), "free");
    check(hipFree(d_C), "free");
    return pass;
}

int main() {
    // ---- 第 1 节：ns_spmm 面对脏 C 必须"覆盖" ---------------------------------
    printf("第 1 节  ns_spmm 输出契约（C 预置脏值 3.0f，不提前清零）\n");
    const CsrCase csr_cases[] = {
        { "uniform/M<2048",     300, 200,  48, 0.30, false },  // 走行切分路径
        { "longtail/M<2048",    128, 256,  64, 0.30, true  },  // 行切分 + 长尾
        { "uniform/M>=2048",   2200, 128,  32, 0.20, false },  // 走整体路径
        { "N%4!=0",             400, 100,  37, 0.25, false },  // 标量路径 + 切分
        { "all_empty_rows",     512,  64,  32, 0.00, false },  // 全空行：必须写出 0
    };
    const int n_csr = (int)(sizeof(csr_cases) / sizeof(csr_cases[0]));
    int csr_fail = 0;
    for (int i = 0; i < n_csr; ++i) if (!run_csr_case(csr_cases[i])) ++csr_fail;

    // ---- 第 2 节：ns_spmm_fused_mask ------------------------------------------
    std::vector<Case> cases;
    // N 是 4 的倍数 -> float4 路径
    cases.push_back({ "vec4/dense_mask",   256, 128,  64, 0.30, 11 });
    cases.push_back({ "vec4/sparse_mask",  128, 256, 128, 0.05, 12 });
    cases.push_back({ "vec4/dense_rows",    32,  64, 256, 1.00, 13 });
    // N 不是 4 的倍数 -> 标量路径
    cases.push_back({ "scalar/N=37",        64,  64,  37, 0.30, 14 });
    cases.push_back({ "scalar/N=1",          8,  32,   1, 0.50, 15 });
    cases.push_back({ "scalar/N=65",        63,  65,  65, 0.40, 16 });
    // 退化情形
    cases.push_back({ "empty_mask",         64, 128,  32, 0.00, 17 });
    cases.push_back({ "single_element",      1,   1,   1, 1.00, 18 });
    cases.push_back({ "K_not_mult32",       16,  33,  16, 0.60, 19 });
    cases.push_back({ "wide_N",             16,  32,1024, 0.25, 20 });

    printf("\n第 2 节  ns_spmm_fused_mask 正确性（官方测试完全不覆盖该接口）\n");
    const int g_fail_before = g_fail;
    for (size_t i = 0; i < cases.size(); ++i) run_case(cases[i]);
    const int mask_fail = g_fail - g_fail_before;

    printf("\n汇总: ns_spmm 契约 %d/%d，掩码融合 %d/%d\n",
           n_csr - csr_fail, n_csr, (int)cases.size() - mask_fail, (int)cases.size());
    return g_fail ? 1 : 0;
}
