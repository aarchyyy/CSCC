// Reuse finite/guarded same-address verification and call+wait implementation.
// This wrapper restricts timing to dynamic frames, avoiding extra static tuning.
#define main frozen_extended_validation_main
#include "deep_validate.hip"
#undef main
int main(int argc, char** argv) {
    checker_selftest();
    std::vector<Dataset> frames;
    if (argc == 1) frames = dynamic_cases();
    else if (argc == 2) {
        std::vector<std::string> paths;
        for (const auto& e : std::filesystem::directory_iterator(argv[1]))
            if (e.is_regular_file() && e.path().extension() == ".bin") paths.push_back(e.path().string());
        std::sort(paths.begin(), paths.end());
        for (const auto& p : paths) frames.push_back(load_dataset(p));
    } else return 2;
    if (frames.empty()) return 3;
    run_same_address_dynamic(frames);
    time_dynamic(frames, 3);
    HIP_CHECK(hipDeviceSynchronize()); HIP_CHECK(hipGetLastError());
    std::printf("VALIDATION_PASS static_cases=0 dynamic_frames=%zu default_suite=0\n", frames.size());
    return 0;
}
