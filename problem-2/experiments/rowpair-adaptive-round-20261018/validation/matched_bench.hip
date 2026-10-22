// Independent qualification timing mode. The frozen evaluator is included
// unchanged; only this executable's main and allocation/postcheck wrapper differ.
#define main frozen_public_evaluator_main
#include "test_spmm.hip"
#undef main

#include <algorithm>
#include <cerrno>
#include <iomanip>
#include <iostream>
#include <limits>
#include <sstream>

namespace {
constexpr size_t GuardFloats = 4; // C offset = 16 bytes, preserving float4 alignment.
constexpr uint32_t DirtyBits = 0x7fc12345u;

std::string json_quote(const std::string& text) {
    std::ostringstream out;
    out << '"';
    for (unsigned char ch : text) {
        switch (ch) {
            case '"': out << "\\\""; break;
            case '\\': out << "\\\\"; break;
            case '\b': out << "\\b"; break;
            case '\f': out << "\\f"; break;
            case '\n': out << "\\n"; break;
            case '\r': out << "\\r"; break;
            case '\t': out << "\\t"; break;
            default:
                if (ch < 0x20) {
                    out << "\\u" << std::hex << std::setw(4)
                        << std::setfill('0') << unsigned(ch) << std::dec;
                } else {
                    out << char(ch);
                }
        }
    }
    out << '"';
    return out.str();
}

uint32_t bits_of(float value) {
    uint32_t bits;
    std::memcpy(&bits, &value, sizeof(bits));
    return bits;
}

float float_of(uint32_t bits) {
    float value;
    std::memcpy(&value, &bits, sizeof(value));
    return value;
}

uint32_t guard_bits(bool suffix, size_t index) {
    return (suffix ? 0x4c135790u : 0x4b2468a0u) + uint32_t(index);
}

struct MatchedResult {
    double milliseconds = 0;
    double max_error = 0;
    double reference_norm = 0;
    bool finite = true;
    bool guards = true;
    bool pass = false;
};

MatchedResult run_matched(const Dataset& ds, int iters) {
    MatchedResult result;
    std::vector<float> reference;
    // Reuse exactly the frozen evaluator's double-sum then float reference.
    cpu_ref(ds.M, ds.N, ds.K, ds.row_ptr, ds.col_idx, ds.values, ds.B, reference);
    const size_t elements = reference.size();
    if (elements > std::numeric_limits<size_t>::max() / sizeof(float) - 2 * GuardFloats)
        return result;

    int *d_rp = nullptr, *d_ci = nullptr;
    float *d_values = nullptr, *d_B = nullptr, *d_storage = nullptr;
    check(hipMalloc(&d_rp, std::max(size_t(1), ds.row_ptr.size()) * sizeof(int)), "matched malloc rp");
    check(hipMalloc(&d_ci, std::max(size_t(1), ds.col_idx.size()) * sizeof(int)), "matched malloc ci");
    check(hipMalloc(&d_values, std::max(size_t(1), ds.values.size()) * sizeof(float)), "matched malloc values");
    check(hipMalloc(&d_B, std::max(size_t(1), ds.B.size()) * sizeof(float)), "matched malloc B");
    check(hipMalloc(&d_storage, (elements + 2 * GuardFloats) * sizeof(float)), "matched malloc guarded C");
    check(hipMemcpy(d_rp, ds.row_ptr.data(), ds.row_ptr.size() * sizeof(int), hipMemcpyHostToDevice), "matched copy rp");
    if (!ds.col_idx.empty())
        check(hipMemcpy(d_ci, ds.col_idx.data(), ds.col_idx.size() * sizeof(int), hipMemcpyHostToDevice), "matched copy ci");
    if (!ds.values.empty())
        check(hipMemcpy(d_values, ds.values.data(), ds.values.size() * sizeof(float), hipMemcpyHostToDevice), "matched copy values");
    if (!ds.B.empty())
        check(hipMemcpy(d_B, ds.B.data(), ds.B.size() * sizeof(float), hipMemcpyHostToDevice), "matched copy B");

    std::vector<float> storage(elements + 2 * GuardFloats, float_of(DirtyBits));
    for (size_t q = 0; q < GuardFloats; ++q) {
        storage[q] = float_of(guard_bits(false, q));
        storage[GuardFloats + elements + q] = float_of(guard_bits(true, q));
    }
    check(hipMemcpy(d_storage, storage.data(), storage.size() * sizeof(float), hipMemcpyHostToDevice), "matched initialize dirty guarded C");
    float* d_C = d_storage + GuardFloats;

    // This is the frozen routine, including its five warmups, device sync,
    // default-stream HIP events and iters complete calls to launch_ns/ns_spmm.
    // No launch_baseline or run_bench invocation occurs in this main's path.
    result.milliseconds = time_ms(launch_ns, ds.M, ds.N, ds.K,
                                 d_rp, d_ci, d_values, d_B, d_C, iters);
    check(hipGetLastError(), "matched last launch error");
    check(hipMemcpy(storage.data(), d_storage, storage.size() * sizeof(float), hipMemcpyDeviceToHost), "matched copy timed guarded C");

    for (size_t q = 0; q < GuardFloats; ++q) {
        result.guards &= bits_of(storage[q]) == guard_bits(false, q);
        result.guards &= bits_of(storage[GuardFloats + elements + q]) == guard_bits(true, q);
    }
    for (size_t q = 0; q < elements; ++q) {
        const float actual = storage[GuardFloats + q];
        const float expected = reference[q];
        if (!std::isfinite(actual) || !std::isfinite(expected)) {
            result.finite = false;
            continue;
        }
        result.max_error = std::max(result.max_error,
                                   std::fabs(double(actual) - double(expected)));
        result.reference_norm = std::max(result.reference_norm, std::fabs(double(expected)));
    }
    // Same global tolerance as run_correct, with explicit finite/guard gates.
    result.pass = result.finite && result.guards
        && std::isfinite(result.milliseconds) && result.milliseconds > 0
        && result.max_error <= 1e-3 + 1e-4 * result.reference_norm;

    check(hipFree(d_rp), "matched free rp");
    check(hipFree(d_ci), "matched free ci");
    check(hipFree(d_values), "matched free values");
    check(hipFree(d_B), "matched free B");
    check(hipFree(d_storage), "matched free C");
    return result;
}
} // namespace

int main(int argc, char** argv) {
    if (argc < 3) {
        std::cerr << "usage: matched_bench iters dataset.bin [dataset.bin ...]\n";
        return 2;
    }
    errno = 0;
    char* end = nullptr;
    const long parsed = std::strtol(argv[1], &end, 10);
    if (errno || end == argv[1] || *end || parsed < 1 || parsed > 1000000) return 2;
    const int iters = int(parsed);
    std::cout << std::setprecision(12);
    std::cout << "MATCHED_MODE {\"mode\":\"matched_ns_only_event_v1\","
              << "\"warmups\":5,\"caller_stream\":0,\"output_offset_bytes\":16,"
              << "\"guard_floats_each_end\":4,\"naive_baseline_timed\":false}\n" << std::flush;
    for (int i = 2; i < argc; ++i) {
        Dataset ds;
        if (!load_dataset(argv[i], ds)) return 3;
        if (ds.M <= 0 || ds.N <= 0 || ds.K < 0) return 3;
        const CorrectResult original = run_correct(ds);
        std::cout << "MATCHED_PRECHECK {\"file\":" << json_quote(argv[i])
                  << ",\"pass\":" << (original.pass ? "true" : "false") << "}\n" << std::flush;
        if (!original.pass) {
            std::cerr << "MATCHED_FAIL phase=original_correctness file=" << json_quote(argv[i]) << '\n';
            return 4;
        }
        const MatchedResult measured = run_matched(ds, iters);
        std::cout << "MATCHED_POSTCHECK {\"file\":" << json_quote(argv[i])
                  << ",\"finite\":" << (measured.finite ? "true" : "false")
                  << ",\"guards\":" << (measured.guards ? "true" : "false")
                  << ",\"max_error\":" << measured.max_error
                  << ",\"reference_norm\":" << measured.reference_norm
                  << ",\"tolerance\":" << 1e-3 + 1e-4 * measured.reference_norm
                  << ",\"pass\":" << (measured.pass ? "true" : "false") << "}\n" << std::flush;
        if (!measured.pass) return 5;
        const double flops = 2.0 * double(ds.nnz) * double(ds.N);
        const double gflops = flops / (measured.milliseconds * 1e6);
        std::cout << "PRECISION {\"file\":" << json_quote(argv[i])
                  << ",\"iters\":" << iters
                  << ",\"candidate_ms\":" << measured.milliseconds
                  << ",\"baseline_ms\":null,\"speedup\":null"
                  << ",\"gflops\":" << gflops
                  << ",\"mode\":\"matched_ns_only_event_v1\"}\n" << std::flush;
    }
    std::cout << "MATCHED_ALL_DATASETS_PASSED\n" << std::flush;
    return 0;
}
