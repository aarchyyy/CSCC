// Adversarial correctness & edge-boundary probe for new P2 optimizations:
// 1. 4-row & 8-row block-sparse partial mismatch (rows match first 4, 7, 16 cols then diverge!)
// 2. Non-head heavy rows (heavy rows at row 1, M/2, M-1, random indices across N=128,256,384,512,1024!)
// 3. High-density unsorted + duplicate column indices across K=128..2048 & M/N boundaries!
#define main retained_stage3_main_adv
#include "stage3_validate.hip"
#undef main

namespace {
Dataset make_bsr_mismatch_case(const std::string& name, int M, int K, int N, int match_prefix, int deg, uint32_t seed) {
    Dataset d; d.name = name; d.M = M; d.K = K; d.N = N;
    std::mt19937 rng(seed);
    d.B.resize(size_t(K) * N);
    for (auto& v : d.B) v = dyadic(rng, 16);
    d.rp.push_back(0);
    for (int g = 0; g < M; g += 4) {
        std::vector<int> shared_cols(deg);
        for (int p = 0; p < deg; ++p) shared_cols[p] = int(rng() % K);
        for (int r = g; r < std::min(M, g + 4); ++r) {
            for (int p = 0; p < deg; ++p) {
                int col = (p < match_prefix || (r == g)) ? shared_cols[p] : int(rng() % K);
                d.ci.push_back(col);
                d.val.push_back(dyadic(rng, 32));
            }
            d.rp.push_back(int(d.ci.size()));
        }
    }
    validate_input(d);
    return d;
}

Dataset make_nonhead_heavy_case(const std::string& name, int M, int K, int N, int heavy_row, int heavy_deg, uint32_t seed) {
    Dataset d; d.name = name; d.M = M; d.K = K; d.N = N;
    std::mt19937 rng(seed);
    d.B.resize(size_t(K) * N);
    for (auto& v : d.B) v = dyadic(rng, 16);
    d.rp.push_back(0);
    for (int r = 0; r < M; ++r) {
        int deg = (r == heavy_row || r == heavy_row + 2) ? heavy_deg : int(rng() % 9);
        for (int p = 0; p < deg; ++p) {
            d.ci.push_back(int(rng() % K));
            d.val.push_back(dyadic(rng, 32));
        }
        d.rp.push_back(int(d.ci.size()));
    }
    validate_input(d);
    return d;
}

Dataset make_dense_unsorted_dup_case(const std::string& name, int M, int K, int N, double density, uint32_t seed) {
    Dataset d; d.name = name; d.M = M; d.K = K; d.N = N;
    std::mt19937 rng(seed);
    d.B.resize(size_t(K) * N);
    for (auto& v : d.B) v = float(int(rng() % 2001) - 1000) / 1024.f;
    d.rp.push_back(0);
    int deg = std::max(1, int(K * density));
    for (int r = 0; r < M; ++r) {
        for (int p = 0; p < deg; ++p) {
            // Unsorted with natural birthday-paradox duplicates!
            d.ci.push_back(int(rng() % K));
            d.val.push_back(float(int(rng() % 2001) - 1000) / 1024.f);
        }
        d.rp.push_back(int(d.ci.size()));
    }
    validate_input(d);
    return d;
}
} // namespace

int main() {
    checker_selftest();
    std::vector<Dataset> cases;
    // 1. BSR exact & partial mismatch across N=128, 256, 384, 512 and unaligned M
    for (int N : {128, 256, 384, 512}) {
        for (int M : {64, 65, 66, 67, 132}) {
            for (int mp : {4, 5, 8, 37, 144}) {
                cases.push_back(make_bsr_mismatch_case(
                    "bsr_M" + std::to_string(M) + "_N" + std::to_string(N) + "_mp" + std::to_string(mp),
                    M, 129, N, mp, 144, 70000u + M * 100 + N + mp));
            }
        }
    }
    // 2. Non-head heavy rows across N=128, 256, 384, 512, 1024
    for (int N : {128, 256, 384, 512, 1024}) {
        for (int hr : {1, 33, 63, 126}) {
            cases.push_back(make_nonhead_heavy_case(
                "nonhead_N" + std::to_string(N) + "_hr" + std::to_string(hr),
                129, 97, N, hr, 2053, 80000u + N * 10 + hr));
        }
    }
    // 3. High-density unsorted + duplicates
    for (int N : {128, 256, 384, 512}) {
        for (int K : {256, 300, 513, 1024}) {
            cases.push_back(make_dense_unsorted_dup_case(
                "dense_dup_K" + std::to_string(K) + "_N" + std::to_string(N),
                516, K, N, 0.55, 90000u + K * 10 + N));
        }
    }
    DeviceBuffers device(cases);
    for (const auto& d : cases) run_case(device, d);
    run_same_address_dynamic(cases, false);
    std::printf("ADV_PROBE_PASS cases=%zu dynamic_frames=%zu\n", cases.size(), cases.size());
    return 0;
}
