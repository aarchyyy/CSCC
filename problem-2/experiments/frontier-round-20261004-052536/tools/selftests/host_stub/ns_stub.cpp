#include "ns_spmm.h"
extern "C" void ns_spmm(int M,int N,int K,const int*rp,const int*ci,const float*v,const float*B,float*C,hipStream_t){
 for(int r=0;r<M;++r)for(int n=0;n<N;++n){float x=0;for(int p=rp[r];p<rp[r+1];++p)x+=v[p]*B[size_t(ci[p])*N+n];C[size_t(r)*N+n]=float(x);}}
