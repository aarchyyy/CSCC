// Independent timing-condition probe. The original evaluator remains unchanged.
// Both preparation modes call its exact run_bench(), including five warmups,
// candidate-then-naive order, HIP events, allocation, and input uploads.
#define main frozen_public_evaluator_main
#include "test_spmm.hip"
#undef main
#include <iomanip>
#include <iostream>

int main(int argc, char** argv) {
    int iters = 200;
    int preparation = -1;
    std::vector<std::string> files;
    for (int i = 1; i < argc; ++i) {
        const std::string arg = argv[i];
        if (arg == "--iters" && i + 1 < argc) {
            char* end = nullptr;
            const long parsed = std::strtol(argv[++i], &end, 10);
            if (!end || *end != '\0' || parsed <= 0 || parsed > 1000000) return 2;
            iters = static_cast<int>(parsed);
        } else if (arg == "--pre-correct" || arg == "--no-correct") {
            if (preparation != -1) return 2;
            preparation = arg == "--pre-correct" ? 1 : 0;
        } else if (arg.size() >= 2 && arg.substr(0, 2) == "--") {
            return 2;
        } else {
            files.push_back(arg);
        }
    }
    if (preparation == -1 || files.empty()) {
        std::cerr << "usage: n40_diagnostic --iters N "
                     "(--pre-correct|--no-correct) dataset.bin [dataset.bin ...]\n";
        return 2;
    }
    std::cout << std::setprecision(15);
    for (size_t i = 0; i < files.size(); ++i) {
        Dataset ds;
        if (!load_dataset(files[i], ds)) return 3;
        if (preparation && !run_correct(ds).pass) return 4;
        const BenchResult b = run_bench(ds, iters);
        std::cout << "N40_DIAGNOSTIC {\"file\":\"" << files[i]
                  << "\",\"file_index\":" << i
                  << ",\"file_count\":" << files.size()
                  << ",\"pre_correct\":" << (preparation ? "true" : "false")
                  << ",\"iters\":" << iters
                  << ",\"warmup\":5,\"candidate_ms\":" << b.spmm_ms
                  << ",\"baseline_ms\":" << b.baseline_ms
                  << ",\"speedup\":" << b.speedup
                  << ",\"gflops\":" << b.gflops << "}\n";
    }
    return 0;
}
