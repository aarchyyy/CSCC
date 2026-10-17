#!/usr/bin/env python3
"""Self-contained R5 reproduction. No SSH, original-score update or input edits.

Python >=3.9, CMake and a working DTK/ROCm HIP toolchain are required. All build
and log output must be outside the sealed package. Set CMAKE_PREFIX_PATH for the
installed HIP package if CMake cannot discover it. --lock can select the same
global lock used by other GPU experiments; default is a shared temporary lock.
"""
import argparse
import datetime
import fcntl
import hashlib
import json
import math
import os
from pathlib import Path, PurePosixPath
import re
import shutil
import signal
import statistics
import struct
import subprocess
import sys
import tempfile
import time

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
ROUND = 'midwidth-window-round-20261017'
SOURCES = {
    'current_control': ('references/d429.hip', 'd429c2634b07251ef19c70bd63a21531747ac7d10024f625937c112065b77acc'),
    'midwidth_tile256_window': ('测试代码/solution_template.hip', '6245584202bb8fa07585845bd359c83c3ea10de93d7c6e6a68b7cb0f3c3dc896'),
}
VERSIONS = list(SOURCES)
PROTECTED = {
    "数据集/block_1024x1024x256_d25.bin": "526e73762c66c7a8f01eac3eb0b3dfe30663c0f4714556c13f0c50fe164c73fa",
    "数据集/dynamic/frame_00.bin": "b9af4bf3d8fac782d9891136edc7ce0dc9a9b99524149ebc720a38cc4da23d44",
    "数据集/dynamic/frame_01.bin": "48e4066cf2df1dcda507e017c8e37a16f9d3f120d75940406f925f330be3e672",
    "数据集/dynamic/frame_02.bin": "b42a5ab65d13a533401dfc8a08b6de4f6645c427bdfcb47a4e97309b4d7b822d",
    "数据集/dynamic/frame_03.bin": "55d14068e895e59f6c471c3cc8dad529024ceb09bdd03b1b63ab910b3f4226d3",
    "数据集/dynamic/frame_04.bin": "a78ab9f6e1486ef3b1fe9342e51108c3457ba42bf38d4613d8157528256dfc4a",
    "数据集/dynamic/frame_05.bin": "c9e6002774443daba7846d21ee9daa4fe514cc25edfa773de95f4c06b8ba0a8f",
    "数据集/dynamic/frame_06.bin": "788f2bf222cd335f99dc69831f311adc7ce05acba6627eb163b13d19428ef3fb",
    "数据集/dynamic/frame_07.bin": "65ceb7c15d04b0ed2632489d0c6f8d8f99e3aa72d772b5094254890b92cae74b",
    "数据集/extreme_2048x2048x512_d1pct.bin": "543179179c727394c5f71840ff4353010acb01976a77f803f9d0197f663bbaf6",
    "数据集/longtail_1024x1024x256_d5.bin": "ac5f096e011df7e53d60af3a0641880453723b117bbe3d93c44ba95384a268d1",
    "数据集/misaligned_250x130x40_d30.bin": "1a58d61d8fbade2f08eac028f06011e233f3c4ff75348174b06092a66f85f09e",
    "数据集/uniform_1024x1024x256_d50.bin": "79b24bf242410d2e4edaa7f1e87b2f4e9756b1e5da226dc18602c0bceca65cf2",
    "数据集/uniform_2048x2048x512_d10.bin": "a84236ee618ecb3de24e9d61df08c7d8d13a7ecc85a84a1b7ed6863628559c41",
    "测试代码/CMakeLists.txt": "16854971592e6722b1649be6b0289bb1d16dc45b116767b82a87d232ab62bd1a",
    "测试代码/ns_spmm.h": "4408483f08a7f928b860cf7d72c9126ba8e6646aa555944fb514d5774262e51d",
    "测试代码/run_all.sh": "9f78e1efc05e670a8efa37a3eb37a6c899946dc23a06163fc9d3ee153bd51b7b",
    "测试代码/test_spmm.hip": "55836285e19014db9b88190a81b72cb7b712f8646610637ec6b67e330d94c965"
}
VALIDATION = {
    "validation/matched_bench.hip": "79c660e3fbc5594430830c06fc943277077318c76d68bf93a6dc5437c0bd1716",
    "validation/probe_cold_call.hip": "7230b5e91ec9ad42f4c35e9cecec872920dd56ded3373cc31fe340c29fbba6a1",
    "validation/probe_dynamic_first.hip": "1b68c4c6485bd41fed9210438c17f297718d2e97ae17a7e58a2d8f3b97039089",
    "validation/stage3_validate.hip": "e9156bfffe730b79849f0a364e1d506e973415b3ec3484be5b19b8d3286c926a"
}
TARGETS = ['test_spmm', 'matched_bench', 'stage3_validate', 'probe_cold_call', 'probe_dynamic_first']
PROTECTED_CODE = ['CMakeLists.txt', 'ns_spmm.h', 'test_spmm.hip', 'run_all.sh']
MODE = dict(mode='matched_ns_only_event_v1', warmups=5, caller_stream=0,
            output_offset_bytes=16, guard_floats_each_end=4, naive_baseline_timed=False)
CASE_RE = re.compile(r'\[case\]\s+(.+?)\s+M=(\d+)\s+K=(\d+)\s+N=(\d+)\s+nnz=(\d+)\s+\(密度=(\S+)%\)')
CORRECT_RE = re.compile(r'正确性:\s*(PASS|FAIL)\s+\(max_abs_err=(\S+)\)')
SUMMARY_RE = re.compile(r'正确性汇总:\s*(\d+)/(\d+)\s*通过')
BENCH_RE = re.compile(r'性能:\s*ns_spmm=(\S+)\s*ms\s+baseline=(\S+)\s*ms\s+加速比=(\S+)x\s+吞吐=(\S+)\s*GFLOP/s')


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def regular(path):
    path = Path(path).absolute()
    require(path.is_file() and not path.is_symlink() and path.resolve() == path,
            'Missing/nonregular/symlinked input: ' + str(path))
    return path


def sha(path):
    return digest(regular(path).read_bytes())


def strict_json(text):
    def pairs(items):
        result = {}
        for key, value in items:
            require(key not in result, 'Duplicate JSON field: ' + key)
            result[key] = value
        return result
    def bad(value):
        raise RuntimeError('Nonfinite JSON constant: ' + value)
    def floating(value):
        result = float(value)
        require(math.isfinite(result), 'Nonfinite JSON number')
        return result
    return json.loads(text, object_pairs_hook=pairs, parse_constant=bad, parse_float=floating)


def read_json(path):
    return strict_json(regular(path).read_text(encoding='utf-8'))


def write_json(path, value):
    with Path(path).open('x', encoding='utf-8') as stream:
        json.dump(value, stream, ensure_ascii=False, indent=2, sort_keys=True, allow_nan=False)
        stream.write('\n')


def relative(value):
    require(isinstance(value, str) and value and not any(x in value for x in ('\\', '\n', '\r', '\0')),
            'Unsafe manifest filename')
    path = PurePosixPath(value)
    require(not path.is_absolute() and str(path) == value and '..' not in path.parts and value != '.',
            'Unsafe relative path: ' + value)
    return value


def number(value, label, positive=False):
    require(type(value) in (int, float) and math.isfinite(value) and
            (value > 0 if positive else value >= 0), 'Invalid numeric field: ' + label)
    return value


def same(actual, expected, label):
    require(json.dumps(actual, sort_keys=True, allow_nan=False) ==
            json.dumps(expected, sort_keys=True, allow_nan=False), label + ' differs')


def dataset_shape(path):
    path = regular(path)
    with path.open('rb') as stream:
        header = stream.read(40)
    require(len(header) == 40, 'Truncated dataset header')
    magic, version, M, K, N, nnz = struct.unpack('<IIqqqq', header)
    require((magic, version) == (0x5053534e, 1) and M > 0 and K >= 0 and N > 0 and nnz >= 0,
            'Invalid dataset header: ' + str(path))
    require(max(M, K, N, nnz) <= 2147483647 and
            path.stat().st_size == 40 + 4 * (M + 1 + 2 * nnz + K * N), 'Dataset byte length/bounds differ')
    return dict(M=M, K=K, N=N, nnz=nnz)


def verify():
    manifest_path = regular(ROOT / 'MANIFEST.json')
    manifest_raw = manifest_path.read_bytes()
    manifest = strict_json(manifest_raw.decode('utf-8'))
    require(manifest.get('schema') == 'p2_r5_portable_manifest_v1' and manifest.get('round') == ROUND,
            'Wrong portable package manifest schema/round')
    entries = manifest.get('files')
    require(isinstance(entries, list) and entries, 'MANIFEST.files must be a nonempty list')
    expected = {}
    for entry in entries:
        require(isinstance(entry, dict) and set(entry) == {'path', 'sha256', 'size'}, 'Manifest entry keys differ')
        rel = relative(entry['path'])
        require(rel not in expected and rel not in ('MANIFEST.json', 'SHA256SUMS'), 'Duplicate/self manifest entry')
        require(isinstance(entry['sha256'], str) and re.fullmatch('[0-9a-f]{64}', entry['sha256']) and
                type(entry['size']) is int and entry['size'] >= 0, 'Invalid manifest hash/size')
        path = regular(ROOT / rel)
        require(path.stat().st_size == entry['size'] and sha(path) == entry['sha256'], 'Package file changed: ' + rel)
        expected[rel] = entry['sha256']
    actual = set()
    for path in ROOT.rglob('*'):
        require(not path.is_symlink(), 'Package contains a symlink')
        if path.is_file():
            actual.add(str(path.relative_to(ROOT)))
        else:
            require(path.is_dir(), 'Package contains a special file')
    require(actual == set(expected) | {'MANIFEST.json', 'SHA256SUMS'}, 'Unlisted/missing package files')
    sums = ''.join(value + '  ' + name + '\n' for name, value in
                   sorted(dict(expected, **{'MANIFEST.json': digest(manifest_raw)}).items()))
    require(regular(ROOT / 'SHA256SUMS').read_text(encoding='utf-8') == sums, 'SHA256SUMS/MANIFEST cross-check failed')
    required = {'STATUS.json', 'build.sh', 'scripts/reproduce.py'} | set(PROTECTED)
    required.update(x[0] for x in SOURCES.values())
    required.update('validation/' + target + '.hip' for target in TARGETS if target != 'test_spmm')
    required.add('data/holdout/manifest.json')
    required.add('data/holdout-specifications.json')
    require(required <= set(expected), 'Package omitted required self-contained files')
    for rel, wanted in dict(PROTECTED, **VALIDATION).items():
        require(expected[rel] == wanted, 'Protected official/validator anchor changed: ' + rel)
    for rel, wanted in SOURCES.values():
        require(expected[rel] == wanted, 'Frozen solution source anchor changed: ' + rel)
    require(isinstance(read_json(ROOT / 'STATUS.json'), dict), 'STATUS.json must be a JSON object')
    official = {str(p.relative_to(ROOT)) for p in (ROOT / '数据集').rglob('*.bin')}
    require(official == {rel for rel in PROTECTED if rel.startswith('数据集/')}, 'Official14 inventory differs')
    for rel in official:
        dataset_shape(ROOT / rel)
    spec_path = ROOT / 'data/holdout-specifications.json'
    require(sha(spec_path) == '091d7aa102908d461f40f84e82b13d41422ef1797e7c57588c9ad98862b3bf18',
            'Fresh specification file anchor differs')
    spec = read_json(spec_path)
    require(spec.get('schema') == 'window_midwidth_r5_holdout_specifications_v1' and
            spec.get('baseline_source_sha256') == SOURCES['current_control'][1] and
            spec.get('expected_candidate_source_sha256') == SOURCES['midwidth_tile256_window'][1] and
            spec.get('case_count') == 24 and isinstance(spec.get('cases'), list) and len(spec['cases']) == 24,
            'Fresh specification scope/source differs')
    holdout = read_json(ROOT / 'data/holdout/manifest.json')
    require(holdout.get('schema') == 'window_midwidth_r5_holdout_manifest_v1' and
            holdout.get('panel') == 'holdout' and holdout.get('case_count') == 24 and
            holdout.get('groups') == {'target_midwidth': 16, 'unchanged_control': 8} and
            holdout.get('baseline_source_sha256') == SOURCES['current_control'][1] and
            holdout.get('expected_candidate_source_sha256') == SOURCES['midwidth_tile256_window'][1] and
            holdout.get('generator_sha256') == spec['generator_sha256'], 'Wrong fresh24 provenance/scope')
    require(holdout.get('frozen_specifications_sha256') ==
            '091d7aa102908d461f40f84e82b13d41422ef1797e7c57588c9ad98862b3bf18', 'Fresh specification anchor differs')
    cases = holdout.get('cases')
    require(isinstance(cases, list) and len(cases) == 24, 'Fresh24 inventory differs')
    seen = set()
    groups = {'target_midwidth': 0, 'unchanged_control': 0}
    for case, declared in zip(cases, spec['cases']):
        same({key: case[key] for key in declared}, declared, 'Actual fresh case versus frozen specification/order')
        name = relative(case['file'])
        require(PurePosixPath(name).name == name and name.endswith('.bin') and name not in seen,
                'Unsafe/duplicate holdout file')
        seen.add(name)
        rel = 'data/holdout/' + name
        require(rel in expected and expected[rel] == case['sha256'] and
                (ROOT / rel).stat().st_size == case['bytes'], 'Holdout manifest/file differs')
        same(dataset_shape(ROOT / rel), {k: case[k] for k in ('M', 'K', 'N', 'nnz')}, 'Holdout header')
        target = 32 <= case['M'] <= 512 and 256 < case['N'] < 512 and case['N'] % 4 == 0
        group = 'target_midwidth' if target else 'unchanged_control'
        require(case['group'] == group, 'Fresh group disagrees with actual changed dispatch')
        groups[group] += 1
    require({p.name for p in (ROOT / 'data/holdout').iterdir()} == seen | {'manifest.json'}, 'Extra/missing holdout inputs')
    same(groups, {'target_midwidth': 16, 'unchanged_control': 8}, 'Fresh group counts')
    require(holdout['total_bytes'] == sum(c['bytes'] for c in cases) == spec['expected_total_bytes'],
            'Fresh total byte count differs')
    return dict(manifest_sha256=digest(manifest_raw), sums_sha256=sha(ROOT / 'SHA256SUMS'),
                file_count=len(expected) + 2, sources={v: x[1] for v, x in SOURCES.items()},
                official_cases=14, holdout_cases=24)


def snapshot(paths):
    return {str(path): sha(path) for path in paths}


def check_guard(guard):
    for path, wanted in (guard or {}).items():
        require(sha(path) == wanted, 'Isolated source/build artifact changed: ' + path)


def command(out, name, argv, env, guard=None, timeout=1800):
    before = verify()
    check_guard(guard)
    folder = out / 'commands'
    folder.mkdir(exist_ok=True)
    argv = [str(x) for x in argv]
    write_json(folder / (name + '.argv.json'), argv)
    start = time.monotonic()
    stamp = datetime.datetime.now(datetime.timezone.utc).isoformat()
    code = None
    exception = None
    with (folder / (name + '.log')).open('xb') as log:
        process = None
        try:
            process = subprocess.Popen(argv, cwd=out, env=env, stdout=log,
                                       stderr=subprocess.STDOUT, start_new_session=True)
            code = process.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            code, exception = 124, 'timeout'
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            process.wait()
        except KeyboardInterrupt:
            code, exception = 130, 'interrupted'
            if process is not None:
                try:
                    os.killpg(process.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                process.wait()
        except OSError as error:
            code, exception = 127, str(error)
    (folder / (name + '.exit')).write_text(str(code) + '\n', encoding='utf-8')
    after = None
    post_error = None
    try:
        after = verify()
        same(after, before, 'Package pre/post identity')
        check_guard(guard)
    except (OSError, ValueError, RuntimeError) as error:
        post_error = str(error)
    write_json(folder / (name + '.receipt.json'), dict(argv=argv, cwd=str(out), exit_code=code,
        exception=exception, timeout_seconds=timeout, started_utc=stamp,
        elapsed_wall_seconds=time.monotonic() - start,
        wall_scope='whole subprocess bookkeeping; not ns_spmm performance',
        log_sha256=sha(folder / (name + '.log')), package_before=before, package_after=after,
        post_error=post_error, isolated_artifact_sha256=guard or {},
        environment={key: env.get(key) for key in ('CMAKE_PREFIX_PATH', 'HIP_PATH', 'ROCM_PATH', 'HIP_VISIBLE_DEVICES', 'ROCR_VISIBLE_DEVICES')}))
    require(code == 0 and post_error is None, 'Command failed; retained ' + str(folder / (name + '.receipt.json')))
    return (folder / (name + '.log')).read_text(encoding='utf-8')


def build(out, version, target, env):
    base = out / version / target
    src = base / 'source'
    src.mkdir(parents=True)
    for name in PROTECTED_CODE:
        shutil.copyfile(ROOT / '测试代码' / name, src / name)
    shutil.copyfile(ROOT / SOURCES[version][0], src / 'solution_template.hip')
    if target != 'test_spmm':
        recipe = (src / 'CMakeLists.txt').read_text(encoding='utf-8')
        require(recipe.count('test_spmm') == 6, 'Original CMake target layout changed')
        (src / 'CMakeLists.txt').write_text(recipe.replace('test_spmm', target), encoding='utf-8')
        shutil.copyfile(ROOT / 'validation' / (target + '.hip'), src / (target + '.hip'))
        if target == 'probe_dynamic_first':
            shutil.copyfile(ROOT / 'validation/stage3_validate.hip', src / 'stage3_validate.hip')
    copied = snapshot(sorted(src.iterdir()))
    b = base / 'build'
    stem = version + '-' + target
    command(out, stem + '-configure', ['cmake', '-S', src, '-B', b, '-G', 'Unix Makefiles', '-DCMAKE_BUILD_TYPE=Release'], env, copied)
    command(out, stem + '-build', ['cmake', '--build', b, '-j2'], env, copied)
    exe = regular(b / target)
    require(exe.read_bytes()[:4] == b'\x7fELF', 'Build result is not an ELF executable')
    flags_path = regular(b / 'CMakeFiles' / (target + '.dir') / 'flags.make')
    flags = flags_path.read_text(encoding='utf-8')
    require('-O3' in flags and not any(x in flags for x in (
        'fast-math', '-Ofast', '-fassociative-math', '-funsafe-math', '-ffinite-math-only', '-fno-signed-zeros')),
        'Unexpected floating point compiler flags')
    normalized = flags.replace(str(src), '<SOURCE_DIR>').replace(str(b), '<BUILD_DIR>')
    guard = dict(copied)
    guard.update(snapshot([exe, flags_path]))
    receipt = dict(version=version, target=target, source_sha256=sha(src / 'solution_template.hip'),
        binary_sha256=sha(exe), flags=flags, flags_sha256=digest(flags.encode()),
        normalized_flags=normalized, normalized_flags_sha256=digest(normalized.encode()),
        configured_cmake_sha256=sha(src / 'CMakeLists.txt'), artifact_sha256=guard,
        protected_original_sha256={name: sha(ROOT / '测试代码' / name) for name in PROTECTED_CODE},
        source_package=verify(), scope='new isolated reproduction build; not original accepted ELF identity')
    require(receipt['source_sha256'] == SOURCES[version][1], 'Built source differs from frozen source')
    write_json(base / 'receipt.json', receipt)
    return exe, receipt


def identical_builds(receipts):
    require(len({r['normalized_flags_sha256'] for r in receipts.values()}) == 1 and
            len({r['configured_cmake_sha256'] for r in receipts.values()}) == 1, 'Control/candidate build recipes differ')


def public_files():
    return [ROOT / rel for rel in sorted(PROTECTED) if rel.startswith('数据集/') and '/dynamic/' not in rel]


def dynamic_files():
    return [ROOT / rel for rel in sorted(PROTECTED) if rel.startswith('数据集/dynamic/')]


def holdout_files():
    return [ROOT / 'data/holdout' / e['file'] for e in read_json(ROOT / 'data/holdout/manifest.json')['cases']]


def official_case(line, expected):
    match = CASE_RE.fullmatch(line)
    require(match is not None and match[1] == expected, 'Unexpected official case')
    dimensions = list(map(int, match.groups()[1:5]))
    number(float(match[6]), 'density')
    return dict(case=match[1], **dict(zip(('M', 'K', 'N', 'nnz'), dimensions)))


def official_correctness(log, expected):
    lines = [x.strip() for x in log.splitlines() if x.strip()]
    require(len(lines) == len(expected) * 2 + 1, 'Official correctness inventory incomplete/extra')
    rows = []
    for i, name in enumerate(expected):
        row = official_case(lines[2 * i], name)
        match = CORRECT_RE.fullmatch(lines[2 * i + 1])
        require(match is not None and match[1] == 'PASS', 'Official correctness failed')
        row.update(pass_=True, max_abs_error=number(float(match[2]), 'official max error'))
        rows.append(row)
    summary = SUMMARY_RE.fullmatch(lines[-1])
    require(summary is not None and tuple(map(int, summary.groups())) == (len(expected), len(expected)), 'Official summary differs')
    return rows


def run_public(out, env, iters):
    files, frames = public_files(), dynamic_files()
    require(len(files) == 6 and len(frames) == 8, 'Official inventory must be6+8')
    results, receipts = {}, {}
    for version in VERSIONS:
        exe, receipts[version] = build(out, version, 'test_spmm', env)
        guard = receipts[version]['artifact_sha256']
        log = command(out, version + '-internal', [exe, '--correctness-only'], env, guard)
        rows = official_correctness(log, ['uniform_50pct', 'extreme_99pct', 'longtail', 'misaligned'])
        for i, path in enumerate(files + frames):
            log = command(out, version + '-correct-' + str(i), [exe, '--correctness-only', path], env, guard)
            checked = official_correctness(log, [str(path)])
            same({k: checked[0][k] for k in ('M', 'K', 'N', 'nnz')}, dataset_shape(path), 'Official/header shape')
            rows.extend(checked)
        benches = []
        for i, path in enumerate(files):
            log = command(out, version + '-performance-' + str(i), [exe, '--bench', '--iters', iters, path], env, guard)
            lines = [x.strip() for x in log.splitlines() if x.strip()]
            require(len(lines) == 2, 'Official performance inventory differs')
            row = official_case(lines[0], str(path))
            same({k: row[k] for k in ('M', 'K', 'N', 'nnz')}, dataset_shape(path), 'Official benchmark/header shape')
            match = BENCH_RE.fullmatch(lines[1])
            require(match is not None, 'Missing official performance row')
            row.update(zip(('candidate_ms', 'naive_ms', 'naive_over_candidate', 'gflops'),
                           [number(float(x), 'official benchmark', True) for x in match.groups()]))
            row.update(iters=iters, iters_basis='saved executed argv; official stdout omits iteration count')
            benches.append(row)
        require(len(rows) == 18 and len(benches) == 6, 'Require actual18 correct+6 performance per version')
        results[version] = dict(correctness=rows, performance=benches, receipt=receipts[version])
    identical_builds(receipts)
    return dict(scope='new direct official evaluator reproduction; original accepted results unchanged',
                run_all_sh_executed=False, results=results)


def matched_rows(log, files, iters):
    lines = log.splitlines()
    require(len(lines) == 2 + 3 * len(files), 'Matched PRE/POST/timing inventory differs')
    require(lines[0].startswith('MATCHED_MODE '), 'Missing matched mode')
    same(strict_json(lines[0][13:]), MODE, 'Matched mode')
    rows = {}
    for i, path in enumerate(files):
        preline, postline, timingline = lines[1 + 3 * i:4 + 3 * i]
        require(preline.startswith('MATCHED_PRECHECK ') and postline.startswith('MATCHED_POSTCHECK ') and
                timingline.startswith('PRECISION '), 'Matched ordered PRE/POST/timing protocol differs')
        pre, post, row = strict_json(preline[17:]), strict_json(postline[18:]), strict_json(timingline[10:])
        same(pre, {'file': str(path), 'pass': True}, 'Matched official PRE')
        require(set(post) == {'file', 'finite', 'guards', 'max_error', 'reference_norm', 'tolerance', 'pass'} and
                post['file'] == str(path) and all(post[k] is True for k in ('finite', 'guards', 'pass')), 'Matched POST failed')
        error = number(post['max_error'], 'POST error')
        norm = number(post['reference_norm'], 'POST norm')
        tol = number(post['tolerance'], 'POST tolerance', True)
        require(math.isclose(tol, 1e-3 + 1e-4 * norm, rel_tol=1e-11, abs_tol=5e-16) and error <= tol,
                'Matched POST global tolerance differs/fails')
        require(set(row) == {'file', 'iters', 'candidate_ms', 'baseline_ms', 'speedup', 'gflops', 'mode'}, 'Matched timing fields differ')
        same({k: row[k] for k in ('file', 'iters', 'baseline_ms', 'speedup', 'mode')},
             dict(file=str(path), iters=iters, baseline_ms=None, speedup=None, mode=MODE['mode']), 'Matched timing scope')
        duration = number(row['candidate_ms'], 'Matched duration', True)
        throughput = number(row['gflops'], 'Matched GFLOP/s')
        shape = dataset_shape(path)
        require(math.isclose(throughput, 2 * shape['nnz'] * shape['N'] / (duration * 1e6), rel_tol=2e-11, abs_tol=1e-12),
                'Matched throughput/header arithmetic differs')
        require(path.name not in rows, 'Duplicate matched file')
        rows[path.name] = dict(row, precheck=pre, postcheck=post, shape=shape)
    require(lines[-1] == 'MATCHED_ALL_DATASETS_PASSED', 'Missing matched completion marker')
    return rows


def gm(values):
    require(values, 'Empty geometric mean')
    return math.exp(sum(math.log(number(x, 'GM input', True)) for x in values) / len(values))


def run_paired(out, env, pairs, iters):
    files = public_files() + holdout_files()
    require(len(files) == 30 and len({p.name for p in files}) == 30, 'Need public6+fresh24 once')
    executables, receipts, raw = {}, {}, {}
    for version in VERSIONS:
        executables[version], receipts[version] = build(out, version, 'matched_bench', env)
    identical_builds(receipts)
    inventory = []
    for pair in range(pairs):
        order = VERSIONS if pair % 2 == 0 else list(reversed(VERSIONS))
        for position, version in enumerate(order):
            name = 'pair-' + str(pair) + '-' + version
            log = command(out, name, [executables[version], iters] + files, env, receipts[version]['artifact_sha256'])
            raw[(pair, version)] = matched_rows(log, files, iters)
            inventory.append(dict(pair=pair, order='AB' if pair % 2 == 0 else 'BA', position=position, version=version, exit_code=0))
    cases = {}
    for path in files:
        records = []
        refs = []
        for pair in range(pairs):
            a, b = (raw[(pair, version)][path.name] for version in VERSIONS)
            refs.extend((a['postcheck']['reference_norm'], b['postcheck']['reference_norm']))
            records.append(dict(pair=pair, order='AB' if pair % 2 == 0 else 'BA',
                control_ms=a['candidate_ms'], candidate_ms=b['candidate_ms'],
                ratio=a['candidate_ms'] / b['candidate_ms'], delay_fraction=b['candidate_ms'] / a['candidate_ms'] - 1))
        require(all(x == refs[0] for x in refs), 'Reference changed across versions/pairs')
        ratios = [r['ratio'] for r in records]
        cases[path.name] = dict(shape=dataset_shape(path), pairs=records, raw_ratios=ratios,
            median_ratio=statistics.median(ratios), raw_pair_geometric_mean=gm(ratios),
            delay_over_10_percent_pairs=[r['pair'] for r in records if r['delay_fraction'] > .1],
            delay_over_10_percent_all_pairs=all(r['delay_fraction'] > .1 for r in records))
    held = read_json(ROOT / 'data/holdout/manifest.json')['cases']
    groups = dict(public=[p.name for p in public_files()],
                  public_without_N40=[p.name for p in public_files() if dataset_shape(p)['N'] != 40],
                  holdout=[c['file'] for c in held],
                  target_midwidth=[c['file'] for c in held if c['group'] == 'target_midwidth'],
                  unchanged_control=[c['file'] for c in held if c['group'] == 'unchanged_control'])
    panels = {label: dict(case_count=len(names), case_files=names,
        median_ratio_equal_case_geometric_mean=gm([cases[n]['median_ratio'] for n in names]),
        raw_pair_ratio_equal_case_geometric_mean=gm([cases[n]['raw_pair_geometric_mean'] for n in names]),
        per_pair_geometric_means=[gm([cases[n]['raw_ratios'][q] for n in names]) for q in range(pairs)])
        for label, names in groups.items()}
    return dict(scope='new reproduction on already-exposed frozen inputs; NEVER splice into original accepted six-pair score',
        original_score_updated=False, final_acceptance_decision=False, pairs=pairs, iters=iters,
        primary_aggregation='per_case_median_of_all_paired_ratios_then_equal_case_geometric_mean',
        inventory=inventory, receipts=receipts, panels=panels, cases=cases,
        raw_rows=[dict(pair=q, version=v, **row) for (q, v), rows in raw.items() for row in rows.values()])


def stage_result(log, static_count, dynamic_count, default_suite):
    lines = log.splitlines()
    require(lines and lines[-1] == 'VALIDATION_PASS static_cases=%d dynamic_frames=%d default_suite=%d' %
            (static_count, dynamic_count, int(default_suite)), 'Incomplete stage3 validation')
    # Default offset probes also call run_case90 times and stream probes call
    # run_case twice for each of four families; these are outside static_cases.
    expected_case_lines = static_count + (90 + 8 if default_suite else 0)
    require(sum(line.startswith('PASS case=') for line in lines) == expected_case_lines and
            sum(line.startswith('PASS dynamic_frame=') for line in lines) == dynamic_count, 'Stage3 case/frame inventory differs')
    require(sum(line.startswith('PASS checker_selftest:') for line in lines) == 1 and
            not any(re.search(r'\b(?:FAIL|ERROR|NaN|Inf)\b', line) and not line.startswith('PASS checker_selftest:') for line in lines),
            'Stage3 checker/failure inventory differs')
    if default_suite:
        require(sum(line.startswith('PASS alignment_probe ') for line in lines) == 90 and
                sum(line.startswith('PASS delayed_nondefault_stream_dependency ') for line in lines) == 4 and
                sum(line.startswith('PASS two_independent_nondefault_streams ') for line in lines) == 4 and
                sum(line.startswith('PASS default_stream ') for line in lines) == 4, 'Stage3 offset/stream inventory differs')
    return dict(static_cases=static_count, dynamic_frames=dynamic_count, default_suite=default_suite, pass_=True)


def cold_result(log, path):
    lines = log.splitlines()
    require(len(lines) == 208 and lines[0].startswith('COLD_PREPARATION ') and
            lines[-1].startswith('COLD_SUMMARY '), 'Cold probe protocol inventory differs')
    prep = strict_json(lines[0][17:])
    require(prep['file'] == str(path) and prep['warmup'] == 5 and prep['steady_iterations'] == 200 and
            prep['nondefault_nonblocking_stream'] is True and prep['no_prior_operator_launch'] is True,
            'Cold preparation scope differs')
    same({k: prep[k] for k in ('M', 'K', 'N', 'nnz')}, dataset_shape(path), 'Cold/header shape')
    calls = []
    tags = [('FIRST_CALL', 0)] + [('WARMUP_CALL', q) for q in range(5)] + [('STEADY_CALL', q) for q in range(200)]
    for line, (tag, iteration) in zip(lines[1:-1], tags):
        require(line.startswith(tag + ' '), 'Cold call tag/order differs')
        value = strict_json(line[len(tag) + 1:])
        require(value['iteration'] == iteration and value['finite'] is True and value['guards'] is True,
                'Cold call finite/guard/index failed')
        number(value['call_wait_us'], 'Cold call wait', True)
        error = number(value['max_abs_error'], 'Cold error')
        norm = number(value['reference_inf'], 'Cold reference norm')
        tol = number(value['tolerance'], 'Cold tolerance', True)
        require(math.isclose(tol, .001 + .0001 * norm, rel_tol=1e-11, abs_tol=5e-16) and error <= tol,
                'Cold numerical criterion failed')
        calls.append(dict(tag=tag, **value))
    summary = strict_json(lines[-1][13:])
    require(summary['file'] == str(path) and summary['validated_calls'] == 206 and summary['pass'] is True,
            'Cold summary incomplete')
    require(summary['first_call_wait_us'] == calls[0]['call_wait_us'] and
            math.isclose(summary['steady_median_call_wait_us'], statistics.median([x['call_wait_us'] for x in calls if x['tag'] == 'STEADY_CALL']), rel_tol=1e-12),
            'Cold summary/raw calls disagree')
    return dict(preparation=prep, summary=summary, calls=calls)


def dynamic_result(log):
    lines = log.splitlines()
    require(len(lines) == 808 and lines[0].startswith('PASS checker_selftest:') and
            lines[1].startswith('FIRST_DYNAMIC_PROTOCOL source_frames=56 selected_frames=4 repeats=200 warmup=5 ') and
            'no_HIP_events=1 external_prepare_and_validation_outside=1' in lines[1], 'Dynamic protocol differs')
    frame_re = re.compile(r'FIRST_DYNAMIC_FRAME frame=(\d+) case=(\S+) M=(\d+) K=(\d+) N=(\d+) nnz=(\d+)')
    frames = []
    for line in lines[2:6]:
        match = frame_re.fullmatch(line)
        require(match is not None and int(match[5]) == 260, 'Dynamic frame inventory differs')
        frames.append(dict(frame=int(match[1]), case=match[2], M=int(match[3]), K=int(match[4]), N=int(match[5]), nnz=int(match[6])))
    require(len({f['frame'] for f in frames}) == 4 and lines[6] ==
            'FIRST_DYNAMIC_WARMUP frame=%d calls=5 finite=1 guards=1 reference=1' % frames[0]['frame'], 'Dynamic warmup differs')
    record_re = re.compile(r'FIRST_DYNAMIC repeat=(\d+) frame=(\d+) case=(\S+) nnz=(\d+) call_wait_us=(\S+) finite=1 guards=1 max_error=(\S+) tolerance=(\S+)')
    calls = []
    for i, line in enumerate(lines[7:-1]):
        match = record_re.fullmatch(line)
        frame = frames[i % 4]
        require(match is not None and int(match[1]) == i // 4 and int(match[2]) == frame['frame'] and
                match[3] == frame['case'] and int(match[4]) == frame['nnz'], 'Dynamic call order/index differs')
        duration = number(float(match[5]), 'Dynamic call wait', True)
        error = number(float(match[6]), 'Dynamic error')
        tolerance = number(float(match[7]), 'Dynamic tolerance', True)
        require(error <= tolerance, 'Dynamic reference check failed')
        calls.append(dict(repeat=i // 4, frame=frame['frame'], case=frame['case'], call_wait_us=duration,
                          max_error=error, tolerance=tolerance))
    require(len(calls) == 800 and lines[-1] ==
            'FIRST_DYNAMIC_PASS selected_frames=4 repeats=200 measured_calls=800 finite=1 guards=1 reference=1 no_dropped_observations=1',
            'Dynamic completion inventory differs')
    return dict(frames=frames, measured_calls=800, calls=calls)


def run_gates(out, env, auxiliary_pairs, skip_aux):
    results, compiled = {}, {}
    files = holdout_files()
    for target in ['stage3_validate'] + ([] if skip_aux else ['probe_cold_call', 'probe_dynamic_first']):
        receipts = {}
        for version in VERSIONS:
            exe, receipts[version] = build(out, version, target, env)
            compiled[(version, target)] = (exe, receipts[version])
        identical_builds(receipts)
    for version in VERSIONS:
        exe, receipt = compiled[(version, 'stage3_validate')]
        log = command(out, version + '-stage3-default', [exe], env, receipt['artifact_sha256'])
        default = stage_result(log, 111, 56, True)
        argv = [exe]
        for path in files:
            argv += ['--dataset', path]
        log = command(out, version + '-stage3-fresh24', argv, env, receipt['artifact_sha256'])
        fresh = stage_result(log, 24, 0, False)
        results[version] = dict(default_suite=default, fresh24=fresh)
    auxiliary = []
    if not skip_aux:
        target320 = [c for c in read_json(ROOT / 'data/holdout/manifest.json')['cases']
                     if c['group'] == 'target_midwidth' and c['N'] == 320]
        require(len(target320) == 1, 'Need one fresh N320 target for cold reproduction')
        cold_cases = [p for p in public_files() if dataset_shape(p)['N'] == 40] + [
            ROOT / '数据集/uniform_2048x2048x512_d10.bin', ROOT / 'data/holdout' / target320[0]['file']]
        require(len(cold_cases) == 3, 'Cold case inventory differs')
        for pair in range(auxiliary_pairs):
            order = VERSIONS if pair % 2 == 0 else list(reversed(VERSIONS))
            for version in order:
                exe, receipt = compiled[(version, 'probe_cold_call')]
                for i, path in enumerate(cold_cases):
                    log = command(out, 'aux-%d-%s-cold-%d' % (pair, version, i), [exe, path], env, receipt['artifact_sha256'])
                    auxiliary.append(dict(pair=pair, version=version, kind='cold', result=cold_result(log, path)))
                exe, receipt = compiled[(version, 'probe_dynamic_first')]
                log = command(out, 'aux-%d-%s-dynamic' % (pair, version), [exe], env, receipt['artifact_sha256'])
                auxiliary.append(dict(pair=pair, version=version, kind='same_address_update', result=dynamic_result(log)))
    return dict(scope='new independent reproduction gates; cold fresh-N320 fixture differs from old exposed auxiliary fixture',
        final_acceptance_decision=False, original_score_updated=False, correctness=results,
        auxiliary_pairs=0 if skip_aux else auxiliary_pairs, auxiliary=auxiliary,
        auxiliary_process_count=len(auxiliary),
        note='wall-call-wait diagnostics and ns-only event scores remain separate; no hidden score/rank inference')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=['verify', 'build', 'public', 'gates', 'paired'])
    parser.add_argument('--out', type=Path, help='new output directory OUTSIDE the sealed package')
    parser.add_argument('--target', choices=TARGETS, default='test_spmm', help='build action target; both implementations are built')
    parser.add_argument('--pairs', type=int, default=6, help='paired action alternating AB/BA process pairs')
    parser.add_argument('--iters', type=int, default=200)
    parser.add_argument('--aux-pairs', type=int, default=6)
    parser.add_argument('--skip-aux', action='store_true', help='gates: explicitly omit cold/dynamic diagnostics; result records omission')
    parser.add_argument('--lock', type=Path, default=Path(tempfile.gettempdir()) / 'p2-spmm-reproduction.lock')
    args = parser.parse_args()
    before = verify()
    if args.action == 'verify':
        same(verify(), before, 'Verify action pre/post identity')
        print('PACKAGE_INPUTS_PASS ' + json.dumps(before, sort_keys=True))
        return 0
    require(args.out is not None and not args.out.exists() and not args.out.is_symlink(), 'Require new --out directory')
    out = args.out.resolve()
    require(not out.is_relative_to(ROOT), 'Output must be outside the sealed package')
    require(1 <= args.pairs <= 100 and 1 <= args.iters <= 1000000 and 1 <= args.aux_pairs <= 100, 'Invalid iteration/pair count')
    require(not args.lock.is_symlink(), 'Lock path is a symlink')
    lock_path = args.lock.resolve()
    require(not lock_path.is_relative_to(ROOT),
            'Lock must be outside package with no symlink component')
    env = dict(os.environ)
    with lock_path.open('a+') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        out.mkdir(parents=True)
        write_json(out / 'invocation.json', dict(argv=sys.argv, package_root=str(ROOT), action=args.action,
            input_identity=before, scope='new reproduction only; original accepted scores unchanged', lock=str(lock_path)))
        try:
            if args.action == 'build':
                receipts = {v: build(out, v, args.target, env)[1] for v in VERSIONS}
                identical_builds(receipts)
                result = dict(receipts=receipts)
            elif args.action == 'public':
                result = run_public(out, env, args.iters)
            elif args.action == 'paired':
                result = run_paired(out, env, args.pairs, args.iters)
            else:
                result = run_gates(out, env, args.aux_pairs, args.skip_aux)
            after = verify()
            same(after, before, 'Complete action package pre/post identity')
            result.update(action=args.action, package_before=before, package_after=after, pass_=True,
                          final_acceptance_decision=False, original_score_updated=False)
            write_json(out / 'result.json', result)
        except BaseException as error:
            after = None
            post_error = None
            try:
                after = verify()
            except BaseException as secondary:
                post_error = str(secondary)
            write_json(out / 'failure.json', dict(error=repr(error), package_before=before,
                package_after=after, post_error=post_error, action=args.action,
                final_acceptance_decision=False, original_score_updated=False))
            raise
    print('REPRODUCTION_PASS ' + args.action + ' ' + str(out / 'result.json'))
    return 0


if __name__ == '__main__':
    try:
        sys.exit(main())
    except (RuntimeError, OSError, ValueError, KeyError, TypeError, struct.error) as error:
        print('REPRODUCTION_FAIL ' + str(error), file=sys.stderr)
        sys.exit(1)
