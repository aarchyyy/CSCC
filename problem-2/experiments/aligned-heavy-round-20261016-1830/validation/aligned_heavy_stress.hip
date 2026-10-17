// Standalone aligned-heavy validation; official evaluator/data stay untouched.
// CPU reference is double multiplication and original CSR p-order summation.
// Every case is rewritten into the same allocations on a nondefault stream.
#include <hip/hip_runtime.h>
#include <algorithm>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <cstdint>
#include <cstring>
#include <limits>
#include <string>
#include <vector>
#include "ns_spmm.h"

static void checked(hipError_t status, const char* operation) {
    if (status != hipSuccess) {
        std::fprintf(stderr,"HIP_ERROR %s: %s\n",operation,hipGetErrorString(status));
        std::exit(2);
    }
}
enum Mode { Benign=0, Random=1, Loss25=2, Loss100=3, Overflow=4,
            ExactDoubleProduct=5, LargeRounding=6, WeightSubnormal=7,
            DenseSubnormal=8, MixedComponentGate=9 };
struct Case {
    std::string name;
    int M=17,K=37,N=256,target=16,mode=Benign;
    int bprefix=16,cprefix=20;
    bool expected_target_split=false, negative_signature=false;
    std::vector<int> rp,ci;
    std::vector<float> values,B;
};
static uint32_t next_random(uint32_t& state) {
    state^=state<<13;state^=state>>17;state^=state<<5;return state;
}
static bool expected_split(const Case& ds,int row) {
    const int degree=ds.rp[row+1]-ds.rp[row];
    const int64_t total=int64_t(ds.rp.back())-ds.rp.front();
    return ds.N>=128&&ds.N<=256&&ds.N%4==0&&ds.bprefix%4==0&&ds.cprefix%4==0
        &&degree>=512&&int64_t(degree)*ds.M>=4*total;
}
static Case make_case(std::string name,int N,const std::vector<int>& degrees,
                      int target,int mode,bool expect_split,bool negative=false) {
    Case out;out.name=name;out.M=int(degrees.size());out.N=N;out.target=target;
    out.mode=mode;out.expected_target_split=expect_split;out.negative_signature=negative;
    out.B.assign(size_t(out.K)*N,1.f);
    uint32_t random=0x813adb7u+uint32_t(N)*17u+uint32_t(mode)*31u;
    if(mode==Benign) {
        for(int k=0;k<out.K;++k)for(int j=0;j<N;++j)
            out.B[size_t(k)*N+j]=float((k*13+j*7)%17-8)*0.125f;
    } else if(mode==Random) {
        for(auto& b:out.B)b=float(int(next_random(random)%2001)-1000)/2137.f;
    } else if(mode==ExactDoubleProduct||mode==MixedComponentGate) {
        for(int j=0;j<N;++j)out.B[j]=mode==ExactDoubleProduct?1.0e38f
            :(j%4==0?1.0e38f:(j%4==1?1.f:(j%4==2?1.0e-38f:0.f)));
    } else if(mode==WeightSubnormal) out.B.assign(size_t(out.K)*N,0x1p127f);
    else if(mode==DenseSubnormal) out.B.assign(size_t(out.K)*N,0x1p-140f);
    out.rp.push_back(0);
    for(int row=0;row<out.M;++row) {
        const int base=int(out.ci.size()),count=degrees[row];
        for(int p=0;p<count;++p) {
            out.ci.push_back((p*17+p/7+row)%out.K); // Repeated and unsorted.
            float w=float((p*5+row*3)%9-4)*0.0625f;
            if(mode==Random)w=float(int(next_random(random)%2001)-1000)/2077.f;
            if(mode>=Loss25)w=0.f;
            if(row==target&&mode==WeightSubnormal)w=0x1p-140f;
            if(row==target&&mode==DenseSubnormal)w=0x1p127f;
            out.values.push_back(w);
        }
        if(row==target&&((mode>=Loss25&&mode<=LargeRounding)||mode==MixedComponentGate)) {
            if(count<8) {std::fprintf(stderr,"INVALID_STRESS_DEGREE\n");std::exit(3);}
            const int boundary=count/2;
            if(mode==Loss25||mode==Loss100) {
                const float large=mode==Loss25?0x1p25f:0x1p100f;
                out.values[base+boundary-1]=large;
                out.values[base+boundary]=-large;
                out.values[base+boundary+1]=1.f;
            } else if(mode==Overflow) {
                out.values[base+boundary-1]=-1.8e38f;
                out.values[base+boundary]=1.8e38f;
                out.values[base+boundary+1]=1.8e38f;
                out.values[base+boundary+2]=-1.8e38f;
            } else if(mode==ExactDoubleProduct||mode==MixedComponentGate) {
                out.ci[base+boundary-1]=0;out.values[base+boundary-1]=1.0e38f;
                out.ci[base+boundary]=0;out.values[base+boundary]=-1.0e38f;
                out.ci[base+boundary+1]=1;out.values[base+boundary+1]=1.f;
            } else if(mode==LargeRounding)out.values[base+17]=0x1p20f;
        }
        out.rp.push_back(int(out.ci.size()));
    }
    if(expected_split(out,target)!=expect_split) {
        std::fprintf(stderr,"INVALID_DISPATCH_DESIGN %s\n",out.name.c_str());std::exit(3);
    }
    return out;
}
static std::vector<int> sparse_degrees(int M,int target,int degree) {
    std::vector<int> result(M);
    for(int row=0;row<M;++row)result[row]=row%4==0?0:5;
    result[target]=degree;return result;
}
static std::vector<float> reference(const Case& ds) {
    std::vector<double> acc(size_t(ds.M)*ds.N,0.0);
    for(int row=0;row<ds.M;++row)for(int p=ds.rp[row];p<ds.rp[row+1];++p)
        for(int j=0;j<ds.N;++j)
            acc[size_t(row)*ds.N+j]+=double(ds.values[p])*double(ds.B[size_t(ds.ci[p])*ds.N+j]);
    std::vector<float> result(acc.size());
    for(size_t i=0;i<acc.size();++i) {
        result[i]=float(acc[i]);
        if(!std::isfinite(acc[i])||!std::isfinite(result[i])) {
            std::fprintf(stderr,"NONFINITE_CPU_REFERENCE %s index=%zu\n",ds.name.c_str(),i);
            std::exit(3);
        }
    }
    return result;
}
// This independent model does not call the GPU candidate. For loss100/exact
// products it proves that an actually reordered four-part double sum is wrong;
// a negative-control success cannot be explained by a harmless input alone.
static float split_model(const Case& ds,int parts) {
    const int first=ds.rp[ds.target],degree=ds.rp[ds.target+1]-first;
    double result=0.0;
    for(int s=0;s<parts;++s) {
        double partial=0.0;
        for(int p=first+int(int64_t(degree)*s/parts);
            p<first+int(int64_t(degree)*(s+1)/parts);++p)
            partial+=double(ds.values[p])*double(ds.B[size_t(ds.ci[p])*ds.N]);
        result+=partial;
    }
    return float(result);
}
template<class T> static bool unchanged(const std::vector<T>& a,const std::vector<T>& b) {
    return a.size()==b.size()&&std::memcmp(a.data(),b.data(),a.size()*sizeof(T))==0;
}
int main() {
    std::vector<Case> cases;
    const int widths[]={128,132,192,252,256};
    const int degrees[]={255,256,257,511,512,513,617};
    for(int N:widths)for(int degree:degrees)
        cases.push_back(make_case("degree"+std::to_string(degree)+"_N"+std::to_string(N),
            N,sparse_degrees(17,16,degree),16,Benign,degree>=512));
    for(int N:widths) {
        auto d=sparse_degrees(17,16,617);d[0]=d[1]=d[2]=617;
        cases.push_back(make_case("cluster_four_N"+std::to_string(N),N,d,16,Random,true));
        std::vector<int> dense(17,617);
        cases.push_back(make_case("allheavy_average_reject_N"+std::to_string(N),N,dense,16,Benign,false));
    }
    for(int M:{3,4,5,7,8,9,15,16,17}) {
        std::vector<int> d(M,0);d[M-1]=513;
        cases.push_back(make_case("Mtail"+std::to_string(M),132,d,M-1,Benign,M>=4));
    }
    for(int delta:{-1,0,1}) {
        std::vector<int> d(8,0);d[0]=512;d[4]=512+delta;
        cases.push_back(make_case("average_boundary_delta"+std::to_string(delta),192,d,0,
                                  Benign,delta<=0));
    }
    for(int N:widths)for(int mode=Loss25;mode<=DenseSubnormal;++mode)
        cases.push_back(make_case("numeric_mode"+std::to_string(mode)+"_N"+std::to_string(N),
            N,sparse_degrees(17,16,617),16,mode,true,
            mode==Loss100||mode==ExactDoubleProduct));
    for(int N:widths)
        cases.push_back(make_case("mixed_component_gate_N"+std::to_string(N),N,
            sparse_degrees(17,16,617),16,MixedComponentGate,true,true));
    // Same shape, addresses and allocations; every upload changes row pointers,
    // values and B. The 511/512/617 transitions catch stale degree dispatch.
    for(int frame=0;frame<5;++frame) {
        const int degree=frame%2?511:617;
        cases.push_back(make_case("dynamic_same_shape_frame"+std::to_string(frame),256,
            sparse_degrees(17,frame%2?3:16,degree),frame%2?3:16,
            frame%2?Benign:Random,degree>=512));
    }
    Case misalignedB=make_case("misaligned_B_reject",132,sparse_degrees(17,16,617),16,Benign,true);
    misalignedB.bprefix=17;misalignedB.expected_target_split=false;cases.push_back(misalignedB);
    Case misalignedC=make_case("misaligned_C_reject",256,sparse_degrees(17,16,617),16,Benign,true);
    misalignedC.cprefix=21;misalignedC.expected_target_split=false;cases.push_back(misalignedC);

    size_t max_rp=0,max_nnz=0,max_B=0,max_C=0;
    int negative_cases=0;
    for(const auto& ds:cases) {
        const auto expected=reference(ds);
        if(expected_split(ds,ds.target)!=ds.expected_target_split) {
            std::fprintf(stderr,"INVALID_POSTMUTATION_DISPATCH %s\n",ds.name.c_str());return 3;
        }
        const double ref=double(expected[size_t(ds.target)*ds.N]);
        if(ds.negative_signature) {
            ++negative_cases;
            const double tolerance=1e-3+1e-4*std::fabs(ref);
            if(!expected_split(ds,ds.target)||std::fabs(double(split_model(ds,4))-ref)<=tolerance) {
                std::fprintf(stderr,"INEFFECTIVE_NEGATIVE_SIGNATURE %s\n",ds.name.c_str());return 3;
            }
        }
        max_rp=std::max(max_rp,ds.rp.size());max_nnz=std::max(max_nnz,ds.ci.size());
        max_B=std::max(max_B,ds.B.size());max_C=std::max(max_C,expected.size());
    }
    constexpr size_t MaxPrefix=32,Suffix=32;
    constexpr float Guard=-12345.75f;
    int *d_rp=nullptr,*d_ci=nullptr;
    float *d_values=nullptr,*d_B_env=nullptr,*d_C_env=nullptr;
    checked(hipMalloc(reinterpret_cast<void**>(&d_rp),max_rp*sizeof(int)),"malloc rp");
    checked(hipMalloc(reinterpret_cast<void**>(&d_ci),max_nnz*sizeof(int)),"malloc ci");
    checked(hipMalloc(reinterpret_cast<void**>(&d_values),max_nnz*sizeof(float)),"malloc values");
    checked(hipMalloc(reinterpret_cast<void**>(&d_B_env),(MaxPrefix+max_B+Suffix)*sizeof(float)),"malloc B guards");
    checked(hipMalloc(reinterpret_cast<void**>(&d_C_env),(MaxPrefix+max_C+Suffix)*sizeof(float)),"malloc C guards");
    hipStream_t stream;checked(hipStreamCreateWithFlags(&stream,hipStreamNonBlocking),"create nondefault stream");
    std::printf("ALIGNED_HEAVY_STRESS_BEGIN cases=%zu orders=2 negative_signature_cases=%d same_allocations=1 nondefault_stream=1 dirty_C=NaN expected_segments=4 expected_min_degree=512 expected_ratio=4\n",cases.size(),negative_cases);
    bool all_pass=true;int failures=0,negative_failures=0;
    for(int order=0;order<2;++order)for(size_t index=0;index<cases.size();++index) {
        const Case& ds=cases[order?cases.size()-1-index:index];
        const auto expected=reference(ds);const size_t count=expected.size();
        std::vector<float> Benv(MaxPrefix+max_B+Suffix,Guard),Cenv(MaxPrefix+max_C+Suffix,Guard);
        std::copy(ds.B.begin(),ds.B.end(),Benv.begin()+ds.bprefix);
        std::fill(Cenv.begin()+ds.cprefix,Cenv.begin()+ds.cprefix+count,std::numeric_limits<float>::quiet_NaN());
        const auto beforeB=Benv;
        auto readrp=ds.rp,readci=ds.ci;auto readvalues=ds.values;
        checked(hipMemcpyAsync(d_rp,ds.rp.data(),ds.rp.size()*sizeof(int),hipMemcpyHostToDevice,stream),"upload rp");
        checked(hipMemcpyAsync(d_ci,ds.ci.data(),ds.ci.size()*sizeof(int),hipMemcpyHostToDevice,stream),"upload ci");
        checked(hipMemcpyAsync(d_values,ds.values.data(),ds.values.size()*sizeof(float),hipMemcpyHostToDevice,stream),"upload values");
        checked(hipMemcpyAsync(d_B_env,Benv.data(),Benv.size()*sizeof(float),hipMemcpyHostToDevice,stream),"upload B guards");
        checked(hipMemcpyAsync(d_C_env,Cenv.data(),Cenv.size()*sizeof(float),hipMemcpyHostToDevice,stream),"dirty C guards");
        float* Bptr=d_B_env+ds.bprefix;float* Cptr=d_C_env+ds.cprefix;
        const bool aligned=(reinterpret_cast<uintptr_t>(Bptr)%16==0&&reinterpret_cast<uintptr_t>(Cptr)%16==0);
        if(aligned!=(ds.bprefix%4==0&&ds.cprefix%4==0)) {
            std::fprintf(stderr,"UNEXPECTED_ALLOCATION_ALIGNMENT\n");return 3;
        }
        ns_spmm(ds.M,ds.N,ds.K,d_rp,d_ci,d_values,Bptr,Cptr,stream);
        checked(hipGetLastError(),"launch ns_spmm");
        checked(hipMemcpyAsync(Cenv.data(),d_C_env,Cenv.size()*sizeof(float),hipMemcpyDeviceToHost,stream),"read C guards");
        checked(hipMemcpyAsync(Benv.data(),d_B_env,Benv.size()*sizeof(float),hipMemcpyDeviceToHost,stream),"read B guards");
        checked(hipMemcpyAsync(readrp.data(),d_rp,readrp.size()*sizeof(int),hipMemcpyDeviceToHost,stream),"read rp");
        checked(hipMemcpyAsync(readci.data(),d_ci,readci.size()*sizeof(int),hipMemcpyDeviceToHost,stream),"read ci");
        checked(hipMemcpyAsync(readvalues.data(),d_values,readvalues.size()*sizeof(float),hipMemcpyDeviceToHost,stream),"read values");
        checked(hipStreamSynchronize(stream),"requested stream sync");
        bool finite=true,guards=true;double norm=0,error=0;
        for(size_t i=0;i<count;++i) {
            const double got=double(Cenv[ds.cprefix+i]);finite=finite&&std::isfinite(got);
            norm=std::max(norm,std::fabs(double(expected[i])));
            error=std::max(error,std::fabs(got-double(expected[i])));
        }
        for(size_t i=0;i<size_t(ds.cprefix);++i)guards=guards&&Cenv[i]==Guard;
        for(size_t i=size_t(ds.cprefix)+count;i<Cenv.size();++i)guards=guards&&Cenv[i]==Guard;
        const bool input_unchanged=unchanged(Benv,beforeB)&&unchanged(readrp,ds.rp)
            &&unchanged(readci,ds.ci)&&unchanged(readvalues,ds.values);
        const double tolerance=1e-3+1e-4*norm;
        const bool pass=finite&&guards&&input_unchanged&&error<=tolerance;
        all_pass=all_pass&&pass;if(!pass)++failures;
        if(!pass&&ds.negative_signature)++negative_failures;
        int splitrows=0;for(int r=0;r<ds.M;++r)splitrows+=int(expected_split(ds,r));
        std::printf("ALIGNED_HEAVY_STRESS_CASE name=%s order=%d M=%d K=%d N=%d row=%d degree=%d nnz=%d aligned=%d expected_split=%d expected_split_rows=%d negative_signature=%d finite=%d ref_finite=1 guards=%d input_unchanged=%d max_error=%.17g tolerance=%.17g target_first=%.9g target_ref=%.9g model_split2=%.9g model_split4=%.9g model_split8=%.9g pass=%d\n",
            ds.name.c_str(),order,ds.M,ds.K,ds.N,ds.target,ds.rp[ds.target+1]-ds.rp[ds.target],ds.rp.back(),int(aligned),int(ds.expected_target_split),splitrows,int(ds.negative_signature),int(finite),int(guards),int(input_unchanged),error,tolerance,double(Cenv[ds.cprefix+size_t(ds.target)*ds.N]),double(expected[size_t(ds.target)*ds.N]),double(split_model(ds,2)),double(split_model(ds,4)),double(split_model(ds,8)),int(pass));
        std::fflush(stdout);
    }
    checked(hipStreamDestroy(stream),"destroy stream");
    checked(hipFree(d_rp),"free rp");checked(hipFree(d_ci),"free ci");
    checked(hipFree(d_values),"free values");checked(hipFree(d_B_env),"free B guards");checked(hipFree(d_C_env),"free C guards");
    std::printf("%s cases=%zu orders=2 failures=%d negative_signature_failures=%d\n",all_pass?"ALIGNED_HEAVY_STRESS_PASS":"ALIGNED_HEAVY_STRESS_FAIL",cases.size(),failures,negative_failures);
    return all_pass?0:1;
}
