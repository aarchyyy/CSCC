// Probe design: each CTA owns 16 adjacent rows and one 128-column N tile.
// Density guard is computed from current CSR every invocation, without host reads.
// Cursors preserve original p order, including unsorted/repeated ci.
__global__ void csr_dense_k_probe(
    int M, int N, int K, const int* __restrict__ rp, const int* __restrict__ ci,
    const float* __restrict__ val, const float* __restrict__ B,
    float* __restrict__ C) {
    constexpr int R = 16, KT = 16, NT = 128;
    __shared__ float4 aligned_dense[KT * NT / 4];
    float* dense = reinterpret_cast<float*>(aligned_dense);
    const size_t row0 = size_t(blockIdx.x) * R;
    const size_t row = row0 + threadIdx.y;
    const size_t j = size_t(blockIdx.y) * NT + size_t(threadIdx.x) * 4;
    const bool valid = row < size_t(M) && j < size_t(N);
    const int live = int(size_t(M)-row0 < R ? size_t(M)-row0 : R);
    const long long degree_sum = (long long)rp[row0+live] - rp[row0];
    const bool reuse = degree_sum * 5 >= (long long)live * K * 2;
    int p = row < size_t(M) ? rp[row] : 0;
    const int end = row < size_t(M) ? rp[row+1] : 0;
    float4 acc{0.f,0.f,0.f,0.f};
    if (!reuse) {
        // Conservative fallback reproduces the original four-term ordered loads.
        if (!valid) return;
        for (; end-p >= 4; p+=4) {
            float w0=val[p], w1=val[p+1], w2=val[p+2], w3=val[p+3];
            float4 d0=*reinterpret_cast<const float4*>(B+size_t(ci[p])*N+j);
            float4 d1=*reinterpret_cast<const float4*>(B+size_t(ci[p+1])*N+j);
            float4 d2=*reinterpret_cast<const float4*>(B+size_t(ci[p+2])*N+j);
            float4 d3=*reinterpret_cast<const float4*>(B+size_t(ci[p+3])*N+j);
            acc.x+=w0*d0.x; acc.y+=w0*d0.y; acc.z+=w0*d0.z; acc.w+=w0*d0.w;
            acc.x+=w1*d1.x; acc.y+=w1*d1.y; acc.z+=w1*d1.z; acc.w+=w1*d1.w;
            acc.x+=w2*d2.x; acc.y+=w2*d2.y; acc.z+=w2*d2.z; acc.w+=w2*d2.w;
            acc.x+=w3*d3.x; acc.y+=w3*d3.y; acc.z+=w3*d3.z; acc.w+=w3*d3.w;
        }
        for (; p<end; ++p) {
            float w=val[p]; float4 d=*reinterpret_cast<const float4*>(B+size_t(ci[p])*N+j);
            acc.x+=w*d.x; acc.y+=w*d.y; acc.z+=w*d.z; acc.w+=w*d.w;
        }
    } else {
        const int t = int(threadIdx.y)*32 + int(threadIdx.x);
        for (int kb=0; kb<K; ) {
            const int count = K-kb<KT ? K-kb : KT;
            for (int x=t; x<KT*NT; x+=R*32) {
                const size_t col=size_t(blockIdx.y)*NT + x%NT;
                dense[x] = x/NT<count && col<size_t(N) ? B[(size_t(kb)+x/NT)*N+col] : 0.f;
            }
            __syncthreads();
            // Stop at a future tile, consume older columns by global fallback.
            // At the final K tile every remaining valid column is consumable.
            if (valid) while (p<end) {
                const int c=ci[p];
                if (c-kb>=count) break;
                const float w=val[p];
                float4 d = c>=kb ? *reinterpret_cast<const float4*>(dense+(c-kb)*NT+threadIdx.x*4)
                                : *reinterpret_cast<const float4*>(B+size_t(c)*N+j);
                acc.x+=w*d.x; acc.y+=w*d.y; acc.z+=w*d.z; acc.w+=w*d.w;
                ++p;
            }
            __syncthreads();
            kb += count;
        }
    }
    if (valid) *reinterpret_cast<float4*>(C+row*size_t(N)+j)=acc;
}
