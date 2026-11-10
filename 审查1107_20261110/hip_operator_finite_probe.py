"""Finite-sample BW HIP operator audit; no model load or implementation patching.

Compares the CURRENT isolated HIP library with installed, unpatched HF/PyTorch
FP16 references. This is new audit evidence, not a recreation of a historical
test, not an all-domain 0-ULP claim, and not end-to-end model acceptance.
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import inspect
import json
from pathlib import Path
import sys
import time
import traceback


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', default='/root/audit_1107_20261110/remote_bundle')
    parser.add_argument('--out', default='hip-operator-finite.json')
    args = parser.parse_args()
    root = Path(args.root).resolve()
    out = root / args.out
    submission = root / 'team_submission/submission'
    library = root / 'hip-build-probe/rope_exact.so'
    report = {'status': 'ERROR', 'scope': __doc__, 'base_seed': 110710,
              'cases': [], 'started_unix_s': time.time(),
              'command_argv': sys.argv, 'script_sha256': sha(__file__)}

    def save():
        out.write_text(json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False) + '\n')

    try:
        import torch
        import transformers
        import torch.nn.functional as F
        from transformers.models.qwen2.modeling_qwen2 import (
            Qwen2RMSNorm, apply_rotary_pos_emb, repeat_kv)
        if not torch.version.hip or not torch.cuda.is_available():
            raise RuntimeError('A visible HIP DCU is required')
        properties = torch.cuda.get_device_properties(0)
        report['environment'] = {'torch': torch.__version__, 'hip': torch.version.hip,
                                 'transformers': transformers.__version__,
                                 'device': properties.name, 'arch': properties.gcnArchName,
                                 'memory_bytes': properties.total_memory}
        report['source_sha256_before'] = {str(p.relative_to(root)): sha(p) for p in (
            submission / 'rope_exact.py', submission / 'rope_exact.hip',
            submission / 'kernels/rope_exact.hip', library)}
        metadata = json.loads(library.with_suffix('.build.json').read_text())
        report['library_build_metadata'] = metadata
        if metadata['source_sha256'] != sha(submission / 'kernels/rope_exact.hip'):
            raise RuntimeError('Library build provenance does not match current delivered HIP source')
        if metadata['library_sha256'] != sha(library):
            raise RuntimeError('Library hash differs from build provenance')
        references = {'apply_rotary_pos_emb': apply_rotary_pos_emb,
                      'Qwen2RMSNorm.forward': Qwen2RMSNorm.forward,
                      'repeat_kv': repeat_kv}
        report['reference_source'] = {name: {'source': inspect.getsource(function),
            'source_sha256': hashlib.sha256(inspect.getsource(function).encode()).hexdigest(),
            'file': inspect.getsourcefile(function),
            'file_sha256': sha(inspect.getsourcefile(function))}
            for name, function in references.items()}
        report['silu_reference'] = 'torch.nn.functional.silu(gate) * up; each operation retains FP16 output rounding'
        report['comparison'] = {
            'authoritative': 'Exact uint16 FP16 storage bits after contiguous copy; signed zeros remain distinct',
            'max_abs_error': 'max(abs(actual.float() - expected.float()))',
            'max_ulp_distance': 'Map uint16 bits to ordered integers: sign ? 65535-bits : bits+32768; absolute difference. -0/+0 are one step apart.',
            'finite_values_required': True,
        }
        spec = importlib.util.spec_from_file_location('audit_delivered_rope_exact', submission / 'rope_exact.py')
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)

        def fallback_forbidden(*unused, **kwargs):
            raise RuntimeError('Unexpected native fallback would invalidate HIP test coverage')

        op = module.ExactRope(library, native_rope=apply_rotary_pos_emb,
                              native_rmsnorm=fallback_forbidden,
                              native_mlp=fallback_forbidden, native_repeat_kv=repeat_kv)
        for name in ('rmsnorm_kernel', 'add_rmsnorm_kernel', 'silu_mul_kernel',
                     'packed_silu_mul_kernel', 'kv_update_kernel'):
            if getattr(op, name) is None:
                raise RuntimeError('Required current HIP export missing: ' + name)

        def compare(actual, expected):
            torch.cuda.synchronize()
            if actual.shape != expected.shape or actual.dtype != expected.dtype:
                raise RuntimeError('Reference and HIP tensor shape/dtype differ')
            if not torch.isfinite(actual).all().item() or not torch.isfinite(expected).all().item():
                raise RuntimeError('Nonfinite value in a finite-input comparison')
            a = actual.contiguous().view(torch.int16).to(torch.int32) & 65535
            b = expected.contiguous().view(torch.int16).to(torch.int32) & 65535
            mismatches = a != b
            mismatch_count = int(mismatches.sum().item())
            order_a = torch.where(a >= 32768, 65535 - a, a + 32768)
            order_b = torch.where(b >= 32768, 65535 - b, b + 32768)
            sample_indices = mismatches.flatten().nonzero().flatten()[:5]
            return {'shape': list(actual.shape), 'numel': actual.numel(),
                    'dtype': str(actual.dtype), 'actual_stride': list(actual.stride()),
                    'reference_stride': list(expected.stride()),
                    'mismatch_elements': mismatch_count,
                    'max_abs_error': float((actual.float() - expected.float()).abs().max().item()),
                    'max_ulp_distance': int((order_a - order_b).abs().max().item()),
                    'examples': [{'flat_index': int(index.item()),
                                  'actual': float(actual.flatten()[index].item()),
                                  'reference': float(expected.flatten()[index].item()),
                                  'actual_bits': int(a.flatten()[index].item()),
                                  'reference_bits': int(b.flatten()[index].item())}
                                 for index in sample_indices],
                    'bitwise_equal': mismatch_count == 0}

        case_index = 0

        def generator():
            nonlocal case_index
            seed = report['base_seed'] + case_index
            case_index += 1
            return seed, torch.Generator(device='cuda').manual_seed(seed)

        def random(shape, gen):
            return torch.randn(shape, dtype=torch.float16, device='cuda', generator=gen)

        def record(kind, seed, details, outputs):
            metrics = {name: compare(actual, expected) for name, actual, expected in outputs}
            passed = all(value['bitwise_equal'] for value in metrics.values())
            case = {'operator_family': kind, 'seed': seed, 'details': details,
                    'comparisons': metrics, 'status': 'PASS' if passed else 'MISMATCH'}
            report['cases'].append(case)
            save()
            print(json.dumps({'case': len(report['cases']), 'operator_family': kind,
                              'seed': seed, 'status': case['status'],
                              'mismatch_elements': {name: value['mismatch_elements'] for name, value in metrics.items()},
                              'max_ulp_distance': {name: value['max_ulp_distance'] for name, value in metrics.items()}},
                             ensure_ascii=False), flush=True)

        with torch.inference_mode():
            for batch, sequence in ((1, 1), (1, 7), (2, 65)):
                seed, gen = generator()
                q = random((batch, sequence, 12, 128), gen).transpose(1, 2)
                k = random((batch, sequence, 2, 128), gen).transpose(1, 2)
                phase = torch.randn((batch, sequence, 64), device='cuda', generator=gen) * 100
                phase = torch.cat((phase, phase), dim=-1)
                cosine, sine = phase.cos().half(), phase.sin().half()
                expected = apply_rotary_pos_emb(q, k, cosine, sine)
                before = op.launch_count, op.fallback_count
                actual = op.apply_rope(q, k, cosine, sine)
                if (op.launch_count - before[0], op.fallback_count - before[1]) != (1, 0):
                    raise RuntimeError('RoPE did not dispatch the HIP kernel')
                record('RoPE', seed, {'batch': batch, 'sequence': sequence,
                       'q_heads': 12, 'kv_heads': 2, 'head_dim': 128,
                       'phase': 'random FP32 phase duplicated across two halves, cos/sin rounded to FP16'},
                       [('q', actual[0], expected[0]), ('k', actual[1], expected[1])])

            for rows in (1, 2, 3, 4, 5, 17):
                seed, gen = generator()
                norm = Qwen2RMSNorm(1536, eps=1e-6).to(device='cuda', dtype=torch.float16)
                norm.weight.copy_(1 + random((1536,), gen) * 0.05)
                x, residual = random((rows, 1536), gen), random((rows, 1536), gen)
                expected_norm = Qwen2RMSNorm.forward(norm, x)
                actual_norm = op.forward_rmsnorm(norm, x)
                record('RMSNorm', seed, {'rows': rows, 'width': 1536, 'eps': 1e-6,
                       'weight_distribution': 'FP16(1 + FP16_Normal(0,1)*0.05)'},
                       [('norm', actual_norm, expected_norm)])
                expected_residual = residual + x
                expected_added_norm = Qwen2RMSNorm.forward(norm, expected_residual)
                actual_residual, actual_added_norm = op.forward_add_rmsnorm(norm, residual, x)
                record('Add+RMSNorm', seed, {'rows': rows, 'width': 1536, 'eps': 1e-6,
                       'residual_rounding': 'FP16 addition before independent native RMSNorm'},
                       [('residual', actual_residual, expected_residual),
                        ('norm', actual_added_norm, expected_added_norm)])

            for rows in (1, 3):
                seed, gen = generator()
                gate, up = random((rows, 8960), gen), random((rows, 8960), gen)
                expected = F.silu(gate) * up
                actual = torch.empty_like(gate)
                stream = torch.cuda.current_stream().cuda_stream
                rc = op.silu_mul_kernel(gate.data_ptr(), up.data_ptr(), actual.data_ptr(), gate.numel(), stream)
                if rc:
                    raise RuntimeError('SiLU*Up HIP launch failed: ' + str(rc))
                packed = torch.cat((gate, up), dim=-1).contiguous()
                packed_actual = torch.empty_like(gate)
                rc = op.packed_silu_mul_kernel(packed.data_ptr(), packed_actual.data_ptr(), rows, 8960, stream)
                if rc:
                    raise RuntimeError('Packed SiLU*Up HIP launch failed: ' + str(rc))
                record('SiLU*Up', seed, {'rows': rows, 'intermediate_width': 8960,
                       'tested_exports': ['silu_mul_exact_f16', 'packed_gate_up_silu_mul_exact_f16']},
                       [('separate_inputs', actual, expected), ('packed_inputs', packed_actual, expected)])

            for layout in ('BHSD_contiguous', 'BSHD_transpose_strided'):
                for past, length in ((0, 1), (5, 7)):
                    seed, gen = generator()
                    if layout == 'BHSD_contiguous':
                        k, v = random((1, 2, length, 128), gen), random((1, 2, length, 128), gen)
                    else:
                        k = random((1, length, 2, 128), gen).transpose(1, 2)
                        v = random((1, length, 2, 128), gen).transpose(1, 2)
                    kc = torch.full((12, 32, 128), -7, dtype=torch.float16, device='cuda')
                    vc = torch.full_like(kc, 11)
                    expected_k, expected_v = kc.clone(), vc.clone()
                    expected_k[:, past:past + length] = repeat_kv(k, 6)[0]
                    expected_v[:, past:past + length] = repeat_kv(v, 6)[0]
                    op.update_kv_cache12(k, v, kc, vc, past, length, 32)
                    record('KV-update+repeat6', seed, {'layout': layout, 'past': past,
                           'q_len': length, 'cache_capacity': 32, 'source_heads': 2,
                           'destination_heads': 12, 'head_dim': 128,
                           'k_input_stride': list(k.stride()), 'v_input_stride': list(v.stride()),
                           'comparison_includes_untouched_cache_sentinels': True},
                           [('key_cache', kc, expected_k), ('value_cache', vc, expected_v)])

        torch.cuda.synchronize()
        report['source_sha256_after'] = {str(p.relative_to(root)): sha(p) for p in (
            submission / 'rope_exact.py', submission / 'rope_exact.hip',
            submission / 'kernels/rope_exact.hip', library)}
        report['sources_unchanged'] = report['source_sha256_before'] == report['source_sha256_after']
        all_passed = all(case['status'] == 'PASS' for case in report['cases'])
        report['status'] = ('FINITE_SAMPLES_BITWISE_PASS_NOT_GLOBAL_0ULP'
                            if all_passed and report['sources_unchanged'] else 'FINITE_SAMPLE_MISMATCH')
        report['operator_family_count'] = len({case['operator_family'] for case in report['cases']})
        report['case_count'] = len(report['cases'])
    except Exception as error:
        report['error'] = {'type': type(error).__name__, 'message': str(error)}
        traceback.print_exc()
    finally:
        report['elapsed_s'] = time.time() - report['started_unix_s']
        save()
        print(json.dumps({'status': report['status'], 'case_count': len(report['cases']),
                          'out': str(out), 'elapsed_s': report['elapsed_s']}, ensure_ascii=False), flush=True)
    return 0 if report['status'] == 'FINITE_SAMPLES_BITWISE_PASS_NOT_GLOBAL_0ULP' else 2


if __name__ == '__main__':
    raise SystemExit(main())
