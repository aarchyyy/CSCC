// Standalone, unchanged evaluator include for loading/reference only.
// All eight identical B replicas are allocated/uploaded outside the measured
// ns_spmm call. 1/2/8 changes the active pointer set, never the matrix values.
// Event batch: five warmups, N calls; allocations, H2D, reference, guards excluded.
// Serial: each call + hipStreamSynchronize; C poisoning/inspection are excluded,
// performed identically before/after every call. No event APIs inside serial time.
#define main frozen_public_evaluator_main
#include "test_spmm.hip"
#undef main
#include <algorithm>
#include <iomanip>
#include <iostream>
#include <limits>
#include <set>
#include <sstream>

namespace {
constexpr size_t Guard = 64;
constexpr float GuardValue = 7317.25f;
constexpr int ReplicaCapacity = 8;

std::string quoted(const std::string& text) {
    std::string result = "\"";
    for (char c : text) {
        if (c == '\\' || c == '\"') result += '\\';
        result += c;
    }
    return result + "\"";
}

std::vector<int> parse_replicas(const std::string& value) {
    std::vector<int> result;
    std::stringstream input(value);
    std::string token;
    while (std::getline(input, token, ',')) {
        if (token != "1" && token != "2" && token != "8") return {};
        const int count = std::atoi(token.c_str());
        if (std::find(result.begin(), result.end(), count) != result.end()) return {};
        result.push_back(count);
    }
    return result;
}

struct Buffers {
    int* rp = nullptr;
    int* ci = nullptr;
    float* val = nullptr;
    float* B[ReplicaCapacity] = {};
    float* raw_C = nullptr;
    float* C = nullptr;
    size_t outputs = 0;
    std::vector<float> dirty;
    std::vector<float> actual;
    std::vector<float> reference;
    hipStream_t stream = nullptr;

    explicit Buffers(const Dataset& ds) {
        outputs = static_cast<size_t>(ds.M) * ds.N;
        dirty.assign(outputs + 2 * Guard, GuardValue);
        std::fill(dirty.begin() + Guard, dirty.begin() + Guard + outputs,
                  std::numeric_limits<float>::quiet_NaN());
        actual.resize(dirty.size());
        cpu_ref(ds.M, ds.N, ds.K, ds.row_ptr, ds.col_idx, ds.values, ds.B, reference);
        // A nonblocking stream avoids relying on implicit default-stream sync.
        check(hipStreamCreateWithFlags(&stream, hipStreamNonBlocking), "rotation create stream");
        check(hipMalloc(&rp, sizeof(int) * ds.row_ptr.size()), "rotation malloc rp");
        check(hipMalloc(&ci, std::max(sizeof(int), sizeof(int) * ds.col_idx.size())), "rotation malloc ci");
        check(hipMalloc(&val, std::max(sizeof(float), sizeof(float) * ds.values.size())), "rotation malloc val");
        check(hipMalloc(&raw_C, sizeof(float) * dirty.size()), "rotation malloc guarded C");
        C = raw_C + Guard;
        check(hipMemcpy(rp, ds.row_ptr.data(), sizeof(int) * ds.row_ptr.size(), hipMemcpyHostToDevice), "rotation H2D rp");
        if (!ds.col_idx.empty()) {
            check(hipMemcpy(ci, ds.col_idx.data(), sizeof(int) * ds.col_idx.size(), hipMemcpyHostToDevice), "rotation H2D ci");
            check(hipMemcpy(val, ds.values.data(), sizeof(float) * ds.values.size(), hipMemcpyHostToDevice), "rotation H2D values");
        }
        for (int copy = 0; copy < ReplicaCapacity; ++copy) {
            check(hipMalloc(&B[copy], std::max(sizeof(float), sizeof(float) * ds.B.size())), "rotation malloc B replica");
            if (!ds.B.empty())
                check(hipMemcpy(B[copy], ds.B.data(), sizeof(float) * ds.B.size(), hipMemcpyHostToDevice), "rotation H2D B replica");
        }
    }

    void poison() {
        check(hipMemcpyAsync(raw_C, dirty.data(), sizeof(float) * dirty.size(),
                             hipMemcpyHostToDevice, stream), "rotation poison C");
        check(hipStreamSynchronize(stream), "rotation poison wait");
    }

    bool verify(double* max_error = nullptr) {
        check(hipMemcpy(actual.data(), raw_C, sizeof(float) * actual.size(), hipMemcpyDeviceToHost), "rotation D2H guards/output");
        for (size_t i = 0; i < Guard; ++i)
            if (actual[i] != GuardValue || actual[Guard + outputs + i] != GuardValue) return false;
        double norm = 0, error = 0;
        for (size_t i = 0; i < outputs; ++i) {
            const float value = actual[Guard + i];
            if (!std::isfinite(value) || !std::isfinite(reference[i])) return false;
            norm = std::max(norm, std::fabs(static_cast<double>(reference[i])));
            error = std::max(error, std::fabs(static_cast<double>(value) - reference[i]));
        }
        if (max_error) *max_error = error;
        return error <= 1e-3 + 1e-4 * norm;
    }

    ~Buffers() {
        for (auto pointer : B) if (pointer) check(hipFree(pointer), "rotation free B");
        if (raw_C) check(hipFree(raw_C), "rotation free C");
        if (val) check(hipFree(val), "rotation free val");
        if (ci) check(hipFree(ci), "rotation free ci");
        if (rp) check(hipFree(rp), "rotation free rp");
        if (stream) check(hipStreamDestroy(stream), "rotation destroy stream");
    }
};

int run(const std::string& file, const Dataset& ds, int iters,
        const std::vector<int>& counts, bool serial) {
    Buffers buffers(ds);
    const auto launch = [&](int copy) {
        ns_spmm(ds.M, ds.N, ds.K, buffers.rp, buffers.ci, buffers.val,
                buffers.B[copy], buffers.C, buffers.stream);
    };
    // Gate all replicas independently against double reference, dirty C, guards.
    double max_error = 0;
    for (int copy = 0; copy < ReplicaCapacity; ++copy) {
        buffers.poison(); launch(copy);
        check(hipStreamSynchronize(buffers.stream), "rotation correctness wait");
        check(hipGetLastError(), "rotation correctness launch");
        double error = 0;
        if (!buffers.verify(&error)) return 4;
        max_error = std::max(max_error, error);
    }
    std::set<int> accessed_rows(ds.col_idx.begin(), ds.col_idx.end());
    const size_t B_bytes = sizeof(float) * ds.B.size();
    const size_t distinct_B_row_bytes = sizeof(float) * accessed_rows.size() * ds.N;
    std::cout << "ROTATION_GATE {\"file\":" << quoted(file)
              << ",\"pass\":true,\"replicas_checked\":8,\"max_error\":" << max_error
              << ",\"M\":" << ds.M << ",\"K\":" << ds.K << ",\"N\":" << ds.N
              << ",\"nnz\":" << ds.nnz << "}\n";
    for (size_t order_index = 0; order_index < counts.size(); ++order_index) {
        const int replicas = counts[order_index];
        buffers.poison();
        for (int i = 0; i < 5; ++i) launch(i % replicas);
        check(hipStreamSynchronize(buffers.stream), "rotation warmup wait");
        check(hipGetLastError(), "rotation warmup launch");
        hipEvent_t start, stop;
        check(hipEventCreate(&start), "rotation event start");
        check(hipEventCreate(&stop), "rotation event stop");
        check(hipEventRecord(start, buffers.stream), "rotation event start record");
        for (int i = 0; i < iters; ++i) launch(i % replicas);
        check(hipEventRecord(stop, buffers.stream), "rotation event stop record");
        check(hipEventSynchronize(stop), "rotation event wait");
        check(hipGetLastError(), "rotation event launch");
        float elapsed_ms = 0;
        check(hipEventElapsedTime(&elapsed_ms, start, stop), "rotation event elapsed");
        check(hipEventDestroy(start), "rotation event destroy start");
        check(hipEventDestroy(stop), "rotation event destroy stop");
        if (!buffers.verify()) return 4;
        std::vector<double> serial_us;
        if (serial) {
            serial_us.reserve(static_cast<size_t>(iters));
            for (int i = 0; i < iters; ++i) {
                buffers.poison();
                const auto begin = std::chrono::steady_clock::now();
                launch(i % replicas);
                check(hipStreamSynchronize(buffers.stream), "rotation serial wait");
                const auto end = std::chrono::steady_clock::now();
                serial_us.push_back(std::chrono::duration<double, std::micro>(end - begin).count());
                check(hipGetLastError(), "rotation serial launch");
                if (!buffers.verify()) return 4;
            }
        }
        std::vector<double> sorted = serial_us;
        std::sort(sorted.begin(), sorted.end());
        const double serial_median = sorted.empty() ? 0 : (sorted.size() % 2
            ? sorted[sorted.size() / 2]
            : .5 * (sorted[sorted.size() / 2 - 1] + sorted[sorted.size() / 2]));
        std::cout << "ROTATION {\"file\":" << quoted(file)
                  << ",\"replicas\":" << replicas << ",\"replica_order_index\":" << order_index
                  << ",\"iters\":" << iters << ",\"warmup\":5,\"event_us\":" << elapsed_ms * 1000.0 / iters
                  << ",\"serial_median_us\":" << serial_median
                  << ",\"serial_enabled\":" << (serial ? "true" : "false")
                  << ",\"all_allocated_B_bytes\":" << B_bytes * ReplicaCapacity
                  << ",\"active_B_allocated_bytes\":" << B_bytes * replicas
                  << ",\"active_distinct_addressed_B_bytes\":" << distinct_B_row_bytes * replicas
                  << ",\"logical_B_bytes_per_call\":" << 4.0 * ds.nnz * ds.N
                  << ",\"serial_raw_us\": [";
        for (size_t i = 0; i < serial_us.size(); ++i) {
            if (i) std::cout << ',';
            std::cout << serial_us[i];
        }
        std::cout << "]}\n";
    }
    return 0;
}
}  // namespace

int main(int argc, char** argv) {
    int iters = 50;
    bool serial = true;
    std::vector<int> replicas = {1, 2, 8};
    std::vector<std::string> files;
    for (int i = 1; i < argc; ++i) {
        const std::string arg = argv[i];
        if (arg == "--iters" && i + 1 < argc) {
            char* end = nullptr;
            const long value = std::strtol(argv[++i], &end, 10);
            if (!end || *end || value < 1 || value > 1000000) return 2;
            iters = static_cast<int>(value);
        } else if (arg == "--replicas" && i + 1 < argc) {
            replicas = parse_replicas(argv[++i]);
            if (replicas.empty()) return 2;
        } else if (arg == "--no-serial") {
            serial = false;
        } else if (arg.rfind("--", 0) == 0) {
            return 2;
        } else files.push_back(arg);
    }
    if (files.empty()) {
        std::cerr << "usage: b_rotation_diagnostic --iters N [--replicas 1,2,8] [--no-serial] dataset.bin ...\n";
        return 2;
    }
    std::cout << std::setprecision(15);
    for (const auto& file : files) {
        Dataset ds;
        if (!load_dataset(file, ds) || ds.M <= 0 || ds.N <= 0 || ds.K <= 0) return 3;
        const int status = run(file, ds, iters, replicas, serial);
        if (status) return status;
    }
    return 0;
}
