// Deliberately incorrect implementations for validation-pipeline self-tests.
// Never use this file as a contestant implementation or performance candidate.
#include <hip/hip_runtime.h>
#include <cstddef>
#include "ns_spmm.h"

#ifndef BAD_MODE
#define BAD_MODE 0
#endif

#if BAD_MODE != 0 && BAD_MODE != 1
#error "BAD_MODE must be 0 (unwritten output) or 1 (NaN output)"
#endif

#if BAD_MODE == 1
namespace {
__global__ void write_nan_kernel(size_t elements, float* C) {
    const size_t first = size_t(blockIdx.x) * blockDim.x + threadIdx.x;
    const size_t stride = size_t(gridDim.x) * blockDim.x;
    for (size_t i = first; i < elements; i += stride)
        C[i] = __int_as_float(0x7fc00000); // fp32 quiet NaN, no out-of-bounds writes.
}
} // namespace
#endif

extern "C" void ns_spmm(int M, int N, int, const int*, const int*,
                         const float*, const float*, float* C,
                         hipStream_t stream) {
#if BAD_MODE == 0
    // Returning without writing must fail the harness's nonzero C sentinel.
    (void)M; (void)N; (void)C; (void)stream;
#elif BAD_MODE == 1
    if (M <= 0 || N <= 0) return;
    const size_t elements = size_t(M) * size_t(N);
    const size_t blocks = (elements + 255) / 256;
    const dim3 grid(blocks < 4096 ? blocks : 4096);
    hipLaunchKernelGGL(write_nan_kernel, grid, dim3(256), 0, stream,
                       elements, C);
#endif
}

extern "C" void ns_spmm_fused_mask(int, int, int, const float*, const float*,
                                   const unsigned int*, float*, hipStream_t) {
    // Optional interface is not exercised by these negative controls.
}
