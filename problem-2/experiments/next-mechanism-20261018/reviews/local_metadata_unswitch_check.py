#!/usr/bin/env python3
"""Local C++ syntax and actual-body CPU model; not HIP/GPU/codegen evidence."""
from pathlib import Path
import hashlib, json, subprocess, tempfile, importlib.util
ROOT=Path(__file__).resolve().parents[1]
REPO=ROOT.parents[2]
BASE=REPO/'problem-2/第二题/测试代码/solution_template.hip'
CAND=ROOT/'candidates/wave64_dual4_metadata_unswitch.hip'
D429='d429c2634b07251ef19c70bd63a21531747ac7d10024f625937c112065b77acc'
A2='e6effadf2cda6ce8ea0eac6eb77e6bd5df90f8b468d0b3a3d434671db993b7af'
def split(s):
 a=s.index('__global__ void csr_wave64_scalar_dual4(')
 b=s.index('\n}\n\n}',a)+2
 return s[:a],s[a:b],s[b:]
s=BASE.read_text(); c=CAND.read_text(); sb,sf,se=split(s); cb,cf,ce=split(c)
assert hashlib.sha256(BASE.read_bytes()).hexdigest()==D429
assert hashlib.sha256(CAND.read_bytes()).hexdigest()==A2
assert sb==cb and se==ce
spec=importlib.util.spec_from_file_location('stub',REPO/'problem-2/experiments/design-round-20261011/reviews/fp64_syntax_check.py')
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
results=[]
with tempfile.TemporaryDirectory(prefix='metadata-local-') as td:
 t=Path(td); (t/'hip').mkdir(); (t/'hip/hip_runtime.h').write_text(m.STUB+'\n#define __builtin_amdgcn_readfirstlane(x) (x)\n')
 cmd=['/usr/bin/clang++','-x','c++','-std=c++17','-fsyntax-only','-I',str(t),'-I',str(BASE.parent),str(CAND)]
 r=subprocess.run(cmd,capture_output=True,text=True);results.append({'kind':'fake_HIP_syntax_only','command':cmd,'exit_code':r.returncode,'stderr':r.stderr});assert r.returncode==0
 src='''#include <cstddef>
#include <cstdint>
#include <vector>
#include <cstring>
#include <cstdio>
#define __global__
#define __builtin_amdgcn_readfirstlane(x) (x)
struct dim3 { unsigned x,y,z; dim3(unsigned X=1,unsigned Y=1,unsigned Z=1):x(X),y(Y),z(Z){} };
dim3 threadIdx,blockIdx;
struct float4 {float x,y,z,w;};
'''+sf.replace('csr_wave64_scalar_dual4','control_dual4')+'\n'+cf.replace('csr_wave64_scalar_dual4','candidate_dual4')+r'''
int main(){
 uint32_t rng=1234567;auto next=[&](){rng^=rng<<13;rng^=rng>>17;rng^=rng<<5;return rng;};
 size_t checks=0,calls=0;
 const int degrees[]={0,1,2,3,4,5,7,8,9,31,32,33,127,128,129,511};
 for(int M: {1,3,4,5,9})for(int N:{512,516,764,768,1024,1028})for(int deg:degrees){
  int K=67; std::vector<int> rp(M+1,0),ci;std::vector<float> val;
  for(int row=0;row<M;row++){
   int len=(row%3==0?deg:row%3==1?0:deg/3);
   for(int p=0;p<len;p++){ci.push_back(next()%K);val.push_back((int(next()%31)-15)*0.03125f);}
   rp[row+1]=int(ci.size());
  }
  std::vector<float> B(size_t(K)*N),a(size_t(M)*N+8,-1234.5f),b(a);
  for(auto& x:B)x=(int(next()%63)-31)*0.0625f;
  for(unsigned by=0;by<unsigned((N+511)/512);by++)for(unsigned bx=0;bx<unsigned((M+3)/4);bx++)for(unsigned y=0;y<4;y++)for(unsigned x=0;x<64;x++){
   blockIdx=dim3(bx,by);threadIdx=dim3(x,y);
   control_dual4(M,N,rp.data(),ci.data(),val.data(),B.data(),a.data());
   candidate_dual4(M,N,rp.data(),ci.data(),val.data(),B.data(),b.data());calls++;
  }
  if(std::memcmp(a.data(),b.data(),a.size()*sizeof(float)))return 2;
  for(size_t j=size_t(M)*N;j<a.size();j++)if(a[j]!=-1234.5f||b[j]!=-1234.5f)return 3;
  checks++;
 }
 std::printf("ACTUAL_BODY_CPU_PASS cases=%zu logical_thread_calls=%zu bitwise_outputs_equal=1 guard=1\n",checks,calls);
}
'''
 (t/'probe.cpp').write_text(src)
 for flag in ['off','fast']:
  cmd=['/usr/bin/clang++','-std=c++17','-O2','-ffp-contract='+flag,str(t/'probe.cpp'),'-o',str(t/'probe')]
  build=subprocess.run(cmd,capture_output=True,text=True);assert build.returncode==0,build.stderr
  run=subprocess.run([str(t/'probe')],capture_output=True,text=True);assert run.returncode==0,run.stderr
  results.append({'kind':'actual_function_body_CPU_model','fp_contract':flag,'exit_code':run.returncode,'stdout':run.stdout,'build_stderr':build.stderr,'scope':'serial CPU thread geometry simulation, no GPU intrinsic/ISA/performance validation'})
output={'schema':'p2_metadata_local_check_v1','control_sha256':D429,'candidate_sha256':A2,'only_changed_function':'csr_wave64_scalar_dual4','host_dispatch_and_all_other_source_bytes_identical':True,'results':results,'GPU_executed':False,'status':'LOCAL_CHECK_PASS_GPU_PENDING'}
(ROOT/'reviews/local-metadata-unswitch-check.json').write_text(json.dumps(output,ensure_ascii=False,indent=2)+'\n')
print(json.dumps(output,ensure_ascii=False,indent=2))
