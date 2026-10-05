#!/usr/bin/env python3
"""Four known diagnostic cases for non-staging cost, never acceptance data.

For each pattern, identical CSR/weights and common B columns at N259/N513.
No public/tuning/holdout artifact is edited, and no candidate is invoked.
"""
from array import array
import hashlib
import json
from pathlib import Path

from data_common import StableRNG, case
from generate_frontier_data import generate_csr, write_case

ROOT = Path(__file__).resolve().parents[1]


def main():
    out = ROOT / 'barrier-diagnostics'
    assert not out.exists(), 'refusing overwrite'
    out.mkdir()
    specs, records = [], []
    for index, pattern in enumerate(('mixed_short_empty', 'uniform')):
        seed = 1104046301 + index
        common = case('unused', 'known', 145, 43, 513, pattern, seed,
                      **({'degrees': [0, 1, 2, 3, 5, 7, 11]} if index == 0 else {'degree': 0}))
        common.update(columns_seed=seed ^ 0x174BC9E5, values_seed=seed ^ 0x68D24137,
                      dense_seed=seed ^ 0x3A715629)
        rp, ci, values, details = generate_csr(common)
        rng = StableRNG(common['dense_seed'])
        wide = array('f', (rng.signed_value() for _ in range(43 * 513)))
        for N in (259, 513):
            name = f'bd_{"mixed" if index == 0 else "empty"}_n{N}'
            spec = dict(common, id=name, N=N, file=name + '.bin', panel='known-diagnostic',
                        purpose='measure fresh guard and initial CTA barrier costs when stage=false',
                        paired_common_CSR_and_B_prefix=True, acceptance_holdout=False)
            dense = array('f', (wide[k * 513 + n] for k in range(43) for n in range(N)))
            assert max(b - a for a, b in zip(rp, rp[1:])) < 1024
            specs.append(spec)
            records.append(write_case(out, spec, rp, ci, values, dense, details))
    mapping = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(out.glob('*.bin'))}
    for name, data in [('spec.json', specs), ('manifest.json', records), ('sha256-manifest.json', mapping)]:
        with (out / name).open('x') as stream:
            stream.write(json.dumps(data, ensure_ascii=False, indent=2) + '\n')
    print('BARRIER_DIAGNOSTICS_GENERATED cases=4 GPU_or_holdout_access=0')


if __name__ == '__main__':
    main()
