#pragma once
#include <cstddef>
#define __global__
#define __device__
#define __forceinline__ inline
struct dim3 { unsigned int x,y,z; dim3(unsigned int a=1,unsigned int b=1,unsigned int c=1):x(a),y(b),z(c){} };
inline dim3 threadIdx,blockIdx;
struct alignas(16) float4 { float x,y,z,w; };
using hipStream_t=void*;
constexpr int warpSize=MODEL_WAVE;
inline int __all(int p){return p;}
template<class T> T __shfl(T v,int,int){return v;}
#define hipLaunchKernelGGL(...) ((void)0)
