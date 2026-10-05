// Frontier partial-CTA and active shared-path numerics gates.
// Copied from the immutable frontier_deep_validate.hip, retaining the same
// stage3 mathematical checker and device-buffer helpers. Original 324/312
// checked-launch gates remain separate executable gates.
// Reuse the frozen stage-3 double CPU reference, finite/global-tolerance checker,
// guarded dirty output, and caller-owned nondefault stream. The original
// 111 static / 56 dynamic / 90 alignment suite is still run separately.
#define main stage3_main
#include "stage3_validate.hip"
#undef main

namespace {
constexpr uint32_t kFrontierSeed = 0x46525054u;

float frontier_fraction(std::mt19937& rng, int denominator) {
    return float(int(rng() % 20001) - 10000) / float(denominator);
}

void frontier_refresh_numbers(Dataset& d, uint32_t seed) {
    std::mt19937 rng(seed);
    for (auto& value : d.val) value = 0.5f * frontier_fraction(rng, 10003);
    for (auto& value : d.B) value = 0.5f * frontier_fraction(rng, 10007);
    validate_input(d);
}

// Every logical R8 group shares its COMPLETE ordered ci, including duplicates.
// Values are independent for each row; the reference never reuses a neighbor.
Dataset frontier_exact(const std::string& name, int M, int K, int N,
                       int degree, uint32_t seed) {
    Dataset d; d.name = name; d.M = M; d.K = K; d.N = N;
    std::mt19937 rng(seed);
    d.B.resize(size_t(K) * N);
    d.rp.push_back(0);
    for (int first = 0; first < M; first += 8) {
        std::vector<int> columns;
        for (int p = 0; p < degree; ++p) {
            // Guaranteed duplicate and descending pair when K>1 / degree>=3.
            int column = p == 0 || p == 2 ? K - 1 : (p == 1 ? 0 : int(rng() % K));
            columns.push_back(column);
        }
        for (int row = first; row < std::min(M, first + 8); ++row) {
            d.ci.insert(d.ci.end(), columns.begin(), columns.end());
            d.val.insert(d.val.end(), columns.size(), 0.f);
            d.rp.push_back(int(d.ci.size()));
        }
    }
    frontier_refresh_numbers(d, seed ^ 0x329017abu);
    return d;
}

bool frontier_ordered_match(const Dataset& d, int leader, int row) {
    const int count = d.rp[leader + 1] - d.rp[leader];
    return d.rp[row + 1] - d.rp[row] == count &&
        std::equal(d.ci.begin() + d.rp[leader], d.ci.begin() + d.rp[leader + 1],
                   d.ci.begin() + d.rp[row]);
}

void frontier_require_exact(const Dataset& d, bool distinct_weights) {
    validate_input(d);
    for (int leader = 0; leader < d.M; leader += 8) {
        for (int row = leader + 1; row < std::min(d.M, leader + 8); ++row) {
            if (!frontier_ordered_match(d, leader, row)) fail("frontier exact fixture ci mismatch");
            if (distinct_weights && d.rp[leader] != d.rp[leader + 1] &&
                std::equal(d.val.begin() + d.rp[leader], d.val.begin() + d.rp[leader + 1],
                           d.val.begin() + d.rp[row])) fail("frontier fixture reused row weights");
        }
    }
}

Dataset frontier_mixed_empty(const std::string& name, int M, int N, uint32_t seed) {
    // The first CTA mixes empty / nonempty rows (uniform fallback). The second
    // CTA is wholly empty (uniform exact match); M17 adds a live one-row tail.
    std::vector<int> counts(size_t(M), 0);
    const int first_counts[] = {0, 1, 4, 5, 8, 16, 33, 43};
    for (int row = 0; row < std::min(M, 8); ++row) counts[row] = first_counts[row];
    if (M > 16) counts[16] = 37;
    Dataset d = make_coop_lengths_case(name, 23, N, counts, seed);
    frontier_refresh_numbers(d, seed ^ 0x08133452u);
    return d;
}

Dataset frontier_cancel(const std::string& name, int N, uint32_t seed) {
    Dataset d = frontier_exact(name, 17, 23, N, 4099, seed);
    std::mt19937 rng(seed ^ 0x61700301u);
    const int pairs = 2049;
    // Same ci order per group, row-specific non-dyadic weights; positive terms
    // followed by their opposites in reverse ORIGINAL p order. Only the final
    // small residual remains in double, so a segmented/reordered sum is stressed.
    for (int leader = 0; leader < d.M; leader += 8) {
        const int begin = d.rp[leader];
        for (int p = 0; p < pairs; ++p) d.ci[begin + p] = int(rng() % d.K);
        for (int p = 0; p < pairs; ++p) d.ci[begin + pairs + p] = d.ci[begin + pairs - 1 - p];
        d.ci[begin + 2 * pairs] = d.K - 1;
        for (int row = leader; row < std::min(d.M, leader + 8); ++row) {
            const int row_begin = d.rp[row];
            if (row != leader)
                std::copy(d.ci.begin() + begin, d.ci.begin() + d.rp[leader + 1], d.ci.begin() + row_begin);
            for (int p = 0; p < pairs; ++p)
                d.val[row_begin + p] = 0.0625f * float(1 + rng() % 10000) / 10003.f;
            for (int p = 0; p < pairs; ++p)
                d.val[row_begin + pairs + p] = -d.val[row_begin + pairs - 1 - p];
            d.val[row_begin + 2 * pairs] = (row + 1) * (0.015625f / 3.0007f);
        }
    }
    frontier_require_exact(d, true);
    return d;
}

// Both probes must enter active sharing, including the final two-row CTA.
// Original-p accumulation retains a finite result; selected regroupings lose
// it. This fixture never stages rounded products or a segmented CPU-reference sum.
Dataset frontier_partial_numeric(int N, bool overflow) {
    Dataset d;
    d.name = std::string("frontier_partial_order_") +
        (overflow ? "overflow16384" : "loss16384") + "_M10_N" + std::to_string(N);
    d.M = 10; d.K = 1; d.N = N;
    constexpr int degree = 16384;
    d.B.assign(size_t(d.K) * N, 1.f);
    d.ci.assign(size_t(d.M) * degree, 0);
    d.val.assign(d.ci.size(), 0.f);
    for (int row = 0; row <= d.M; ++row) d.rp.push_back(row * degree);
    for (int row = 0; row < d.M; ++row) {
        const int start = d.rp[row];
        if (overflow) {
            // Ten distinct fp32 amplitudes, all exceeding FLT_MAX/2. Opposite
            // adjacent terms cancel in original order; grouping like signs can
            // overflow. Every input and every ordered intermediate is finite.
            const float magnitude = 1.8e38f - float(row) * 1.0e36f;
            if (!std::isfinite(magnitude) ||
                double(magnitude) * 2 <= double(std::numeric_limits<float>::max()))
                fail("partial overflow amplitude drift");
            d.val[start + 4095] = -magnitude;
            d.val[start + 4096] = magnitude;
            d.val[start + 4097] = magnitude;
            d.val[start + 4098] = -magnitude;
        } else {
            d.val[start + 4095] = 33554432.f;
            d.val[start + 4096] = -33554432.f;
            d.val[start + 4097] = float(row + 1);
        }
    }
    frontier_require_exact(d, true);
    const auto reference = cpu_reference(d);
    for (int row = 0; row < d.M; ++row) for (int col = 0; col < N; ++col) {
        const float expected = overflow ? 0.f : float(row + 1);
        if (!std::isfinite(reference[size_t(row) * N + col]) ||
            reference[size_t(row) * N + col] != expected)
            fail("partial ordered numerical reference drift");
    }
    return d;
}

std::vector<Dataset> frontier_static_cases() {
    std::vector<Dataset> cases;
    uint32_t seed = kFrontierSeed;
    // Each final CTA has two through seven live rows. Invalid M threads still
    // have to produce shared sparse slots and reach all uniform barriers.
    for (int N : {128, 256}) for (int M : {10, 11, 12, 13, 14, 15})
        for (int degree : {64, 65, 129}) {
            const std::string shape = "_degree" + std::to_string(degree) +
                "_M" + std::to_string(M) + "_N" + std::to_string(N);
            auto exact = frontier_exact("frontier_partial_exact_distinct" + shape,
                                        M, 23, N, degree, seed++);
            frontier_require_exact(exact, true);
            cases.push_back(std::move(exact));
        }
    for (int N : {128, 256}) for (bool overflow : {false, true})
        cases.push_back(frontier_partial_numeric(N, overflow));
    if (cases.size() != 40) fail("frontier partial static fixture count drift");
    return cases;
}

std::vector<Dataset> frontier_partial_dynamic_frames(int M, int N, uint32_t seed) {
    const std::string shape = "_M" + std::to_string(M) + "_N" + std::to_string(N);
    auto exact = frontier_exact("frontier_partial_dynamic_exact" + shape, M, 23, N, 129, seed);
    frontier_require_exact(exact, true);
    std::vector<Dataset> frames{exact};
    for (int offset : {4, 128}) {
        auto negative = exact;
        negative.name = (offset == 4 ? "frontier_partial_dynamic_fifth_mismatch" : "frontier_partial_dynamic_last_mismatch") + shape;
        for (int row = 0; row < M; ++row) if (row % 8) {
            int& ci = negative.ci[negative.rp[row] + offset]; ci = (ci + 1) % negative.K;
        }
        // Negative pairs preserve all rp/weights/B bits and the entire earlier
        // prefix; changing only ci rules out stale/prefix-only sharing guards.
        if (negative.rp != exact.rp || negative.val != exact.val || negative.B != exact.B)
            fail("frontier negative pair changed an unrelated input");
        for (int row = 0; row < M; ++row) if (row % 8) {
            const int leader = row - row % 8;
            if (frontier_ordered_match(negative, leader, row)) fail("negative fixture still matched");
            for (int p = 0; p < 129; ++p) {
                const bool changed = negative.ci[negative.rp[row] + p] != exact.ci[exact.rp[row] + p];
                if (changed != (p == offset)) fail("deep negative changed more than its declared ci");
            }
        }
        for (int leader = 0; leader < M; leader += 8)
            if (!std::equal(negative.ci.begin() + negative.rp[leader],
                            negative.ci.begin() + negative.rp[leader + 1],
                            exact.ci.begin() + exact.rp[leader]))
                fail("deep negative changed a leader row");
        validate_input(negative); frames.push_back(std::move(negative));
    }
    auto refreshed = exact; refreshed.name = "frontier_partial_dynamic_exact_numbers_refresh" + shape;
    frontier_refresh_numbers(refreshed, seed ^ 0x47003281u);
    frontier_require_exact(refreshed, true); frames.push_back(std::move(refreshed));
    frames.push_back(frontier_mixed_empty("frontier_partial_dynamic_rp_nnz_changed" + shape, M, N, seed ^ 0x52931471u));
    auto restored = exact; restored.name = "frontier_partial_dynamic_restore_exact" + shape;
    frontier_refresh_numbers(restored, seed ^ 0x69981322u);
    frontier_require_exact(restored, true); frames.push_back(std::move(restored));
    auto swapped = exact; swapped.name = "frontier_partial_dynamic_order_swap" + shape;
    for (int row = 0; row < M; ++row) if (row % 8) {
        const int begin = swapped.rp[row];
        // Find unequal ci after the first four, preserving the ordered prefix.
        int other = 5;
        while (other < 129 && swapped.ci[begin + other] == swapped.ci[begin + 4]) ++other;
        if (other == 129) fail("order-swap fixture has no different later column");
        std::swap(swapped.ci[begin + 4], swapped.ci[begin + other]);
        if (frontier_ordered_match(swapped, row - row % 8, row)) fail("order-swap fixture still matched");
    }
    if (swapped.rp != exact.rp || swapped.val != exact.val || swapped.B != exact.B)
        fail("order-swap fixture changed an unrelated input");
    validate_input(swapped); frames.push_back(std::move(swapped));
    auto again = exact; again.name = "frontier_partial_dynamic_final_exact_refresh" + shape;
    frontier_refresh_numbers(again, seed ^ 0x81735902u);
    frontier_require_exact(again, true); frames.push_back(std::move(again));
    if (frames.size() != 8 || frames[4].rp == exact.rp || frames[4].ci.size() == exact.ci.size())
        fail("frontier dynamic fixture count/structure-change drift");
    return frames;
}

void frontier_run_dynamic(const std::vector<Dataset>& frames) {
    DeviceBuffers device(frames);
    const int* rp = device.rp; const int* ci = device.ci;
    const float* val = device.val; const float* B = device.B; const float* C = device.output();
    for (size_t i = 0; i < frames.size(); ++i) {
        const auto& d = frames[i];
        auto reference = cpu_reference(d);
        if (rp != device.rp || ci != device.ci || val != device.val || B != device.B || C != device.output())
            fail("frontier dynamic device pointer changed");
        device.upload(d); device.poison(reference.size(), i % 2 ? -23456.5f : kPayloadValue);
        device.launch(d, device.stream);
        auto result = device.collect(reference); require_correct(d, result, "frontier-same-address-dynamic");
        std::printf("PASS frontier_dynamic_frame=%zu case=%s M=%d K=%d N=%d nnz=%zu "
                    "max_error=%.9g tolerance=%.9g same_addresses=1\n",
                    i, d.name.c_str(), d.M, d.K, d.N, d.ci.size(), result.max_error, result.tolerance);
    }
    std::printf("PASS frontier_same_address_dynamic frames=%zu M=%d N=%d "
                "nondefault_stream=1 finite=1 guards=1 double_cpu=1\n",
                frames.size(), frames.front().M, frames.front().N);
}
} // namespace

int main(int argc, char** argv) {
    bool host_only = false;
    for (int arg = 1; arg < argc; ++arg) {
        const std::string option = argv[arg];
        if (option == "--host-spec-only") host_only = true;
        else if (option == "--help") {
            std::puts("Usage: frontier_partial_validate [--host-spec-only]\n"
                      "Default: 40 static cases (3 launches each) + 12 same-address suites x 8 frames.\n"
                      "N=128/256; M=10..15; degree=64/65/129, plus ordered loss/overflow16384. Original gates run separately.\n"
                      "--host-spec-only: fixture/checker assertions only, no HIP API or GPU launch.");
            return 0;
        } else fail("unknown frontier option: " + option);
    }
    checker_selftest();
    auto cases = frontier_static_cases();
    std::vector<std::vector<Dataset>> suites;
    uint32_t seed = kFrontierSeed + 1000;
    for (int N : {128, 256}) for (int M : {10, 11, 12, 13, 14, 15})
        suites.push_back(frontier_partial_dynamic_frames(M, N, seed++));
    size_t frame_count = 0;
    for (const auto& frames : suites) frame_count += frames.size();
    if (suites.size() != 12 || frame_count != 96) fail("frontier dynamic suite count drift");
    std::printf("FRONTIER_PARTIAL_SPEC_PASS static_cases=%zu static_launches=120 dynamic_suites=%zu "
                "dynamic_frames=%zu total_checked_launches=216 seed=%u original_stage3_separate=1 original_frontier324_separate=1 original_frontier312_separate=1\n",
                cases.size(), suites.size(), frame_count, kFrontierSeed);
    if (host_only) return 0;
    int device_count = 0; HIP_CHECK(hipGetDeviceCount(&device_count));
    if (device_count == 0) fail("no HIP device");
    int device_id = 0; HIP_CHECK(hipGetDevice(&device_id));
    hipDeviceProp_t properties{}; HIP_CHECK(hipGetDeviceProperties(&properties, device_id));
    std::printf("DEVICE name=%s warpSize=%d seed=%u atol=%.9g rtol=%.9g\n",
                properties.name, properties.warpSize, kFrontierSeed, kAtol, kRtol);
    {
        DeviceBuffers device(cases);
        for (const auto& d : cases) run_case(device, d);
    }
    for (const auto& frames : suites) frontier_run_dynamic(frames);
    HIP_CHECK(hipDeviceSynchronize()); HIP_CHECK(hipGetLastError());
    std::printf("FRONTIER_PARTIAL_VALIDATION_PASS static_cases=%zu static_launches=120 dynamic_suites=%zu "
                "dynamic_frames=%zu total_checked_launches=216 original_stage3_separate=1 original_frontier324_separate=1 original_frontier312_separate=1\n",
                cases.size(), suites.size(), frame_count);
    return 0;
}
