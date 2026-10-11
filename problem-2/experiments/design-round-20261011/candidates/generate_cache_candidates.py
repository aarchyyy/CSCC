from pathlib import Path
import re, hashlib, json

root = Path(__file__).resolve().parents[1]
source = (root/'control/solution_template.hip').read_text()
# Only CSR column/value expressions use the temporal hint; B loads retain theirs.
nt = re.sub(r'\b(ci|val)\[([^\]]+)\]', r'__builtin_nontemporal_load(\1 + (\2))', source)
(root/'candidates/csr_nt_load.hip').write_text(nt)

# Partition the wide N tiles across launches without a host read of CSR.
# blockIdx.y is offset inside the kernel; total ns_spmm timing includes both launches.
phase = source.replace('float* __restrict__ C) {\n    const size_t row = size_t(blockIdx.x) * Rows + threadIdx.y;\n    const size_t j0',
 'float* __restrict__ C, int n_tile_offset) {\n    const size_t row = size_t(blockIdx.x) * Rows + threadIdx.y;\n    const size_t j0', 1)
phase = phase.replace('size_t(blockIdx.y) * (Group * 8)', '(size_t(blockIdx.y) + size_t(n_tile_offset)) * (Group * 8)', 1)
old = '''    hipLaunchKernelGGL(csr_dual4_p1, grid, block, 0, stream,
                       M, N, rp, ci, val, B, C);'''
new = '''    if (N > 256 && size_t(K) * size_t(N) * sizeof(float) >= 4u * 1024u * 1024u) {
        // Diagnostic 4 MiB working-set threshold, not a measured L2 capacity.
        const unsigned tiles = grid.y;
        const unsigned first = (tiles + 1) / 2;
        hipLaunchKernelGGL(csr_dual4_p1, dim3(grid.x, first), block, 0, stream,
                           M, N, rp, ci, val, B, C, 0);
        if (tiles > first) hipLaunchKernelGGL(csr_dual4_p1, dim3(grid.x, tiles-first), block, 0, stream,
                           M, N, rp, ci, val, B, C, int(first));
    } else {
        hipLaunchKernelGGL(csr_dual4_p1, grid, block, 0, stream,
                           M, N, rp, ci, val, B, C, 0);
    }'''
assert old in phase
phase = phase.replace(old, new)
phase = phase.replace('void launch_dual4(int M, int N, const int* rp', 'void launch_dual4(int M, int N, int K, const int* rp')
phase = phase.replace('launch_dual4(M, N, rp, ci, val, B, C, stream)', 'launch_dual4(M, N, K, rp, ci, val, B, C, stream)')
(root/'candidates/n_tile_phases.hip').write_text(phase)
manifest = {name:hashlib.sha256((root/'candidates'/name).read_bytes()).hexdigest()
            for name in ['csr_nt_load.hip', 'n_tile_phases.hip']}
(root/'candidates/cache-candidates.json').write_text(json.dumps(manifest, indent=2)+'\n')
print(json.dumps(manifest))
