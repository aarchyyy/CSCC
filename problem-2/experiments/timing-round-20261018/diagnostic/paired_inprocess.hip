// Diagnostic only: does not replace any frozen official/acceptance measurement.
// The evaluator is reused unchanged for its loader and double reference.
#define ns_spmm diag_spmm_a
#define ns_spmm_fused_mask diag_mask_a
#define main unused_frozen_evaluator_main
#include "test_spmm.hip"
#undef main
#undef ns_spmm_fused_mask
#undef ns_spmm

#include <algorithm>
#include <chrono>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <map>
#include <sstream>
#include <sys/resource.h>
#include <unistd.h>

extern "C" void diag_spmm_b(int, int, int, const int*, const int*,
                             const float*, const float*, float*, hipStream_t);

namespace {
using Launcher = void (*)(int, int, int, const int*, const int*, const float*,
                         const float*, float*, hipStream_t);
using Clock = std::chrono::steady_clock;
constexpr size_t Guard = 4;

// One block delays this same stream so the host can enqueue the measured calls
// before the start event executes. This diagnostic perturbation can also alter
// clocks/cache/scheduling; it is not an official or production timing mode.
__global__ void queue_delay(unsigned long long cycles, unsigned int* sink) {
    if (threadIdx.x == 0 && blockIdx.x == 0) {
        const unsigned long long start = clock64();
        unsigned int count = 0;
        while (clock64() - start < cycles) ++count;
        *sink = count;
    }
}

std::string quote(const std::string& s) {
    std::ostringstream o; o << '"';
    for (unsigned char c : s) {
        if (c == '"' || c == '\\') o << '\\' << c;
        else if (c < 32) o << "\\u" << std::hex << std::setw(4) << std::setfill('0') << unsigned(c) << std::dec;
        else o << char(c); // Preserve UTF-8 bytes for dataset paths.
    }
    o << '"'; return o.str();
}
double ms(Clock::time_point a, Clock::time_point b) {
    return std::chrono::duration<double, std::milli>(b - a).count();
}
double timeval_ms(const timeval& t) { return double(t.tv_sec) * 1000.0 + t.tv_usec / 1000.0; }
uint32_t bits(float f) { uint32_t b; std::memcpy(&b, &f, 4); return b; }
float unbits(uint32_t b) { float f; std::memcpy(&f, &b, 4); return f; }

// Per-cgroup statistics can include other processes/descendants. Paths and raw
// counters are logged; a delta alone is not attribution to this process.
struct Cgroup {
    std::map<std::string, long long> values;
    std::string json() const {
        std::ostringstream o; o << '{'; bool first = true;
        for (const auto& kv : values) {
            if (!first) o << ','; first = false;
            o << quote(kv.first) << ':' << kv.second;
        }
        o << '}'; return o.str();
    }
};
struct CgroupReader {
    std::vector<std::string> files;
    CgroupReader() {
        // Namespace-relative root works for typical container cgroup mounts.
        std::vector<std::string> dirs = {"/sys/fs/cgroup", "/sys/fs/cgroup/cpu", "/sys/fs/cgroup/cpu,cpuacct", "/sys/fs/cgroup/cpuacct"};
        std::ifstream membership("/proc/self/cgroup"); std::string line;
        while (std::getline(membership, line)) {
            const auto p = line.find(':');
            const auto q = p == std::string::npos ? p : line.find(':', p + 1);
            if (q == std::string::npos) continue;
            const std::string rel = line.substr(q + 1);
            if (!rel.empty() && rel != "/" && rel.find("..") == std::string::npos) {
                dirs.push_back("/sys/fs/cgroup" + rel);
                dirs.push_back("/sys/fs/cgroup/cpu" + rel);
                dirs.push_back("/sys/fs/cgroup/cpu,cpuacct" + rel);
                dirs.push_back("/sys/fs/cgroup/cpuacct" + rel);
            }
        }
        for (const auto& d : dirs) for (const char* name : {"cpu.stat", "cpuacct.usage"}) {
            const std::string path = d + "/" + name;
            std::ifstream f(path);
            if (f && std::find(files.begin(), files.end(), path) == files.end()) files.push_back(path);
        }
    }
    Cgroup read() const {
        Cgroup r;
        for (const auto& path : files) {
            std::ifstream f(path);
            if (path.find("cpuacct.usage") != std::string::npos) {
                long long v; if (f >> v) r.values[path + ":ns"] = v;
            } else {
                std::string key; long long v;
                while (f >> key >> v) r.values[path + ":" + key] = v;
            }
        }
        return r;
    }
};
Cgroup delta(const Cgroup& a, const Cgroup& b) {
    Cgroup d;
    for (const auto& kv : b.values) {
        const auto it = a.values.find(kv.first);
        if (it != a.values.end()) d.values[kv.first] = kv.second - it->second;
    }
    return d;
}

struct DeviceData {
    const Dataset& ds;
    std::vector<float> reference, storage;
    int *rp = nullptr, *ci = nullptr;
    float *val = nullptr, *b = nullptr, *raw = nullptr, *c = nullptr;
    unsigned int* delay_sink = nullptr;
    explicit DeviceData(const Dataset& x) : ds(x) {
        cpu_ref(ds.M, ds.N, ds.K, ds.row_ptr, ds.col_idx, ds.values, ds.B, reference);
        storage.resize(reference.size() + 2 * Guard);
        check(hipMalloc(&rp, std::max(size_t(1), ds.row_ptr.size()) * sizeof(int)), "diag malloc rp");
        check(hipMalloc(&ci, std::max(size_t(1), ds.col_idx.size()) * sizeof(int)), "diag malloc ci");
        check(hipMalloc(&val, std::max(size_t(1), ds.values.size()) * sizeof(float)), "diag malloc val");
        check(hipMalloc(&b, std::max(size_t(1), ds.B.size()) * sizeof(float)), "diag malloc B");
        check(hipMalloc(&raw, storage.size() * sizeof(float)), "diag malloc guarded C");
        check(hipMalloc(&delay_sink, sizeof(unsigned int)), "diag malloc delay sink");
        c = raw + Guard;
        check(hipMemcpy(rp, ds.row_ptr.data(), ds.row_ptr.size() * sizeof(int), hipMemcpyHostToDevice), "diag copy rp");
        if (!ds.col_idx.empty()) check(hipMemcpy(ci, ds.col_idx.data(), ds.col_idx.size() * sizeof(int), hipMemcpyHostToDevice), "diag copy ci");
        if (!ds.values.empty()) check(hipMemcpy(val, ds.values.data(), ds.values.size() * sizeof(float), hipMemcpyHostToDevice), "diag copy val");
        if (!ds.B.empty()) check(hipMemcpy(b, ds.B.data(), ds.B.size() * sizeof(float), hipMemcpyHostToDevice), "diag copy B");
    }
    void dirty() {
        std::fill(storage.begin(), storage.end(), unbits(0x7fc12345u));
        for (size_t i = 0; i < Guard; ++i) {
            storage[i] = unbits(0x4b2468a0u + uint32_t(i));
            storage[Guard + reference.size() + i] = unbits(0x4c135790u + uint32_t(i));
        }
        check(hipMemcpy(raw, storage.data(), storage.size() * sizeof(float), hipMemcpyHostToDevice), "diag initialize C");
    }
    void launch(Launcher f) const { f(ds.M, ds.N, ds.K, rp, ci, val, b, c, nullptr); }
    bool verify(double& error, double& norm, bool& finite, bool& guards) {
        check(hipMemcpy(storage.data(), raw, storage.size() * sizeof(float), hipMemcpyDeviceToHost), "diag read C");
        error = norm = 0; finite = guards = true;
        for (size_t i = 0; i < Guard; ++i) {
            guards &= bits(storage[i]) == 0x4b2468a0u + uint32_t(i);
            guards &= bits(storage[Guard + reference.size() + i]) == 0x4c135790u + uint32_t(i);
        }
        for (size_t i = 0; i < reference.size(); ++i) {
            const double got = storage[Guard + i], want = reference[i];
            finite &= std::isfinite(got) && std::isfinite(want);
            if (std::isfinite(got) && std::isfinite(want)) {
                error = std::max(error, std::fabs(got - want)); norm = std::max(norm, std::fabs(want));
            }
        }
        return finite && guards && error <= 1e-3 + 1e-4 * norm;
    }
    ~DeviceData() { hipFree(rp); hipFree(ci); hipFree(val); hipFree(b); hipFree(raw); hipFree(delay_sink); }
};

bool batch(DeviceData& d, Launcher launch, const CgroupReader& cg,
           const std::string& file, const std::string& mode,
           const std::string& event_mode, int clock_rate_khz, int delay_ms,
           int round, int slot, char label, int iters) {
    d.dirty();
    for (int i = 0; i < 5; ++i) d.launch(launch);
    check(hipDeviceSynchronize(), "diag warmup sync");
    // Poison again after warmups: a timed path that performs no output write
    // cannot inherit a correct warmup result. The synchronous copy is untimed.
    d.dirty();
    hipEvent_t delay_begin, begin, end;
    check(hipEventCreate(&delay_begin), "diag event delay begin");
    check(hipEventCreate(&begin), "diag event begin");
    check(hipEventCreate(&end), "diag event end");
    const Cgroup cg0 = cg.read();
    rusage ru0{}, ru1{}; getrusage(RUSAGE_SELF, &ru0);
    const auto wall0 = Clock::now();
    const unsigned long long delay_cycles = event_mode == "queued"
        ? static_cast<unsigned long long>(clock_rate_khz) * delay_ms : 0;
    if (delay_cycles) {
        check(hipEventRecord(delay_begin, nullptr), "diag record delay begin");
        hipLaunchKernelGGL(queue_delay, dim3(1), dim3(1), 0, nullptr, delay_cycles, d.delay_sink);
    }
    check(hipEventRecord(begin, nullptr), "diag record begin");
    for (int i = 0; i < iters; ++i) d.launch(launch);
    check(hipEventRecord(end, nullptr), "diag record end");
    const auto enqueue_end = Clock::now();
    check(hipEventSynchronize(end), "diag timed sync");
    const auto wall1 = Clock::now();
    getrusage(RUSAGE_SELF, &ru1);
    const Cgroup cg1 = cg.read();
    float event_ms = 0, actual_delay_ms = 0;
    check(hipEventElapsedTime(&event_ms, begin, end), "diag elapsed");
    if (delay_cycles) check(hipEventElapsedTime(&actual_delay_ms, delay_begin, begin), "diag delay elapsed");
    check(hipEventDestroy(delay_begin), "diag destroy delay begin");
    check(hipEventDestroy(begin), "diag destroy begin");
    check(hipEventDestroy(end), "diag destroy end");
    check(hipGetLastError(), "diag launch error");
    double error, norm; bool finite, guards;
    const bool correct = d.verify(error, norm, finite, guards);
    const double cpu_ms = timeval_ms(ru1.ru_utime) - timeval_ms(ru0.ru_utime)
                        + timeval_ms(ru1.ru_stime) - timeval_ms(ru0.ru_stime);
    const bool pass = correct && std::isfinite(event_ms) && event_ms > 0;
    std::cout << "DIAG_BATCH {\"mode\":" << quote(mode) << ",\"file\":" << quote(file)
              << ",\"event_mode\":" << quote(event_mode)
              << ",\"round\":" << round << ",\"slot\":" << slot << ",\"label\":\"" << label
              << "\",\"iters\":" << iters << ",\"event_total_ms\":" << event_ms
              << ",\"event_per_call_ms\":" << double(event_ms) / iters
              << ",\"enqueue_ms\":" << ms(wall0, enqueue_end)
              << ",\"wall_ms\":" << ms(wall0, wall1)
              << ",\"requested_delay_ms\":" << delay_ms << ",\"clock_rate_khz\":" << clock_rate_khz
              << ",\"delay_cycles\":" << delay_cycles << ",\"actual_delay_ms\":" << actual_delay_ms
              << ",\"process_cpu_ms\":" << cpu_ms
              << ",\"voluntary_context_switches\":" << ru1.ru_nvcsw - ru0.ru_nvcsw
              << ",\"involuntary_context_switches\":" << ru1.ru_nivcsw - ru0.ru_nivcsw
              << ",\"cgroup_before\":" << cg0.json() << ",\"cgroup_after\":" << cg1.json()
              << ",\"cgroup_delta\":" << delta(cg0, cg1).json()
              << ",\"finite\":" << (finite ? "true" : "false")
              << ",\"guards\":" << (guards ? "true" : "false")
              << ",\"max_error\":" << error << ",\"reference_norm\":" << norm
              << ",\"tolerance\":" << 1e-3 + 1e-4 * norm
              << ",\"pass\":" << (pass ? "true" : "false") << "}\n" << std::flush;
    return pass;
}
int positive(const char* s, int maximum) {
    char* end = nullptr; const long v = std::strtol(s, &end, 10);
    return !end || *end || v <= 0 || v > maximum ? -1 : int(v);
}
} // namespace

int main(int argc, char** argv) {
    if (argc < 7) {
        std::cerr << "usage: paired_inprocess mode event_mode iters rounds delay_ms dataset.bin [...]\n"
                     "mode: same_pointer | separate_objects (build receipt defines A/A or A/B)\n";
        return 2;
    }
    const std::string mode = argv[1];
    if (mode != "same_pointer" && mode != "separate_objects") return 2;
    const std::string event_mode = argv[2];
    if (event_mode != "natural" && event_mode != "queued") return 2;
    const int iters = positive(argv[3], 1000000), rounds = positive(argv[4], 1000);
    const int delay_ms = positive(argv[5], 1000);
    if (iters < 0 || rounds < 0 || delay_ms < 0) return 2;
    int device = 0; check(hipGetDevice(&device), "diag get device");
    hipDeviceProp_t prop{}; check(hipGetDeviceProperties(&prop, device), "diag properties");
    if (event_mode == "queued" && prop.clockRate <= 0) return 2;
    CgroupReader cg;
    std::cout << std::setprecision(12)
              << "DIAG_MODE {\"schema\":\"p2_same_process_diagnostic_v1\",\"mode\":" << quote(mode)
              << ",\"event_mode\":" << quote(event_mode)
              << ",\"pid\":" << getpid() << ",\"rounds\":" << rounds << ",\"iters\":" << iters
              << ",\"orders\":[\"ABBA\",\"BAAB\"],\"warmups_per_batch\":5,\"stream\":0,"
                 "\"guard_floats\":4,\"diagnostic_only\":true,\"replaces_old_acceptance\":false,\"datasets\":[";
    for (int arg = 6; arg < argc; ++arg) {
        if (arg != 6) std::cout << ',';
        std::cout << quote(argv[arg]);
    }
    std::cout << "]}\n" << std::flush;
    for (int arg = 6; arg < argc; ++arg) {
        Dataset ds;
        if (!load_dataset(argv[arg], ds) || ds.M <= 0 || ds.N <= 0 || ds.K < 0) return 3;
        DeviceData d(ds);
        for (int r = 0; r < rounds; ++r) {
            const std::string order = r % 2 == 0 ? "ABBA" : "BAAB";
            for (int s = 0; s < 4; ++s) {
                const char label = order[size_t(s)];
                Launcher f = label == 'A' || mode == "same_pointer" ? diag_spmm_a : diag_spmm_b;
                if (!batch(d, f, cg, argv[arg], mode, event_mode, prop.clockRate,
                           delay_ms, r, s, label, iters)) return 4;
            }
        }
    }
    std::cout << "DIAG_ALL_PASSED\n" << std::flush;
    return 0;
}
