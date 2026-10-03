#include "ns_spmm.h"
#include <limits>
extern "C" void ns_spmm(int M,int N,int K,const int*,const int*,const float*,const float*,float*C,hipStream_t){for(size_t t=0;t<size_t(M)*N;++t)C[t]=std::numeric_limits<float>::quiet_NaN();}
extern "C" void ns_spmm_fused_mask(int M,int N,int K,const float*,const float*,const unsigned*,float*C,hipStream_t){for(size_t t=0;t<size_t(M)*N;++t)C[t]=std::numeric_limits<float>::quiet_NaN();}
