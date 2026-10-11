// Standalone validation: no official evaluator, dataset, or generator changes.
#include <hip/hip_runtime.h>
#include <algorithm>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <cstdint>
#include <limits>
#include <string>
#include <vector>
#include "ns_spmm.h"

static void checked(hipError_t status, const char* operation) {
    if (status != hipSuccess) {
        std::fprintf(stderr, "HIP_ERROR %s: %s\n", operation, hipGetErrorString(status));
        std::exit(2);
    }
}
struct Case {
    std::string name;
    int M = 17, K = 33, N = 257, long_row = 13, degree = 16387;
    std::vector<int> rp, ci;
    std::vector<float> values, B;
    bool expect_error_gate = false;
};
static uint32_t next_random(uint32_t& state) {
    state ^= state << 13; state ^= state >> 17; state ^= state << 5; return state;
}
static Case make_case(const char* name, int N, int long_row, int degree,
                      int mode, bool expect_gate) {
    Case out;
    out.name = name; out.N = N; out.long_row = long_row; out.degree = degree;
    out.expect_error_gate = expect_gate;
    out.B.assign(size_t(out.K) * N, 1.f);
    uint32_t random = 0x1064a11u;
    if (mode == 5) {
        for (int k = 0; k < out.K; ++k)
            for (int j = 0; j < N; ++j)
                out.B[size_t(k) * N + j] = float(int(next_random(random) % 2001) - 1000) / 2137.f;
    }
    if (mode == 6) {
        for (int j = 0; j < N; ++j) out.B[j] = 1.0e38f;
    }
    // Denormal-conversion probes: only the selected heavy row contributes.
    // Keeping other rows at zero prevents a huge matrix norm from masking FTZ.
    if (mode == 8) out.B.assign(size_t(out.K) * N, 0x1p127f);
    if (mode == 9) out.B.assign(size_t(out.K) * N, 0x1p-149f);
    out.rp.push_back(0);
    for (int row = 0; row < out.M; ++row) {
        int count = row == long_row ? degree : (row % 4 == 0 ? 0 : 5);
        if (mode == 7 && row == long_row + 1) count = degree; // Ratio rejects equal heavy pair.
        const int base = int(out.ci.size());
        for (int p = 0; p < count; ++p) {
            // Deliberately repeated and unsorted ci. No sorted-input assumption.
            out.ci.push_back((p * 17 + p / 7 + row) % out.K);
            float weight = (p % 7 - 3) * 0.0625f;
            if (row == long_row && mode <= 4) weight = 0.f;
            if (mode == 5) weight = float(int(next_random(random) % 2001) - 1000) / 2077.f;
            if (row == long_row && mode == 6) weight = 0.f;
            if (mode == 8) weight = row == long_row ? 0x1p-149f : 0.f;
            if (mode == 9) weight = row == long_row ? 0x1p127f : 0.f;
            out.values.push_back(weight);
        }
        if (row == long_row && mode <= 4) {
            const int boundary = count / 8;
            if (mode == 0 || mode == 2 || mode == 3) {
                const float large = mode == 0 ? 0x1p25f : 0x1p100f;
                out.values[base + boundary - 1] = large;
                out.values[base + boundary] = -large;
                out.values[base + boundary + 1] = 1.f;
            } else if (mode == 1) {
                out.values[base + boundary - 1] = -1.8e38f;
                out.values[base + boundary] = 1.8e38f;
                out.values[base + boundary + 1] = 1.8e38f;
                out.values[base + boundary + 2] = -1.8e38f;
            } else if (mode == 4) out.values[base + 17] = 0x1p20f;
        }
        if (row == long_row && mode == 6) {
            const int boundary = count / 8;
            out.ci[base + boundary - 1] = 0; out.values[base + boundary - 1] = 1.0e38f;
            out.ci[base + boundary] = 0; out.values[base + boundary] = -1.0e38f;
            out.ci[base + boundary + 1] = 1; out.values[base + boundary + 1] = 1.f;
        }
        // Keep other rows away from the special huge B row in mode 6.
        if (row != long_row && mode == 6)
            for (int p = base; p < int(out.ci.size()); ++p) out.ci[p] = 2 + out.ci[p] % 31;
        out.rp.push_back(int(out.ci.size()));
    }
    return out;
}
static std::vector<float> reference(const Case& ds) {
    std::vector<double> acc(size_t(ds.M) * ds.N, 0.0);
    for (int row = 0; row < ds.M; ++row)
        for (int p = ds.rp[row]; p < ds.rp[row + 1]; ++p) {
            const double weight = double(ds.values[p]);
            const size_t dense_row = size_t(ds.ci[p]) * ds.N;
            for (int j = 0; j < ds.N; ++j)
                acc[size_t(row) * ds.N + j] += weight * double(ds.B[dense_row + j]);
        }
    std::vector<float> result(acc.size());
    for (size_t i = 0; i < acc.size(); ++i) result[i] = float(acc[i]);
    return result;
}
int main() {
    std::vector<Case> cases;
    cases.push_back(make_case("old_fp32_loss_2p25", 257, 13, 16387, 0, true));
    cases.push_back(make_case("old_fp32_partial_overflow", 777, 13, 16387, 1, true));
    cases.push_back(make_case("fp64_loss_2p100", 257, 13, 16387, 2, true));
    cases.push_back(make_case("fp64_loss_tail_4097", 777, 16, 4097, 3, true));
    cases.push_back(make_case("large_normal_round_gate", 257, 13, 4097, 4, true));
    cases.push_back(make_case("nondyadic_unsorted_repeat", 777, 13, 4097, 5, false));
    cases.push_back(make_case("large_exact_double_product", 257, 13, 16387, 6, true));
    cases.push_back(make_case("equal_cluster_guard_reject", 777, 13, 4097, 7, false));
    cases.push_back(make_case("below_degree_guard", 257, 16, 511, 7, false));
    // Each exact double product is 2^-22; degree 16387 produces ~0.003907.
    // Flushing either float input before conversion yields zero and fails atol.
    cases.push_back(make_case("weight_subnormal_double_conversion", 257, 13, 16387, 8, false));
    cases.push_back(make_case("dense_subnormal_double_conversion", 777, 16, 16387, 9, false));
    size_t maximum_nnz = 0, maximum_B = 0, maximum_C = 0;
    for (const auto& ds : cases) {
        maximum_nnz = std::max(maximum_nnz, ds.ci.size());
        maximum_B = std::max(maximum_B, ds.B.size());
        maximum_C = std::max(maximum_C, size_t(ds.M) * ds.N);
    }
    constexpr size_t Prefix = 19, Suffix = 23;
    constexpr float Guard = -12345.75f;
    int *d_rp = nullptr, *d_ci = nullptr;
    float *d_values = nullptr, *d_B = nullptr, *d_envelope = nullptr;
    checked(hipMalloc(reinterpret_cast<void**>(&d_rp), 18 * sizeof(int)), "malloc rp");
    checked(hipMalloc(reinterpret_cast<void**>(&d_ci), maximum_nnz * sizeof(int)), "malloc ci");
    checked(hipMalloc(reinterpret_cast<void**>(&d_values), maximum_nnz * sizeof(float)), "malloc values");
    checked(hipMalloc(reinterpret_cast<void**>(&d_B), maximum_B * sizeof(float)), "malloc B");
    checked(hipMalloc(reinterpret_cast<void**>(&d_envelope), (Prefix + maximum_C + Suffix) * sizeof(float)), "malloc guards+C");
    hipStream_t stream;
    checked(hipStreamCreateWithFlags(&stream, hipStreamNonBlocking), "create nondefault stream");
    std::printf("FP64_STRESS_BEGIN cases=%zu orders=forward,reverse same_allocations=1 nondefault_stream=1 dirty_C=NaN\n", cases.size());
    std::fflush(stdout);
    bool all_pass = true;
    for (int order = 0; order < 2; ++order) {
        for (size_t index = 0; index < cases.size(); ++index) {
            const auto& ds = cases[order ? cases.size() - 1 - index : index];
            const auto expected = reference(ds);
            const size_t count = expected.size();
            std::vector<float> envelope(Prefix + maximum_C + Suffix, Guard);
            std::fill(envelope.begin() + Prefix, envelope.begin() + Prefix + count,
                      std::numeric_limits<float>::quiet_NaN());
            checked(hipMemcpyAsync(d_rp, ds.rp.data(), ds.rp.size() * sizeof(int), hipMemcpyHostToDevice, stream), "upload rp");
            checked(hipMemcpyAsync(d_ci, ds.ci.data(), ds.ci.size() * sizeof(int), hipMemcpyHostToDevice, stream), "upload ci");
            checked(hipMemcpyAsync(d_values, ds.values.data(), ds.values.size() * sizeof(float), hipMemcpyHostToDevice, stream), "upload values");
            checked(hipMemcpyAsync(d_B, ds.B.data(), ds.B.size() * sizeof(float), hipMemcpyHostToDevice, stream), "upload B");
            checked(hipMemcpyAsync(d_envelope, envelope.data(), envelope.size() * sizeof(float), hipMemcpyHostToDevice, stream), "dirty output+guards");
            ns_spmm(ds.M, ds.N, ds.K, d_rp, d_ci, d_values, d_B, d_envelope + Prefix, stream);
            checked(hipGetLastError(), "launch ns_spmm");
            checked(hipMemcpyAsync(envelope.data(), d_envelope, envelope.size() * sizeof(float), hipMemcpyDeviceToHost, stream), "read output+guards");
            checked(hipStreamSynchronize(stream), "requested stream sync");
            bool finite = true, guards = true;
            double norm = 0.0, error = 0.0;
            for (size_t i = 0; i < count; ++i) {
                const float got = envelope[Prefix + i];
                finite = finite && std::isfinite(got) && std::isfinite(expected[i]);
                norm = std::max(norm, std::fabs(double(expected[i])));
                error = std::max(error, std::fabs(double(got) - double(expected[i])));
            }
            for (size_t i = 0; i < Prefix; ++i) guards = guards && envelope[i] == Guard;
            for (size_t i = Prefix + count; i < envelope.size(); ++i) guards = guards && envelope[i] == Guard;
            const double tolerance = 1e-3 + 1e-4 * norm;
            const bool pass = finite && guards && error <= tolerance;
            all_pass = all_pass && pass;
            // fp64_loss* and large_exact_double_product distinguish fallback
            // output=1 from ungated eight-segment double output=0.
            std::printf("FP64_STRESS_CASE name=%s order=%d M=%d K=%d N=%d row=%d degree=%d expected_gate=%d finite=%d guards=%d max_error=%.17g tolerance=%.17g heavy_first=%.9g heavy_ref=%.9g pass=%d\n",
                ds.name.c_str(), order, ds.M, ds.K, ds.N, ds.long_row, ds.degree,
                int(ds.expect_error_gate), int(finite), int(guards), error, tolerance,
                double(envelope[Prefix + size_t(ds.long_row) * ds.N]),
                double(expected[size_t(ds.long_row) * ds.N]), int(pass));
            std::fflush(stdout);
        }
    }
    checked(hipStreamDestroy(stream), "destroy stream");
    checked(hipFree(d_rp), "free rp"); checked(hipFree(d_ci), "free ci");
    checked(hipFree(d_values), "free values"); checked(hipFree(d_B), "free B");
    checked(hipFree(d_envelope), "free guards+C");
    std::printf("%s cases=%zu orders=2\n", all_pass ? "FP64_SPLIT_STRESS_PASS" : "FP64_SPLIT_STRESS_FAIL", cases.size());
    return all_pass ? 0 : 1;
}
