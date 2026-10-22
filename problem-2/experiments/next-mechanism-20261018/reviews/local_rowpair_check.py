#!/usr/bin/env python3
"""Actual-body local CPU model and syntax only, not HIP/GPU evidence."""
from pathlib import Path
import hashlib,json,subprocess,tempfile,importlib.util
R=Path(__file__).resolve().parents[1];REPO=R.parents[2]
BASE=REPO/'problem-2/第二题/测试代码/solution_template.hip';CAND=R/'candidates/rowpair_register_merge.hip'
D429='d429c2634b07251ef19c70bd63a21531747ac7d10024f625937c112065b77acc';C31='31ad995f200e0e5076ff41e1c0d347d7a650b798f8c57879f1c800b8bd618b11'
s=BASE.read_text();c=CAND.read_text()
assert hashlib.sha256(BASE.read_bytes()).hexdigest()==D429 and hashlib.sha256(CAND.read_bytes()).hexdigest()==C31
ha=c.index('// Original-p4 recomputation for one row owned entirely by this wave.')
hb=c.index('\n\n}\ntemplate<int Regs> void launch_registers',ha)
added=c[ha:hb]
clean=c[:ha]+c[hb:];clean=clean.replace('\n\n\n}\ntemplate<int Regs> void launch_registers','\n}\ntemplate<int Regs> void launch_registers',1)
add='''    if (N >= 128 && N <= 256 && N % 4 == 0 && aligned) {
        const dim3 block(64, 4);
        const dim3 grid((size_t(M) + 7) / 8);
        hipLaunchKernelGGL(csr_rowpair_register_merge, grid, block, 0, stream,
                           M, N, rp, ci, val, B, C);
        return;
    }
'''
assert clean.count(add)==1;clean=clean.replace(add,'',1)
assert clean==s,repr(clean[ha-10:ha+20])
a=s.index('__global__ void csr_wave64_scalar_vector4(');b=s.index('\n__global__ void csr_wave64_scalar_dual4',a)
control=s[a:b].replace('csr_wave64_scalar_vector4','control_vector4')
spec=importlib.util.spec_from_file_location('stub',REPO/'problem-2/experiments/design-round-20261011/reviews/fp64_syntax_check.py');m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
results=[]
with tempfile.TemporaryDirectory(prefix='rowpair-local-') as td:
 t=Path(td);(t/'hip').mkdir();(t/'hip/hip_runtime.h').write_text(m.STUB+'\n#define __builtin_amdgcn_readfirstlane(x) (x)\n')
 cmd=['/usr/bin/clang++','-x','c++','-std=c++17','-fsyntax-only','-I',str(t),'-I',str(BASE.parent),str(CAND)];p=subprocess.run(cmd,capture_output=True,text=True);assert p.returncode==0,p.stderr
 results.append({'kind':'fake_HIP_CXX17_syntax_only','exit_code':p.returncode,'stderr':p.stderr})
 prefix='''#include <cstddef>
#include <cstdint>
#include <vector>
#include <cstring>
#include <cstdio>
#include <algorithm>
#include <cmath>
#define __global__
#define __device__
#define __forceinline__ inline
#define __builtin_amdgcn_readfirstlane(x) (x)
struct dim3 { unsigned x,y,z; dim3(unsigned X=1,unsigned Y=1,unsigned Z=1):x(X),y(Y),z(Z){} };
dim3 threadIdx,blockIdx;
struct float4 {float x,y,z,w;};
size_t fallback_thread_count=0;
'''
 # Counter adds no mathematical computation or control decision to extracted body.
 instrumented=added.replace('    if (unordered) {','    if (unordered) {\n        ++fallback_thread_count;',1)
 suffix=r'''
int main(){
 uint32_t rng=716239;auto rnd=[&](){rng^=rng<<13;rng^=rng>>17;rng^=rng<<5;return rng;};
 size_t checks=0,thread_calls=0,sorted_pairs=0,unordered_pairs=0,late_inversions=0,nonfinite=0;
 auto check=[&](int M,int N,int degree,int pat){
  const int K=257;std::vector<int>rp(M+1,0),ci;std::vector<float>val;
  for(int row=0;row<M;row++){
   int len=degree;
   if(pat==5&&row%2)len=0;
   if(pat==6)len=(row%3==0?degree:row%3==1?0:degree/3);
   std::vector<int> cols(len);
   for(int p=0;p<len;p++)cols[p]=(pat==7||pat==8)?0:int(rnd()%K);
   if(pat!=1&&pat!=9)std::sort(cols.begin(),cols.end());
   if(pat==2&&len>=2){cols[0]=2;cols[1]=1;}
   if(pat==3&&len>=2){cols[len-2]=2;cols[len-1]=1;late_inversions++;}
   if(pat==4&&len>=2){for(int p=0;p<len;p++)cols[p]=(p/3)%K;std::sort(cols.begin(),cols.end());}
   for(int p=0;p<len;p++){
    ci.push_back(cols[p]);float w;
    if(pat==7){const float stress[4]={16777216.f,1.f,-16777216.f,3.f};w=stress[p%4];}
    else if(pat==8){const float stress[4]={1.e30f,1.e-20f,-1.e30f,0x1p-140f};w=stress[p%4];}
    else w=(int(rnd()%63)-31)*0.03125f;
    val.push_back(w);
   }
   rp[row+1]=int(ci.size());
  }
  for(int row=0;row<M;row+=2){bool sorted=true;for(int rr=row;rr<std::min(row+2,M);rr++)for(int p=rp[rr]+1;p<rp[rr+1];p++)if(ci[p]<ci[p-1])sorted=false;if(sorted)sorted_pairs++;else unordered_pairs++;}
  std::vector<float>B(size_t(K)*N),a(size_t(M)*N+8,-1234.5f),b(a);
  for(auto&x:B)x=(pat==7||pat==8)?1.f:(int(rnd()%63)-31)*0.0625f;
  for(unsigned bx=0;bx<unsigned((M+3)/4);bx++)for(unsigned y=0;y<4;y++)for(unsigned x=0;x<64;x++){
   blockIdx=dim3(bx,0);threadIdx=dim3(x,y);control_vector4(M,N,rp.data(),ci.data(),val.data(),B.data(),a.data());thread_calls++;
  }
  for(unsigned bx=0;bx<unsigned((M+7)/8);bx++)for(unsigned y=0;y<4;y++)for(unsigned x=0;x<64;x++){
   blockIdx=dim3(bx,0);threadIdx=dim3(x,y);csr_rowpair_register_merge(M,N,rp.data(),ci.data(),val.data(),B.data(),b.data());thread_calls++;
  }
  if(std::memcmp(a.data(),b.data(),a.size()*sizeof(float))){std::fprintf(stderr,"mismatch M%d N%d deg%d pat%d\n",M,N,degree,pat);return false;}
  for(size_t j=size_t(M)*N;j<a.size();j++)if(a[j]!=-1234.5f||b[j]!=-1234.5f)return false;
  for(size_t j=0;j<size_t(M)*N;j++)if(!std::isfinite(b[j]))nonfinite++;
  checks++;return true;
 };
 const int degrees[]={0,1,2,3,4,5,7,8,9,31,32,33,127,128,129};
 for(int M:{1,2,3,7,8,9})for(int N:{128,132,192,252,256})for(int d:degrees)for(int pat=0;pat<10;pat++)if(!check(M,N,d,pat))return 2;
 for(int d:{511,1025,4099,16387})for(int pat:{0,1,3,4,7,8})if(!check(3,132,d,pat))return 3;
 if(!fallback_thread_count||!unordered_pairs||!sorted_pairs||nonfinite)return 4;
 std::printf("ACTUAL_ROWPAIR_CPU_PASS cases=%zu logical_thread_calls=%zu sorted_pairs=%zu unordered_pairs=%zu late_inverse_rows=%zu fallback_thread_count=%zu bitwise_outputs_equal=1 guard=1 finite=1\n",checks,thread_calls,sorted_pairs,unordered_pairs,late_inversions,fallback_thread_count);
}
'''
 (t/'check.cpp').write_text(prefix+control+'\n'+instrumented+'\n'+suffix)
 for mode in ['off','fast']:
  cmd=['/usr/bin/clang++','-O2','-std=c++17','-ffp-contract='+mode,str(t/'check.cpp'),'-o',str(t/'check')];p=subprocess.run(cmd,capture_output=True,text=True);assert p.returncode==0,p.stderr
  p=subprocess.run([str(t/'check')],capture_output=True,text=True);assert p.returncode==0,p.stderr
  results.append({'kind':'actual_body_CPU_model','fp_contract':mode,'exit_code':p.returncode,'stdout':p.stdout,'scope':'serial CPU thread simulation; fallback counter instrumentation only; no GPU intrinsic/ISA/speed evidence'})
o={'schema':'p2_rowpair_local_check_v1','control_sha256':D429,'candidate_sha256':C31,'original_source_unchanged_except_added_kernel_helper_and_host_branch':True,'results':results,'GPU_executed':False,'status':'LOCAL_PASS_GPU_PENDING'}
(R/'reviews/local-rowpair-check.json').write_text(json.dumps(o,ensure_ascii=False,indent=2)+'\n');print(json.dumps(o,ensure_ascii=False,indent=2))
