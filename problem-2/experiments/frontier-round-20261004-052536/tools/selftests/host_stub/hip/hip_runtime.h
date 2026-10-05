#pragma once
#include <cstdlib>
#include <cstring>
#include <chrono>
#define __global__
struct dim3 { unsigned int x,y,z; dim3(unsigned int a=1,unsigned int b=1,unsigned int c=1): x(a),y(b),z(c){} };
inline dim3 threadIdx, blockIdx;
using hipError_t = int;
using hipStream_t = void*;
using hipEvent_t = void*;
constexpr int hipSuccess=0, hipStreamNonBlocking=1, hipMemcpyHostToDevice=1, hipMemcpyDeviceToHost=2;
struct hipDeviceProp_t { char name[32]="HOST STUB"; int warpSize=64; };
inline const char* hipGetErrorString(int){return "host stub";}
inline int hipMalloc(void**p,size_t n){*p=std::malloc(n);return *p?0:1;}
inline int hipHostMalloc(void**p,size_t n){return hipMalloc(p,n);}
inline int hipFree(void*p){std::free(p);return 0;}
inline int hipHostFree(void*p){return hipFree(p);}
inline int hipMemcpyAsync(void*d,const void*s,size_t n,int,void*){std::memcpy(d,s,n);return 0;}
inline int hipStreamCreateWithFlags(void**p,unsigned int){*p=std::malloc(1);return 0;}
inline int hipStreamSynchronize(void*){return 0;}
inline int hipStreamDestroy(void*p){std::free(p);return 0;}
inline int hipGetLastError(){return 0;}
inline int hipGetDeviceCount(int*p){*p=1;return 0;}
inline int hipGetDevice(int*p){*p=0;return 0;}
inline int hipGetDeviceProperties(hipDeviceProp_t*p,int){*p=hipDeviceProp_t{};return 0;}
inline int hipDeviceSynchronize(){return 0;}
inline int hipEventCreate(void**p){*p=std::malloc(1);return 0;}
inline int hipEventDestroy(void*p){std::free(p);return 0;}
inline int hipEventRecord(void*,void*){return 0;}
inline int hipEventSynchronize(void*){return 0;}
inline int hipEventElapsedTime(float*p,void*,void*){*p=0;return 0;}
inline unsigned long long clock64(){return std::chrono::steady_clock::now().time_since_epoch().count();}
#define hipLaunchKernelGGL(...) ((void)0)
