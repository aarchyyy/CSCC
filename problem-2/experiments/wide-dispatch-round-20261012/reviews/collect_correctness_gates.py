#!/usr/bin/env python3
"""Read this round's saved correctness evidence; no remote commands."""
import hashlib
import json
import math
import re
from pathlib import Path

ROUND=Path(__file__).resolve().parents[1]


def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()


def main():
    freeze=json.loads((ROUND/'acceptance-freeze.json').read_text())
    sources=freeze['candidates']
    identity=json.loads(sorted((ROUND/'logs').glob('*-pod-identity-before/identity.json'))[-1].read_text())
    gates={}
    specs={
        'runtime':('runtime-gate',None,{}),
        'official_control':('official-solution_template','current_control',dict(correctness_pass=18,benchmarks=6)),
        'official_candidate':('official-wave64_fp64_guarded','wave64_fp64_guarded',dict(correctness_pass=18,benchmarks=6)),
        'suite_control':('suite-current_control','current_control',dict(static_cases=111,dynamic_frames=56,offset_cases=90,stream_families=4)),
        'suite_candidate':('suite-wave64_fp64_guarded','wave64_fp64_guarded',dict(static_cases=111,dynamic_frames=56,offset_cases=90,stream_families=4)),
        'numeric_positive':('fp64_split_stress_v2-wave64_fp64_guarded','wave64_fp64_guarded',dict(calls=22,passed=22)),
        'numeric_negative':('fp64_split_stress_v2-negative_fp64_ungated_v2','negative_fp64_ungated_v2',dict(calls=22,expected_failures=6,passed=16)),
        'boundary':('fp64_split_boundaries-wave64_fp64_guarded','wave64_fp64_guarded',dict(calls=24,passed=24))}
    artifact=sorted((ROUND/'logs').glob('*-artifact-identity-before/run.log'))[-1]
    snap=[json.loads(x.split(' ',1)[1]) for x in artifact.read_text().splitlines() if x.startswith('ARTIFACT_IDENTITY_SNAPSHOT ')]
    assert len(snap)==1 and snap[0]['hostname']==identity['name']
    for name,(label,version,counts) in specs.items():
        p=sorted((ROUND/'logs').glob('*-'+label+'/run.log'))[-1]
        raw=p.read_text();lines=raw.splitlines();expected_exit=1 if name=='numeric_negative' else 0
        assert (p.parent/'exit-code.txt').read_text().strip()==str(expected_exit)
        if name=='runtime':
            assert lines.count('RUNTIME_GATE_PASS')==1 and lines.count('HIP_ALLOCATION_FREE_PASS')==1 and identity['name'] in lines
            apis=[json.loads(x.split(' ',1)[1]) for x in lines if x.startswith('RUNTIME_API ')]
            assert [x['api'] for x in apis]==['hipInit','hipSetDevice','hipMalloc128','hipFree'] and all(x['status']==0 for x in apis) and apis[2]['allocated'] is True
        elif name.startswith('official'):
            summary=json.loads((p.parent/'summary.json').read_text())
            assert summary['success'] is True and summary['correctness_passed']==18 and summary['correctness_total']==18 and len(summary['benchmarks'])==6 and summary['benchmarks_complete'] is True
            assert summary['source_sha256']==sources[version] and summary['iters']==200 and all(x['valid'] is True for x in summary['benchmarks'])
            metas=[json.loads(x.split(' ',1)[1]) for x in lines if x.startswith('P2_META ')]
            assert len(metas)==1 and metas[0]['source_sha256']==sources[version]
            assert len(re.findall(r'正确性:\s*PASS\b',raw))==18 and len(re.findall(r'性能:\s*ns_spmm=',raw))==6 and lines.count('ALL PUBLIC TESTS PASSED')==1 and lines.count('P2_EXIT 0')==1
        elif name.startswith('suite'):
            assert 'VALIDATION_PASS static_cases=111 dynamic_frames=56 default_suite=1' in lines and lines.count('SUITE_PASS')==1
            assert len(re.findall(r'^PASS alignment_probe N=',raw,re.M))==90
            assert len(re.findall(r'^PASS delayed_nondefault_stream_dependency ',raw,re.M))==4 and len(re.findall(r'^PASS two_independent_nondefault_streams ',raw,re.M))==4
            s=snap[0]['versions'][version]['suite']
            assert s['source_sha256']==sources[version] and s['validator_sha256']==sha(ROUND/'validation/stage3_validate.hip') and s['compile_flags_sha256']==freeze['compile_flags_sha256']
        else:
            marker='FP64_BOUNDARY_CASE ' if name=='boundary' else 'FP64_STRESS_CASE '
            rows=[dict(re.findall(r'(\w+)=([^\s]+)',x)) for x in lines if x.startswith(marker)]
            assert len(rows)==counts['calls'] and len({(x['name'],x['order']) for x in rows})==len(rows)
            assert all(x['finite']=='1' and x['guards']=='1' and math.isfinite(float(x['max_error'])) and math.isfinite(float(x['tolerance'])) and float(x['tolerance'])>0 for x in rows)
            receipts=[json.loads(x.split(' ',1)[1]) for x in lines if x.startswith('EXTRA_RECEIPT ')]
            assert len(receipts)==1
            val='fp64_split_boundaries.hip' if name=='boundary' else 'fp64_split_stress_v2.hip'
            wanted=sources.get(version,freeze['negative_control_sources'].get(version))
            assert receipts[0]['source_sha256']==wanted and receipts[0]['validator_sha256']==sha(ROUND/'validation'/val)
            failed={(x['name'],x['order']) for x in rows if x['pass']=='0'}
            if name=='numeric_negative':
                assert failed=={(c,o) for c in ['fp64_loss_2p100','fp64_loss_tail_4097','large_exact_double_product'] for o in ['0','1']}
                assert 'FP64_SPLIT_STRESS_FAIL cases=11 orders=2' in lines
            else:
                assert not failed and lines.count('EXTRA_PASS')==1 and all(x['pass']=='1' for x in rows)
                if name=='boundary':assert all(x['input_unchanged']=='1' for x in rows)
            assert all((float(x['max_error'])<=float(x['tolerance']))==(x['pass']=='1') for x in rows)
        gate=dict(status='EXPECTED_FAIL_PASS' if name=='numeric_negative' else 'PASS',evidence_kind='saved_runner_logs',instance_id=identity['uid'],counts=counts,
                  log=str(p),log_sha256=sha(p),command_sha256=sha(p.parent/'command.sh'),outer_exit_code=expected_exit)
        if version:gate['source_sha256']=sources.get(version,freeze['negative_control_sources'].get(version))
        if name.startswith('suite'):gate['artifact_identity_evidence']=dict(path=str(artifact),sha256=sha(artifact),suite=snap[0]['versions'][version]['suite'])
        gates[name]=gate
    out=dict(status='SAVED_CORRECTNESS_GATES_PASS',synthetic=False,freeze_sha256=sha(ROUND/'acceptance-freeze.json'),gates=gates,
             scope='saved real runner outputs, official summaries, actual suite artifact snapshot; instance linkage also requires after environment/Pod verification')
    p=ROUND/'reviews/correctness-gates-review.json'
    with p.open('x') as f:f.write(json.dumps(out,indent=2)+'\n')
    print(json.dumps(dict(status=out['status'],gates=list(gates))))


if __name__=='__main__':main()
