// Supplemental remainder coverage for the five-load vector4 heavy-row loop.
// Build with the frozen validation-tool include directory and one candidate.
// No change is made to the official evaluator or the retained validation tool.
#define main retained_stage3_main
#include "stage3_validate.hip"
#undef main

namespace {
Dataset make_heavy_tail_case(int M, int N, int degree) {
    const std::string name = "heavy_tail_M" + std::to_string(M) + "_N" +
        std::to_string(N) + "_D" + std::to_string(degree);
    constexpr int K = 31;
    const uint32_t seed = 114000u + uint32_t(M * 1000 + N * 30 + degree);
    Dataset d = make_case(name, M, K, N, 0, seed);
    std::mt19937 rng(seed + 1u);
    // Positive dyadic contributions make a dropped tail term observable while
    // avoiding an unrelated floating-point cancellation stress in this probe.
    for (auto& value : d.B) value = float(16u + rng() % 17u) / 32.f;
    d.rp.assign(1, 0);
    d.ci.clear();
    d.val.clear();
    for (int row = 0; row < M; ++row) {
        const int count = row == 0 ? degree : row % 5;
        for (int p = 0; p < count; ++p) {
            d.ci.push_back(int(rng() % K));
            d.val.push_back(float(16u + rng() % 17u) / 32.f);
        }
        d.rp.push_back(int(d.ci.size()));
    }
    validate_input(d);
    const int degree0 = d.rp[1] - d.rp[0];
    const int degree1 = d.rp[2] - d.rp[1];
    const int total = d.rp.back() - d.rp.front();
    if (!(M >= 64 && degree0 >= 256 &&
          int64_t(degree0) * M >= 4 * int64_t(total) && degree0 != degree1))
        fail("tail probe did not establish use_strided conditions");
    return d;
}
} // namespace

int main() {
    checker_selftest();
    bool seen_remainder[5] = {};
    int cases = 0;
    int dynamic_frames = 0;
    for (int M : {65, 67}) {
        for (int N : {256, 512}) {
            std::vector<Dataset> frames;
            for (int degree = 256; degree <= 275; ++degree) {
                frames.push_back(make_heavy_tail_case(M, N, degree));
                if (N == 256) {
                    for (int segment = 0; segment < 4; ++segment) {
                        const int begin = degree * segment / 4;
                        const int end = degree * (segment + 1) / 4;
                        seen_remainder[(end - begin) % 5] = true;
                    }
                }
            }
            DeviceBuffers device(frames);
            // run_case checks nondefault stream, two dirty-C payloads, a repeat
            // without reset, finite values and both output guard regions.
            for (const auto& d : frames) {
                run_case(device, d);
                ++cases;
            }
            // Allocations stay fixed while row_ptr/indices/values/B are replaced.
            run_same_address_dynamic(frames);
            dynamic_frames += int(frames.size());
        }
    }
    for (int remainder = 0; remainder < 5; ++remainder)
        if (!seen_remainder[remainder]) fail("missing modulo-five segment tail");
    std::printf("HEAVY_TAIL_PASS cases=%d dynamic_frames=%d "
                "segment_mod5=0,1,2,3,4 M=65,67 N=256,512 degree=256..275\n",
                cases, dynamic_frames);
    return 0;
}
