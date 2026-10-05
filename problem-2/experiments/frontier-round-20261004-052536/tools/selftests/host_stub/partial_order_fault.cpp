#include "ns_spmm.h"
#include <cmath>
#include <algorithm>
// Deliberately wrong four contiguous partial sums; CPU-only harness sensitivity.
// Compile with ONLY_OVERFLOW to let the loss probe run correctly first.
extern "C" void ns_spmm(int M,int N,int,const int*rp,const int*ci,const float*v,const float*B,float*C,hipStream_t){
 for(int r=0;r<M;++r) for(int n=0;n<N;++n){
  int begin=rp[r],end=rp[r+1],len=end-begin;
  bool broken=len==16384;
#ifdef ONLY_OVERFLOW
  broken=broken&&std::fabs(v[begin+4095])>1e37f;
#endif
  float result=0.f;
  if(broken){
   float part[4]={};
   for(int q=0;q<4;++q) for(int p=begin+q*4096;p<begin+(q+1)*4096;++p)
    part[q]+=v[p]*B[size_t(ci[p])*N+n];
   for(float x:part)result+=x;
  }else for(int p=begin;p<end;++p)result+=v[p]*B[size_t(ci[p])*N+n];
  C[size_t(r)*N+n]=result;
 }
}
