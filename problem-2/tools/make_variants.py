"""Generate controlled register-tile candidates. No dataset identity dispatch."""
from pathlib import Path
import json

root = Path(__file__).resolve().parents[1]
run = root.parent / (root / 'experiments/ACTIVE_RUN').read_text().strip()
out = run / 'candidates'
out.mkdir(exist_ok=True)
if any((out / (name + '.hip')).exists() for name in ['reg2', 'reg4', 'reg8']):
    raise SystemExit('Refusing to overwrite recorded candidates; start a new ACTIVE_RUN.')
template = r'''// Original implementation for this competition; register tiling, fp32.
#include <hip/hip_runtime.h>
#include <cstddef>
#include "ns_spmm.h"

namespace {
constexpr int Group = @GROUP@;
constexpr int Rows = 256 / Group;
constexpr int Regs = @REGS@;
__global__ void csr_register_tile(
    int M, int N, const int* __restrict__ rp, const int* __restrict__ ci,
    const float* __restrict__ val, const float* __restrict__ B,
    float* __restrict__ C) {
    const size_t row = size_t(blockIdx.x) * Rows + threadIdx.y;
    if (row >= size_t(M)) return;
    const size_t first = size_t(blockIdx.y) * (Group * Regs) + threadIdx.x;
    float acc[Regs] = {};
    for (int p = rp[row]; p < rp[row + 1]; ++p) {
        const float a = val[p];
        const size_t b = size_t(ci[p]) * size_t(N);
        #pragma unroll
        for (int q = 0; q < Regs; ++q) {
            const size_t j = first + q * Group;
            if (j < size_t(N)) acc[q] += a * B[b + j];
        }
    }
    #pragma unroll
    for (int q = 0; q < Regs; ++q) {
        const size_t j = first + q * Group;
        if (j < size_t(N)) C[row * size_t(N) + j] = acc[q];
    }
}
}
extern "C" void ns_spmm(int M, int N, int K, const int* rp, const int* ci,
                         const float* val, const float* B, float* C,
                         hipStream_t stream) {
    if (M <= 0 || N <= 0) return;
    const dim3 grid((size_t(M) + Rows - 1) / Rows,
                    (size_t(N) + Group * Regs - 1) / (Group * Regs));
    const dim3 block(Group, Rows);
    hipLaunchKernelGGL(csr_register_tile, grid, block, 0, stream,
                       M, N, rp, ci, val, B, C);
}
extern "C" void ns_spmm_fused_mask(int, int, int, const float*, const float*,
                                   const unsigned int*, float*, hipStream_t) {
    // Optional interface remains unimplemented, as in the original template.
}
'''
variants = [('reg2', 32, 2), ('reg4', 32, 4), ('reg8', 32, 8)]
for name, group, regs in variants:
    (out / (name + '.hip')).write_text(template.replace('@GROUP@', str(group)).replace('@REGS@', str(regs)))
(out / 'candidates.json').write_text(json.dumps([
    {'name':name,'group':g,'register_outputs':r,'block_threads':256,
     'hypothesis':'reuse CSR value/index across outputs; expose independent fp32 accumulator chains',
     'expected_scenarios':'N >= 64; improvement is unmeasured until correctness and DCU timing'}
    for name,g,r in variants],indent=2)+'\n')
print(out)
