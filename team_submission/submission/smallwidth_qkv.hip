#include <hip/hip_runtime.h>
#include <hip/hip_fp16.h>
#include <math.h>
// Bit formulas independently checked against all 256 one-hot-derived entries.
#ifndef MMAC_TRANSPOSE
#define MMAC_TRANSPOSE 1
#endif
#define M_TILE blockIdx.x
#define N_TILE blockIdx.y
#define OUT_M(l,j) (MMAC_TRANSPOSE ? ((l>>4)+4*(j)) : ((l)&15))
#define OUT_N(l,j) (MMAC_TRANSPOSE ? ((l)&15) : ((l>>4)+4*(j)))

typedef _Float16 H4 __attribute__((ext_vector_type(4)));
typedef float F4 __attribute__((ext_vector_type(4)));
// Meta: (macroN/16) | staggerU<<8 | strideShift<<16 | GSU<<24.
// Only shape-selected, independently verified DTK/gfx936 parameters are accepted.
__device__ __forceinline__ int start_chunk(int tile_n,int meta,int loops){
 int stagger=(meta>>8)&255,shift=(meta>>16)&15,macro=(meta&255)*16;
 if(!stagger)return 0;
 while((stagger<<shift)>loops)stagger>>=1;
 return stagger?(((tile_n*16/macro)&(stagger-1))<<shift):0;
}
template<int K> __device__ __forceinline__ void load_pair(
 const _Float16* __restrict__ x,const _Float16* __restrict__ w,int m,int tile_n,int group,int z,H4&a,H4&b){
 int lane=threadIdx.x&63,row=M_TILE*16+(lane&15),col=tile_n*16+(lane&15),kk=group*32+z*16+(lane>>4)*4;
 H4 ax={0,0,0,0};
 if(row<m)ax=*reinterpret_cast<const H4*>(x+row*K+kk);
 H4 bw=*reinterpret_cast<const H4*>(w+col*K+kk);
 if constexpr(MMAC_TRANSPOSE){a=bw;b=ax;}else{a=ax;b=bw;}
}
template<int K,int S> __device__ __forceinline__ F4 part_dot(
 const _Float16* __restrict__ x,const _Float16* __restrict__ w,int m,int tile_n,int part,int meta){
 constexpr int loops=K/32/S;
 int begin=start_chunk(tile_n,meta,loops);F4 acc={0,0,0,0};
 H4 a0,b0,a1,b1;int group=part+begin*S;
 load_pair<K>(x,w,m,tile_n,group,0,a0,b0);load_pair<K>(x,w,m,tile_n,group,1,a1,b1);
 for(int iteration=0;iteration<loops;++iteration){
  H4 na0,nb0,na1,nb1;
  if(iteration+1<loops){int next=part+((iteration+1+begin)%loops)*S;
   load_pair<K>(x,w,m,tile_n,next,0,na0,nb0);load_pair<K>(x,w,m,tile_n,next,1,na1,nb1);
  }
  acc=__builtin_amdgcn_mmac_f32_16x16x16f16(a0,b0,acc);
  acc=__builtin_amdgcn_mmac_f32_16x16x16f16(a1,b1,acc);
  if(iteration+1<loops){a0=na0;b0=nb0;a1=na1;b1=nb1;}
 }
 return acc;
}
struct DotPair { F4 first,second; };
struct TwoFragments { H4 a,b,c,d; };
template<int K> __device__ __forceinline__ TwoFragments load_two(
 const _Float16* __restrict__ x,const _Float16* __restrict__ w0,const _Float16* __restrict__ w1,
 int m,int tile0,int tile1,int group0,int group1,int z){
 TwoFragments f;load_pair<K>(x,w0,m,tile0,group0,z,f.a,f.b);
 if(group0==group1){
  int lane=threadIdx.x&63,col=tile1*16+(lane&15),kk=group1*32+z*16+(lane>>4)*4;
  H4 ww=*reinterpret_cast<const H4*>(w1+col*K+kk);
  if constexpr(MMAC_TRANSPOSE){f.c=ww;f.d=f.b;}else{f.c=f.a;f.d=ww;}
 }else load_pair<K>(x,w1,m,tile1,group1,z,f.c,f.d);
 return f;
}
template<int K,int S> __device__ __forceinline__ DotPair part_pair(
 const _Float16* __restrict__ x,const _Float16* __restrict__ w0,const _Float16* __restrict__ w1,
 int m,int tile0,int tile1,int part,int meta0,int meta1){
 constexpr int loops=K/32/S;int begin0=start_chunk(tile0,meta0,loops),begin1=start_chunk(tile1,meta1,loops);
 DotPair result={{0,0,0,0},{0,0,0,0}};
 TwoFragments f0=load_two<K>(x,w0,w1,m,tile0,tile1,part+begin0*S,part+begin1*S,0);
 TwoFragments f1=load_two<K>(x,w0,w1,m,tile0,tile1,part+begin0*S,part+begin1*S,1);
 for(int iteration=0;iteration<loops;++iteration){
  TwoFragments n0,n1;
  if(iteration+1<loops){int g0=part+((iteration+1+begin0)%loops)*S,g1=part+((iteration+1+begin1)%loops)*S;
   n0=load_two<K>(x,w0,w1,m,tile0,tile1,g0,g1,0);n1=load_two<K>(x,w0,w1,m,tile0,tile1,g0,g1,1);
  }
  result.first=__builtin_amdgcn_mmac_f32_16x16x16f16(f0.a,f0.b,result.first);
  result.second=__builtin_amdgcn_mmac_f32_16x16x16f16(f0.c,f0.d,result.second);
  result.first=__builtin_amdgcn_mmac_f32_16x16x16f16(f1.a,f1.b,result.first);
  result.second=__builtin_amdgcn_mmac_f32_16x16x16f16(f1.c,f1.d,result.second);
  if(iteration+1<loops){f0=n0;f1=n1;}
 }
 return result;
}
template<int S> __device__ __forceinline__ F4 merge_parts(F4 value,float*shared){
 if constexpr(S>1){
  int lane=threadIdx.x&63,part=threadIdx.x>>6;
  #pragma unroll
  for(int j=0;j<4;++j)shared[part*256+lane*4+j]=value[j];
  __syncthreads();
  if(part==0){
   #pragma unroll
   for(int j=0;j<4;++j){value[j]=shared[lane*4+j];
    #pragma unroll
    for(int p=1;p<S;++p)value[j]+=shared[p*256+lane*4+j];
   }
  }
 }
 return value;
}
__global__ __launch_bounds__(64) void fused_gate_up_silu(
 const _Float16*x,const _Float16*w,__half*y,__half*raw,int m,int meta){
 int tile=N_TILE,lane=threadIdx.x;
 DotPair pair=part_pair<1536,1>(x,w,w+8960*1536,m,tile,tile,0,meta,meta);
 F4 g=pair.first,u=pair.second;
 #pragma unroll
 for(int j=0;j<4;++j){int row=M_TILE*16+OUT_M(lane,j),col=tile*16+OUT_N(lane,j);
  if(row<m){__half gh=__float2half_rn(g[j]),uh=__float2half_rn(u[j]);
   if(raw){raw[row*17920+col]=gh;raw[row*17920+8960+col]=uh;}
   float gf=__half2float(gh);__half sh=__float2half_rn(gf/(1.0f+expf(-gf)));
   y[row*8960+col]=__float2half_rn(__half2float(sh)*__half2float(uh));
  }
 }
 return;
}
template<int S,bool KV> __global__ __launch_bounds__(S*64) void fused_qkv_rope(
 const _Float16*x,const _Float16*w,const _Float16*b,const __half*cos,const __half*sin,
 __half*q,__half*k,__half*v,int m,int qmeta,int kmeta,int vmeta){
 int lane=threadIdx.x&63,part=threadIdx.x>>6,block=N_TILE;
 bool value=KV&&block>=8;int tile=value?block-8:(block/4)*8+block%4;
 int offset=KV?(value?1792:1536):0,meta=KV?(value?vmeta:kmeta):qmeta;
 DotPair pair;
 if(value){pair.first=part_dot<1536,S>(x,w+offset*1536,m,tile,part,meta);pair.second={0,0,0,0};}
 else pair=part_pair<1536,S>(x,w+offset*1536,w+offset*1536,m,tile,tile^4,part,meta,meta);
 __shared__ float sa[S*256],sz[S*256];
 F4 a=merge_parts<S>(pair.first,sa),z={0,0,0,0};if(!value)z=merge_parts<S>(pair.second,sz);
 if(part==0){
  #pragma unroll
  for(int j=0;j<4;++j){int row=M_TILE*16+OUT_M(lane,j),col=tile*16+OUT_N(lane,j);
   if(row<m){float av=a[j];if(b)av+=(float)b[offset+col];__half ah=__float2half_rn(av);
    int idx=((col/128)*m+row)*128+col%128;
    if(value){v[idx]=ah;continue;}
    float zv=z[j];if(b)zv+=(float)b[offset+(col^64)];__half zh=__float2half_rn(zv);
    int d=col%128;__half*out=KV?k:q;
    __half lo1=__float2half_rn(__half2float(ah)*__half2float(cos[row*128+d]));
    __half lo2=__float2half_rn(-__half2float(zh)*__half2float(sin[row*128+d]));
    __half hi1=__float2half_rn(__half2float(zh)*__half2float(cos[row*128+d+64]));
    __half hi2=__float2half_rn(__half2float(ah)*__half2float(sin[row*128+d+64]));
    out[idx]=__float2half_rn(__half2float(lo1)+__half2float(lo2));
    out[idx+64]=__float2half_rn(__half2float(hi1)+__half2float(hi2));
   }
  }
 }
 return;
}
template<int K,int S> __global__ __launch_bounds__(S*64) void fused_projection_postgsu(
 const _Float16*x,const _Float16*w,const _Float16*b,__half*y,int m,int meta){
 int lane=threadIdx.x&63,part=threadIdx.x>>6,tile=N_TILE*2;
 DotPair p=part_pair<K,S>(x,w,w,m,tile,tile+1,part,meta,meta);
 __shared__ float s0[S*256],s1[S*256];p.first=merge_parts<S>(p.first,s0);p.second=merge_parts<S>(p.second,s1);
 if(part==0){
  #pragma unroll
  for(int t=0;t<2;++t){F4 a=t==0?p.first:p.second;
   #pragma unroll
   for(int j=0;j<4;++j){int row=M_TILE*16+OUT_M(lane,j),col=(tile+t)*16+OUT_N(lane,j);
    if(row<m){float av=a[j];if(b)av+=(float)b[col];y[row*1536+col]=__float2half_rn(av);}
   }
  }
 }
 return;
}
extern "C" int run_gate_up(const void*x,const void*w,void*y,void*raw,int m,int meta,hipStream_t stream){
 if(!x||!w||!y||m<2||m>64||((meta>>24)&15)!=1||(meta&255)==0)return (int)hipErrorInvalidValue;
 hipLaunchKernelGGL(fused_gate_up_silu,dim3((m+15)/16,560),dim3(64),0,stream,(const _Float16*)x,(const _Float16*)w,(__half*)y,(__half*)raw,m,meta);
 return (int)hipGetLastError();
}
extern "C" int run_qkv_rope(const void*x,const void*w,const void*b,const void*cos,const void*sin,
 void*q,void*k,void*v,int m,int qm,int km,int vm,hipStream_t stream){
 int sk=(km>>24)&15,sv=(vm>>24)&15;
 if(!x||!w||!cos||!sin||!q||!k||!v||m<2||m>64||((qm>>24)&15)!=1||sk!=sv||(sk!=1&&sk!=4))return (int)hipErrorInvalidValue;
 hipLaunchKernelGGL((fused_qkv_rope<1,false>),dim3((m+15)/16,48),dim3(64),0,stream,(const _Float16*)x,(const _Float16*)w,(const _Float16*)b,(const __half*)cos,(const __half*)sin,(__half*)q,(__half*)k,(__half*)v,m,qm,km,vm);
 hipError_t e=hipGetLastError();if(e!=hipSuccess)return (int)e;
 if(sk==1)hipLaunchKernelGGL((fused_qkv_rope<1,true>),dim3((m+15)/16,24),dim3(64),0,stream,(const _Float16*)x,(const _Float16*)w,(const _Float16*)b,(const __half*)cos,(const __half*)sin,(__half*)q,(__half*)k,(__half*)v,m,qm,km,vm);
 else hipLaunchKernelGGL((fused_qkv_rope<4,true>),dim3((m+15)/16,24),dim3(256),0,stream,(const _Float16*)x,(const _Float16*)w,(const _Float16*)b,(const __half*)cos,(const __half*)sin,(__half*)q,(__half*)k,(__half*)v,m,qm,km,vm);
 return (int)hipGetLastError();
}
extern "C" int run_projection_fused(const void*x,const void*w,const void*b,void*y,int m,int cols,int meta,hipStream_t stream){
 int split=(meta>>24)&15;
 if(!x||!w||!y||m<2||m>64)return (int)hipErrorInvalidValue;
 if(cols==1536&&split==1)hipLaunchKernelGGL((fused_projection_postgsu<1536,1>),dim3((m+15)/16,48),dim3(64),0,stream,(const _Float16*)x,(const _Float16*)w,(const _Float16*)b,(__half*)y,m,meta);
 else if(cols==8960&&split==8)hipLaunchKernelGGL((fused_projection_postgsu<8960,8>),dim3((m+15)/16,48),dim3(512),0,stream,(const _Float16*)x,(const _Float16*)w,(const _Float16*)b,(__half*)y,m,meta);
 else return (int)hipErrorInvalidValue;
 return (int)hipGetLastError();
}
