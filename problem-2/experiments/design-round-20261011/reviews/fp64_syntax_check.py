#!/usr/bin/env python3
"""C++17 syntax check with a fake HIP API. Not HIP compile/GPU validation."""
from pathlib import Path
import json
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parent.parent
HEADER = ROOT.parents[1] / '第二题/测试代码'
STUB = r'''
#pragma once
#include <cstddef>
#define __global__
#define __device__
#define __forceinline__ inline
#define __shared__ static
using hipStream_t = void*;
using hipError_t = int;
constexpr int hipSuccess=0, hipStreamNonBlocking=1, hipMemcpyHostToDevice=1, hipMemcpyDeviceToHost=2;
struct dim3 { unsigned x,y,z; dim3(unsigned X=1,unsigned Y=1,unsigned Z=1):x(X),y(Y),z(Z){} };
inline dim3 threadIdx, blockIdx;
struct float4 { float x,y,z,w; };
template<class T> T __shfl(T value,int,int) { return value; }
inline void __syncthreads() {}
#define hipLaunchKernelGGL(kernel,grid,block,bytes,stream,...) kernel(__VA_ARGS__)
inline const char* hipGetErrorString(int) { return "STUB"; }
inline int hipMalloc(void**,std::size_t) { return 0; }
inline int hipFree(void*) { return 0; }
inline int hipStreamCreateWithFlags(void**,unsigned) { return 0; }
inline int hipStreamDestroy(void*) { return 0; }
inline int hipMemcpyAsync(void*,const void*,std::size_t,int,void*) { return 0; }
inline int hipGetLastError() { return 0; }
inline int hipStreamSynchronize(void*) { return 0; }
'''

def run():
    results=[]
    with tempfile.TemporaryDirectory(prefix='fp64-syntax-',dir=ROOT/'reviews') as directory:
        include=Path(directory); (include/'hip').mkdir()
        (include/'hip/hip_runtime.h').write_text(STUB)
        for source in (ROOT/'candidates/fp64_heavy_split.hip', ROOT/'validation/fp64_split_stress.hip'):
            command=['/usr/bin/clang++','-x','c++','-std=c++17','-fsyntax-only','-I',str(include),'-I',str(HEADER),str(source)]
            result=subprocess.run(command,capture_output=True,text=True)
            results.append({'source':str(source.relative_to(ROOT)),'exit_code':result.returncode,'stderr':result.stderr})
    output={'scope':'Fake HIP declarations only: C++17 parsing; no device compile, ISA, runtime, resource or numerical GPU claim','results':results,'status':'CXX_SYNTAX_PASS' if all(x['exit_code']==0 for x in results) else 'CXX_SYNTAX_FAIL'}
    print(json.dumps(output,ensure_ascii=False,indent=2))
    return 0 if output['status']=='CXX_SYNTAX_PASS' else 1

if __name__=='__main__':
    raise SystemExit(run())
