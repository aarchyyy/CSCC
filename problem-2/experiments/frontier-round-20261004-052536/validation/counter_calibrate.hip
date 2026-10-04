// Independent counter sanity workload; no ns_spmm, evaluator or sparse kernel.
// One disjoint input/output float4 streaming pass: output = input + 1.
#include <hip/hip_runtime.h>

#include <algorithm>
#include <chrono>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <iomanip>
#include <iostream>
#include <limits>
#include <stdexcept>
#include <string>
#include <vector>

namespace {
constexpr size_t GuardFloats = 64;
constexpr float GuardValue = -1234567.0f;
constexpr int Warmup = 5;
constexpr int Measured = 2;
using Clock = std::chrono::steady_clock;

static void hip_check(hipError_t status, const char* description) {
    if (status != hipSuccess)
        throw std::runtime_error(std::string(description) + ": " + hipGetErrorString(status));
}

static void require(bool condition, const char* description) {
    if (!condition) throw std::runtime_error(description);
}

// Entropy-rich deterministic dyadic fp32 data, so x+1 is exactly representable.
static float input_value(size_t index) {
    uint32_t x = uint32_t(index) * 0x9e3779b9u;
    x ^= x >> 16; x *= 0x7feb352du; x ^= x >> 15;
    const int signed_bits = int((x >> 8) & 0xffffu) - 32768;
    return float(signed_bits) * (1.0f / 32768.0f);
}

__global__ __launch_bounds__(256) void counter_stream_copy(
        const float4* __restrict__ input, float4* __restrict__ output,
        size_t vectors) {
    const size_t index = size_t(blockIdx.x) * blockDim.x + threadIdx.x;
    if (index >= vectors) return;
    float4 value = input[index];
    value.x += 1.0f; value.y += 1.0f; value.z += 1.0f; value.w += 1.0f;
    output[index] = value;
}

static void validate_output(const std::vector<float>& input,
                            const std::vector<float>& output, size_t elements) {
    for (size_t i = 0; i < GuardFloats; ++i) {
        require(output[i] == GuardValue, "output prefix guard changed");
        require(output[GuardFloats + elements + i] == GuardValue,
                "output suffix guard changed");
    }
    for (size_t i = 0; i < elements; ++i) {
        const float observed = output[GuardFloats + i];
        const float expected = input[GuardFloats + i] + 1.0f;
        require(std::isfinite(observed), "nonfinite or unwritten output");
        require(observed == expected, "incorrect streaming copy/add output");
    }
}

static int run(size_t MiB) {
    constexpr size_t MiBBytes = 1024 * 1024;
    const size_t bytes = MiB * MiBBytes;
    const size_t elements = bytes / sizeof(float);
    const size_t vectors = elements / 4;
    require(bytes % sizeof(float4) == 0, "logical byte count not float4 aligned");
    const size_t guarded_elements = elements + 2 * GuardFloats;
    const size_t guarded_bytes = sizeof(float) * guarded_elements;

    const auto host_start = Clock::now();
    std::vector<float> input(guarded_elements, GuardValue);
    std::vector<float> dirty(guarded_elements, GuardValue);
    std::vector<float> observed(guarded_elements);
    for (size_t i = 0; i < elements; ++i) input[GuardFloats + i] = input_value(i);
    std::fill(dirty.begin() + GuardFloats, dirty.begin() + GuardFloats + elements,
              std::numeric_limits<float>::quiet_NaN());
    const auto host_end = Clock::now();

    const auto runtime_start = Clock::now();
    hip_check(hipInit(0), "initialize HIP");
    hip_check(hipSetDevice(0), "select single GPU");
    hipStream_t stream;
    hip_check(hipStreamCreateWithFlags(&stream, hipStreamNonBlocking), "create stream");
    hip_check(hipStreamSynchronize(stream), "runtime stream sync");
    const auto runtime_end = Clock::now();

    float *d_input = nullptr, *d_output = nullptr;
    const auto alloc_start = Clock::now();
    hip_check(hipMalloc(&d_input, guarded_bytes), "allocate independent input");
    hip_check(hipMalloc(&d_output, guarded_bytes), "allocate independent output");
    require(d_input != d_output, "input/output allocation alias");
    const auto alloc_end = Clock::now();

    const auto upload_start = Clock::now();
    hip_check(hipMemcpyAsync(d_input, input.data(), guarded_bytes,
                            hipMemcpyHostToDevice, stream), "external input upload");
    hip_check(hipMemcpyAsync(d_output, dirty.data(), guarded_bytes,
                            hipMemcpyHostToDevice, stream), "external dirty output upload");
    hip_check(hipStreamSynchronize(stream), "external upload sync");
    const auto upload_end = Clock::now();
    const unsigned blocks = unsigned((vectors + 255) / 256);

    auto us = [](Clock::time_point a, Clock::time_point b) {
        return std::chrono::duration<double, std::micro>(b - a).count();
    };
    std::cout << std::setprecision(17);
    std::cout << "COUNTER_WORKLOAD {\"MiB\":" << MiB
              << ",\"logical_read_bytes_per_dispatch\":" << bytes
              << ",\"logical_write_bytes_per_dispatch\":" << bytes
              << ",\"allocated_device_bytes\":" << 2 * guarded_bytes
              << ",\"distinct_input_bytes\":" << bytes
              << ",\"distinct_output_bytes\":" << bytes
              << ",\"float4_vectors\":" << vectors << ",\"threads_per_CTA\":256"
              << ",\"blocks\":" << blocks
              << ",\"warmup_dispatches\":" << Warmup
              << ",\"measured_dispatches\":" << Measured
              << ",\"single_GPU\":true,\"disjoint_input_output\":true"
              << ",\"host_input_preparation_us\":" << us(host_start, host_end)
              << ",\"runtime_stream_init_us\":" << us(runtime_start, runtime_end)
              << ",\"device_allocation_us\":" << us(alloc_start, alloc_end)
              << ",\"external_initial_H2D_us\":" << us(upload_start, upload_end) << "}\n";

    for (int iteration = 0; iteration < Warmup + Measured; ++iteration) {
        if (iteration > 0) {
            hip_check(hipMemcpyAsync(d_output, dirty.data(), guarded_bytes,
                                    hipMemcpyHostToDevice, stream), "external re-poison output");
            hip_check(hipStreamSynchronize(stream), "external re-poison sync");
        }
        const auto start = Clock::now();
        hipLaunchKernelGGL(counter_stream_copy, dim3(blocks), dim3(256), 0, stream,
            reinterpret_cast<const float4*>(d_input + GuardFloats),
            reinterpret_cast<float4*>(d_output + GuardFloats), vectors);
        const hipError_t status = hipStreamSynchronize(stream);
        const auto finish = Clock::now();
        hip_check(status, "streaming copy stream wait");
        hip_check(hipGetLastError(), "streaming copy launch");
        hip_check(hipMemcpyAsync(observed.data(), d_output, guarded_bytes,
                                hipMemcpyDeviceToHost, stream), "read output and guards");
        hip_check(hipStreamSynchronize(stream), "validation D2H sync");
        validate_output(input, observed, elements);
        std::cout << "COUNTER_DISPATCH {\"dispatch\":" << iteration + 1
                  << ",\"phase\":\"" << (iteration < Warmup ? "warmup" : "measured")
                  << "\",\"phase_iteration\":" << (iteration < Warmup ? iteration : iteration - Warmup)
                  << ",\"call_wait_us\":" << us(start, finish)
                  << ",\"logical_read_bytes\":" << bytes
                  << ",\"logical_write_bytes\":" << bytes
                  << ",\"all_output_words_finite_and_exact\":true,\"output_guards\":true}\n";
    }

    float input_guards[2 * GuardFloats];
    hip_check(hipMemcpyAsync(input_guards, d_input, GuardFloats * sizeof(float),
                            hipMemcpyDeviceToHost, stream), "read input prefix guard");
    hip_check(hipMemcpyAsync(input_guards + GuardFloats, d_input + GuardFloats + elements,
                            GuardFloats * sizeof(float), hipMemcpyDeviceToHost, stream),
              "read input suffix guard");
    hip_check(hipStreamSynchronize(stream), "input guard read sync");
    for (float value : input_guards) require(value == GuardValue, "input guard changed");
    std::cout << "COUNTER_CALIBRATION_PASS {\"MiB\":" << MiB
              << ",\"validated_dispatches\":" << Warmup + Measured
              << ",\"output_words_checked_per_dispatch\":" << elements
              << ",\"input_guards\":true,\"pass\":true}\n";
    hip_check(hipFree(d_input), "free input"); hip_check(hipFree(d_output), "free output");
    hip_check(hipStreamDestroy(stream), "destroy stream");
    return 0;
}
} // namespace

int main(int argc, char** argv) {
    if (argc != 2) {
        std::cerr << "usage: counter_calibrate nMiB (recommended 64 or 256; accepted 1..1024)\n";
        return 2;
    }
    try {
        const std::string argument(argv[1]);
        require(!argument.empty() && std::all_of(argument.begin(), argument.end(),
                [](char c) { return c >= '0' && c <= '9'; }), "nMiB must be a positive integer");
        const unsigned long long MiB = std::stoull(argument);
        require(MiB >= 1 && MiB <= 1024, "nMiB must be within 1..1024");
        return run(size_t(MiB));
    } catch (const std::exception& error) {
        std::cerr << "COUNTER_CALIBRATION_FAIL: " << error.what() << '\n';
        return 1;
    }
}
