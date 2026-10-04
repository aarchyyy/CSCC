// Only dynamic timing from the frozen stage3 harness; all per-frame checks stay.
#define main frozen_stage3_validation_main
#include "stage3_validate.hip"
#undef main
int main(int argc, char** argv) {
    if (argc != 1) return 2;
    checker_selftest();
    auto frames = dynamic_cases();
    if (frames.size() != 56) return 3;
    run_same_address_dynamic(frames);
    time_dynamic(frames, 3);
    HIP_CHECK(hipDeviceSynchronize()); HIP_CHECK(hipGetLastError());
    std::printf("VALIDATION_PASS static_cases=0 dynamic_frames=%zu default_suite=0\n", frames.size());
    return 0;
}
