#!/usr/bin/env python3
"""CPU-only self-audit of validator syntax/finite inputs/negative signatures.

This is not GPU validation, barrier testing, or candidate-kernel execution.
The HIP calls are a local host stub; only the independent fixture is audited.
"""
from pathlib import Path
import hashlib
import json
import subprocess
import tempfile

ROOT=Path(__file__).resolve().parents[1]
SOURCE=ROOT/'validation/aligned_heavy_stress.hip'
HEADER=ROOT.parents[1]/'第二题/测试代码/ns_spmm.h'
HIP=r'''#pragma once
#include <cstdlib>
#include <cstring>
typedef int hipError_t;typedef void* hipStream_t;
constexpr int hipSuccess=0,hipMemcpyHostToDevice=1,hipMemcpyDeviceToHost=2,hipStreamNonBlocking=1;
inline const char* hipGetErrorString(int){return "CPU_STUB_NOT_DEVICE";}
inline int hipMalloc(void** p,size_t n){return posix_memalign(p,256,n);}
inline int hipFree(void* p){free(p);return 0;}
inline int hipMemcpyAsync(void* a,const void* b,size_t n,int,hipStream_t){memcpy(a,b,n);return 0;}
inline int hipStreamCreateWithFlags(hipStream_t* p,int){*p=reinterpret_cast<void*>(1);return 0;}
inline int hipStreamDestroy(hipStream_t){return 0;}
inline int hipStreamSynchronize(hipStream_t){return 0;}
inline int hipGetLastError(){return 0;}
'''
MODEL=r'''#include <cstdint>
#include <cstdlib>
#include "ns_spmm.h"
extern "C" void ns_spmm(int M,int N,int,const int* rp,const int* ci,
    const float* values,const float* B,float* C,hipStream_t){
    const bool negative=std::getenv("P2_CPU_UNGATED_MODEL")!=nullptr;
    const bool aligned=(reinterpret_cast<uintptr_t>(B)%16==0&&reinterpret_cast<uintptr_t>(C)%16==0);
    for(int row=0;row<M;++row)for(int j=0;j<N;++j){
        double acc=0.0;const int d=rp[row+1]-rp[row];
        const bool split=negative&&aligned&&N>=128&&N<=256&&N%4==0&&d>=512
            &&int64_t(d)*M>=4*int64_t(rp[M]-rp[0]);
        if(split){for(int s=0;s<4;++s){double part=0;
            for(int p=rp[row]+int(int64_t(d)*s/4);p<rp[row]+int(int64_t(d)*(s+1)/4);++p)
                part+=double(values[p])*double(B[size_t(ci[p])*N+j]);
            acc+=part;}}
        else for(int p=rp[row];p<rp[row+1];++p)
            acc+=double(values[p])*double(B[size_t(ci[p])*N+j]);
        C[size_t(row)*N+j]=float(acc);
    }
}
'''

def main():
    review=dict(scope='CPU_MODEL_NOT_DEVICE',source_sha256=hashlib.sha256(SOURCE.read_bytes()).hexdigest())
    with tempfile.TemporaryDirectory(prefix='p2-aligned-fixture-',dir='/private/tmp') as tmp:
        tmp=Path(tmp);(tmp/'hip').mkdir();(tmp/'hip/hip_runtime.h').write_text(HIP)
        (tmp/'ns_spmm.h').write_bytes(HEADER.read_bytes());(tmp/'model.cpp').write_text(MODEL)
        command=['/usr/bin/clang++','-std=c++17','-O2','-fno-fast-math','-ffp-contract=off',
                 '-I',str(tmp),'-x','c++',str(SOURCE),str(tmp/'model.cpp'),'-o',str(tmp/'fixture')]
        build=subprocess.run(command,capture_output=True,text=True)
        review['compile_exit_code']=build.returncode;review['compile_stderr']=build.stderr
        if build.returncode:raise RuntimeError(build.stderr)
        import os
        for name,negative,code,failures in [('original_p_double',False,0,0),('ungated_split4',True,1,30)]:
            environment=dict(os.environ)
            if negative:environment['P2_CPU_UNGATED_MODEL']='1'
            run=subprocess.run([str(tmp/'fixture')],env=environment,capture_output=True,text=True)
            lines=run.stdout.splitlines();cases=[line for line in lines if line.startswith('ALIGNED_HEAVY_STRESS_CASE ')]
            failed=[line for line in cases if line.endswith('pass=0')]
            signature=[line for line in failed if 'negative_signature=1 ' in line]
            review[name]=dict(exit_code=run.returncode,calls=len(cases),failures=len(failed),
                signature_failures=len(signature),first_line=lines[0] if lines else None,
                last_line=lines[-1] if lines else None,stderr=run.stderr,
                stdout_sha256=hashlib.sha256(run.stdout.encode()).hexdigest(),
                failed_names=[line.split(' name=')[1].split(' ')[0] for line in failed])
            (ROOT/'reviews'/('aligned-fixture-cpu-'+name+'.log')).write_text(run.stdout)
            if run.returncode!=code or len(cases)!=208 or len(failed)!=failures or len(signature)!=failures:
                raise RuntimeError(json.dumps(review[name],indent=2))
    review['pass']=True
    (ROOT/'reviews/aligned-fixture-cpu-review.json').write_text(json.dumps(review,indent=2)+'\n')
    print(json.dumps(review,indent=2))

if __name__=='__main__':main()
