// Independent probe of the optional ns_spmm_fused_mask API.
#include <hip/hip_runtime.h>
#include "ns_spmm.h"
#include <algorithm>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <vector>

#define CHECK(x) do { hipError_t e=(x); if(e!=hipSuccess){std::fprintf(stderr,"HIP_ERROR %s line=%d\n",hipGetErrorString(e),__LINE__);return 2;} } while(0)
int main() {
    int pass=0, failed=0;
    for(int K : {0,1,31,32,33,65}) for(int N : {3,4,40,128}) {
        const int M=3;
        const size_t wc=std::max<size_t>(1,size_t(M)*K), bc=std::max<size_t>(1,size_t(K)*N);
        const size_t mc=std::max<size_t>(1,(size_t(K)+31)/32), cc=size_t(M)*N;
        std::vector<float> W(wc), B(bc), out(cc,12345.f), ref(cc,0.f);
        std::vector<unsigned> mask(mc,0);
        for(size_t i=0;i<wc;i++) W[i]=float(int(i%11)-5)/8.f;
        for(size_t i=0;i<bc;i++) B[i]=float(int(i%13)-6)/8.f;
        for(int k=0;k<K;k++) if(k%3!=1) mask[k/32]|=1u<<(k%32);
        // Invalid high bits in the final word must be ignored.
        if(K>0 && K%32) mask.back() |= ~((1u<<(K%32))-1u);
        for(int i=0;i<M;i++) for(int j=0;j<N;j++) {
            double s=0;
            for(int k=0;k<K;k++) if((mask[k/32]>>(k%32))&1u) s+=double(W[size_t(i)*K+k])*B[size_t(k)*N+j];
            ref[size_t(i)*N+j]=float(s);
        }
        float *dw,*db,*dc; unsigned *dm; hipStream_t stream;
        CHECK(hipMalloc(&dw,wc*sizeof(float))); CHECK(hipMalloc(&db,bc*sizeof(float)));
        CHECK(hipMalloc(&dm,mc*sizeof(unsigned))); CHECK(hipMalloc(&dc,cc*sizeof(float)));
        CHECK(hipStreamCreateWithFlags(&stream,hipStreamNonBlocking));
        CHECK(hipMemcpyAsync(dw,W.data(),wc*sizeof(float),hipMemcpyHostToDevice,stream));
        CHECK(hipMemcpyAsync(db,B.data(),bc*sizeof(float),hipMemcpyHostToDevice,stream));
        CHECK(hipMemcpyAsync(dm,mask.data(),mc*sizeof(unsigned),hipMemcpyHostToDevice,stream));
        CHECK(hipMemcpyAsync(dc,out.data(),cc*sizeof(float),hipMemcpyHostToDevice,stream));
        ns_spmm_fused_mask(M,N,K,dw,db,dm,dc,stream); CHECK(hipGetLastError());
        CHECK(hipMemcpyAsync(out.data(),dc,cc*sizeof(float),hipMemcpyDeviceToHost,stream));
        CHECK(hipStreamSynchronize(stream));
        double err=0,norm=0; bool finite=true;
        for(size_t i=0;i<cc;i++) {finite &= std::isfinite(out[i]); err=std::max(err,std::abs(double(out[i])-ref[i])); norm=std::max(norm,std::abs(double(ref[i])));}
        const double tol=0.001+0.0001*norm; const bool ok=finite&&err<=tol;
        if(ok) ++pass; else ++failed;
        std::printf("%s fused M=%d K=%d N=%d err=%.9g tol=%.9g actual0=%.9g ref0=%.9g\n",ok?"PASS":"FAIL",M,K,N,err,tol,out[0],ref[0]);
        CHECK(hipStreamDestroy(stream)); CHECK(hipFree(dw)); CHECK(hipFree(db)); CHECK(hipFree(dm)); CHECK(hipFree(dc));
    }
    std::printf("FUSED_PROBES pass=%d fail=%d\n",pass,failed);
    return failed ? 1 : 0;
}
