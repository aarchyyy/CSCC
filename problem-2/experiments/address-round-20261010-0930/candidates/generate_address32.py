#!/usr/bin/env python3
"""Generate isolated address-arithmetic candidates; never modify formal source.

This is a HIP source generator, not a benchmark data generator. The unchanged
round control must match the promoted SHA before any candidates are written.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path


CONTROL_SHA = "55363c42e20443d10f9149dcfa4ae9ca79e28146dcd4e721db1bb4cfdd1b64a0"
ROUND = Path(__file__).resolve().parents[1]
CONTROL = ROUND / "control" / "solution_template.hip"
OUTPUT = ROUND / "candidates"


def replace_once(source: str, old: str, new: str) -> str:
    if source.count(old) != 1:
        raise ValueError(f"Expected one occurrence, found {source.count(old)}: {old[:100]!r}")
    return source.replace(old, new, 1)


HELPERS = """
// Offset32 stores dense row offsets in bytes. CSR addressing is unchanged.
template<bool Offset32>
using DenseRowOffset = std::conditional_t<Offset32, uint32_t, size_t>;

template<bool Offset32>
__device__ __forceinline__ DenseRowOffset<Offset32> dense_row_offset(size_t row, int N) {
    if constexpr (Offset32) {
        const uint32_t element_offset = uint32_t(row) * uint32_t(N);
        return element_offset << 2;
    } else {
        return row * size_t(N);
    }
}

template<bool Offset32>
__device__ __forceinline__ const float* dense_pointer(
        const float* base, DenseRowOffset<Offset32> row_offset, size_t column) {
    if constexpr (Offset32) {
        const uint32_t byte_offset = row_offset + (uint32_t(column) << 2);
        // Scale in uint32 before pointer addition; float* + uint32 may widen first.
        return reinterpret_cast<const float*>(
            reinterpret_cast<const char*>(base) + byte_offset);
    } else {
        return base + row_offset + column;
    }
}

template<bool Offset32>
__device__ __forceinline__ float* dense_pointer(
        float* base, DenseRowOffset<Offset32> row_offset, size_t column) {
    if constexpr (Offset32) {
        const uint32_t byte_offset = row_offset + (uint32_t(column) << 2);
        return reinterpret_cast<float*>(reinterpret_cast<char*>(base) + byte_offset);
    } else {
        return base + row_offset + column;
    }
}

inline bool dense_byte_offset_fits(int M, int N, int K) {
    // ns_spmm already returns for M<=0 or N<=0. A negative K uses the original path.
    const uint64_t max_elements = uint64_t(UINT32_MAX / 4u);
    return K >= 0 && uint64_t(K) * uint64_t(N) <= max_elements &&
                     uint64_t(M) * uint64_t(N) <= max_elements;
}
"""


def transformed_control(source: str) -> str:
    source = replace_once(source, '#include <cstdint>\n', '#include <cstdint>\n#include <type_traits>\n')
    source = replace_once(source, 'constexpr int Rows = 8;\n', 'constexpr int Rows = 8;\n' + HELPERS)
    source = replace_once(source, '__global__ void csr_vector4_tile(', 'template<bool Offset32>\n__global__ void csr_vector4_tile(')
    source = replace_once(source, '__global__ void csr_dual4_p1(', 'template<bool Offset32>\n__global__ void csr_dual4_p1(')

    start = source.index('template<bool Offset32>\n__global__ void csr_vector4_tile(')
    end = source.index('\n}\ntemplate<int Regs> void launch_registers', start)
    aligned = source[start:end]
    for suffix, ci_expr in [('0', 'ci[p]'), ('1', 'ci[p + 1]'), ('2', 'ci[p + 2]'), ('3', 'ci[p + 3]')]:
        aligned = replace_once(aligned,
            f'const size_t b{suffix} = size_t({ci_expr}) * size_t(N) + j;',
            f'const auto b{suffix} = dense_row_offset<Offset32>(size_t({ci_expr}), N);')
        aligned = replace_once(aligned,
            f'reinterpret_cast<const float4*>(B + b{suffix})',
            f'reinterpret_cast<const float4*>(dense_pointer<Offset32>(B, b{suffix}, j))')
    aligned = replace_once(aligned,
        'const size_t b = size_t(ci[p]) * size_t(N) + j;',
        'const auto b = dense_row_offset<Offset32>(size_t(ci[p]), N);')
    aligned = replace_once(aligned,
        'reinterpret_cast<const float4*>(B + b)',
        'reinterpret_cast<const float4*>(dense_pointer<Offset32>(B, b, j))')
    aligned = replace_once(aligned,
        '*reinterpret_cast<float4*>(C + row * size_t(N) + j) = acc;',
        '*reinterpret_cast<float4*>(dense_pointer<Offset32>(C, dense_row_offset<Offset32>(row, N), j)) = acc;')

    aligned = replace_once(aligned,
        'const size_t b0 = size_t(ci[p]) * size_t(N);',
        'const auto b0 = dense_row_offset<Offset32>(size_t(ci[p]), N);')
    for column in ['j0', 'j1']:
        aligned = replace_once(aligned,
            f'reinterpret_cast<const float4*>(B + b0 + {column})',
            f'reinterpret_cast<const float4*>(dense_pointer<Offset32>(B, b0, {column}))')
        aligned = replace_once(aligned,
            f'reinterpret_cast<float4*>(C + row * size_t(N) + {column})',
            f'reinterpret_cast<float4*>(dense_pointer<Offset32>(C, dense_row_offset<Offset32>(row, N), {column}))')
    source = source[:start] + aligned + source[end:]

    source = replace_once(source, 'void launch_dual4(int M, int N,', 'template<bool Offset32> void launch_dual4(int M, int N,')
    source = replace_once(source, 'hipLaunchKernelGGL(csr_dual4_p1, grid, block, 0, stream,',
                          'hipLaunchKernelGGL((csr_dual4_p1<Offset32>), grid, block, 0, stream,')
    return source


def make_candidate(source: str, small: bool, wide: bool) -> str:
    small_original = '''        hipLaunchKernelGGL(csr_vector4_tile, grid, block, 0, stream,
                           M, N, rp, ci, val, B, C);'''
    if small:
        small_launch = '''        if (dense_byte_offset_fits(M, N, K)) {
            hipLaunchKernelGGL((csr_vector4_tile<true>), grid, block, 0, stream,
                               M, N, rp, ci, val, B, C);
        } else {
            hipLaunchKernelGGL((csr_vector4_tile<false>), grid, block, 0, stream,
                               M, N, rp, ci, val, B, C);
        }'''
    else:
        small_launch = '''        hipLaunchKernelGGL((csr_vector4_tile<false>), grid, block, 0, stream,
                           M, N, rp, ci, val, B, C);'''
    source = replace_once(source, small_original, small_launch)
    wide_original = '        launch_dual4(M, N, rp, ci, val, B, C, stream);'
    if wide:
        wide_launch = '''        if (dense_byte_offset_fits(M, N, K)) {
            launch_dual4<true>(M, N, rp, ci, val, B, C, stream);
        } else {
            launch_dual4<false>(M, N, rp, ci, val, B, C, stream);
        }'''
    else:
        wide_launch = '        launch_dual4<false>(M, N, rp, ci, val, B, C, stream);'
    source = replace_once(source, wide_original, wide_launch)
    preamble = (f'// Address-arithmetic OFAT: Offset32 small={str(small).lower()}, wide={str(wide).lower()}.\n'
                f'// Control SHA256: {CONTROL_SHA}\n')
    return preamble + source


def extract(source: str, begin: str, end: str) -> str:
    return source[source.index(begin):source.index(end, source.index(begin))]


def validate(source: str, control: str, small: bool, wide: bool) -> None:
    # Both scalar kernels, their wrappers, and the final scalar/fused dispatch are byte-identical.
    assert extract(source, 'template<int Regs>\n__global__ void csr_coop_wide8(',
                   '// Host dispatch guarantees both base-pointer alignment') == extract(
                       control, 'template<int Regs>\n__global__ void csr_coop_wide8(',
                       '// Host dispatch guarantees both base-pointer alignment')
    assert extract(source, 'template<int Regs> void launch_registers(',
                   'template<bool Offset32> void launch_dual4(') == extract(
                       control, 'template<int Regs> void launch_registers(', 'void launch_dual4(')
    assert extract(source, '// Wide scalar fallback only;', 'extern "C" void ns_spmm(') == extract(
                       control, '// Wide scalar fallback only;', 'extern "C" void ns_spmm(')
    assert source[source.index('    // Safe scalar paths:'):] == control[control.index('    // Safe scalar paths:'):]
    assert source.count('if (dense_byte_offset_fits(M, N, K))') == int(small) + int(wide)
    assert '(csr_vector4_tile<true>)' in source if small else '(csr_vector4_tile<true>)' not in source
    assert 'launch_dual4<true>' in source if wide else 'launch_dual4<true>' not in source
    # Float accumulator updates have the same count and exact spelling/order in both aligned kernels.
    aligned_original = extract(control, '__global__ void csr_vector4_tile(', '\n}\ntemplate<int Regs> void launch_registers')
    aligned_candidate = extract(source, 'template<bool Offset32>\n__global__ void csr_vector4_tile(', '\n}\ntemplate<int Regs> void launch_registers')
    operations = lambda s: [line.strip() for line in s.splitlines() if ' += ' in line]
    assert operations(aligned_candidate) == operations(aligned_original)


def main() -> None:
    data = CONTROL.read_bytes()
    sha = hashlib.sha256(data).hexdigest()
    if sha != CONTROL_SHA:
        raise ValueError(f'Control SHA mismatch: {sha}')
    control = data.decode('utf-8')
    shared = transformed_control(control)
    outputs = []
    for name, small, wide in [('address32_small.hip', True, False),
                              ('address32_wide.hip', False, True),
                              ('address32_both.hip', True, True)]:
        generated = make_candidate(shared, small, wide)
        validate(generated, control, small, wide)
        payload = generated.encode('utf-8')
        destination = OUTPUT / name
        if destination.exists() and destination.read_bytes() != payload:
            raise FileExistsError(f'Refusing to overwrite different candidate: {destination}')
        destination.write_bytes(payload)
        outputs.append({'file': str(destination.relative_to(ROUND)),
                        'sha256': hashlib.sha256(payload).hexdigest(),
                        'offset32_small': small, 'offset32_wide': wide})
    manifest = {'control_sha256': CONTROL_SHA,
                'validation': 'local source invariants passed; HIP compilation and GPU checks pending',
                'candidates': outputs}
    manifest_path = OUTPUT / 'address32-manifest.json'
    serialized = json.dumps(manifest, indent=2, ensure_ascii=False) + '\n'
    if manifest_path.exists() and manifest_path.read_text() != serialized:
        raise FileExistsError(f'Refusing to overwrite different manifest: {manifest_path}')
    manifest_path.write_text(serialized)
    print(serialized, end='')


if __name__ == '__main__':
    main()
