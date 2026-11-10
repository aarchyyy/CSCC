from pathlib import Path
import hashlib
import json
import statistics
import zipfile

ROOT = Path('/Users/renfate/Desktop/先导杯')
PKG = ROOT / 'CSCC/1107最终交付包/261107最终P1交付包'
OFFICIAL = ROOT / '第一题_4/code'
sha = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
candidate = json.loads((PKG / 'evidence/results_submission_formal.json').read_text())
baseline = json.loads((OFFICIAL / 'results_baseline_formal.json').read_text())
fields = ['ttft_ms', 'tpot_ms', 'prefill_tokens_per_sec', 'decode_tokens_per_sec', 'c_process_peak_allocated_mb']
recomputed = {k: statistics.median(r['performance'][k] for r in candidate['runs']) for k in fields}
manifest = json.loads((PKG / 'submission/source-manifest.json').read_text())
zips = {}
for name in ['P1_20261107_submission.zip', '261107最终P1交付包.zip']:
    with zipfile.ZipFile(PKG.parent / name) as archive:
        bad = []
        for name_in_zip in archive.namelist():
            if name_in_zip.endswith('/'):
                continue
            rel = '/'.join(name_in_zip.split('/')[1:])
            local = PKG / rel
            if not local.exists() or archive.read(name_in_zip) != local.read_bytes():
                bad.append(rel)
        zips[name] = {'files': len(archive.namelist()), 'mismatches': bad, 'sha256': sha(PKG.parent / name)}

numeric_arrays = []
def inspect(value, path):
    if isinstance(value, list):
        if len(value) > 1 and all(type(x) is int for x in value):
            numeric_arrays.append(path)
        for i, item in enumerate(value):
            inspect(item, f'{path}[{i}]')
    elif isinstance(value, dict):
        for key, item in value.items():
            inspect(item, f'{path}.{key}')
for p in (PKG / 'evidence').glob('*.json'):
    inspect(json.loads(p.read_text()), p.name)

bm, cm = baseline['performance_median'], recomputed
out = {
    'candidate_result_sha256': sha(PKG / 'evidence/results_submission_formal.json'),
    'candidate_recorded_submission': candidate['submission'],
    'same_result_as_1101': (PKG / 'evidence/results_submission_formal.json').read_bytes() == (PKG.parent.parent / '1101最终交付包/261101最终P1交付包/evidence/results_submission_formal.json').read_bytes(),
    '1101_1107_submission_byte_equality': {str(p.relative_to(PKG / 'submission')): p.read_bytes() == (PKG.parent.parent / '1101最终交付包/261101最终P1交付包/submission' / p.relative_to(PKG / 'submission')).read_bytes() for p in (PKG / 'submission').rglob('*') if p.is_file()},
    'manifest': {name: {'recorded': digest, 'actual': sha(PKG / 'submission' / name), 'matches': sha(PKG / 'submission' / name) == digest} for name, digest in manifest['files'].items()},
    'zip_comparison': zips,
    'candidate_medians_recomputed': recomputed,
    'candidate_medians_recorded': candidate['performance_median'],
    'medians_match': recomputed == candidate['performance_median'],
    'baseline_medians': bm,
    'speedups_recomputed': {'ttft': bm['ttft_ms']/cm['ttft_ms'], 'tpot': bm['tpot_ms']/cm['tpot_ms'], 'prefill': cm['prefill_tokens_per_sec']/bm['prefill_tokens_per_sec'], 'decode': cm['decode_tokens_per_sec']/bm['decode_tokens_per_sec']},
    'baseline_candidate_equality': {k: candidate[k] == baseline[k] for k in ['fingerprint', 'reference_files_sha256', 'input_counts', 'baseline_prefill_execution', 'policy']},
    'baseline_policy': baseline['policy'],
    'candidate_policy': candidate['policy'],
    'current_root_policy': json.loads((OFFICIAL / 'config/evaluation_policy.json').read_text()),
    'current_root_practice_policy': json.loads((OFFICIAL / 'config/practice_policy.json').read_text()),
    'current_CSCC_practice_policy': json.loads((ROOT / 'CSCC/第一题_4/code/config/practice_policy.json').read_text()),
    'reference_hash_matches_current_files': {kind: sha(OFFICIAL / f'data/dataset_{kind}_reference.json') == digest for kind, digest in candidate['reference_files_sha256'].items()},
    'correctness_by_run': [{key: {k:v for k,v in data.items() if k != 'samples'} for key, data in r['correctness'].items()} for r in candidate['runs']],
    'evidence_integer_arrays_longer_than_one': numeric_arrays,
    'limits': ['Historical JSON self-records, not a new remote execution.', 'Result contains no candidate source hash and points at a 1101 directory.', 'No integer token arrays were found in evidence JSON; full reference outputs were not embedded there.']
}
(ROOT / '审查1107_20261110/metrics-recalculation.json').write_text(json.dumps(out, ensure_ascii=False, indent=2) + '\n')
print(json.dumps({'medians_match': out['medians_match'], 'manifest_all_match': all(x['matches'] for x in out['manifest'].values()), 'zip_mismatches': {k:v['mismatches'] for k,v in zips.items()}, 'speedups':out['speedups_recomputed'], 'evidence_integer_arrays':numeric_arrays}, ensure_ascii=False, indent=2))
