// Standalone validation: no official evaluator, dataset, or generator changes.
#include <hip/hip_runtime.h>
#include <algorithm>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <cstdint>
#include <limits>
#include <string>
#include <vector>
#include "ns_spmm.h"

static void checked(hipError_t status, const char* operation) {
    if (status != hipSuccess) {
        std::fprintf(stderr, "HIP_ERROR %s: %s\n", operation, hipGetErrorString(status));
        std::exit(2);
    }
}
struct Case {
    std::string name;
    int M = 17, K = 33, N = 257, long_row = 13, degree = 1024;
    int second_row = -1, second_degree = 0;
    bool expected_split = false;
    std::vector<int> rp, ci;
    std::vector<float> values, B;
};
// Local boundary inputs only; original v2 and official datasets remain unchanged.
static Case make_case(const char* name, int M, int N, int long_row, int degree,
                      int second_row, int second_degree, bool expected_split) {
    Case out;
    out.name=name; out.M=M; out.N=N; out.long_row=long_row; out.degree=degree;
    out.second_row=second_row; out.second_degree=second_degree;
    out.expected_split=expected_split;
    out.B.resize(size_t(out.K)*N);
    for(int k=0;k<out.K;++k)
        for(int j=0;j<N;++j)
            out.B[size_t(k)*N+j]=float((k*13+j*7)%17-8)*0.125f;
    out.rp.push_back(0);
    for(int row=0;row<M;++row) {
        const int count=row==long_row ? degree
            : (row==second_row ? second_degree : (row%4==0 ? 0 : 5));
        for(int p=0;p<count;++p) {
            out.ci.push_back((p*17+p/7+row)%out.K); // Repeated/unsorted columns.
            out.values.push_back(float((p*5+row*3)%9-4)*0.0625f);
        }
        out.rp.push_back(int(out.ci.size()));
    }
    return out;
}
struct ExpectedDispatch { int maximum, second, owner, total; bool split; };
static ExpectedDispatch expected_dispatch(const Case& ds) {
    const int first=(ds.long_row/8)*8, last=std::min(first+8,ds.M);
    ExpectedDispatch result{0,0,0,ds.rp[last]-ds.rp[first],false};
    for(int row=first;row<last;++row) {
        const int count=ds.rp[row+1]-ds.rp[row];
        if(count>result.maximum) {
            result.second=result.maximum;result.maximum=count;result.owner=row-first;
        } else if(count>result.second) result.second=count;
    }
    result.split=result.maximum>=1024&&int64_t(result.maximum)>=4*int64_t(result.second);
    return result;
}
static std::vector<float> reference(const Case& ds) {
    std::vector<double> acc(size_t(ds.M) * ds.N, 0.0);
    for (int row = 0; row < ds.M; ++row)
        for (int p = ds.rp[row]; p < ds.rp[row + 1]; ++p) {
            const double weight = double(ds.values[p]);
            const size_t dense_row = size_t(ds.ci[p]) * ds.N;
            for (int j = 0; j < ds.N; ++j)
                acc[size_t(row) * ds.N + j] += weight * double(ds.B[dense_row + j]);
        }
    std::vector<float> result(acc.size());
    for (size_t i = 0; i < acc.size(); ++i) result[i] = float(acc[i]);
    return result;
}
int main() {
    std::vector<Case> cases;
    cases.push_back(make_case("degree1023_barrier_reject_M7", 7,257,6,1023,0,9,false));
    cases.push_back(make_case("degree1024_tail_M7", 7,511,6,1024,0,9,true));
    cases.push_back(make_case("degree1025_owner7_M8", 8,777,7,1025,0,9,true));
    cases.push_back(make_case("ratio_second255_M8", 8,257,5,1024,2,255,true));
    cases.push_back(make_case("ratio_second256_M8", 8,511,5,1024,2,256,true));
    cases.push_back(make_case("ratio_second257_M8", 8,777,5,1024,2,257,false));
    cases.push_back(make_case("degree1023_shortfast_M9", 9,257,8,1023,-1,0,false));
    cases.push_back(make_case("degree1024_single_tail_M9", 9,511,8,1024,-1,0,true));
    cases.push_back(make_case("degree1025_single_tail_M9", 9,777,8,1025,-1,0,true));
    cases.push_back(make_case("degree1024_single_tail_M17", 17,257,16,1024,-1,0,true));
    cases.push_back(make_case("ratio_exact_owner7_M17", 17,511,15,1024,8,256,true));
    cases.push_back(make_case("ratio_reject_middle_M17", 17,777,12,1024,9,257,false));
    for(const auto& ds:cases) {
        if(expected_dispatch(ds).split!=ds.expected_split) {
            std::fprintf(stderr,"INVALID_BOUNDARY_DESIGN %s\n",ds.name.c_str());
            return 3;
        }
    }
    size_t maximum_nnz = 0, maximum_B = 0, maximum_C = 0;
    for (const auto& ds : cases) {
        maximum_nnz = std::max(maximum_nnz, ds.ci.size());
        maximum_B = std::max(maximum_B, ds.B.size());
        maximum_C = std::max(maximum_C, size_t(ds.M) * ds.N);
    }
    constexpr size_t Prefix = 19, BPrefix = 17, Suffix = 23;
    constexpr float Guard = -12345.75f;
    int *d_rp = nullptr, *d_ci = nullptr;
    float *d_values = nullptr, *d_B_envelope = nullptr, *d_envelope = nullptr;
    checked(hipMalloc(reinterpret_cast<void**>(&d_rp), 18 * sizeof(int)), "malloc rp");
    checked(hipMalloc(reinterpret_cast<void**>(&d_ci), maximum_nnz * sizeof(int)), "malloc ci");
    checked(hipMalloc(reinterpret_cast<void**>(&d_values), maximum_nnz * sizeof(float)), "malloc values");
    checked(hipMalloc(reinterpret_cast<void**>(&d_B_envelope), (BPrefix + maximum_B + Suffix) * sizeof(float)), "malloc B+guards");
    float* const d_B = d_B_envelope + BPrefix;
    checked(hipMalloc(reinterpret_cast<void**>(&d_envelope), (Prefix + maximum_C + Suffix) * sizeof(float)), "malloc guards+C");
    hipStream_t stream;
    checked(hipStreamCreateWithFlags(&stream, hipStreamNonBlocking), "create nondefault stream");
    std::printf("FP64_BOUNDARIES_BEGIN cases=%zu orders=forward,reverse same_addresses=1 B_offset_floats=17 C_offset_floats=19 nondefault_stream=1 dirty_C=NaN\n", cases.size());
    std::fflush(stdout);
    bool all_pass = true;
    for (int order = 0; order < 2; ++order) {
        for (size_t index = 0; index < cases.size(); ++index) {
            const auto& ds = cases[order ? cases.size() - 1 - index : index];
            const auto expected = reference(ds);
            const size_t count = expected.size();
            const auto dispatch = expected_dispatch(ds);
            std::vector<float> dense_envelope(BPrefix + maximum_B + Suffix, Guard);
            std::copy(ds.B.begin(), ds.B.end(), dense_envelope.begin() + BPrefix);
            const auto dense_before = dense_envelope;
            std::vector<float> envelope(Prefix + maximum_C + Suffix, Guard);
            std::fill(envelope.begin() + Prefix, envelope.begin() + Prefix + count,
                      std::numeric_limits<float>::quiet_NaN());
            checked(hipMemcpyAsync(d_rp, ds.rp.data(), ds.rp.size() * sizeof(int), hipMemcpyHostToDevice, stream), "upload rp");
            checked(hipMemcpyAsync(d_ci, ds.ci.data(), ds.ci.size() * sizeof(int), hipMemcpyHostToDevice, stream), "upload ci");
            checked(hipMemcpyAsync(d_values, ds.values.data(), ds.values.size() * sizeof(float), hipMemcpyHostToDevice, stream), "upload values");
            checked(hipMemcpyAsync(d_B_envelope, dense_envelope.data(), dense_envelope.size() * sizeof(float), hipMemcpyHostToDevice, stream), "upload B+guards");
            checked(hipMemcpyAsync(d_envelope, envelope.data(), envelope.size() * sizeof(float), hipMemcpyHostToDevice, stream), "dirty output+guards");
            ns_spmm(ds.M, ds.N, ds.K, d_rp, d_ci, d_values, d_B, d_envelope + Prefix, stream);
            checked(hipGetLastError(), "launch ns_spmm");
            checked(hipMemcpyAsync(envelope.data(), d_envelope, envelope.size() * sizeof(float), hipMemcpyDeviceToHost, stream), "read output+guards");
            checked(hipMemcpyAsync(dense_envelope.data(), d_B_envelope, dense_envelope.size() * sizeof(float), hipMemcpyDeviceToHost, stream), "read B+guards");
            checked(hipStreamSynchronize(stream), "requested stream sync");
            bool finite = true, guards = true;
            double norm = 0.0, error = 0.0;
            for (size_t i = 0; i < count; ++i) {
                const float got = envelope[Prefix + i];
                finite = finite && std::isfinite(got) && std::isfinite(expected[i]);
                norm = std::max(norm, std::fabs(double(expected[i])));
                error = std::max(error, std::fabs(double(got) - double(expected[i])));
            }
            for (size_t i = 0; i < Prefix; ++i) guards = guards && envelope[i] == Guard;
            for (size_t i = Prefix + count; i < envelope.size(); ++i) guards = guards && envelope[i] == Guard;
            const double tolerance = 1e-3 + 1e-4 * norm;
            const bool input_unchanged = dense_envelope == dense_before;
            const bool pass = finite && guards && input_unchanged && error <= tolerance;
            all_pass = all_pass && pass;
            std::printf("FP64_BOUNDARY_CASE name=%s order=%d M=%d K=%d N=%d row=%d degree=%d max=%d second=%d owner=%d cta_nnz=%d expected_split=%d expected_shortfast=%d finite=%d guards=%d input_unchanged=%d max_error=%.17g tolerance=%.17g heavy_first=%.9g heavy_ref=%.9g pass=%d\n",
                ds.name.c_str(),order,ds.M,ds.K,ds.N,ds.long_row,ds.degree,
                dispatch.maximum,dispatch.second,dispatch.owner,dispatch.total,
                int(dispatch.split),int(dispatch.total<1024),int(finite),int(guards),
                int(input_unchanged),error,tolerance,
                double(envelope[Prefix+size_t(ds.long_row)*ds.N]),
                double(expected[size_t(ds.long_row)*ds.N]),int(pass));
            std::fflush(stdout);
        }
    }
    checked(hipStreamDestroy(stream), "destroy stream");
    checked(hipFree(d_rp), "free rp"); checked(hipFree(d_ci), "free ci");
    checked(hipFree(d_values), "free values"); checked(hipFree(d_B_envelope), "free B+guards");
    checked(hipFree(d_envelope), "free guards+C");
    std::printf("%s cases=%zu orders=2\n", all_pass ? "FP64_SPLIT_BOUNDARIES_PASS" : "FP64_SPLIT_BOUNDARIES_FAIL", cases.size());
    return all_pass ? 0 : 1;
}
