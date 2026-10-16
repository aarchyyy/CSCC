python3 -c 'payload = {'"'"'remote'"'"': '"'"'/root/private_data/p2-workspace-20261008/experiments/design-round-20261011'"'"', '"'"'manifest_sha256'"'"': '"'"'74343d6ac3667bc76b2c5d1dc6196b5a9f534a76e82a575cb7342709c3129fed'"'"', '"'"'label'"'"': '"'"'before'"'"', '"'"'freeze_sha256'"'"': '"'"'cd31af0aac12907e0a4dbed5eb3bb65a6a56d08f85eee2d717ac01f631d21948'"'"', '"'"'freeze'"'"': {'"'"'frozen'"'"': True, '"'"'created_utc'"'"': '"'"'2026-10-11T10:22:26.552718+00:00'"'"', '"'"'candidates'"'"': {'"'"'current_control'"'"': '"'"'55363c42e20443d10f9149dcfa4ae9ca79e28146dcd4e721db1bb4cfdd1b64a0'"'"', '"'"'wave64_fp64_guarded'"'"': '"'"'421258f87bd9b46d05bfad6c51b72f843cd5586d5c1485ee3549755f9b698144'"'"'}, '"'"'validator_sha256'"'"': '"'"'1dd99c6906ba47ba3c5b2ed09bdfbb83fb132b520956be229f129ad1789f0e9f'"'"', '"'"'flags_sha256'"'"': {'"'"'current_control'"'"': '"'"'83d5a2d7be0a449cc66497b009b8f549801494a77cd49060d40f0a1022e673d6'"'"', '"'"'wave64_fp64_guarded'"'"': '"'"'3803b5ed4856beb6f1cdce7a24fedbee803a96bd6acd1cba6b5b38f7a6818751'"'"'}, '"'"'compile_flags_sha256'"'"': '"'"'32f8a2a630ab9f5ecacdd5e0a640705fa04ec348b3cae2d0589fdbc5dcf57953'"'"', '"'"'matched_cmake_sha256'"'"': '"'"'ee6a96b543481c1b3fbbbdc0bff5e854b06e2a389f41f26facf0299b8ae65d57'"'"', '"'"'binaries'"'"': {'"'"'current_control'"'"': '"'"'2338674549b16642a4e22fc312f51ef84a695367baf8b45dd573935e3348b686'"'"', '"'"'wave64_fp64_guarded'"'"': '"'"'6e6cb205577f4d0d2237b746958e6154251db58394b824ccaac291621c97d07d'"'"'}, '"'"'fixture_spec_sha256'"'"': '"'"'f39140a705eea1284cddb3eab8082f6997bc18b972a97dcff38d3edea22e898f'"'"', '"'"'protected_reference_sha256'"'"': '"'"'74343d6ac3667bc76b2c5d1dc6196b5a9f534a76e82a575cb7342709c3129fed'"'"', '"'"'protocol'"'"': {'"'"'pairs'"'"': 6, '"'"'iters'"'"': 200, '"'"'panels'"'"': ['"'"'public'"'"', '"'"'holdout'"'"'], '"'"'mode'"'"': '"'"'matched_ns_only_event_v1'"'"', '"'"'order'"'"': '"'"'AB BA AB BA AB BA; two separate processes per pair; all cases in same order on both sides'"'"', '"'"'warmups'"'"': 5, '"'"'output_offset_bytes'"'"': 16, '"'"'summary'"'"': '"'"'median of six paired ratios per case; equal-case geometric mean per panel'"'"', '"'"'scope'"'"': '"'"'complete ns_spmm event call, no naive baseline; initial+post-timing full output checks'"'"'}, '"'"'acceptance'"'"': {'"'"'public_gm_min'"'"': 1.05, '"'"'public_gm_without_unchanged_N40_min'"'"': 1.05, '"'"'fresh_holdout_gm_min'"'"': 1.05, '"'"'correctness'"'"': '"'"'official18/18, expanded static/dynamic/offset/stream, numerical stress and negative-control detection'"'"', '"'"'regressions'"'"': '"'"'review all cases and each pair; material >10% sustained delay needs explicit rejection or code-grounded justification, no assumption about hidden weights'"'"', '"'"'stop'"'"': '"'"'no source or guard tuning after fresh holdout; fail keeps553'"'"'}, '"'"'limitations'"'"': ['"'"'public block screening shows about5-6 percent delay; accepted for qualification in exchange for broad observed gains, hidden weights unknown'"'"', '"'"'N40 code unchanged; short-call timings vary, report sensitivity excluding N40'"'"', '"'"'holdout intentionally covers novel small-M regimes; not a prediction of arbitrary large-M hidden data'"'"', '"'"'FP64 path only wide scalar withisolateddegree>=1024 andmax>=4second; no claim that all finite CSR meet fp32 checker under arbitrary cancellation'"'"'], '"'"'screening_evidence_log_sha256'"'"': '"'"'547a1037765f6aa85e057f629fdb0c164a89e48820b8318a0815bd58ffa9e1d4'"'"'}, '"'"'stage3_sha256'"'"': '"'"'e9156bfffe730b79849f0a364e1d506e973415b3ec3484be5b19b8d3286c926a'"'"'}

import base64, hashlib, json, os, re, sys
from pathlib import Path
def digest(data):
    return hashlib.sha256(data).hexdigest()
def safe_path(root, rel):
    p = Path(rel)
    if not rel or p.is_absolute() or '"'"'..'"'"' in p.parts or chr(92) in rel:
        raise RuntimeError('"'"'Unsafe manifest path: '"'"' + repr(rel))
    path = root / p
    if path.is_symlink() or path.resolve() != path or not path.is_file():
        raise RuntimeError('"'"'Missing or symlinked protected file: '"'"' + rel)
    return path
def validate_workspace(root):
    if not root.is_dir() or root.is_symlink() or root.resolve() != root:
        raise RuntimeError('"'"'Workspace missing or symlinked: '"'"' + str(root))
    raw = safe_path(root, '"'"'reference-manifest.json'"'"').read_bytes()
    manifest = json.loads(raw)
    entries = manifest.get('"'"'files'"'"')
    if not isinstance(entries, list) or not entries:
        raise RuntimeError('"'"'Manifest files missing.'"'"')
    seen = set()
    for entry in entries:
        rel, wanted = entry['"'"'path'"'"'], entry['"'"'sha256'"'"']
        if rel in seen or not re.fullmatch('"'"'[0-9a-f]{64}'"'"', wanted):
            raise RuntimeError('"'"'Invalid/duplicate manifest entry.'"'"')
        seen.add(rel)
        if digest(safe_path(root, rel).read_bytes()) != wanted:
            raise RuntimeError('"'"'Protected remote file changed: '"'"' + rel)
    code = ['"'"'CMakeLists.txt'"'"','"'"'ns_spmm.h'"'"','"'"'test_spmm.hip'"'"','"'"'run_all.sh'"'"']
    static = ['"'"'block_1024x1024x256_d25.bin'"'"','"'"'extreme_2048x2048x512_d1pct.bin'"'"','"'"'longtail_1024x1024x256_d5.bin'"'"','"'"'misaligned_250x130x40_d30.bin'"'"','"'"'uniform_1024x1024x256_d50.bin'"'"','"'"'uniform_2048x2048x512_d10.bin'"'"']
    required = {'"'"'reference/测试代码/'"'"' + name for name in code}
    required.update('"'"'reference/数据集/'"'"' + name for name in static)
    required.update('"'"'reference/数据集/dynamic/frame_%02d.bin'"'"' % i for i in range(8))
    required.add('"'"'baseline/solution_template.hip'"'"')
    if not required.issubset(seen):
        raise RuntimeError('"'"'Manifest does not cover official tests/data and original baseline.'"'"')
    if next(entry['"'"'sha256'"'"'] for entry in entries if entry['"'"'path'"'"'] == '"'"'baseline/solution_template.hip'"'"') != '"'"'1225879a6b0e39a132bc5516050121593565bbd75d61d593c054d1b3be53aad7'"'"':
        raise RuntimeError('"'"'Manifest baseline hash is not the original naive template.'"'"')
    return manifest, digest(raw)

import fcntl, shutil, subprocess
root=Path('"'"'/root/private_data/p2-workspace-20261008'"'"')
lock=os.open(root/'"'"'.p2-test.lock'"'"',os.O_CREAT|os.O_RDWR|os.O_NOFOLLOW,0o600)
fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
_,ms=validate_workspace(root)
if ms!=payload['"'"'manifest_sha256'"'"']: raise RuntimeError('"'"'Reference mismatch'"'"')
experiment=Path(payload['"'"'remote'"'"'])
if experiment.is_symlink() or experiment.resolve()!=experiment: raise RuntimeError('"'"'Unsafe experiment'"'"')
experiment.mkdir(parents=True,exist_ok=True)
env=dict(os.environ,CMAKE_PREFIX_PATH='"'"'/opt/dtk-25.04/.hyhal'"'"')
def put(path,entry):
    data=base64.b64decode(entry['"'"'content'"'"'],validate=True)
    if digest(data)!=entry['"'"'sha256'"'"']: raise RuntimeError('"'"'Payload hash mismatch'"'"')
    if path.exists():
        if path.is_symlink() or digest(path.read_bytes())!=entry['"'"'sha256'"'"']: raise RuntimeError('"'"'Existing file differs '"'"'+str(path))
    else:
        with path.open('"'"'xb'"'"') as f: f.write(data)
def run(args,cwd=None):
    print('"'"'COMMAND '"'"'+json.dumps(args),flush=True)
    subprocess.run(args,cwd=cwd,env=env,check=True)

import datetime,socket
if digest((experiment/'"'"'acceptance-freeze.json'"'"').read_bytes())!=payload['"'"'freeze_sha256'"'"']:
    raise RuntimeError('"'"'Remote acceptance freeze differs'"'"')
snapshots={}
for version,source_sha in payload['"'"'freeze'"'"']['"'"'candidates'"'"'].items():
    v=experiment/'"'"'versions'"'"'/version;code=v/'"'"'code'"'"';wrapper=v/'"'"'suite-src'"'"';build=v/'"'"'suite-build'"'"'
    for name in ['"'"'CMakeLists.txt'"'"','"'"'ns_spmm.h'"'"','"'"'test_spmm.hip'"'"','"'"'run_all.sh'"'"']:
        file=code/name
        if file.is_symlink() or file.read_bytes()!=(root/'"'"'reference/测试代码'"'"'/name).read_bytes():
            raise RuntimeError('"'"'Protected code copy differs: '"'"'+version+'"'"'/'"'"'+name)
    source=code/'"'"'solution_template.hip'"'"'
    if source.is_symlink() or digest(source.read_bytes())!=source_sha:raise RuntimeError('"'"'Suite source differs'"'"')
    links={}
    for name in ['"'"'solution_template.hip'"'"','"'"'ns_spmm.h'"'"']:
        link=wrapper/name
        if not link.is_symlink() or link.resolve()!=(code/name).resolve():raise RuntimeError('"'"'Suite link differs'"'"')
        links[name]=str(link.resolve())
    validator=wrapper/'"'"'stage3_validate.hip'"'"'
    if validator.is_symlink() or digest(validator.read_bytes())!=payload['"'"'stage3_sha256'"'"']:
        raise RuntimeError('"'"'Suite validator differs'"'"')
    config=wrapper/'"'"'CMakeLists.txt'"'"'
    cm=(root/'"'"'reference/测试代码/CMakeLists.txt'"'"').read_text().replace('"'"'test_spmm'"'"','"'"'stage3_validate'"'"')
    if config.is_symlink() or config.read_text()!=cm:raise RuntimeError('"'"'Suite CMake differs'"'"')
    flags_file=build/'"'"'CMakeFiles/stage3_validate.dir/flags.make'"'"'
    if flags_file.is_symlink():raise RuntimeError('"'"'Suite flags symlink'"'"')
    flags=flags_file.read_text();normalized=flags.replace(str(wrapper),'"'"'<MATCHED_SOURCE_DIR>'"'"')
    if digest(normalized.encode())!=payload['"'"'freeze'"'"']['"'"'compile_flags_sha256'"'"']:
        raise RuntimeError('"'"'Suite compiler configuration differs from freeze'"'"')
    exe=build/'"'"'stage3_validate'"'"'
    if exe.is_symlink() or not exe.is_file():raise RuntimeError('"'"'Suite ELF missing or symlinked'"'"')
    suite=dict(source_sha256=digest(source.read_bytes()),links=links,
        validator_sha256=digest(validator.read_bytes()),binary_sha256=digest(exe.read_bytes()),
        flags=flags,flags_sha256=digest(flags.encode()),
        compile_flags_sha256=digest(normalized.encode()),cmake_sha256=digest(config.read_bytes()))
    matched=None;receipt_path=v/'"'"'matched-receipt-v2.json'"'"'
    if receipt_path.exists():
        if receipt_path.is_symlink():raise RuntimeError('"'"'Matched receipt symlink'"'"')
        receipt=json.loads(receipt_path.read_text());mw=v/'"'"'matched_bench-src'"'"';mb=v/'"'"'matched_bench-build'"'"'
        for name in ['"'"'solution_template.hip'"'"','"'"'ns_spmm.h'"'"','"'"'test_spmm.hip'"'"']:
            link=mw/name
            if not link.is_symlink() or link.resolve()!=(code/name).resolve():raise RuntimeError('"'"'Matched link differs'"'"')
        mf=(mb/'"'"'CMakeFiles/matched_bench.dir/flags.make'"'"').read_text()
        mc=(root/'"'"'reference/测试代码/CMakeLists.txt'"'"').read_text().replace('"'"'test_spmm'"'"','"'"'matched_bench'"'"')
        if (mb/'"'"'matched_bench'"'"').is_symlink() or (v/'"'"'build/test_spmm'"'"').is_symlink():
            raise RuntimeError('"'"'Matched or official ELF symlink'"'"')
        binary_sha=digest((mb/'"'"'matched_bench'"'"').read_bytes())
        if receipt['"'"'version'"'"']!=version or receipt['"'"'source_sha256'"'"']!=source_sha:
            raise RuntimeError('"'"'Matched receipt source differs'"'"')
        if binary_sha!=receipt['"'"'binary_sha256'"'"'] or binary_sha!=payload['"'"'freeze'"'"']['"'"'binaries'"'"'][version]:
            raise RuntimeError('"'"'Matched ELF differs from freeze'"'"')
        if receipt['"'"'official_sha256'"'"']!=digest((v/'"'"'build/test_spmm'"'"').read_bytes()):
            raise RuntimeError('"'"'Official ELF differs from matched receipt'"'"')
        if digest((mw/'"'"'matched_bench.hip'"'"').read_bytes())!=receipt['"'"'validator_sha256'"'"'] or receipt['"'"'validator_sha256'"'"']!=payload['"'"'freeze'"'"']['"'"'validator_sha256'"'"']:
            raise RuntimeError('"'"'Matched validator differs'"'"')
        if mf!=receipt['"'"'flags'"'"'] or digest(mf.encode())!=receipt['"'"'flags_sha256'"'"'] or receipt['"'"'flags_sha256'"'"']!=payload['"'"'freeze'"'"']['"'"'flags_sha256'"'"'][version]:
            raise RuntimeError('"'"'Matched raw compiler flags differ'"'"')
        if digest(mf.replace(str(mw),'"'"'<MATCHED_SOURCE_DIR>'"'"').encode())!=receipt['"'"'compile_flags_sha256'"'"'] or receipt['"'"'compile_flags_sha256'"'"']!=payload['"'"'freeze'"'"']['"'"'compile_flags_sha256'"'"']:
            raise RuntimeError('"'"'Matched normalized compiler flags differ'"'"')
        if (mw/'"'"'CMakeLists.txt'"'"').read_text()!=mc or digest(mc.encode())!=receipt['"'"'cmake_sha256'"'"'] or receipt['"'"'cmake_sha256'"'"']!=payload['"'"'freeze'"'"']['"'"'matched_cmake_sha256'"'"']:
            raise RuntimeError('"'"'Matched CMake differs'"'"')
        matched=dict(receipt_sha256=digest(receipt_path.read_bytes()),receipt=receipt)
    snapshots[version]=dict(suite=suite,matched=matched)
after_manifest_sha=validate_workspace(root)[1]
if after_manifest_sha!=ms:raise RuntimeError('"'"'Protected reference changed'"'"')
if digest((experiment/'"'"'acceptance-freeze.json'"'"').read_bytes())!=payload['"'"'freeze_sha256'"'"']:
    raise RuntimeError('"'"'Remote acceptance freeze changed'"'"')
snapshot=dict(label=payload['"'"'label'"'"'],utc=str(datetime.datetime.now(datetime.timezone.utc)),
    hostname=socket.gethostname(),freeze_sha256=payload['"'"'freeze_sha256'"'"'],
    reference_manifest_sha256=after_manifest_sha,versions=snapshots,
    scope='"'"'read-only source/link/validator/ELF/flags/CMake metadata; no compiler/GPU execution'"'"')
print('"'"'ARTIFACT_IDENTITY_SNAPSHOT '"'"'+json.dumps(snapshot),flush=True)
print('"'"'ARTIFACT_IDENTITY_PASS'"'"',flush=True)
'
