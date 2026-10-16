// Independent diagnostic; frozen implementation and stage3 harness are unchanged.
// First operator after each external input update; no HIP event in the interval.
#define main frozen_stage3_validation_main
#include "stage3_validate.hip"
#undef main

int main(int argc, char** argv) {
    if (argc != 1) {
        std::fprintf(stderr, "usage: probe_dynamic_first (fixed N260 frames, 200 repeats)\n");
        return 2;
    }
    (void)argv;
    checker_selftest();
    constexpr int Repeats = 200;
    constexpr int Warmup = 5;
    const auto frames = dynamic_cases();
    if (frames.size() != 56) fail("frozen dynamic frame count differs");
    std::vector<size_t> selected;
    std::vector<std::vector<float>> references;
    for (size_t frame = 0; frame < frames.size(); ++frame) {
        const auto& d = frames[frame];
        if (d.N != 260) continue;
        validate_input(d);
        selected.push_back(frame);
        references.push_back(cpu_reference(d));
    }
    if (selected.size() != 4) fail("frozen N260 frame count differs");

    // Preserve capacities from all 56 frozen frames, as in time_dynamic(frames).
    // Runtime initialization, allocation, reference preparation and uploads are
    // outside every measured interval; addresses stay fixed across all updates.
    DeviceBuffers device(frames);
    std::printf("FIRST_DYNAMIC_PROTOCOL source_frames=%zu selected_frames=%zu "
                "repeats=%d warmup=%d source_order=frozen_original "
                "allocation_capacities=all56 nondefault_nonblocking_stream=1 "
                "scope=first_ns_spmm_plus_passed_stream_wait_after_external_upload_poison_sync "
                "no_HIP_events=1 external_prepare_and_validation_outside=1\n",
                frames.size(), selected.size(), Repeats, Warmup);
    for (size_t slot = 0; slot < selected.size(); ++slot) {
        const auto& d = frames[selected[slot]];
        std::printf("FIRST_DYNAMIC_FRAME frame=%zu case=%s M=%d K=%d N=%d nnz=%zu\n",
                    selected[slot], d.name.c_str(), d.M, d.K, d.N, d.ci.size());
    }

    const auto& first = frames[selected.front()];
    device.upload(first); device.poison(references.front().size());
    HIP_CHECK(hipStreamSynchronize(device.stream));
    for (int iteration = 0; iteration < Warmup; ++iteration)
        device.launch(first, device.stream);
    HIP_CHECK(hipStreamSynchronize(device.stream));
    require_correct(first, device.collect(references.front()), "first-dynamic-warmup");
    std::printf("FIRST_DYNAMIC_WARMUP frame=%zu calls=%d finite=1 guards=1 reference=1\n",
                selected.front(), Warmup);

    for (int repeat = 0; repeat < Repeats; ++repeat) {
        for (size_t slot = 0; slot < selected.size(); ++slot) {
            const size_t frame = selected[slot];
            const auto& d = frames[frame];
            const auto& reference = references[slot];
            device.upload(d);
            device.poison(reference.size(), repeat % 2 ? -23456.5f : kPayloadValue);
            HIP_CHECK(hipStreamSynchronize(device.stream));
            HIP_CHECK(hipGetLastError());
            // Precisely ns_spmm + its requested stream wait. Error checks,
            // poisoning, copies, reference/guard checks and stdout stay outside.
            const auto start = std::chrono::steady_clock::now();
            ns_spmm(d.M, d.N, d.K, device.rp, device.ci, device.val,
                    device.B, device.output(), device.stream);
            const hipError_t waited = hipStreamSynchronize(device.stream);
            const auto finish = std::chrono::steady_clock::now();
            HIP_CHECK(waited); HIP_CHECK(hipGetLastError());
            const auto result = device.collect(reference);
            require_correct(d, result, "first-after-external-update-serial");
            const double call_wait_us =
                std::chrono::duration<double, std::micro>(finish - start).count();
            std::printf("FIRST_DYNAMIC repeat=%d frame=%zu case=%s nnz=%zu "
                        "call_wait_us=%.9f finite=1 guards=1 max_error=%.12g tolerance=%.12g\n",
                        repeat, frame, d.name.c_str(), d.ci.size(), call_wait_us,
                        result.max_error, result.tolerance);
        }
    }
    HIP_CHECK(hipStreamSynchronize(device.stream)); HIP_CHECK(hipGetLastError());
    std::printf("FIRST_DYNAMIC_PASS selected_frames=%zu repeats=%d measured_calls=%zu "
                "finite=1 guards=1 reference=1 no_dropped_observations=1\n",
                selected.size(), Repeats, selected.size() * size_t(Repeats));
    return 0;
}
