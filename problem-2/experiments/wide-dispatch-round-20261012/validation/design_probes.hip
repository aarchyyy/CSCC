// Diagnostics only. Never link these kernels as the submitted ns_spmm.
// Reuse the official loader and CPU reference without editing the evaluator.
#define main frozen_public_evaluator_main
#include "test_spmm.hip"
#undef main

#include <algorithm>
#include <array>
#include <climits>
#include <iomanip>
#include <iostream>
#include <limits>
#include <memory>
#include <stdexcept>

namespace design_probe {
constexpr int Group = 32;
constexpr int Rows = 8;

__device__ inline void consume(uint4& acc, float weight, float4 dense) {
    const unsigned w = __float_as_uint(weight);
    acc.x ^= __float_as_uint(dense.x) ^ w;
    acc.y ^= __float_as_uint(dense.y) ^ w;
    acc.z ^= __float_as_uint(dense.z) ^ w;
    acc.w ^= __float_as_uint(dense.w) ^ w;
}

// Same row/N mapping, p4 batch, metadata loads and float4 B loads as control.
// XOR replaces all FP32 FMA; it deliberately changes the dependency graph.
__global__ void gather_vector4_p4(
    int M, int N, const int* __restrict__ rp, const int* __restrict__ ci,
    const float* __restrict__ val, const float* __restrict__ B,
    unsigned* __restrict__ output) {
    const size_t row = size_t(blockIdx.x) * Rows + threadIdx.y;
    const size_t j = (size_t(blockIdx.y) * Group + threadIdx.x) * 4;
    if (row >= size_t(M) || j >= size_t(N)) return;
    uint4 acc{0u, 0u, 0u, 0u};
    const int end = rp[row + 1];
    int p = rp[row];
    for (; end - p >= 4; p += 4) {
        const float w0 = val[p];
        const float w1 = val[p + 1];
        const float w2 = val[p + 2];
        const float w3 = val[p + 3];
        const size_t b0 = size_t(ci[p]) * size_t(N) + j;
        const size_t b1 = size_t(ci[p + 1]) * size_t(N) + j;
        const size_t b2 = size_t(ci[p + 2]) * size_t(N) + j;
        const size_t b3 = size_t(ci[p + 3]) * size_t(N) + j;
        const float4 dense0 = *reinterpret_cast<const float4*>(B + b0);
        const float4 dense1 = *reinterpret_cast<const float4*>(B + b1);
        const float4 dense2 = *reinterpret_cast<const float4*>(B + b2);
        const float4 dense3 = *reinterpret_cast<const float4*>(B + b3);
        consume(acc, w0, dense0);
        consume(acc, w1, dense1);
        consume(acc, w2, dense2);
        consume(acc, w3, dense3);
    }
    for (; p < end; ++p) {
        const float weight = val[p];
        const size_t b = size_t(ci[p]) * size_t(N) + j;
        consume(acc, weight, *reinterpret_cast<const float4*>(B + b));
    }
    *reinterpret_cast<uint4*>(output + row * size_t(N) + j) = acc;
}

// Same dual-float4 p1 mapping and tail policy as the aligned wide control.
__global__ void gather_dual4_p1(
    int M, int N, const int* __restrict__ rp, const int* __restrict__ ci,
    const float* __restrict__ val, const float* __restrict__ B,
    unsigned* __restrict__ output) {
    const size_t row = size_t(blockIdx.x) * Rows + threadIdx.y;
    const size_t j0 = size_t(blockIdx.y) * (Group * 8) + size_t(threadIdx.x) * 4;
    const size_t j1 = j0 + Group * 4;
    if (row >= size_t(M) || j0 >= size_t(N)) return;
    const bool valid1 = j1 < size_t(N);
    uint4 acc0{0u, 0u, 0u, 0u};
    uint4 acc1{0u, 0u, 0u, 0u};
    for (int p = rp[row]; p < rp[row + 1]; ++p) {
        const float weight = val[p];
        const size_t b = size_t(ci[p]) * size_t(N);
        const float4 d0 = *reinterpret_cast<const float4*>(B + b + j0);
        if (valid1) {
            const float4 d1 = *reinterpret_cast<const float4*>(B + b + j1);
            consume(acc0, weight, d0);
            consume(acc1, weight, d1);
        } else {
            consume(acc0, weight, d0);
        }
    }
    *reinterpret_cast<uint4*>(output + row * size_t(N) + j0) = acc0;
    if (valid1) *reinterpret_cast<uint4*>(output + row * size_t(N) + j1) = acc1;
}

__global__ void empty_kernel() {}

static std::string json_string(const std::string& input) {
    std::string result = "\"";
    const char* hex = "0123456789abcdef";
    for (unsigned char c : input) {
        if (c == '"' || c == '\\') { result += '\\'; result += char(c); }
        else if (c < 0x20) {
            result += "\\u00"; result += hex[c >> 4]; result += hex[c & 15];
        } else result += char(c);
    }
    return result + "\"";
}

static unsigned bits(float value) {
    static_assert(sizeof(unsigned) == sizeof(float), "32-bit unsigned required");
    unsigned result;
    std::memcpy(&result, &value, sizeof(result));
    return result;
}

// The official loader is reused after checking narrowing, exact length and CSR.
static Dataset read_validated(const std::string& path) {
    std::ifstream file(path, std::ios::binary | std::ios::ate);
    if (!file) throw std::runtime_error("Cannot open dataset " + path);
    const auto length = file.tellg();
    file.seekg(0);
    uint32_t magic = 0, version = 0;
    std::array<int64_t, 4> dims{};
    file.read(reinterpret_cast<char*>(&magic), 4);
    file.read(reinterpret_cast<char*>(&version), 4);
    file.read(reinterpret_cast<char*>(dims.data()), 32);
    if (!file || magic != 0x5053534Eu || version != 1)
        throw std::runtime_error("Bad dataset header");
    for (int i = 0; i < 3; ++i)
        if (dims[i] <= 0 || dims[i] > INT_MAX)
            throw std::runtime_error("Probe requires positive int32 M/K/N");
    if (dims[3] < 0 || dims[3] > INT_MAX)
        throw std::runtime_error("CSR nnz must fit int32 row_ptr");
    const uint64_t M = uint64_t(dims[0]), K = uint64_t(dims[1]);
    const uint64_t N = uint64_t(dims[2]), nnz = uint64_t(dims[3]);
    const uint64_t overhead = 40 + 4 * (M + 1) + 8 * nnz;
    if (K * N > (std::numeric_limits<uint64_t>::max() - overhead) / 4)
        throw std::runtime_error("Dataset length overflow");
    const uint64_t expected = overhead + 4 * K * N;
    if (length < 0 || uint64_t(length) != expected ||
        expected > std::numeric_limits<size_t>::max())
        throw std::runtime_error("Unexpected dataset length");
    Dataset ds;
    if (!load_dataset(path, ds)) throw std::runtime_error("Official loader failed");
    if (ds.row_ptr.front() != 0 || ds.row_ptr.back() != ds.nnz)
        throw std::runtime_error("Invalid row_ptr endpoints");
    for (int i = 0; i < ds.M; ++i)
        if (ds.row_ptr[i] > ds.row_ptr[i + 1] || ds.row_ptr[i] < 0)
            throw std::runtime_error("Invalid CSR row boundaries");
    for (int column : ds.col_idx)
        if (column < 0 || column >= ds.K) throw std::runtime_error("Invalid CSR column");
    return ds;
}

// Only row boundaries change. The flattened ci/values and every B byte remain.
// Old row boundaries disappear, so cross-row locality and unroll tails change.
static Dataset uniform_row_boundaries(const Dataset& input) {
    Dataset result = input;
    const long long each = input.nnz / input.M;
    const long long extra = input.nnz % input.M;
    long long offset = 0;
    result.row_ptr[0] = 0;
    for (int row = 0; row < input.M; ++row) {
        offset += each + (row < extra ? 1 : 0);
        result.row_ptr[row + 1] = int(offset);
    }
    if (offset != input.nnz) throw std::runtime_error("Uniformization lost nnz");
    return result;
}

static std::vector<unsigned> cpu_digest(const Dataset& ds) {
    std::vector<unsigned> result(size_t(ds.M) * size_t(ds.N), 0u);
    for (int row = 0; row < ds.M; ++row)
        for (int p = ds.row_ptr[row]; p < ds.row_ptr[row + 1]; ++p) {
            const unsigned weight = bits(ds.values[p]);
            const size_t base = size_t(ds.col_idx[p]) * size_t(ds.N);
            const size_t output = size_t(row) * size_t(ds.N);
            for (int j = 0; j < ds.N; ++j)
                result[output + j] ^= bits(ds.B[base + j]) ^ weight;
        }
    return result;
}

struct DeviceDataset {
    int* rp = nullptr;
    int* ci = nullptr;
    float* values = nullptr;
    float* B = nullptr;
    float* C = nullptr;
    size_t outputs = 0;
    explicit DeviceDataset(const Dataset& ds) : outputs(size_t(ds.M) * ds.N) {
        check(hipMalloc(&rp, ds.row_ptr.size() * sizeof(int)), "probe malloc rp");
        check(hipMalloc(&ci, std::max<size_t>(1, ds.col_idx.size()) * sizeof(int)), "probe malloc ci");
        check(hipMalloc(&values, std::max<size_t>(1, ds.values.size()) * sizeof(float)), "probe malloc values");
        check(hipMalloc(&B, ds.B.size() * sizeof(float)), "probe malloc B");
        check(hipMalloc(&C, outputs * sizeof(float)), "probe malloc C");
        check(hipMemcpy(rp, ds.row_ptr.data(), ds.row_ptr.size() * sizeof(int), hipMemcpyHostToDevice), "probe copy rp");
        if (ds.nnz) {
            check(hipMemcpy(ci, ds.col_idx.data(), ds.col_idx.size() * sizeof(int), hipMemcpyHostToDevice), "probe copy ci");
            check(hipMemcpy(values, ds.values.data(), ds.values.size() * sizeof(float), hipMemcpyHostToDevice), "probe copy values");
        }
        check(hipMemcpy(B, ds.B.data(), ds.B.size() * sizeof(float), hipMemcpyHostToDevice), "probe copy B");
        check(hipMemset(C, 0, outputs * sizeof(float)), "probe clear C");
    }
    DeviceDataset(const DeviceDataset&) = delete;
    DeviceDataset& operator=(const DeviceDataset&) = delete;
    ~DeviceDataset() {
        if (rp) hipFree(rp); if (ci) hipFree(ci); if (values) hipFree(values);
        if (B) hipFree(B); if (C) hipFree(C);
    }
};

enum Mode { NS_FULL, GATHER_XOR, EMPTY_MINIMAL, EMPTY_GEOMETRY };
static const char* mode_name(Mode mode) {
    switch (mode) {
        case NS_FULL: return "ns_spmm_full_call";
        case GATHER_XOR: return "gather_xor_metadata_retained";
        case EMPTY_MINIMAL: return "empty_one_thread";
        case EMPTY_GEOMETRY: return "empty_control_geometry";
    }
    return "invalid";
}

static dim3 control_grid(const Dataset& ds) {
    const unsigned tile = ds.N <= 256 ? 128u : 256u;
    return dim3((unsigned(ds.M) + Rows - 1) / Rows,
                (unsigned(ds.N) + tile - 1) / tile);
}

static void launch(Mode mode, const Dataset& ds, DeviceDataset& gpu, hipStream_t stream) {
    if (mode == NS_FULL) {
        ns_spmm(ds.M, ds.N, ds.K, gpu.rp, gpu.ci, gpu.values, gpu.B, gpu.C, stream);
    } else if (mode == EMPTY_MINIMAL) {
        hipLaunchKernelGGL(empty_kernel, dim3(1), dim3(1), 0, stream);
    } else if (mode == EMPTY_GEOMETRY) {
        hipLaunchKernelGGL(empty_kernel, control_grid(ds), dim3(Group, Rows), 0, stream);
    } else if (ds.N <= 256) {
        hipLaunchKernelGGL(gather_vector4_p4, control_grid(ds), dim3(Group, Rows), 0, stream,
                           ds.M, ds.N, gpu.rp, gpu.ci, gpu.values, gpu.B,
                           reinterpret_cast<unsigned*>(gpu.C));
    } else {
        hipLaunchKernelGGL(gather_dual4_p1, control_grid(ds), dim3(Group, Rows), 0, stream,
                           ds.M, ds.N, gpu.rp, gpu.ci, gpu.values, gpu.B,
                           reinterpret_cast<unsigned*>(gpu.C));
    }
}

struct Timing { double event_us; double synchronized_batch_wall_us_per_call; };
static Timing time_batch(Mode mode, const Dataset& ds, DeviceDataset& gpu,
                         hipStream_t stream, int iters, int warmup) {
    for (int i = 0; i < warmup; ++i) launch(mode, ds, gpu, stream);
    check(hipGetLastError(), "probe warmup launch");
    check(hipStreamSynchronize(stream), "probe warmup sync");
    hipEvent_t begin, end;
    check(hipEventCreate(&begin), "probe begin event");
    check(hipEventCreate(&end), "probe end event");
    const auto wall_begin = std::chrono::steady_clock::now();
    check(hipEventRecord(begin, stream), "probe record begin");
    for (int i = 0; i < iters; ++i) launch(mode, ds, gpu, stream);
    check(hipEventRecord(end, stream), "probe record end");
    check(hipEventSynchronize(end), "probe synchronize end");
    const auto wall_end = std::chrono::steady_clock::now();
    check(hipGetLastError(), "probe timed launches");
    float milliseconds = 0;
    check(hipEventElapsedTime(&milliseconds, begin, end), "probe elapsed time");
    check(hipEventDestroy(begin), "probe destroy begin event");
    check(hipEventDestroy(end), "probe destroy end event");
    const double event_us = double(milliseconds) * 1000.0 / iters;
    const double wall_us = std::chrono::duration<double, std::micro>(wall_end - wall_begin).count() / iters;
    if (!(event_us > 0) || !std::isfinite(event_us) || !std::isfinite(wall_us))
        throw std::runtime_error("Nonpositive or nonfinite timing");
    return {event_us, wall_us};
}

static uint64_t verify_digest(DeviceDataset& gpu, const std::vector<unsigned>& reference) {
    std::vector<unsigned> result(gpu.outputs);
    check(hipMemcpy(result.data(), gpu.C, result.size() * sizeof(unsigned), hipMemcpyDeviceToHost), "probe copy digest");
    uint64_t checksum = 1469598103934665603ull;
    for (size_t i = 0; i < result.size(); ++i) {
        if (result[i] != reference[i])
            throw std::runtime_error("Gather CPU bit-digest mismatch at output " + std::to_string(i));
        checksum ^= result[i]; checksum *= 1099511628211ull;
    }
    return checksum;
}

static void verify_ns(const Dataset& ds, DeviceDataset& gpu, hipStream_t stream,
                      const std::string& file, const char* variant) {
    std::vector<float> reference;
    cpu_ref(ds.M, ds.N, ds.K, ds.row_ptr, ds.col_idx, ds.values, ds.B, reference);
    launch(NS_FULL, ds, gpu, stream);
    check(hipGetLastError(), "probe ns validation launch");
    check(hipStreamSynchronize(stream), "probe ns validation sync");
    std::vector<float> output(gpu.outputs);
    check(hipMemcpy(output.data(), gpu.C, output.size() * sizeof(float), hipMemcpyDeviceToHost), "probe copy ns output");
    double error = 0, norm = 0;
    for (size_t i = 0; i < output.size(); ++i) {
        if (!std::isfinite(output[i]) || !std::isfinite(reference[i]))
            throw std::runtime_error("Nonfinite ns_spmm output/reference");
        error = std::max(error, std::fabs(double(output[i]) - double(reference[i])));
        norm = std::max(norm, std::fabs(double(reference[i])));
    }
    const double limit = 1e-3 + 1e-4 * norm;
    if (error > limit) throw std::runtime_error("Control ns_spmm failed CPU double reference");
    std::cout << "PROBE_VERIFY {\"file\":" << json_string(file)
              << ",\"variant\":\"" << variant << "\",\"kind\":\"ns_spmm\""
              << ",\"max_error\":" << error << ",\"tolerance\":" << limit
              << ",\"pass\":true}\n";
}

static void describe(const Dataset& ds, const std::string& file, const char* variant) {
    int minimum = INT_MAX, maximum = 0;
    double squares = 0;
    for (int row = 0; row < ds.M; ++row) {
        const int degree = ds.row_ptr[row + 1] - ds.row_ptr[row];
        minimum = std::min(minimum, degree); maximum = std::max(maximum, degree);
        squares += double(degree) * degree;
    }
    const double mean = double(ds.nnz) / ds.M;
    const double variance = std::max(0.0, squares / ds.M - mean * mean);
    std::cout << "PROBE_DATASET {\"file\":" << json_string(file)
              << ",\"variant\":\"" << variant << "\",\"M\":" << ds.M
              << ",\"K\":" << ds.K << ",\"N\":" << ds.N << ",\"nnz\":" << ds.nnz
              << ",\"degree_min\":" << minimum << ",\"degree_max\":" << maximum
              << ",\"degree_mean\":" << mean << ",\"degree_cv\":" << (mean ? std::sqrt(variance) / mean : 0)
              << ",\"gather_supported\":" << (ds.N % 4 == 0 ? "true" : "false") << "}\n";
}
} // namespace design_probe

int main(int argc, char** argv) {
    using namespace design_probe;
    try {
        int iters = 200, rounds = 6, warmup = 5;
        bool uniformize = false;
        std::vector<std::string> files;
        for (int i = 1; i < argc; ++i) {
            const std::string arg = argv[i];
            if (arg == "--help") {
                std::cout << "design_probes [--iters 200] [--rounds 6] [--warmup 5] [--uniformize] dataset.bin ...\n"
                          << "Read-only diagnostics. Gather XOR supports aligned allocations and N%4==0.\n"
                          << "Uniformization changes row_ptr in memory only; same exact nnz/ci/val/B bytes.\n";
                return 0;
            } else if (arg == "--uniformize") uniformize = true;
            else if (arg == "--iters" || arg == "--rounds" || arg == "--warmup") {
                if (++i == argc) throw std::runtime_error("Missing numeric option value");
                const std::string value = argv[i];
                size_t used = 0;
                const int parsed = std::stoi(value, &used);
                if (used != value.size()) throw std::runtime_error("Bad numeric option value");
                if (arg == "--iters") iters = parsed;
                else if (arg == "--rounds") rounds = parsed;
                else warmup = parsed;
            } else if (arg.rfind("--", 0) == 0) throw std::runtime_error("Unknown option " + arg);
            else files.push_back(arg);
        }
        if (files.empty() || iters <= 0 || rounds <= 0 || warmup < 0)
            throw std::runtime_error("Provide dataset files and positive iters/rounds");
        std::cout << std::setprecision(17) << std::unitbuf;
        int device = 0;
        hipDeviceProp_t properties{};
        check(hipGetDevice(&device), "probe get device");
        check(hipGetDeviceProperties(&properties, device), "probe properties");
        std::cout << "PROBE_BEGIN {\"schema\":1,\"device\":" << json_string(properties.name)
                  << ",\"arch\":" << json_string(properties.gcnArchName)
                  << ",\"iters\":" << iters << ",\"rounds\":" << rounds << ",\"warmup\":" << warmup
                  << ",\"uniformize\":" << (uniformize ? "true" : "false")
                  << ",\"timing\":\"same-stream HIP event back-to-back full launch loop; allocations and validation excluded\"}\n";
        hipStream_t stream = nullptr; // Identical default-stream scope to public time_ms.
        for (const auto& file : files) {
            Dataset original = read_validated(file);
            Dataset uniform;
            if (uniformize) uniform = uniform_row_boundaries(original);
            DeviceDataset gpu_original(original);
            std::vector<unsigned> digest_original;
            if (original.N % 4 == 0) digest_original = cpu_digest(original);
            describe(original, file, "original");
            verify_ns(original, gpu_original, stream, file, "original");
            if (original.N % 4 != 0)
                std::cout << "PROBE_SKIP {\"file\":" << json_string(file) << ",\"kind\":\"gather_xor_metadata_retained\",\"reason\":\"N not divisible by four: aligned vector-path diagnostic intentionally unsupported\"}\n";
            // Uniformized buffer lifetime covers paired ABBA comparison only.
            std::unique_ptr<DeviceDataset> gpu_uniform;
            if (uniformize) {
                gpu_uniform.reset(new DeviceDataset(uniform));
                describe(uniform, file, "uniform_row_boundaries");
                verify_ns(uniform, *gpu_uniform, stream, file, "uniform_row_boundaries");
            }
            auto report = [&](Mode mode, const Dataset& ds, DeviceDataset& gpu,
                              const char* variant, int round, int slot, const char* panel) {
                const Timing timing = time_batch(mode, ds, gpu, stream, iters, warmup);
                std::cout << "PROBE_TIMING {\"file\":" << json_string(file)
                          << ",\"variant\":\"" << variant << "\",\"panel\":\"" << panel
                          << "\",\"round\":" << round << ",\"slot\":" << slot
                          << ",\"mode\":\"" << mode_name(mode) << "\",\"iters\":" << iters
                          << ",\"event_us_per_call\":" << timing.event_us
                          << ",\"synchronized_batch_wall_us_per_call\":" << timing.synchronized_batch_wall_us_per_call << "}\n";
                if (mode == GATHER_XOR) {
                    const uint64_t checksum = verify_digest(gpu, digest_original);
                    std::cout << "PROBE_VERIFY {\"file\":" << json_string(file)
                              << ",\"variant\":\"original\",\"kind\":\"gather_xor\",\"round\":" << round
                              << ",\"slot\":" << slot << ",\"checksum\":" << checksum << ",\"pass\":true}\n";
                }
            };
            for (int round = 1; round <= rounds; ++round) {
                // ABBA then BAAB counterbalances chronology; retain every raw batch.
                for (Mode diagnostic : {GATHER_XOR, EMPTY_MINIMAL, EMPTY_GEOMETRY}) {
                    if (diagnostic == GATHER_XOR && original.N % 4 != 0) continue;
                    for (int slot = 0; slot < 4; ++slot) {
                        const bool outer = slot == 0 || slot == 3;
                        const bool control = (round % 2) ? outer : !outer;
                        report(control ? NS_FULL : diagnostic, original, gpu_original,
                               "original", round, slot, mode_name(diagnostic));
                    }
                }
                if (uniformize) {
                    for (int slot = 0; slot < 4; ++slot) {
                        const bool outer = slot == 0 || slot == 3;
                        const bool control = (round % 2) ? outer : !outer;
                        report(NS_FULL, control ? original : uniform,
                               control ? gpu_original : *gpu_uniform,
                               control ? "original" : "uniform_row_boundaries",
                               round, slot, "same_nnz_uniformization");
                    }
                }
            }
        }
        std::cout << "DESIGN_PROBES_PASS\n";
        return 0;
    } catch (const std::exception& error) {
        std::cerr << "DESIGN_PROBES_FAIL " << error.what() << '\n';
        return 2;
    }
}
