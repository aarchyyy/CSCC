#!/usr/bin/env python3
"""Actual-body local CPU model and syntax only, not HIP/GPU evidence."""
from pathlib import Path
import hashlib,json,subprocess,tempfile,importlib.util
R=Path(__file__).resolve().parents[1];REPO=R.parents[2]
BASE=REPO/'problem-2/第二题/测试代码/solution_template.hip';CAND=R/'candidates/rowpair_adaptive_continue.hip'
D429='d429c2634b07251ef19c70bd63a21531747ac7d10024f625937c112065b77acc';C31='21ced1dbdac8dddd3f84f983441f6fe8ca9bd083353386754fecfed39b139632'
s=BASE.read_text();c=CAND.read_text()
assert hashlib.sha256(BASE.read_bytes()).hexdigest()==D429 and hashlib.sha256(CAND.read_bytes()).hexdigest()==C31
ha=c.index('// Original-p4 recomputation for one row owned entirely by this wave.')
hb=c.index('\n\n}\ntemplate<int Regs> void launch_registers',ha)
added=c[ha:hb]
clean=c[:ha]+c[hb:];clean=clean.replace('\n\n\n}\ntemplate<int Regs> void launch_registers','\n}\ntemplate<int Regs> void launch_registers',1)
add='''    if (N >= 128 && N <= 256 && N % 4 == 0 && aligned) {
        const dim3 block(64, 4);
        const size_t H = ((size_t(M) + 3u) / 4u) * 2u;
        const dim3 grid((H + 3u) / 4u);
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
size_t fallback_thread_count=0,near_threads=0,far_threads=0;
std::vector<unsigned>* cpu_writes=nullptr;
'''
 # Counter adds no mathematical computation or control decision to extracted body.
 instrumented=added.replace('    if (mismatch) {','    if (mismatch) {\n        ++fallback_thread_count;',1)
 instrumented=instrumented.replace('    bool mismatch = !near ||','    if (near) ++near_threads; else ++far_threads;\n    bool mismatch = !near ||',1)
 instrumented=instrumented.replace('    *reinterpret_cast<float4*>(C + row0 * size_t(N) + j) = acc0;','    for(size_t q=0;q<4;++q) ++cpu_writes->at(row0*size_t(N)+j+q);\n    *reinterpret_cast<float4*>(C + row0 * size_t(N) + j) = acc0;',1)
 instrumented=instrumented.replace('    if (valid1) *reinterpret_cast<float4*>(C + row1 * size_t(N) + j) = acc1;','    if (valid1) { for(size_t q=0;q<4;++q) ++cpu_writes->at(row1*size_t(N)+j+q); *reinterpret_cast<float4*>(C + row1 * size_t(N) + j) = acc1; }',1)
 suffix=r'''
int main(){
 uint32_t rng=716239;auto rnd=[&](){rng^=rng<<13;rng^=rng>>17;rng^=rng<<5;return rng;};
 size_t checks=0,thread_calls=0,sorted_pairs=0,unordered_pairs=0,late_inversions=0,nonfinite=0,identical_pairs=0,nonidentical_pairs=0;
 auto check=[&](int M,int N,int degree,int pat){
  const int K=257;std::vector<int>rp(M+1,0),ci;std::vector<float>val;std::vector<int>previous;
  for(int row=0;row<M;row++){
   int len=degree;
   if(pat==15&&row%2)len=degree+1;
   if(pat==5&&row%2)len=0;
   if(pat==6)len=(row%3==0?degree:row%3==1?0:degree/3);
   std::vector<int> cols(len);
   for(int p=0;p<len;p++)cols[p]=(pat==7||pat==8)?0:int(rnd()%K);
   if(pat!=1&&pat!=9&&pat!=11&&pat!=13&&pat!=14)std::sort(cols.begin(),cols.end());
   if(pat==2&&len>=2){cols[0]=2;cols[1]=1;}
   if(pat==3&&len>=2){cols[len-2]=2;cols[len-1]=1;late_inversions++;}
   if(pat==4&&len>=2){for(int p=0;p<len;p++)cols[p]=(p/3)%K;std::sort(cols.begin(),cols.end());}
   if(pat>=10){
    if(row%2){
     for(int p=0;p<std::min(int(previous.size()),len);p++)cols[p]=previous[p];
     if(pat==13&&len){cols[len-1]=(cols[len-1]+1)%K;late_inversions++;}
     if(pat==14&&len){int q=std::max(0,len-4);cols[q]=(cols[q]+1)%K;late_inversions++;}
     if(pat>=17&&pat<=20&&len>8){int q=4+(pat-17);cols[q]=(cols[q]+1)%K;late_inversions++;}
     if(pat>=21&&pat<=24&&len>8){int q=len-1-((pat-21)%(len-4));cols[q]=(cols[q]+1)%K;late_inversions++;}
    }
    if(pat==12){for(int p=0;p<len;p++)cols[p]=(p/3)%K;}
    if(pat==16){for(int p=0;p<len;p++)cols[p]=0;}
   }
   if(row%2==0)previous=cols;
   for(int p=0;p<len;p++){
    ci.push_back(cols[p]);float w;
    if(pat==7||pat==16){const float stress[4]={16777216.f,1.f,-16777216.f,3.f};w=stress[p%4];}
    else if(pat==8){const float stress[4]={1.e30f,1.e-20f,-1.e30f,0x1p-140f};w=stress[p%4];}
    else w=(int(rnd()%63)-31)*0.03125f;
    val.push_back(w);
   }
   rp[row+1]=int(ci.size());
  }
  for(int row=0;row<M;row+=2){if(row+1<M){bool eq=(rp[row+1]-rp[row]==rp[row+2]-rp[row+1]);if(eq)for(int p=0;p<rp[row+1]-rp[row];p++)if(ci[rp[row]+p]!=ci[rp[row+1]+p])eq=false;if(eq)identical_pairs++;else nonidentical_pairs++;}bool sorted=true;for(int rr=row;rr<std::min(row+2,M);rr++)for(int p=rp[rr]+1;p<rp[rr+1];p++)if(ci[p]<ci[p-1])sorted=false;if(sorted)sorted_pairs++;else unordered_pairs++;}
  std::vector<float>B(size_t(K)*N),a(size_t(M)*N+8,-1234.5f),b(a);
  for(auto&x:B)x=(pat==7||pat==8||pat==16)?1.f:(int(rnd()%63)-31)*0.0625f;
  for(unsigned bx=0;bx<unsigned((M+3)/4);bx++)for(unsigned y=0;y<4;y++)for(unsigned x=0;x<64;x++){
   blockIdx=dim3(bx,0);threadIdx=dim3(x,y);control_vector4(M,N,rp.data(),ci.data(),val.data(),B.data(),a.data());thread_calls++;
  }
  std::vector<unsigned>writes(size_t(M)*N,0);cpu_writes=&writes;
  const size_t H=((size_t(M)+3u)/4u)*2u;
  for(unsigned bx=0;bx<unsigned((H+3u)/4u);bx++)for(unsigned y=0;y<4;y++)for(unsigned x=0;x<64;x++){
   blockIdx=dim3(bx,0);threadIdx=dim3(x,y);csr_rowpair_register_merge(M,N,rp.data(),ci.data(),val.data(),B.data(),b.data());thread_calls++;
  }
  for(auto n:writes)if(n!=1)return false;
  if(std::memcmp(a.data(),b.data(),a.size()*sizeof(float))){std::fprintf(stderr,"mismatch M%d N%d deg%d pat%d\n",M,N,degree,pat);return false;}
  for(size_t j=size_t(M)*N;j<a.size();j++)if(a[j]!=-1234.5f||b[j]!=-1234.5f)return false;
  for(size_t j=0;j<size_t(M)*N;j++)if(!std::isfinite(b[j]))nonfinite++;
  checks++;return true;
 };
 const int degrees[]={0,1,2,3,4,5,7,8,9,31,32,33,127,128,129};
 for(int M:{0,1,2,3,4,5,7,8,9,10,15,16,17})for(int N:{128,132,192,252,256})for(int d:degrees)for(int pat=0;pat<25;pat++)if(!check(M,N,d,pat))return 2;
 for(int d:{511,1025,4099,16387})for(int pat:{0,1,3,4,7,8,10,11,12,13,14,15,16})if(!check(3,132,d,pat))return 3;
 for(int d:{16387,65539})for(int pat:{10,11,12,13,14,16,17,18,19,20,21,22,23,24})if(!check(9,128,d,pat))return 12;
 {
  const int M=9,N=132,K=257,d=9;
  std::vector<int> rp(M+1),ci(M*d);std::vector<float> val(M*d),B(size_t(K)*N),a(size_t(M)*N+8),b(a);
  const int* rp_addr=rp.data();const int* ci_addr=ci.data();const float* v_addr=val.data();const float* B_addr=B.data();const float* C_addr=b.data();
  for(int frame=0;frame<8;frame++){
   for(int row=0;row<=M;row++)rp[row]=row*d;
   if(frame==3)rp[2]--;
   if(frame==5)std::fill(rp.begin(),rp.end(),0);
   if(frame==6){rp[0]=0;for(int row=1;row<=M;row++)rp[row]=M*d;}
   for(int row=0;row<M;row++)for(int q=rp[row];q<rp[row+1];q++){
    int pos=q-rp[row];ci[q]=((row/2)*23+pos*17)%K;
    val[q]=(int((q+frame*3)%31)-15)*0.03125f;
   }
   if(frame==1)ci[rp[1]]=(ci[rp[1]]+1)%K;
   if(frame==2)ci[rp[2]-1]=(ci[rp[2]-1]+1)%K;
   for(size_t q=0;q<B.size();q++)B[q]=(int((q+frame*7)%63)-31)*0.0625f;
   std::fill(a.begin(),a.end(),-1234.5f);std::fill(b.begin(),b.end(),-1234.5f);
   std::vector<unsigned>writes(size_t(M)*N,0);cpu_writes=&writes;
   size_t near_before=near_threads,far_before=far_threads,fallback_before=fallback_thread_count;
   for(unsigned bx=0;bx<unsigned((M+3)/4);bx++)for(unsigned y=0;y<4;y++)for(unsigned x=0;x<64;x++){
    blockIdx=dim3(bx,0);threadIdx=dim3(x,y);control_vector4(M,N,rp.data(),ci.data(),val.data(),B.data(),a.data());
   }
   const size_t H=((size_t(M)+3)/4)*2;
   for(unsigned bx=0;bx<unsigned((H+3)/4);bx++)for(unsigned y=0;y<4;y++)for(unsigned x=0;x<64;x++){
    blockIdx=dim3(bx,0);threadIdx=dim3(x,y);csr_rowpair_register_merge(M,N,rp.data(),ci.data(),val.data(),B.data(),b.data());
   }
   if(rp.data()!=rp_addr||ci.data()!=ci_addr||val.data()!=v_addr||B.data()!=B_addr||b.data()!=C_addr)return 8;
   if(std::memcmp(a.data(),b.data(),a.size()*sizeof(float)))return 9;
   for(auto x:writes)if(x!=1)return 10;
   bool expected_near=frame==0||frame==2||frame==4||frame==7;
   if(bool(near_threads>near_before)!=expected_near)return 11;
   std::printf("SAME_ADDRESS_FRAME_PASS frame=%d near_threads=%zu far_threads=%zu fallback_threads=%zu bitwise=1 unique_per_output_write=1 addresses_unchanged=1\n",frame,near_threads-near_before,far_threads-far_before,fallback_thread_count-fallback_before);
  }
 }
 if(!fallback_thread_count||!near_threads||!far_threads||!unordered_pairs||!sorted_pairs||!identical_pairs||!nonidentical_pairs||nonfinite)return 4;
 std::printf("ACTUAL_ADAPTIVE_ROWPAIR_CPU_PASS cases=%zu logical_thread_calls=%zu sorted_pairs=%zu unordered_pairs=%zu late_inverse_or_mismatch_rows=%zu fallback_thread_count=%zu identical_pairs=%zu nonidentical_pairs=%zu bitwise_outputs_equal=1 guard=1 finite=1 unique_per_output_write=1\n",checks,thread_calls,sorted_pairs,unordered_pairs,late_inversions,fallback_thread_count,identical_pairs,nonidentical_pairs);
}
'''
 (t/'check.cpp').write_text(prefix+control+'\n'+instrumented+'\n'+suffix)
 for mode in ['off','fast']:
  cmd=['/usr/bin/clang++','-O2','-std=c++17','-ffp-contract='+mode,str(t/'check.cpp'),'-o',str(t/'check')];p=subprocess.run(cmd,capture_output=True,text=True);assert p.returncode==0,p.stderr
  p=subprocess.run([str(t/'check')],capture_output=True,text=True);assert p.returncode==0,p.stderr
  results.append({'kind':'actual_body_CPU_model','fp_contract':mode,'exit_code':p.returncode,'stdout':p.stdout,'scope':'serial CPU thread simulation; fallback counter instrumentation only; no GPU intrinsic/ISA/speed evidence'})
o={'schema':'p2_adaptive_continuation_local_check_v1','control_sha256':D429,'candidate_sha256':C31,'original_source_unchanged_except_added_kernel_helper_and_host_branch':True,'results':results,'GPU_executed':False,'status':'LOCAL_PASS_GPU_PENDING'}
(R/'reviews/local-adaptive-continue-boundary-check.json').write_text(json.dumps(o,ensure_ascii=False,indent=2)+'\n');print(json.dumps(o,ensure_ascii=False,indent=2))
