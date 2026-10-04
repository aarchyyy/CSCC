// Fresh-process first ns_spmm call and serial steady calls, independently checked.
// The unchanged evaluator supplies Dataset/load_dataset/cpu_ref only. Its GPU
// correctness/benchmark helpers and naive kernel are never invoked here.
#define main frozen_evaluator_main
#include "test_spmm.hip"
#undef main

#include <algorithm>
#include <iomanip>
#include <iostream>
#include <limits>
#include <stdexcept>

namespace cold_probe {
using Clock = std::chrono::steady_clock;
constexpr size_t GuardFloats = 64;
constexpr float GuardValue = -9.87654321e20f;
constexpr int Warmup = 5;
constexpr int Iterations = 200;

static double elapsed_us(Clock::time_point a, Clock::time_point b) {
    return std::chrono::duration<double, std::micro>(b - a).count();
}

static void require(bool ok, const char* message) {
    if (!ok) throw std::runtime_error(message);
}

static size_t product(int a, int b) {
    require(a >= 0 && b >= 0, "negative dataset shape");
    require(b == 0 || size_t(a) <= std::numeric_limits<size_t>::max() / size_t(b),
            "shape product overflow");
    return size_t(a) * size_t(b);
}

static std::string json_string(const std::string& value) {
    std::string out = "\"";
    for (unsigned char c : value) {
        if (c == '\\' || c == '"') { out += '\\'; out += char(c); }
        else if (c == '\n') out += "\\n";
        else if (c == '\r') out += "\\r";
        else if (c == '\t') out += "\\t";
        else if (c < 32) {
            const char* hex = "0123456789abcdef";
            out += "\\u00"; out += hex[c >> 4]; out += hex[c & 15];
        } else out += char(c);
    }
    out += '"';
    return out;
}

struct Validation {
    double max_error = 0.0;
    double reference_norm = 0.0;
    double tolerance = 0.0;
};

static Validation validate(const std::vector<float>& got,
                           const std::vector<float>& reference) {
    require(got.size() == reference.size() + 2 * GuardFloats, "C allocation mismatch");
    for (size_t i = 0; i < GuardFloats; ++i) {
        require(got[i] == GuardValue, "C prefix guard changed");
        require(got[GuardFloats + reference.size() + i] == GuardValue,
                "C suffix guard changed");
    }
    Validation result;
    for (size_t i = 0; i < reference.size(); ++i) {
        require(std::isfinite(reference[i]), "nonfinite CPU reference");
        require(std::isfinite(got[GuardFloats + i]), "nonfinite or unwritten C");
        result.max_error = std::max(result.max_error,
            std::fabs(double(got[GuardFloats + i]) - double(reference[i])));
        result.reference_norm = std::max(result.reference_norm, std::fabs(double(reference[i])));
    }
    result.tolerance = 1e-3 + 1e-4 * result.reference_norm;
    require(result.max_error <= result.tolerance, "C exceeds original global infinity tolerance");
    return result;
}

static void record_call(const char* tag, int iteration, double duration,
                        const Validation& result) {
    std::cout << tag << " {\"iteration\":" << iteration
              << ",\"call_wait_us\":" << duration
              << ",\"finite\":true,\"guards\":true,\"max_abs_error\":" << result.max_error
              << ",\"reference_inf\":" << result.reference_norm
              << ",\"tolerance\":" << result.tolerance << "}\n";
}

static int run(const std::string& path) {
    // Host input loading/reference occur before any explicit HIP runtime API.
    const auto input_start = Clock::now();
    Dataset ds;
    require(load_dataset(path, ds), "failed to load dataset");
    const size_t output_count = product(ds.M, ds.N);
    require(ds.K >= 0 && ds.nnz >= 0, "negative K/nnz");
    require(ds.row_ptr.size() == size_t(ds.M) + 1 &&
            ds.col_idx.size() == size_t(ds.nnz) && ds.values.size() == size_t(ds.nnz) &&
            ds.B.size() == product(ds.K, ds.N), "dataset vector sizes mismatch");
    require(!ds.row_ptr.empty() && ds.row_ptr.front() == 0 &&
            ds.row_ptr.back() == ds.nnz, "invalid CSR endpoint");
    for (size_t i = 1; i < ds.row_ptr.size(); ++i)
        require(ds.row_ptr[i] >= ds.row_ptr[i - 1], "nonmonotone row_ptr");
    for (int column : ds.col_idx) require(column >= 0 && column < ds.K, "invalid CSR column");
    std::vector<float> reference;
    cpu_ref(ds.M, ds.N, ds.K, ds.row_ptr, ds.col_idx, ds.values, ds.B, reference);
    require(reference.size() == output_count, "reference shape mismatch");
    const auto input_end = Clock::now();

    require(output_count <= (std::numeric_limits<size_t>::max() / sizeof(float)) - 2 * GuardFloats,
            "guarded C allocation overflow");
    std::vector<float> dirty(output_count + 2 * GuardFloats, GuardValue);
    std::fill(dirty.begin() + GuardFloats, dirty.begin() + GuardFloats + output_count,
              std::numeric_limits<float>::quiet_NaN());
    std::vector<float> got(dirty.size());

    // Explicit runtime/stream phase; no ns_spmm or other GPU kernel launch.
    const auto runtime_start = Clock::now();
    check(hipInit(0), "hipInit");
    check(hipSetDevice(0), "hipSetDevice");
    hipStream_t stream;
    check(hipStreamCreateWithFlags(&stream, hipStreamNonBlocking), "create nondefault stream");
    check(hipStreamSynchronize(stream), "runtime stream sync");
    const auto runtime_end = Clock::now();

    int *d_rp = nullptr, *d_ci = nullptr;
    float *d_value = nullptr, *d_B = nullptr, *d_guarded_C = nullptr;
    const auto allocation_start = Clock::now();
    check(hipMalloc(&d_rp, sizeof(int) * ds.row_ptr.size()), "allocate row_ptr");
    check(hipMalloc(&d_ci, sizeof(int) * std::max<size_t>(1, ds.col_idx.size())), "allocate col_idx");
    check(hipMalloc(&d_value, sizeof(float) * std::max<size_t>(1, ds.values.size())), "allocate values");
    check(hipMalloc(&d_B, sizeof(float) * std::max<size_t>(1, ds.B.size())), "allocate B");
    check(hipMalloc(&d_guarded_C, sizeof(float) * dirty.size()), "allocate guarded C");
    const auto allocation_end = Clock::now();
    float* d_C = d_guarded_C + GuardFloats;

    const auto upload_start = Clock::now();
    check(hipMemcpyAsync(d_rp, ds.row_ptr.data(), sizeof(int) * ds.row_ptr.size(),
                         hipMemcpyHostToDevice, stream), "upload row_ptr");
    if (!ds.col_idx.empty())
        check(hipMemcpyAsync(d_ci, ds.col_idx.data(), sizeof(int) * ds.col_idx.size(),
                             hipMemcpyHostToDevice, stream), "upload col_idx");
    if (!ds.values.empty())
        check(hipMemcpyAsync(d_value, ds.values.data(), sizeof(float) * ds.values.size(),
                             hipMemcpyHostToDevice, stream), "upload values");
    if (!ds.B.empty())
        check(hipMemcpyAsync(d_B, ds.B.data(), sizeof(float) * ds.B.size(),
                             hipMemcpyHostToDevice, stream), "upload B");
    check(hipMemcpyAsync(d_guarded_C, dirty.data(), sizeof(float) * dirty.size(),
                         hipMemcpyHostToDevice, stream), "upload dirty guarded C");
    check(hipStreamSynchronize(stream), "external preparation sync");
    const auto upload_end = Clock::now();

    auto call_wait = [&]() {
        const auto start = Clock::now();
        ns_spmm(ds.M, ds.N, ds.K, d_rp, d_ci, d_value, d_B, d_C, stream);
        const hipError_t sync_status = hipStreamSynchronize(stream);
        const auto finish = Clock::now();
        check(sync_status, "ns_spmm stream synchronize");
        check(hipGetLastError(), "ns_spmm last error");
        return elapsed_us(start, finish);
    };
    auto read_validate = [&]() {
        check(hipMemcpyAsync(got.data(), d_guarded_C, sizeof(float) * got.size(),
                             hipMemcpyDeviceToHost, stream), "read guarded C");
        check(hipStreamSynchronize(stream), "validation copy sync");
        return validate(got, reference);
    };
    auto poison = [&]() {
        check(hipMemcpyAsync(d_guarded_C, dirty.data(), sizeof(float) * dirty.size(),
                             hipMemcpyHostToDevice, stream), "re-poison guarded C");
        check(hipStreamSynchronize(stream), "re-poison sync");
    };

    // This is the first ns_spmm launch in this process. The immediate first
    // output validation is outside its measured function+stream-wait interval.
    const double first_us = call_wait();
    const Validation first_validation = read_validate();
    std::cout << std::setprecision(17);
    std::cout << "COLD_PREPARATION {\"file\":" << json_string(path)
              << ",\"M\":" << ds.M << ",\"K\":" << ds.K << ",\"N\":" << ds.N
              << ",\"nnz\":" << ds.nnz << ",\"host_load_and_reference_us\":" << elapsed_us(input_start, input_end)
              << ",\"runtime_and_stream_init_us\":" << elapsed_us(runtime_start, runtime_end)
              << ",\"device_allocation_us\":" << elapsed_us(allocation_start, allocation_end)
              << ",\"external_H2D_and_dirty_C_us\":" << elapsed_us(upload_start, upload_end)
              << ",\"warmup\":" << Warmup << ",\"steady_iterations\":" << Iterations
              << ",\"nondefault_nonblocking_stream\":true,\"no_prior_operator_launch\":true}\n";
    record_call("FIRST_CALL", 0, first_us, first_validation);

    for (int i = 0; i < Warmup; ++i) {
        poison();
        const double duration = call_wait();
        const Validation result = read_validate();
        record_call("WARMUP_CALL", i, duration, result);
    }
    std::vector<double> durations;
    durations.reserve(Iterations);
    for (int i = 0; i < Iterations; ++i) {
        poison();
        const double duration = call_wait();
        const Validation result = read_validate();
        durations.push_back(duration);
        record_call("STEADY_CALL", i, duration, result);
    }
    auto ordered = durations;
    std::sort(ordered.begin(), ordered.end());
    const double median = 0.5 * (ordered[Iterations / 2 - 1] + ordered[Iterations / 2]);
    double total = 0.0;
    for (double duration : durations) total += duration;
    std::cout << "COLD_SUMMARY {\"file\":" << json_string(path)
              << ",\"first_call_wait_us\":" << first_us
              << ",\"steady_median_call_wait_us\":" << median
              << ",\"steady_mean_call_wait_us\":" << total / Iterations
              << ",\"steady_min_call_wait_us\":" << ordered.front()
              << ",\"steady_max_call_wait_us\":" << ordered.back()
              << ",\"validated_calls\":" << 1 + Warmup + Iterations
              << ",\"pass\":true}\n";

    check(hipFree(d_rp), "free row_ptr"); check(hipFree(d_ci), "free col_idx");
    check(hipFree(d_value), "free values"); check(hipFree(d_B), "free B");
    check(hipFree(d_guarded_C), "free guarded C");
    check(hipStreamDestroy(stream), "destroy nondefault stream");
    return 0;
}
} // namespace cold_probe

int main(int argc, char** argv) {
    if (argc != 2) {
        std::cerr << "usage: probe_cold_call DATASET.bin (one dataset per fresh process)\n";
        return 2;
    }
    try { return cold_probe::run(argv[1]); }
    catch (const std::exception& error) {
        std::cerr << "COLD_PROBE_FAIL: " << error.what() << '\n';
        return 1;
    }
}
