#include <hip/hip_runtime.h>
#include <hip/hip_fp16.h>

// Experiment only. Each workgroup computes one gate/up output pair.
__global__ void gate_up_gemv_silu(const __half* x, const __half* w, __half* out) {
    constexpr int input_size = 1536;
    constexpr int inter = 8960;
    const int row = blockIdx.x;
    const int tid = threadIdx.x;
    float gate = 0.0f, up = 0.0f;
    for (int i = tid; i < input_size; i += 256) {
        float a = __half2float(x[i]);
        gate = fmaf(a, __half2float(w[row * input_size + i]), gate);
        up = fmaf(a, __half2float(w[(row + inter) * input_size + i]), up);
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
