#define main original_validation_main
#include "next_validate.hip"
#undef main
int main(int argc, char** argv) {
    if (argc < 5) fail("usage: offset_bench ITERS B_OFFSET_FLOATS C_OFFSET_FLOATS FILE ...");
    const int iters = std::stoi(argv[1]), bo = std::stoi(argv[2]), co = std::stoi(argv[3]);
    if (iters < 1 || bo < 0 || bo > 1 || co < 0 || co > 1) fail("bad offset arguments");
    checker_selftest();
    std::vector<Dataset> cases;
    for (int i = 4; i < argc; ++i) cases.push_back(load_dataset(argv[i]));
    DeviceBuffers device(cases, bo, co);
    std::printf("OFFSET_BENCH b_offset_floats=%d c_offset_floats=%d iters=%d\n", bo, co, iters);
    for (const auto& d : cases) { run_case(device, d); time_static(device, d, iters); }
    HIP_CHECK(hipDeviceSynchronize());
    std::printf("OFFSET_PASS cases=%zu\n", cases.size());
    return 0;
}
