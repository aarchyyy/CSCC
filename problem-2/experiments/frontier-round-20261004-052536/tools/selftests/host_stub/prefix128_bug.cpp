#include "ns_spmm.h"
#include <algorithm>
// Deliberately broken CPU adapter: accepts equality of ONLY the first 128 ci.
// Local harness sensitivity test, never a DCU implementation or benchmark.
extern "C" void ns_spmm(int M,int N,int,const int*rp,const int*ci,const float*v,const float*B,float*C,hipStream_t){
 for(int first=0;first<M;first+=8){
  bool match=std::min(M-first,8)>=2;
  for(int r=first;r<std::min(M,first+8);++r){
   const int len=rp[r+1]-rp[r];
   if(len!=rp[first+1]-rp[first]){match=false;continue;}
   for(int q=0;q<std::min(128,len);++q)if(ci[rp[r]+q]!=ci[rp[first]+q])match=false;
  }
  for(int r=first;r<std::min(M,first+8);++r)for(int n=0;n<N;++n){
   float x=0;for(int p=rp[r];p<rp[r+1];++p){int c=match?ci[rp[first]+p-rp[r]]:ci[p];x+=v[p]*B[size_t(c)*N+n];}C[size_t(r)*N+n]=x;
  }
 }
}
