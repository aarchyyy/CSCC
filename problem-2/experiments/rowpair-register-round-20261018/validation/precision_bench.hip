// Independent precision reporter: include the frozen evaluator unchanged,
// reuse its loading and HIP event benchmark, replace only this executable's main.
#define main frozen_public_evaluator_main
#include "test_spmm.hip"
#undef main
#include <iomanip>
#include <iostream>

int main(int argc, char** argv) {
    if (argc < 3) {
        std::cerr << "usage: precision_bench iters dataset.bin [dataset.bin ...]\n";
        return 2;
    }
    const int iters = std::atoi(argv[1]);
    if (iters <= 0) return 2;
    std::cout << std::setprecision(12);
    for (int i = 2; i < argc; ++i) {
        Dataset ds;
        if (!load_dataset(argv[i], ds)) return 3;
        CorrectResult cr = run_correct(ds);
        if (!cr.pass) return 4;
        BenchResult b = run_bench(ds, iters);
        std::cout << "PRECISION {\"file\":\"" << argv[i]
                  << "\",\"iters\":" << iters
                  << ",\"candidate_ms\":" << b.spmm_ms
                  << ",\"baseline_ms\":" << b.baseline_ms
                  << ",\"speedup\":" << b.speedup
                  << ",\"gflops\":" << b.gflops << "}\n";
    }
    return 0;
}
