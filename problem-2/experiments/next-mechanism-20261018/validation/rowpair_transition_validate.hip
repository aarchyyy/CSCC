// Amalgamated independent validator: byte-identical stage3 harness below.
// Build/link this single file with the selected ns_spmm solution.
#define main rowpair_included_stage3_main
// Independent ns_spmm validation. Link this file with one candidate implementation.
// Public evaluator, interface and datasets remain unchanged.
#include <hip/hip_runtime.h>
#include "ns_spmm.h"

#include <algorithm>
#include <chrono>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <filesystem>
#include <fstream>
#include <limits>
#include <random>
#include <string>
#include <vector>

namespace {
constexpr size_t kGuard = 64; // Preserve alignment of C for vectorized candidates.
constexpr float kGuardValue = -987654.25f;
constexpr float kPayloadValue = 12345.25f;
constexpr uint32_t kSeed = 0x53504d4du;
constexpr double kAtol = 1e-3, kRtol = 1e-4;

void hip_check(hipError_t status, const char* expression, int line) {
    if (status != hipSuccess) {
        std::fprintf(stderr, "HIP ERROR line %d (%s): %s\n", line, expression,
                     hipGetErrorString(status));
        std::exit(2);
    }
}
#define HIP_CHECK(expr) hip_check((expr), #expr, __LINE__)

[[noreturn]] void fail(const std::string& reason) {
    std::fprintf(stderr, "FAIL %s\n", reason.c_str());
    std::exit(1);
}

struct Dataset {
    std::string name;
    int M = 0, K = 0, N = 0;
    std::vector<int> rp, ci;
    std::vector<float> val, B;
};

size_t output_count(const Dataset& d) { return size_t(d.M) * size_t(d.N); }

void validate_input(const Dataset& d) {
    if (d.M < 0 || d.N < 0 || d.K < 0 || d.rp.size() != size_t(d.M) + 1 ||
        d.rp.empty() || d.rp[0] != 0 || d.ci.size() != d.val.size() ||
        d.ci.size() > size_t(std::numeric_limits<int>::max()) ||
        d.rp.back() != int(d.ci.size()) || d.B.size() != size_t(d.K) * size_t(d.N))
        fail("invalid generated/loaded dataset: " + d.name);
    for (int i = 0; i < d.M; ++i)
        if (d.rp[i] < 0 || d.rp[i] > d.rp[i + 1]) fail("invalid CSR row offsets");
    for (int k : d.ci) if (k < 0 || k >= d.K) fail("invalid CSR column index");
    for (float v : d.val) if (!std::isfinite(v)) fail("nonfinite input value");
    for (float v : d.B) if (!std::isfinite(v)) fail("nonfinite B");
}

std::vector<float> cpu_reference(const Dataset& d) {
    std::vector<double> accum(output_count(d), 0.0);
    for (int r = 0; r < d.M; ++r)
        for (int p = d.rp[r]; p < d.rp[r + 1]; ++p)
            for (int n = 0; n < d.N; ++n)
                accum[size_t(r) * d.N + n] += double(d.val[p]) *
                    double(d.B[size_t(d.ci[p]) * d.N + n]);
    std::vector<float> reference(accum.size());
    for (size_t i = 0; i < accum.size(); ++i) reference[i] = float(accum[i]);
    return reference;
}

struct CheckResult {
    bool pass = true;
    double max_error = 0, max_reference = 0, tolerance = 0;
    size_t worst = 0;
    std::string reason;
};

// Use precisely the public whole-matrix infinity-norm criterion, plus finite
// output and both guard regions. This deliberately does not use elementwise allclose.
CheckResult check_output(const std::vector<float>& reference,
                         const float* guarded_output) {
    CheckResult result;
    for (size_t i = 0; i < kGuard; ++i) {
        if (guarded_output[i] != kGuardValue ||
            guarded_output[kGuard + reference.size() + i] != kGuardValue) {
            result.pass = false;
            result.reason = "output prefix/suffix guard changed";
            return result;
        }
    }
    for (size_t i = 0; i < reference.size(); ++i) {
        float actual = guarded_output[kGuard + i];
        if (!std::isfinite(actual) || !std::isfinite(reference[i])) {
            result.pass = false;
            result.worst = i;
            result.reason = "NaN/Inf output or reference";
            return result;
        }
        double error = std::abs(double(actual) - double(reference[i]));
        result.max_reference = std::max(result.max_reference, std::abs(double(reference[i])));
        if (error > result.max_error) { result.max_error = error; result.worst = i; }
    }
    result.tolerance = kAtol + kRtol * result.max_reference;
    if (result.max_error > result.tolerance) {
        result.pass = false;
        result.reason = "whole-matrix error exceeds tolerance";
    }
    return result;
}

void checker_selftest() {
    std::vector<float> reference{0.f, 1.f, -2.f, 0.125f};
    std::vector<float> good(kGuard * 2 + reference.size(), kGuardValue);
    std::copy(reference.begin(), reference.end(), good.begin() + kGuard);
    if (!check_output(reference, good.data()).pass) fail("checker rejects correct output");
    // A small elementwise discrepancy can still pass the public global criterion.
    auto near = good; near[kGuard] += 0.0011f;
    if (!check_output(reference, near.data()).pass) fail("checker does not implement global tolerance");
    for (int mutation = 0; mutation < 6; ++mutation) {
        auto wrong = good;
        switch (mutation) {
            case 0: wrong[kGuard + 1] += 1.f; break;
            case 1: wrong[kGuard] = std::numeric_limits<float>::quiet_NaN(); break;
            case 2: wrong[kGuard] = std::numeric_limits<float>::infinity(); break;
            case 3: wrong[kGuard + 3] = kPayloadValue; break;
            case 4: wrong[0] = 0.f; break;
            case 5: wrong[kGuard + reference.size()] = 0.f; break;
        }
        if (check_output(reference, wrong.data()).pass)
            fail("checker accepted deliberate corruption " + std::to_string(mutation));
    }
    std::puts("PASS checker_selftest: correct/global-tolerance accepted; wrong/NaN/Inf/unwritten/both-guards rejected");
}

float dyadic(std::mt19937& rng, int denominator = 16) {
    return float(int(rng() % 33) - 16) / float(denominator);
}

Dataset make_case(const std::string& name, int M, int K, int N, int pattern,
                  uint32_t seed) {
    Dataset d; d.name = name; d.M = M; d.K = K; d.N = N;
    std::mt19937 rng(seed);
    d.B.resize(size_t(K) * N);
    for (auto& v : d.B) v = dyadic(rng);
    d.rp.push_back(0);
    for (int r = 0; r < M; ++r) {
        int count = 0;
        if (K > 0) {
            if (pattern == 1) count = r == M / 2 ? 1 : 0;
            else if (pattern == 2) count = r % 7 == 0 ? 0 : 1 + int(rng() % (2 * K + 1));
            else if (pattern == 3) count = r == 0 ? 16387 : (r % 11 == 0 ? 0 : int(rng() % 23));
            else if (pattern == 4) count = r == M / 2 ? 65539 : int(rng() % 3);
            else if (pattern == 5) count = r % 5 == 0 ? 0 : 4 + int(rng() % (3 * K + 1));
        }
        for (int p = 0; p < count; ++p) {
            // Random sampling with replacement supplies duplicate and unsorted columns.
            d.ci.push_back(int(rng() % K));
            d.val.push_back(dyadic(rng, 32));
        }
        // Explicit duplicate pairs, signed values and exact cancellation.
        if (pattern == 5 && K > 0 && r % 3 == 1) {
            int col = int(rng() % K);
            d.ci.insert(d.ci.end(), {col, (col + 1) % K, col});
            d.val.insert(d.val.end(), {4.f, -0.25f, -4.f});
        }
        d.rp.push_back(int(d.ci.size()));
    }
    validate_input(d);
    return d;
}

Dataset make_rounding_case(const std::string& name, int M, int K, int N,
                          int long_count, float value_scale, uint32_t seed,
                          bool random_signs = false) {
    Dataset d = make_case(name, M, K, N, long_count ? 0 : 5, seed);
    std::mt19937 rng(seed + 1);
    for (auto& v : d.B)
        v = long_count ? 0.5f * float(1 + rng() % 10000) / 10007.f
                       : 0.5f * float(int(rng() % 20001) - 10000) / 10007.f;
    if (!long_count) {
        for (auto& v : d.val) v = value_scale * float(int(rng() % 20001) - 10000) / 10003.f;
    } else {
        d.rp.clear(); d.rp.push_back(0);
        for (int r = 0; r < M; ++r) {
            int count = r == M / 2 ? long_count : (r % 3 ? 7 : 0);
            int start = int(d.ci.size()), pairs = count / 2;
            // First terms (positive, or randomly signed when requested), then
            // their opposites in reverse order. Values are ordinary fp32
            // fractions, with cancellation and moderate absolute scale.
            for (int p = 0; p < pairs; ++p) {
                d.ci.push_back(int(rng() % K));
                float value = value_scale * float(1 + rng() % 10000) / 10003.f;
                if (random_signs && (rng() & 1u)) value = -value;
                d.val.push_back(value);
            }
            for (int p = pairs - 1; p >= 0; --p) {
                d.ci.push_back(d.ci[size_t(start + p)]);
                d.val.push_back(-d.val[size_t(start + p)]);
            }
            if (count % 2) {
                d.ci.push_back(int(rng() % K)); d.val.push_back(0.015625f / 3.0007f);
            }
            d.rp.push_back(int(d.ci.size()));
        }
    }
    validate_input(d); return d;
}

// Stage-3 cooperative-reader gates. CPU reference remains the independent
// original CSR/double loop; this generator does not reproduce GPU cooperation.
Dataset make_coop_lengths_case(const std::string& name, int K, int N,
                               const std::vector<int>& counts, uint32_t seed,
                               bool non_dyadic_cancel = false) {
    Dataset d; d.name = name; d.M = int(counts.size()); d.K = K; d.N = N;
    std::mt19937 rng(seed);
    d.B.resize(size_t(K) * size_t(N));
    for (auto& value : d.B)
        value = non_dyadic_cancel ? 0.5f * float(1 + rng() % 10000) / 10007.f
                                 : dyadic(rng);
    d.rp.push_back(0);
    for (int count : counts) {
        if (count < 0 || (count && K <= 0)) fail("invalid cooperative test row length");
        const size_t start = d.ci.size();
        if (non_dyadic_cancel) {
            const int pairs = count / 2;
            for (int p = 0; p < pairs; ++p) {
                const int column = p == 0 ? K - 1 : (p == 1 ? 0 : int(rng() % K));
                float value = 0.015625f * float(1 + rng() % 10000) / 10003.f;
                if (rng() & 1u) value = -value;
                d.ci.push_back(column); d.val.push_back(value);
            }
            // Opposites in reverse order stress accumulated fp32 cancellation.
            for (int p = pairs - 1; p >= 0; --p) {
                d.ci.push_back(d.ci[start + size_t(p)]);
                d.val.push_back(-d.val[start + size_t(p)]);
            }
            if (count % 2) {
                d.ci.push_back(int(rng() % K)); d.val.push_back(0.015625f / 3.0007f);
            }
        } else {
            for (int p = 0; p < count; ++p) {
                const int column = p == 0 || p == 2 ? K - 1 : (p == 1 ? 0 : int(rng() % K));
                d.ci.push_back(column); d.val.push_back(dyadic(rng, 32));
            }
        }
        d.rp.push_back(int(d.ci.size()));
    }
    validate_input(d); return d;
}

std::vector<Dataset> synthetic_cases() {
    std::vector<Dataset> cases;
    cases.push_back(make_case("zero_M", 0, 7, 33, 2, kSeed));
    cases.push_back(make_case("zero_N", 7, 11, 0, 2, kSeed + 1));
    cases.push_back(make_case("zero_K", 9, 0, 5, 0, kSeed + 2));
    cases.push_back(make_case("zero_MNK", 0, 0, 0, 0, kSeed + 3));
    cases.push_back(make_case("all_zero_CSR", 13, 17, 33, 0, kSeed + 4));
    cases.push_back(make_case("single_nonzero", 5, 7, 3, 1, kSeed + 5));
    for (int N : {1, 3, 31, 33, 63, 65})
        cases.push_back(make_case("tails_N" + std::to_string(N), 19, 37, N, 5, kSeed + N));
    cases.push_back(make_case("longtail_16387", 257, 127, 33, 3, kSeed + 10));
    cases.push_back(make_case("superlong_65539", 9, 17, 1, 4, kSeed + 11));
    cases.push_back(make_case("wide_tail_129", 65, 77, 129, 2, kSeed + 12));
    cases.push_back(make_case("wide_tail_257", 33, 39, 257, 5, kSeed + 13));
    std::mt19937 rng(kSeed + 100);
    const int Ns[] = {1, 3, 5, 31, 33, 40, 63, 65, 67, 127, 129, 257};
    for (int i = 0; i < 16; ++i) {
        // Sequence RNG draws explicitly: function-argument evaluation order is
        // unspecified and otherwise changes generated cases between compilers.
        int M = 1 + int(rng() % 79), K = 1 + int(rng() % 137), N = Ns[rng() % 12];
        uint32_t seed = rng();
        auto d = make_case("random_" + std::to_string(i), M, K, N, 5, seed);
        // Tail/long-row cases use exact dyadic arithmetic; these small random
        // cases additionally exercise genuine fp32 rounding against CPU double.
        std::mt19937 values_rng(seed + 1);
        for (auto& v : d.val) v = float(int(values_rng() % 20001) - 10000) / 10003.f;
        for (auto& v : d.B) v = float(int(values_rng() % 20001) - 10000) / 10007.f;
        cases.push_back(std::move(d));
    }
    cases.push_back(make_rounding_case("fp32_random_N3", 23, 29, 3, 0, 0.5f, kSeed + 4001));
    cases.push_back(make_rounding_case("fp32_random_N257", 17, 31, 257, 0, 0.5f, kSeed + 4002));
    cases.push_back(make_rounding_case("fp32_cancel_4099_N65", 9, 23, 65, 4099, 0.125f, kSeed + 4003));
    cases.push_back(make_rounding_case("fp32_cancel_65539_N3", 7, 17, 3, 65539, 0.00390625f, kSeed + 4004));
    for (int N : {4, 16, 32, 64, 128, 256})
        cases.push_back(make_rounding_case("fp32_aligned_N" + std::to_string(N),
                                          17, 29, N, 0, 0.5f, kSeed + 5000 + N));
    // Isolated teammate audit additions: divisible-by-four widths reach the
    // vector split/atomic paths, unlike the original N=33/65/3 long-row cases.
    for (int N : {64, 128, 256}) {
        cases.push_back(make_case("audit_vector_long_16387_N" + std::to_string(N),
                                  17, 29, N, 3, kSeed + 7000 + N));
        cases.push_back(make_case("audit_vector_superlong_65539_N" + std::to_string(N),
                                  9, 17, N, 4, kSeed + 7100 + N));
        int count = N == 128 ? 65539 : 16387;
        cases.push_back(make_rounding_case("audit_vector_fp32_signed_cancel_" +
                                          std::to_string(count) + "_N" + std::to_string(N),
                                          9, 23, N, count, 0.0625f,
                                          kSeed + 7200 + N, true));
    }
    for (int N : {4, 64}) {
        cases.push_back(make_case("audit_vector_zero_K_N" + std::to_string(N),
                                  17, 0, N, 0, kSeed + 7300 + N));
        cases.push_back(make_case("audit_vector_all_zero_CSR_N" + std::to_string(N),
                                  17, 29, N, 0, kSeed + 7400 + N));
    }
    // New-round wide scalar guards; original 55 tests and tolerances unchanged.
    for (int N : {257, 384, 512, 777}) {
        cases.push_back(make_case("next_wide_long_16387_N" + std::to_string(N),
                                  17, 29, N, 3, kSeed + 8000 + N));
        cases.push_back(make_rounding_case("next_wide_fp32_signed_cancel_N" + std::to_string(N),
                                          9, 23, N, 16387, 0.0625f,
                                          kSeed + 8100 + N, true));
    }
    // Deep-round gates: adjacent component tails and partial dual-vector tiles.
    for (int N : {2, 5, 127, 129, 255, 259, 260, 264, 380, 388, 508, 511, 513, 516}) {
        cases.push_back(make_rounding_case("deep_tail_N" + std::to_string(N),
                                          9, 31, N, 0, 0.5f, kSeed + 11000 + N));
    }
    for (int N : {260, 384, 516}) {
        cases.push_back(make_case("deep_dual_zero_K_N" + std::to_string(N), 7, 0, N, 0, kSeed + N));
        cases.push_back(make_case("deep_dual_superlong_N" + std::to_string(N), 9, 17, N, 4, kSeed + 12000 + N));
        cases.push_back(make_rounding_case("deep_dual_cancel_N" + std::to_string(N),
                                          7, 23, N, 65539, 0.015625f, kSeed + 13000 + N, true));
    }
    // Exact CSR-chunk boundaries and live long work in otherwise-invalid tail CTAs.
    for (int N : {1, 31, 33, 257, 777}) {
        const std::vector<int> mixed{0, 1, 31, 32, 33, 63, 64, 65,
                                     65, 0, 64, 1, 63, 31, 33, 32, 65};
        cases.push_back(make_coop_lengths_case("coop_chunk_boundaries_N" + std::to_string(N),
                                              17, N, mixed, kSeed + 21000 + N));
        cases.push_back(make_coop_lengths_case("coop_all_CTA_empty_N" + std::to_string(N),
                                              17, N, std::vector<int>(8, 0), kSeed + 22000 + N));
        cases.push_back(make_coop_lengths_case("coop_M1_only_long_N" + std::to_string(N),
                                              17, N, {16387}, kSeed + 23000 + N));
        const std::vector<int> tail_long{0, 1, 31, 32, 33, 63, 64, 65, 65539};
        cases.push_back(make_coop_lengths_case("coop_M9_row8_long_N" + std::to_string(N),
                                              17, N, tail_long, kSeed + 24000 + N));
        cases.push_back(make_coop_lengths_case("coop_M9_row8_fp32_cancel_N" + std::to_string(N),
                                              23, N, tail_long, kSeed + 25000 + N, true));
    }
    return cases;
}

std::vector<Dataset> dynamic_cases() {
    std::vector<Dataset> frames;
    for (int i = 0; i < 16; ++i) {
        Dataset d = make_case("dynamic_" + std::to_string(i), 37, 43, 65,
                              i % 4 == 0 ? 0 : (i % 2 ? 5 : 2), kSeed + 1000 + i);
        // Alternate an empty row and a long row at the same address/shape.
        if (i % 4 == 2) {
            std::vector<int> ci(4099), rp(size_t(d.M) + 1);
            std::vector<float> val(4099);
            std::mt19937 rng(kSeed + 2000 + i);
            for (size_t p = 0; p < ci.size(); ++p) {
                ci[p] = int(rng() % d.K); val[p] = dyadic(rng, 32);
            }
            ci.insert(ci.end(), d.ci.begin(), d.ci.end());
            val.insert(val.end(), d.val.begin(), d.val.end());
            rp[0] = 0;
            for (int r = 1; r <= d.M; ++r) rp[r] = d.rp[r] + 4099;
            d.rp = std::move(rp); d.ci = std::move(ci); d.val = std::move(val);
        }
        validate_input(d); frames.push_back(std::move(d));
    }
    // Same-address wide dynamic frames reach Regs8, with all CSR/B contents updated.
    for (int i = 0; i < 16; ++i) {
        auto d = make_case("next_wide_dynamic_" + std::to_string(i),
                           37, 43, 777, i % 4 == 0 ? 0 : (i % 2 ? 5 : 3),
                           kSeed + 9000 + i);
        validate_input(d); frames.push_back(std::move(d));
    }
    for (int N : {127, 260, 384, 516}) {
        for (int i = 0; i < 4; ++i) {
            auto d = make_case("deep_dynamic_N" + std::to_string(N) + "_" + std::to_string(i),
                               9, 43, N, i == 0 ? 0 : (i == 2 ? 3 : 5), kSeed + 14000 + N + i);
            validate_input(d); frames.push_back(std::move(d));
        }
    }
    // Same pointers and shapes: the only valid row of the tail CTA changes
    // between empty, 65539-long, empty and 32-long while B/values/columns refresh.
    for (int N : {33, 777}) {
        const std::vector<std::vector<int>> row_lengths{
            {0, 1, 31, 32, 33, 63, 64, 65, 0},
            {65, 64, 63, 33, 32, 31, 1, 0, 65539},
            {0, 0, 0, 0, 0, 0, 0, 0, 0},
            {33, 0, 65, 1, 64, 31, 63, 0, 32}};
        for (size_t i = 0; i < row_lengths.size(); ++i)
            frames.push_back(make_coop_lengths_case("coop_dynamic_N" + std::to_string(N) + "_" + std::to_string(i),
                                                   23, N, row_lengths[i], kSeed + 26000 + N + uint32_t(i), i == 1));
    }
    return frames;
}

template<typename T> void read_exact(std::ifstream& file, T* destination, size_t count) {
    if (count) file.read(reinterpret_cast<char*>(destination), std::streamsize(sizeof(T) * count));
    if (!file) fail("truncated dataset");
}

Dataset load_dataset(const std::string& path) {
    std::ifstream file(path, std::ios::binary);
    if (!file) fail("cannot read dataset: " + path);
    uint32_t magic, version; int64_t M, K, N, nnz;
    read_exact(file, &magic, 1); read_exact(file, &version, 1);
    read_exact(file, &M, 1); read_exact(file, &K, 1); read_exact(file, &N, 1);
    read_exact(file, &nnz, 1);
    if (magic != 0x5053534eu || version != 1 || M < 0 || K < 0 || N < 0 || nnz < 0 ||
        M > INT32_MAX || K > INT32_MAX || N > INT32_MAX || nnz > INT32_MAX ||
        uint64_t(M) * uint64_t(N) > SIZE_MAX / sizeof(float) ||
        uint64_t(K) * uint64_t(N) > SIZE_MAX / sizeof(float)) fail("invalid dataset header");
    Dataset d; d.name = std::filesystem::path(path).filename().string();
    d.M = int(M); d.K = int(K); d.N = int(N);
    d.rp.resize(size_t(M) + 1); d.ci.resize(size_t(nnz)); d.val.resize(size_t(nnz));
    d.B.resize(size_t(K) * size_t(N));
    read_exact(file, d.rp.data(), d.rp.size()); read_exact(file, d.ci.data(), d.ci.size());
    read_exact(file, d.val.data(), d.val.size()); read_exact(file, d.B.data(), d.B.size());
    char trailing;
    if (file.read(&trailing, 1)) fail("unexpected trailing dataset bytes");
    validate_input(d); return d;
}

template<typename T> void allocate_device(T*& pointer, size_t elements) {
    HIP_CHECK(hipMalloc(reinterpret_cast<void**>(&pointer), std::max(size_t(1), elements) * sizeof(T)));
}
template<typename T> void allocate_pinned(T*& pointer, size_t elements) {
    HIP_CHECK(hipHostMalloc(reinterpret_cast<void**>(&pointer), std::max(size_t(1), elements) * sizeof(T)));
}

// A clock-based dependency probe makes wrong-default-stream launches observable:
// the caller stream delays, then replaces input and poisons C, then calls ns_spmm.
__global__ void delay_kernel(unsigned long long cycles, unsigned int* sink) {
    if (threadIdx.x == 0 && blockIdx.x == 0) {
        unsigned long long start = clock64();
        unsigned int count = 0;
        while (clock64() - start < cycles) ++count;
        *sink = count;
    }
}

struct DeviceBuffers {
    size_t rp_capacity = 1, nnz_capacity = 1, B_capacity = 1, C_capacity = 0;
    size_t B_offset = 0, C_offset = 0;
    int *rp = nullptr, *ci = nullptr, *host_rp = nullptr, *host_ci = nullptr;
    float *val = nullptr, *B = nullptr, *B_storage = nullptr, *C_storage = nullptr;
    float *host_val = nullptr, *host_B = nullptr, *host_C = nullptr;
    unsigned int* delay_sink = nullptr;
    hipStream_t stream = nullptr;

    explicit DeviceBuffers(const std::vector<Dataset>& cases,
                           size_t B_offset_floats = 0, size_t C_offset_floats = 0)
        : B_offset(B_offset_floats), C_offset(C_offset_floats) {
        if (B_offset > 3 || C_offset > 3) fail("offset probe only supports 0/4/8/12 bytes");
        for (const auto& d : cases) {
            rp_capacity = std::max(rp_capacity, d.rp.size());
            nnz_capacity = std::max(nnz_capacity, d.ci.size());
            B_capacity = std::max(B_capacity, d.B.size());
            C_capacity = std::max(C_capacity, output_count(d));
        }
        allocate_device(rp, rp_capacity); allocate_device(ci, nnz_capacity);
        allocate_device(val, nnz_capacity); allocate_device(B_storage, B_capacity + B_offset);
        B = B_storage + B_offset;
        allocate_device(C_storage, C_capacity + 2 * kGuard + C_offset); allocate_device(delay_sink, 1);
        allocate_pinned(host_rp, rp_capacity); allocate_pinned(host_ci, nnz_capacity);
        allocate_pinned(host_val, nnz_capacity); allocate_pinned(host_B, B_capacity);
        allocate_pinned(host_C, C_capacity + 2 * kGuard + C_offset);
        HIP_CHECK(hipStreamCreateWithFlags(&stream, hipStreamNonBlocking));
    }
    DeviceBuffers(const DeviceBuffers&) = delete;
    DeviceBuffers& operator=(const DeviceBuffers&) = delete;
    ~DeviceBuffers() {
        HIP_CHECK(hipStreamSynchronize(stream)); HIP_CHECK(hipStreamDestroy(stream));
        HIP_CHECK(hipFree(rp)); HIP_CHECK(hipFree(ci)); HIP_CHECK(hipFree(val));
        HIP_CHECK(hipFree(B_storage)); HIP_CHECK(hipFree(C_storage)); HIP_CHECK(hipFree(delay_sink));
        HIP_CHECK(hipHostFree(host_rp)); HIP_CHECK(hipHostFree(host_ci));
        HIP_CHECK(hipHostFree(host_val)); HIP_CHECK(hipHostFree(host_B)); HIP_CHECK(hipHostFree(host_C));
    }
    float* output() { return C_storage + kGuard + C_offset; }
    void delay() {
        hipLaunchKernelGGL(delay_kernel, dim3(1), dim3(1), 0, stream, 20000000ull, delay_sink);
        HIP_CHECK(hipGetLastError());
    }
    void upload(const Dataset& d) {
        if (d.rp.size() > rp_capacity || d.ci.size() > nnz_capacity ||
            d.B.size() > B_capacity || output_count(d) > C_capacity) fail("buffer capacity exceeded");
        std::memcpy(host_rp, d.rp.data(), d.rp.size() * sizeof(int));
        if (!d.ci.empty()) {
            std::memcpy(host_ci, d.ci.data(), d.ci.size() * sizeof(int));
            std::memcpy(host_val, d.val.data(), d.val.size() * sizeof(float));
        }
        if (!d.B.empty()) std::memcpy(host_B, d.B.data(), d.B.size() * sizeof(float));
        HIP_CHECK(hipMemcpyAsync(rp, host_rp, d.rp.size() * sizeof(int), hipMemcpyHostToDevice, stream));
        if (!d.ci.empty()) {
            HIP_CHECK(hipMemcpyAsync(ci, host_ci, d.ci.size() * sizeof(int), hipMemcpyHostToDevice, stream));
            HIP_CHECK(hipMemcpyAsync(val, host_val, d.val.size() * sizeof(float), hipMemcpyHostToDevice, stream));
        }
        if (!d.B.empty()) HIP_CHECK(hipMemcpyAsync(B, host_B, d.B.size() * sizeof(float), hipMemcpyHostToDevice, stream));
    }
    void poison(size_t logical_count, float payload = kPayloadValue) {
        std::fill(host_C, host_C + C_capacity + 2 * kGuard + C_offset, kGuardValue);
        std::fill(host_C + kGuard + C_offset, host_C + kGuard + C_offset + logical_count, payload);
        HIP_CHECK(hipMemcpyAsync(C_storage, host_C, (C_capacity + 2 * kGuard + C_offset) * sizeof(float),
                                hipMemcpyHostToDevice, stream));
    }
    void launch(const Dataset& d, hipStream_t requested_stream) {
        HIP_CHECK(hipGetLastError()); // Do not silently swallow an earlier asynchronous launch error.
        ns_spmm(d.M, d.N, d.K, rp, ci, val, B, output(), requested_stream);
        HIP_CHECK(hipGetLastError());
    }
    CheckResult collect(const std::vector<float>& reference) {
        HIP_CHECK(hipMemcpyAsync(host_C, C_storage, (C_capacity + 2 * kGuard + C_offset) * sizeof(float),
                                hipMemcpyDeviceToHost, stream));
        HIP_CHECK(hipStreamSynchronize(stream)); // Includes deferred execution/copy failures.
        HIP_CHECK(hipGetLastError());
        return check_output(reference, host_C + C_offset);
    }
};

void require_correct(const Dataset& d, const CheckResult& result, const char* phase) {
    if (!result.pass) {
        std::fprintf(stderr, "FAIL case=%s phase=%s M=%d K=%d N=%d nnz=%zu reason=%s "
                     "max_error=%.12g tolerance=%.12g worst=%zu\n", d.name.c_str(), phase,
                     d.M, d.K, d.N, d.ci.size(), result.reason.c_str(), result.max_error,
                     result.tolerance, result.worst);
        std::exit(1);
    }
}

void run_case(DeviceBuffers& device, const Dataset& d) {
    auto reference = cpu_reference(d);
    device.upload(d); device.poison(reference.size());
    device.launch(d, device.stream);
    auto result = device.collect(reference); require_correct(d, result, "nondefault-stream");
    // No reset: this call must overwrite rather than accumulate its preceding output.
    device.launch(d, device.stream);
    require_correct(d, device.collect(reference), "repeat-no-reset");
    // A different nonzero initial value catches omitted writes without relying on zero-fill.
    device.poison(reference.size(), -23456.5f); device.launch(d, device.stream);
    require_correct(d, device.collect(reference), "repeat-different-sentinel");
    std::printf("PASS case=%s M=%d K=%d N=%d nnz=%zu max_error=%.9g tolerance=%.9g\n",
                d.name.c_str(), d.M, d.K, d.N, d.ci.size(), result.max_error, result.tolerance);
}

void run_same_address_dynamic(const std::vector<Dataset>& frames, bool print = true) {
    DeviceBuffers device(frames);
    for (size_t i = 0; i < frames.size(); ++i) {
        const auto& d = frames[i]; auto reference = cpu_reference(d);
        device.upload(d); device.poison(reference.size(), i % 2 ? -23456.5f : kPayloadValue);
        device.launch(d, device.stream);
        auto result = device.collect(reference); require_correct(d, result, "same-address-dynamic");
        if (print) std::printf("PASS dynamic_frame=%zu case=%s nnz=%zu max_error=%.9g\n",
                               i, d.name.c_str(), d.ci.size(), result.max_error);
    }
    std::printf("PASS same_address_dynamic frames=%zu (row_ptr/col_idx/values/B/C addresses unchanged)\n",
                frames.size());
}

void run_alignment_probes() {
    for (int N : {4, 40, 128, 260, 384, 516}) {
        Dataset d = make_rounding_case("alignment_probe_N" + std::to_string(N),
                                      17, 23, N, 0, 0.5f, kSeed + 6000 + N);
        for (size_t B_offset = 0; B_offset < 4; ++B_offset) {
            for (size_t C_offset = 0; C_offset < 4; ++C_offset) {
            if (B_offset == 0 && C_offset == 0) continue;
            DeviceBuffers device({d}, B_offset, C_offset);
            size_t B_mod = reinterpret_cast<uintptr_t>(device.B) % 16;
            size_t C_mod = reinterpret_cast<uintptr_t>(device.output()) % 16;
            if (B_mod != B_offset * sizeof(float) || C_mod != C_offset * sizeof(float))
                fail("device allocation did not provide expected offset alignment");
            run_case(device, d);
            std::printf("PASS alignment_probe N=%d B_mod16=%zu C_mod16=%zu "
                        "output_guards_relative_to_shifted_C=1\n", N, B_mod, C_mod);
            }
        }
    }
    std::puts("PASS alignment_probes cases=90 (all B/C modulo16 float offsets except both-zero; N=4/40/128/260/384/516)");
}

void run_stream_probes(int N_A = 65, int N_B = 33) {
    std::printf("STREAM_PROBES N_A=%d N_B=%d\n", N_A, N_B);
    Dataset old_a = make_case("stream_old_A_N" + std::to_string(N_A), 37, 43, N_A, 2, kSeed + 3001);
    Dataset new_a = make_case("stream_new_A_N" + std::to_string(N_A), 37, 43, N_A, 5, kSeed + 3002);
    Dataset old_b = make_case("stream_old_B_N" + std::to_string(N_B), 43, 29, N_B, 2, kSeed + 3011);
    Dataset new_b = make_case("stream_new_B_N" + std::to_string(N_B), 43, 29, N_B, 5, kSeed + 3012);
    DeviceBuffers a({old_a, new_a}), b({old_b, new_b});
    run_case(a, old_a); run_case(b, old_b); // Initialized, valid inputs and warmed candidate.
    auto ref_a = cpu_reference(new_a), ref_b = cpu_reference(new_b);
    for (int round = 0; round < 4; ++round) {
        // Pinned H2D sources keep this queue truly asynchronous. Old input is valid
        // even if a broken candidate reads it before this stream's dependency.
        a.delay(); a.upload(new_a); a.poison(ref_a.size()); a.launch(new_a, a.stream);
        require_correct(new_a, a.collect(ref_a), "delayed-nondefault-stream");
        b.delay(); b.upload(new_b); b.poison(ref_b.size()); b.launch(new_b, b.stream);
        require_correct(new_b, b.collect(ref_b), "delayed-nondefault-stream");
    }
    std::printf("PASS delayed_nondefault_stream_dependency rounds=4 N_A=%d N_B=%d\n", N_A, N_B);
    for (int round = 0; round < 8; ++round) {
        const Dataset& da = round % 2 ? old_a : new_a;
        const Dataset& db = round % 2 ? new_b : old_b;
        a.upload(da); a.poison(output_count(da));
        b.upload(db); b.poison(output_count(db));
        // Both independent launches are submitted before either stream is waited.
        if (round % 2) { b.launch(db, b.stream); a.launch(da, a.stream); }
        else { a.launch(da, a.stream); b.launch(db, b.stream); }
        require_correct(da, a.collect(cpu_reference(da)), "two-independent-streams");
        require_correct(db, b.collect(cpu_reference(db)), "two-independent-streams");
    }
    std::printf("PASS two_independent_nondefault_streams rounds=8 N_A=%d N_B=%d; "
                "probe, not proof of every schedule\n", N_A, N_B);
    // Also cover callers which request the default stream explicitly.
    a.upload(new_a); a.poison(ref_a.size()); HIP_CHECK(hipStreamSynchronize(a.stream));
    a.launch(new_a, nullptr); HIP_CHECK(hipStreamSynchronize(nullptr));
    require_correct(new_a, a.collect(ref_a), "default-stream");
    std::printf("PASS default_stream N_A=%d N_B=%d\n", N_A, N_B);
}

struct Events {
    hipEvent_t start, end;
    Events() { HIP_CHECK(hipEventCreate(&start)); HIP_CHECK(hipEventCreate(&end)); }
    ~Events() { HIP_CHECK(hipEventDestroy(start)); HIP_CHECK(hipEventDestroy(end)); }
};

void time_static(DeviceBuffers& device, const Dataset& d, int iterations) {
    auto reference = cpu_reference(d);
    device.upload(d); device.poison(reference.size());
    for (int i = 0; i < 5; ++i) device.launch(d, device.stream);
    HIP_CHECK(hipStreamSynchronize(device.stream));
    require_correct(d, device.collect(reference), "timing-warmup");
    Events events;
    auto wall_start = std::chrono::steady_clock::now();
    HIP_CHECK(hipEventRecord(events.start, device.stream));
    for (int i = 0; i < iterations; ++i) device.launch(d, device.stream);
    HIP_CHECK(hipEventRecord(events.end, device.stream));
    HIP_CHECK(hipEventSynchronize(events.end));
    auto wall_end = std::chrono::steady_clock::now();
    HIP_CHECK(hipGetLastError());
    float elapsed_ms = 0; HIP_CHECK(hipEventElapsedTime(&elapsed_ms, events.start, events.end));
    require_correct(d, device.collect(reference), "timing-output");
    double event_us = double(elapsed_ms) * 1000.0 / iterations;
    double batch_wall_us = std::chrono::duration<double, std::micro>(wall_end - wall_start).count() / iterations;
    // Serial call + wait measurements explicitly include host dispatch, scratch
    // initialization/transform calls performed inside ns_spmm, and execution wait.
    double serial_wall_us = 0;
    for (int i = 0; i < iterations; ++i) {
        auto start = std::chrono::steady_clock::now();
        device.launch(d, device.stream); HIP_CHECK(hipStreamSynchronize(device.stream));
        serial_wall_us += std::chrono::duration<double, std::micro>(std::chrono::steady_clock::now() - start).count();
    }
    require_correct(d, device.collect(reference), "serial-wall-output");
    std::printf("TIMING_STATIC case=%s M=%d K=%d N=%d nnz=%zu iters=%d "
                "event_us=%.9f batch_call_wait_wall_us=%.9f serial_call_wait_wall_us=%.9f\n",
                d.name.c_str(), d.M, d.K, d.N, d.ci.size(), iterations, event_us,
                batch_wall_us, serial_wall_us / iterations);
}

void time_dynamic(const std::vector<Dataset>& frames, int repeats) {
    DeviceBuffers device(frames); Events events;
    // Warm only the first frame. All updates to structure and content are still
    // submitted before each measured call; no preprocessing/output cache is accepted.
    device.upload(frames.front()); device.poison(output_count(frames.front()));
    for (int i = 0; i < 5; ++i) device.launch(frames.front(), device.stream);
    HIP_CHECK(hipStreamSynchronize(device.stream));
    for (int repeat = 0; repeat < repeats; ++repeat)
        for (size_t frame = 0; frame < frames.size(); ++frame) {
            const auto& d = frames[frame]; auto reference = cpu_reference(d);
            device.upload(d); device.poison(reference.size());
            HIP_CHECK(hipStreamSynchronize(device.stream)); // External H2D is not operator cost.
            auto wall_start = std::chrono::steady_clock::now();
            HIP_CHECK(hipEventRecord(events.start, device.stream));
            device.launch(d, device.stream);
            HIP_CHECK(hipEventRecord(events.end, device.stream));
            HIP_CHECK(hipEventSynchronize(events.end));
            auto wall_end = std::chrono::steady_clock::now();
            HIP_CHECK(hipGetLastError());
            float elapsed_ms = 0; HIP_CHECK(hipEventElapsedTime(&elapsed_ms, events.start, events.end));
            require_correct(d, device.collect(reference), "dynamic-timing-per-frame");
            // A second independent call measures precisely launch + stream wait,
            // without event API overhead. Input preparation and poisoning remain
            // outside the timed region; both timed calls get full output checks.
            device.poison(reference.size(), -23456.5f);
            HIP_CHECK(hipStreamSynchronize(device.stream));
            auto serial_start = std::chrono::steady_clock::now();
            device.launch(d, device.stream);
            HIP_CHECK(hipStreamSynchronize(device.stream));
            auto serial_end = std::chrono::steady_clock::now();
            require_correct(d, device.collect(reference), "dynamic-serial-wall-per-frame");
            std::printf("TIMING_DYNAMIC repeat=%d frame=%zu case=%s nnz=%zu event_us=%.9f "
                        "instrumented_call_wait_wall_us=%.9f serial_call_wait_wall_us=%.9f\n",
                        repeat, frame, d.name.c_str(), d.ci.size(),
                        double(elapsed_ms) * 1000.0,
                        std::chrono::duration<double, std::micro>(wall_end - wall_start).count(),
                        std::chrono::duration<double, std::micro>(serial_end - serial_start).count());
        }
}
} // namespace

int main(int argc, char** argv) {
    bool timing = false, selftest_only = false;
    int iterations = 200, dynamic_repeats = 3;
    std::vector<std::string> dataset_paths;
    std::string dynamic_dir;
    for (int arg = 1; arg < argc; ++arg) {
        std::string option = argv[arg];
        if (option == "--timing") timing = true;
        else if (option == "--checker-selftest-only") selftest_only = true;
        else if ((option == "--iters" || option == "--dynamic-repeats" ||
                  option == "--dataset" || option == "--dynamic-dir") && arg + 1 < argc) {
            std::string value = argv[++arg];
            if (option == "--dataset") dataset_paths.push_back(value);
            else if (option == "--dynamic-dir") dynamic_dir = value;
            else {
                char* end = nullptr; long count = std::strtol(value.c_str(), &end, 10);
                if (!end || *end || count < 1 || count > 1000000) fail("invalid positive iteration count");
                if (option == "--iters") iterations = int(count); else dynamic_repeats = int(count);
            }
        } else if (option == "--help") {
            std::puts("Usage: validate_spmm [--checker-selftest-only] [--dataset FILE ...]\n"
                      "  [--dynamic-dir DIR] [--timing] [--iters 200] [--dynamic-repeats 3]\n"
                      "No dataset arguments: fixed-seed synthetic suite + synthetic dynamic + stream probes.\n"
                      "Dataset arguments: validate/time selected files; dynamic-dir reuses the same buffers.");
            return 0;
        } else fail("unknown/missing option: " + option);
    }
    checker_selftest(); if (selftest_only) return 0;
    int device_count = 0; HIP_CHECK(hipGetDeviceCount(&device_count));
    if (device_count == 0) fail("no HIP device");
    int device_id = 0; HIP_CHECK(hipGetDevice(&device_id));
    hipDeviceProp_t properties{}; HIP_CHECK(hipGetDeviceProperties(&properties, device_id));
    std::printf("DEVICE name=%s warpSize=%d seed=%u atol=%.9g rtol=%.9g\n",
                properties.name, properties.warpSize, kSeed, kAtol, kRtol);
    std::vector<Dataset> cases;
    for (const auto& path : dataset_paths) cases.push_back(load_dataset(path));
    const bool default_suite = dataset_paths.empty() && dynamic_dir.empty();
    if (default_suite) cases = synthetic_cases();
    if (!cases.empty()) {
        DeviceBuffers device(cases);
        for (const auto& d : cases) run_case(device, d);
        if (timing) for (const auto& d : cases) time_static(device, d, iterations);
    }
    std::vector<Dataset> frames;
    if (!dynamic_dir.empty()) {
        std::vector<std::string> paths;
        for (const auto& entry : std::filesystem::directory_iterator(dynamic_dir))
            if (entry.is_regular_file() && entry.path().extension() == ".bin") paths.push_back(entry.path().string());
        std::sort(paths.begin(), paths.end());
        if (paths.empty()) fail("dynamic directory has no .bin files");
        for (const auto& path : paths) frames.push_back(load_dataset(path));
    } else if (default_suite) frames = dynamic_cases();
    if (!frames.empty()) {
        run_same_address_dynamic(frames);
        if (timing) time_dynamic(frames, dynamic_repeats);
    }
    if (default_suite) {
        run_alignment_probes(); run_stream_probes(65, 33); run_stream_probes(64, 40); run_stream_probes(512, 777); run_stream_probes(260, 516);
    }
    HIP_CHECK(hipDeviceSynchronize()); HIP_CHECK(hipGetLastError());
    std::printf("VALIDATION_PASS static_cases=%zu dynamic_frames=%zu default_suite=%d\n",
                cases.size(), frames.size(), int(default_suite));
    return 0;
}

#undef main
// New fixtures and execution gates only: the operator is not reproduced here.
namespace {
constexpr const char* RowpairSchema = "rowpair_transition_gate_v1";

Dataset rowpair_fixture(const std::string& name, int M, int N, int degree,
                        int mode, int frame = 0) {
    Dataset d; d.name=name; d.M=M; d.N=N; d.K=61; d.rp.push_back(0);
    const int H=((M+3)/4)*2; // Fixture dimensions are bounded to M<=65.
    for(int row=0;row<M;++row) {
        int count=degree;
        if(mode==5 && row%2) count=degree ? degree-1 : 1;
        if(mode==6) count=0;
        if(mode==7) count=row<std::max(1,M/4)?std::max(4099,degree):row%3;
        if(mode==8) count=row==M-1?std::max(4099,degree):row%3;
        if(mode==10 && row<H) count=3;
        const int begin=int(d.ci.size());
        for(int p=0;p<count;++p) {
            int column=mode==0 ? (count?int(int64_t(p)*d.K/count):0)
                              : ((row/2)*13+p*17)%d.K;
            if(mode==12) column=0;
            if(mode==2 && row%2 && p==0) column=(column+1)%d.K;
            if(mode==3 && row%2 && count>=8 && p==count-4) column=(column+1)%d.K;
            if(mode==4 && row%2 && count>=5 && p==count-1) column=(column+1)%d.K;
            if(mode==9 && row>=H && row%2 && p==2) column=(column+1)%d.K;
            d.ci.push_back(column);
            if(mode==12) {
                const float cancellation[]={1024.f,0.03125f,-1024.f,0.0625f};
                d.val.push_back(cancellation[p%4]*(1.f+float(row%4)/16.f));
            } else d.val.push_back(float((row*7+p*3+frame*11)%17-8)/32.f);
        }
        if(int(d.ci.size())-begin!=count) fail("rowpair fixture count");
        d.rp.push_back(int(d.ci.size()));
    }
    d.B.resize(size_t(d.K)*N);
    for(int k=0;k<d.K;++k)for(int n=0;n<N;++n)
        d.B[size_t(k)*N+n]=mode==12?1.f:float((k*13+n*7+frame*5)%33-16)/16.f;
    validate_input(d);return d;
}

std::vector<Dataset> rowpair_static_cases() {
    std::vector<Dataset> v;
    auto add=[&](const std::string& category,int M,int N,int degree,int mode) {
        v.push_back(rowpair_fixture("rp_"+category+"_M"+std::to_string(M)+"_N"+
            std::to_string(N)+"_D"+std::to_string(degree)+"_P"+std::to_string(mode),
            M,N,degree,mode));
    };
    for(int M=0;M<=17;++M)for(int N:{128,132,256})add("tail",M,N,13,1);
    for(int M:{31,32,33,63,64,65})add("half",M,252,17,0);
    for(int M:{9,17})for(int mode:{2,3,4,5,6,9,10,12})add("structure",M,132,13,mode);
    for(int degree:{0,1,2,3,4,5,6,7,8,9,15,16,17,31,32,33,127,128,129,511})
        for(int mode:{1,4})add("degree",17,256,degree,mode);
    for(int N:{124,127,128,129,132,252,255,256,257,260})
        for(int mode:{1,4})add("dispatch",9,N,13,mode);
    add("clustered",17,128,4099,7);add("isolated_tail",9,132,16387,8);
    add("cancellation",9,256,4099,12);add("late_upper",33,132,1025,9);
    if(v.size()!=140)fail("rowpair static fixture cardinality changed");
    return v;
}

std::vector<Dataset> rowpair_frames(int M,int N) {
    const int modes[]={1,2,3,4,9,5,6,7,1,10,12,1};
    std::vector<Dataset> v;
    for(int f=0;f<12;++f)v.push_back(rowpair_fixture("rp_dynamic_M"+std::to_string(M)+
       "_N"+std::to_string(N)+"_F"+std::to_string(f)+"_P"+std::to_string(modes[f]),
       M,N,13,modes[f],f+1));
    return v;
}

void rowpair_inputs_unchanged(DeviceBuffers& dev,const Dataset& d) {
    HIP_CHECK(hipMemcpyAsync(dev.host_rp,dev.rp,d.rp.size()*sizeof(int),hipMemcpyDeviceToHost,dev.stream));
    if(!d.ci.empty()) {
        HIP_CHECK(hipMemcpyAsync(dev.host_ci,dev.ci,d.ci.size()*sizeof(int),hipMemcpyDeviceToHost,dev.stream));
        HIP_CHECK(hipMemcpyAsync(dev.host_val,dev.val,d.val.size()*sizeof(float),hipMemcpyDeviceToHost,dev.stream));
    }
    if(!d.B.empty())HIP_CHECK(hipMemcpyAsync(dev.host_B,dev.B,d.B.size()*sizeof(float),hipMemcpyDeviceToHost,dev.stream));
    HIP_CHECK(hipStreamSynchronize(dev.stream));
    if(std::memcmp(dev.host_rp,d.rp.data(),d.rp.size()*sizeof(int)) ||
       (!d.ci.empty() && (std::memcmp(dev.host_ci,d.ci.data(),d.ci.size()*sizeof(int)) ||
                          std::memcmp(dev.host_val,d.val.data(),d.val.size()*sizeof(float)))) ||
       (!d.B.empty() && std::memcmp(dev.host_B,d.B.data(),d.B.size()*sizeof(float))))
        fail("rowpair implementation modified immutable input: "+d.name);
}

void rowpair_dynamic(const std::vector<Dataset>& frames) {
    DeviceBuffers dev(frames);
    const uintptr_t identity[]={uintptr_t(dev.rp),uintptr_t(dev.ci),uintptr_t(dev.val),
                                uintptr_t(dev.B),uintptr_t(dev.output())};
    for(size_t f=0;f<frames.size();++f) {
        const auto& d=frames[f];auto ref=cpu_reference(d);
        const uintptr_t now[]={uintptr_t(dev.rp),uintptr_t(dev.ci),uintptr_t(dev.val),
                              uintptr_t(dev.B),uintptr_t(dev.output())};
        if(std::memcmp(identity,now,sizeof(identity)))fail("dynamic device addresses changed");
        dev.upload(d);dev.poison(ref.size(),f%2?-23456.5f:kPayloadValue);
        dev.launch(d,dev.stream);const auto result=dev.collect(ref);
        require_correct(d,result,"rowpair-first-after-structure-update");
        dev.launch(d,dev.stream);
        require_correct(d,dev.collect(ref),"rowpair-repeat-without-reset");
        rowpair_inputs_unchanged(dev,d);
        std::printf("ROWPAIR_DYNAMIC_PASS frame=%zu case=%s M=%d N=%d nnz=%zu addresses_unchanged=1 finite_guard=1 input_unchanged=1 max_error=%.12g tolerance=%.12g\n",
                    f,d.name.c_str(),d.M,d.N,d.ci.size(),result.max_error,result.tolerance);
    }
    std::printf("ROWPAIR_SEQUENCE_PASS M=%d N=%d frames=%zu same_device_pointers=1\n",
                frames.front().M,frames.front().N,frames.size());
}

void rowpair_alignment() {
    size_t count=0;
    for(int N:{127,128,132,256,257}) {
        const auto d=rowpair_fixture("rp_alignment_N"+std::to_string(N),17,N,13,1);
        for(size_t bo=0;bo<4;++bo)for(size_t co=0;co<4;++co) {
            DeviceBuffers dev({d},bo,co);
            if(uintptr_t(dev.B)%16!=bo*4 || uintptr_t(dev.output())%16!=co*4)
                fail("unexpected B/C offset alignment");
            run_case(dev,d);rowpair_inputs_unchanged(dev,d);++count;
            std::printf("ROWPAIR_OFFSET_PASS N=%d B_mod16=%zu C_mod16=%zu finite_guard=1 input_unchanged=1\n",N,bo*4,co*4);
        }
    }
    if(count!=80)fail("rowpair offset cardinality");
}

void rowpair_streams(const std::vector<Dataset>& af,const std::vector<Dataset>& bf) {
    DeviceBuffers a(af),b(bf);
    run_case(a,af[0]);run_case(b,bf[0]);
    for(int round=0;round<8;++round) {
        const auto& da=af[size_t(round+1)%af.size()];
        const auto& db=bf[size_t(round*3+2)%bf.size()];
        auto ra=cpu_reference(da),rb=cpu_reference(db);
        // Delay then replace CSR/B/dirty C on each nonblocking caller stream.
        // Both independent launches are submitted before either is collected.
        a.delay();a.upload(da);a.poison(ra.size());
        b.delay();b.upload(db);b.poison(rb.size());
        if(round%2){b.launch(db,b.stream);a.launch(da,a.stream);}
        else {a.launch(da,a.stream);b.launch(db,b.stream);}
        require_correct(da,a.collect(ra),"rowpair-delayed-dual-stream-A");
        require_correct(db,b.collect(rb),"rowpair-delayed-dual-stream-B");
        rowpair_inputs_unchanged(a,da);rowpair_inputs_unchanged(b,db);
        std::printf("ROWPAIR_STREAM_PAIR_PASS round=%d N_A=%d N_B=%d delayed=1 independent_buffers=1\n",round,da.N,db.N);
    }
    const auto& d=af.back();auto ref=cpu_reference(d);
    a.upload(d);a.poison(ref.size());HIP_CHECK(hipStreamSynchronize(a.stream));
    a.launch(d,nullptr);HIP_CHECK(hipStreamSynchronize(nullptr));
    require_correct(d,a.collect(ref),"rowpair-explicit-default-stream");
    rowpair_inputs_unchanged(a,d);
    std::puts("ROWPAIR_DEFAULT_STREAM_PASS");
}
} // namespace

int main(int argc,char** argv) {
    bool describe=false,checker_only=false;
    for(int i=1;i<argc;++i) {
        const std::string arg=argv[i];
        if(arg=="--describe-only")describe=true;
        else if(arg=="--checker-selftest-only")checker_only=true;
        else fail("unknown rowpair validator option: "+arg);
    }
    checker_selftest();if(checker_only){std::puts("ROWPAIR_CHECKER_SELFTEST_PASS controls=6");return 0;}
    const auto cases=rowpair_static_cases();const auto af=rowpair_frames(9,132),bf=rowpair_frames(17,256);
    if(describe) {
        size_t refs=0;
        for(const auto* panel:{&cases,&af,&bf})for(const auto& d:*panel) {
            validate_input(d);const auto ref=cpu_reference(d);
            for(float x:ref)if(!std::isfinite(x))fail("nonfinite local CPU fixture reference");
            ++refs;
            std::printf("ROWPAIR_FIXTURE case=%s M=%d K=%d N=%d nnz=%zu\n",d.name.c_str(),d.M,d.K,d.N,d.ci.size());
        }
        std::printf("ROWPAIR_DESCRIBE_PASS schema=%s static=140 dynamic=24 offset=80 stream_pairs=8 default=1 cpu_references=%zu GPU_executed=0\n",RowpairSchema,refs);
        return 0;
    }
    int devices=0;HIP_CHECK(hipGetDeviceCount(&devices));if(devices<1)fail("no HIP device");
    DeviceBuffers dev(cases);
    for(const auto& d:cases){run_case(dev,d);rowpair_inputs_unchanged(dev,d);}
    rowpair_dynamic(af);rowpair_dynamic(bf);rowpair_alignment();rowpair_streams(af,bf);
    HIP_CHECK(hipDeviceSynchronize());HIP_CHECK(hipGetLastError());
    std::printf("ROWPAIR_VALIDATION_PASS schema=%s static=140 dynamic=24 offset=80 stream_pairs=8 default=1 finite_guard=1 input_unchanged=1\n",RowpairSchema);
    return 0;
}
