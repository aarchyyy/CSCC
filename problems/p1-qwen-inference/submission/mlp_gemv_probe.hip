#include <hip/hip_runtime.h>
#include <hip/hip_fp16.h>

// Experiment only. Each workgroup computes one gate/up output pair.
__global__ void gate_up_gemv_silu(const __half* __restrict__ x, const __half* __restrict__ w, __half* __restrict__ out) {
    constexpr int input_size = 1536;
    constexpr int inter = 8960;
    const int row = blockIdx.x;
    const int tid = threadIdx.x;
    float gate = 0.0f, up = 0.0f;
    {
        const float a0 = __half2float(x[tid + 0 * 256]);
        const float wg0 = __half2float(w[row * input_size + tid + 0 * 256]);
        const float wu0 = __half2float(w[(row + inter) * input_size + tid + 0 * 256]);
        const float a1 = __half2float(x[tid + 1 * 256]);
        const float wg1 = __half2float(w[row * input_size + tid + 1 * 256]);
        const float wu1 = __half2float(w[(row + inter) * input_size + tid + 1 * 256]);
        gate = fmaf(a0, wg0, gate);
        up = fmaf(a0, wu0, up);
        gate = fmaf(a1, wg1, gate);
        up = fmaf(a1, wu1, up);
    }
    {
        const float a2 = __half2float(x[tid + 2 * 256]);
        const float wg2 = __half2float(w[row * input_size + tid + 2 * 256]);
        const float wu2 = __half2float(w[(row + inter) * input_size + tid + 2 * 256]);
        const float a3 = __half2float(x[tid + 3 * 256]);
        const float wg3 = __half2float(w[row * input_size + tid + 3 * 256]);
        const float wu3 = __half2float(w[(row + inter) * input_size + tid + 3 * 256]);
        gate = fmaf(a2, wg2, gate);
        up = fmaf(a2, wu2, up);
        gate = fmaf(a3, wg3, gate);
        up = fmaf(a3, wu3, up);
    }
    {
        const float a4 = __half2float(x[tid + 4 * 256]);
        const float wg4 = __half2float(w[row * input_size + tid + 4 * 256]);
        const float wu4 = __half2float(w[(row + inter) * input_size + tid + 4 * 256]);
        const float a5 = __half2float(x[tid + 5 * 256]);
        const float wg5 = __half2float(w[row * input_size + tid + 5 * 256]);
        const float wu5 = __half2float(w[(row + inter) * input_size + tid + 5 * 256]);
        gate = fmaf(a4, wg4, gate);
        up = fmaf(a4, wu4, up);
        gate = fmaf(a5, wg5, gate);
        up = fmaf(a5, wu5, up);
    }
    for (int d = 32; d > 0; d >>= 1) {
        gate += __shfl_down(gate, d, 64);
        up += __shfl_down(up, d, 64);
    }
    __shared__ float shared_gate[4], shared_up[4];
    if ((tid & 63) == 0) {
        shared_gate[tid >> 6] = gate;
        shared_up[tid >> 6] = up;
    }
    __syncthreads();
    if (tid == 0) {
        float g = (shared_gate[0] + shared_gate[1]) + (shared_gate[2] + shared_gate[3]);
        float u = (shared_up[0] + shared_up[1]) + (shared_up[2] + shared_up[3]);
        g = __half2float(__float2half_rn(g));
        u = __half2float(__float2half_rn(u));
        float silu = g / (1.0f + expf(-g));
        out[row] = __float2half_rn(__half2float(__float2half_rn(silu)) * u);
    }
    return;
}

extern "C" int run_mlp_gemv(const void* x, const void* w, void* out, hipStream_t stream) {
    hipLaunchKernelGGL(gate_up_gemv_silu, dim3(8960), dim3(256), 0, stream,
                       static_cast<const __half*>(x), static_cast<const __half*>(w),
                       static_cast<__half*>(out));
    return static_cast<int>(hipGetLastError());
}
