#!/usr/bin/env python3
"""Generate CPU-only secondary sealed R8 mechanism coverage, never GPU output.

This supplement remains separate from the original 12-case primary holdout.
Only StableRNG is reused; serialization clones arrays on big-endian hosts.
"""
from array import array
import hashlib
import json
import math
from pathlib import Path
import struct
import sys

from data_common import StableRNG

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'shared-holdout'
SEED_BASE = 10410048301
POLICY = ('Secondary sealed mechanism holdout only: no candidate/guard selection '
          'or timing access. Report separately; cannot replace or pool into the '
          'original 12-case primary holdout.')
SHAPES = [
    (337, 769, 128, 73, 'exact'),
    (769, 1291, 256, 379, 'exact'),
    (577, 941, 256, 141, 'exact'),
    (577, 941, 256, 141, 'fifth_negative'),
    (577, 941, 256, 141, 'last_negative'),
    (513, 881, 256, 63, 'exact'),
    (515, 887, 128, 64, 'exact'),
    (519, 929, 256, 65, 'exact'),
    (261, 839, 132, 173, 'exact'),
    (267, 853, 192, 181, 'exact'),
    (269, 877, 256, 198, 'duplicate_unsorted'),
    (277, 883, 128, 128, 'exact'),
]

def sha(b):
    return hashlib.sha256(b).hexdigest()

def write_json(path, value):
    with path.open('x') as f:
        f.write(json.dumps(value, ensure_ascii=False, indent=2) + '\n')

def little_bytes(values):
    assert values.itemsize == 4
    copy = array(values.typecode, values)
    if sys.byteorder != 'little':
        copy.byteswap()
    return copy.tobytes()

def make_specs():
    cases = []
    for index, (M, K, N, degree, mode) in enumerate(SHAPES):
        seed = SEED_BASE + index
        cases.append(dict(id=f'fs{index+1:02}', panel='secondary_sealed_shared12',
                          file=f'fs{index+1:02}.bin', M=M, K=K, N=N,
                          pattern='shared_r8', parameters=dict(degree=degree, mode=mode, row_group=8),
                          seed=seed, columns_seed=seed ^ 0x174BC9E5,
                          values_seed=seed ^ 0x68D24137, dense_seed=seed ^ 0x3A715629,
                          holdout_policy=POLICY))
    for index in [3, 4]:
        cases[index]['matched_positive'] = 'fs03'
        cases[index]['changed_zero_based_term'] = 4 if index == 3 else 140
        for role in ['columns_seed', 'values_seed', 'dense_seed']:
            cases[index][role] = cases[2][role]
    cases[2]['matched_negatives'] = ['fs04', 'fs05']
    roles = ['seed', 'columns_seed', 'values_seed', 'dense_seed']
    prior = json.loads((ROOT / 'data/spec.json').read_text())
    prior_seeds = {c[r] for c in prior['cases'] for r in roles}
    new_seeds = {c[r] for c in cases for r in roles}
    assert not prior_seeds.intersection(new_seeds)
    return cases

def build_case(spec):
    M, K, N = spec['M'], spec['K'], spec['N']
    degree, mode = spec['parameters']['degree'], spec['parameters']['mode']
    columns_rng = StableRNG(spec['columns_seed'])
    weights_rng = StableRNG(spec['values_seed'])
    dense_rng = StableRNG(spec['dense_seed'])
    rp, ci, val = array('i', [0]), array('i'), array('f')
    for start in range(0, M, 8):
        if mode == 'duplicate_unsorted':
            assert degree % 2 == 0
            unique = columns_rng.sample(K, degree // 2)
            columns = unique + unique
            columns_rng.shuffle(columns)
            if not any(a > b for a, b in zip(columns, columns[1:])):
                columns.reverse()
        else:
            columns = columns_rng.sample(K, degree)
        group_weights = []
        for lane in range(min(8, M-start)):
            row_columns = list(columns)
            if mode in ('fifth_negative', 'last_negative'):
                term = 4 if mode == 'fifth_negative' else degree-1
                row_columns[term] = (row_columns[term] + lane) % K
            ci.extend(row_columns)
            row_weights = array('f', (weights_rng.signed_value() for _ in row_columns))
            group_weights.append(row_weights.tobytes())
            val.extend(row_weights)
            rp.append(len(ci))
        assert len(set(group_weights)) == len(group_weights)
    B = array('f', (dense_rng.signed_value() for _ in range(K*N)))
    nnz = len(ci)
    assert nnz == M*degree and len(rp)==M+1 and rp[-1]==nnz
    assert all(0 <= a <= b <= nnz for a,b in zip(rp,rp[1:]))
    assert all(0 <= c < K for c in ci)
    assert all(math.isfinite(x) for x in val) and all(math.isfinite(x) for x in B)
    sections = {name: little_bytes(values) for name,values in
                [('row_ptr',rp),('col_idx',ci),('values',val),('B',B)]}
    header = struct.pack('<iiqqqq',0x5053534E,1,M,K,N,nnz)
    raw = header + b''.join(sections.values())
    with (OUT/spec['file']).open('xb') as f:
        f.write(raw)
    # Read back actual bytes and unpack them, independently of native arrays.
    saved = (OUT/spec['file']).read_bytes()
    assert saved==raw and len(saved)==40+4*(M+1)+8*nnz+4*K*N
    assert struct.unpack_from('<iiqqqq',saved)==(0x5053534E,1,M,K,N,nnz)
    pos=40; arrays={}
    for name,count,kind in [('row_ptr',M+1,'i'),('col_idx',nnz,'i'),('values',nnz,'f'),('B',K*N,'f')]:
        arrays[name]=[x[0] for x in struct.iter_unpack('<'+kind,saved[pos:pos+count*4])]
        assert len(arrays[name])==count
        pos+=count*4
    assert pos==len(saved)
    srp,sci,sval,sB=(arrays[k] for k in ['row_ptr','col_idx','values','B'])
    assert srp[0]==0 and srp[-1]==nnz
    assert all(0<=a<=b<=nnz for a,b in zip(srp,srp[1:]))
    assert all(0<=c<K for c in sci)
    assert all(math.isfinite(x) for x in sval+sB)
    spots=[]
    for row in sorted(set([0,min(7,M-1),M-1])):
        for column in [0,N-1]:
            ref=sum(sval[p]*sB[sci[p]*N+column] for p in range(srp[row],srp[row+1]))
            assert math.isfinite(ref)
            spots.append(dict(row=row,column=column,double_reference=ref))
    duplicates=sum(len(set(sci[srp[r]:srp[r+1]]))!=degree for r in range(M))
    unsorted=sum(any(a>b for a,b in zip(sci[srp[r]:srp[r+1]],sci[srp[r]+1:srp[r+1]])) for r in range(M))
    rec=dict(spec,nnz=nnz,bytes=len(saved),sha256=sha(saved),
             row_ptr_sha256=sha(sections['row_ptr']),col_idx_sha256=sha(sections['col_idx']),
             values_sha256=sha(sections['values']),B_sha256=sha(sections['B']),
             complete_R8_groups=M//8,partial_R8_group_rows=M%8,
             duplicate_column_rows=duplicates,unsorted_column_rows=unsorted,
             allocated_B_bytes=4*K*N,allocated_C_bytes=4*M*N,
             logical_B_bytes=4*nnz*N,ideal_distinct_B_row_bytes=4*len(set(sci))*N,
             effective_flops=2*nnz*N,data_only_double_reference_spots=spots,
             local_actual_bin_CSR_bounds_finite_length_validation='PASS',
             per_row_weight_vectors_distinct_within_each_group=True)
    return rec,sections

def main():
    if OUT.exists():
        raise SystemExit('refuse existing secondary holdout directory')
    cases=make_specs()
    OUT.mkdir()
    spec=dict(schema_version=1,case_count=12,seed_base=SEED_BASE,
              role='secondary_sealed_mechanism_holdout',primary_holdout_unchanged='data/holdout',
              holdout_policy=POLICY,holdout_state='sealed_generated_CPU_only_no_candidate_or_latency_access',
              format='little-endian int32 magic/version; int64 M,K,N,nnz; int32 rp/ci; fp32 val/B',
              RNG='xorshift64* StableRNG; separate columns, weights, B seeded streams; paired negatives explicitly share all three streams',
              generator_sha256=sha(Path(__file__).read_bytes()),
              reused_data_common_sha256=sha((ROOT/'scripts/data_common.py').read_bytes()),
              prior_frontier_spec_sha256=sha((ROOT/'data/spec.json').read_bytes()),
              new_all_role_seeds_disjoint_from_prior_frontier_spec=True,cases=cases)
    write_json(OUT/'spec.json',spec)
    records=[]; paired={}
    for c in cases:
        rec,sections=build_case(c);records.append(rec)
        if c['id'] in ['fs03','fs04','fs05']: paired[c['id']]=sections
    proofs=[]
    positive=paired['fs03']
    M,degree=cases[2]['M'],cases[2]['parameters']['degree']
    for negid,term in [('fs04',4),('fs05',degree-1)]:
        negative=paired[negid]
        for key in ['row_ptr','values','B']:
            assert positive[key]==negative[key]
        old=[x[0] for x in struct.iter_unpack('<i',positive['col_idx'])]
        new=[x[0] for x in struct.iter_unpack('<i',negative['col_idx'])]
        changed=[i for i,(a,b) in enumerate(zip(old,new)) if a!=b]
        expected=[r*degree+term for r in range(M) if r%8]
        assert changed==expected
        assert all(new[r*degree+term]==(old[r*degree+term]+r%8)%cases[2]['K'] for r in range(M) if r%8)
        proofs.append(dict(positive='fs03',negative=negid,changed_zero_based_term=term,
                           actual_changed_ci_terms=len(changed),expected_changed_ci_terms=len(expected),
                           actual_rp_values_B_bytes_identical=True,only_nonleader_requested_term_changes=True,
                           changed_positions_sha256_int64_LE=sha(struct.pack('<'+'q'*len(changed),*changed))))
    manifest=dict(schema_version=1,role=spec['role'],case_count=12,
                  total_bin_bytes=sum(c['bytes'] for c in records),spec_sha256=sha((OUT/'spec.json').read_bytes()),
                  holdout_state=spec['holdout_state'],holdout_policy=POLICY,
                  byte_metric_boundary='logical/ideal accounting only; no HBM traffic measurement',
                  CPU_actual_bin_validation='PASS',negative_pairs_actual_byte_proofs=proofs,cases=records)
    write_json(OUT/'manifest.json',manifest)
    with (OUT/'files.txt').open('x') as f:
        f.write(''.join(c['file']+'\n' for c in cases))
    with (OUT/'NOTES.md').open('x') as f:
        f.write('12 secondary sealed shared-mechanism holdout cases, generated and validated using CPU actual binary bytes only.\n\n'+POLICY+'\n\nNo GPU, candidate output or timing was accessed. Seed base10410048301; fs03/04/05 intentionally share rp, row weights and B, with only nonleader fifth/final ci changed. All other cases use fresh streams.\n\nLogical B bytes and ideal distinct-row bytes are accounting estimates, not observed HBM traffic.\n')
    frozen={str(p.relative_to(OUT)):sha(p.read_bytes()) for p in sorted(OUT.rglob('*')) if p.is_file()}
    write_json(OUT/'sha256-manifest.json',frozen)
    print(json.dumps(dict(output=str(OUT),cases=12,total_bin_bytes=manifest['total_bin_bytes'],
                          spec_sha256=manifest['spec_sha256'],manifest_sha256=sha((OUT/'manifest.json').read_bytes()),
                          frozen_sha256_manifest_sha256=sha((OUT/'sha256-manifest.json').read_bytes()),
                          GPU_or_candidate_or_latency_access=False),ensure_ascii=False))

if __name__=='__main__':
    main()
