export CMAKE_PREFIX_PATH=/opt/dtk-25.04/.hyhal; python3 -c '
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

payload = {'"'"'run_id'"'"': '"'"'20261017T045829Z-2550411edb23'"'"', '"'"'baseline'"'"': False, '"'"'iters'"'"': 200, '"'"'source_sha256'"'"': '"'"'d429c2634b07251ef19c70bd63a21531747ac7d10024f625937c112065b77acc'"'"', '"'"'manifest_sha256'"'"': '"'"'74343d6ac3667bc76b2c5d1dc6196b5a9f534a76e82a575cb7342709c3129fed'"'"'}
import fcntl, shutil, subprocess
root = Path('"'"'/root/private_data/p2-workspace-20261008'"'"')
run = root / '"'"'runs'"'"' / payload['"'"'run_id'"'"']
try:
    if not re.fullmatch(r'"'"'[0-9]{8}T[0-9]{6}Z-[0-9a-f]{12}'"'"', payload['"'"'run_id'"'"']):
        raise RuntimeError('"'"'Invalid run identifier.'"'"')
    if not isinstance(payload['"'"'iters'"'"'], int) or not 1 <= payload['"'"'iters'"'"'] <= 1000000:
        raise RuntimeError('"'"'Invalid benchmark iterations.'"'"')
    if not root.is_dir() or root.is_symlink() or root.resolve() != root:
        raise RuntimeError('"'"'Container workspace missing or symlinked.'"'"')
    lock_path = root / '"'"'.p2-test.lock'"'"'
    if lock_path.is_symlink():
        raise RuntimeError('"'"'Workspace lock is symlinked.'"'"')
    lock_fd = os.open(lock_path, os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600)
    try:
        # The flock syscall with LOCK_NB has the semantics of flock -n.
        fcntl.flock(lock_fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        raise RuntimeError('"'"'Another p2-test-new holds the persistent workspace lock.'"'"')
    manifest, manifest_sha = validate_workspace(root)
    if manifest_sha != payload['"'"'manifest_sha256'"'"']:
        raise RuntimeError('"'"'Reference manifest differs from sync preflight.'"'"')
    if payload['"'"'baseline'"'"']:
        source = safe_path(root, '"'"'baseline/solution_template.hip'"'"')
        expected_sha = '"'"'1225879a6b0e39a132bc5516050121593565bbd75d61d593c054d1b3be53aad7'"'"'
    else:
        source = safe_path(root, '"'"'source-snapshots/'"'"'+payload['"'"'source_sha256'"'"']+'"'"'/solution_template.hip'"'"')
        expected_sha = payload['"'"'source_sha256'"'"']
    source_content = source.read_bytes()
    source_sha = digest(source_content)
    if source_sha != expected_sha:
        raise RuntimeError('"'"'Frozen source/baseline hash mismatch.'"'"')
    runs = root / '"'"'runs'"'"'
    if runs.is_symlink() or (runs.exists() and not runs.is_dir()):
        raise RuntimeError('"'"'Runs destination is symlinked/not a directory.'"'"')
    runs.mkdir(mode=0o700, exist_ok=True)
    run.mkdir(mode=0o700)  # Unique runs never overwrite existing files.
    code = run / '"'"'测试代码'"'"'
    code.mkdir(mode=0o700)
    for name in ['"'"'CMakeLists.txt'"'"','"'"'ns_spmm.h'"'"','"'"'test_spmm.hip'"'"','"'"'run_all.sh'"'"']:
        original = safe_path(root, '"'"'reference/测试代码/'"'"'+name)
        shutil.copyfile(original, code/name)
        if digest((code/name).read_bytes()) != digest(original.read_bytes()):
            raise RuntimeError('"'"'Copied official file hash mismatch: '"'"'+name)
    (code/'"'"'solution_template.hip'"'"').write_bytes(source_content)
    if digest((code/'"'"'solution_template.hip'"'"').read_bytes()) != source_sha:
        raise RuntimeError('"'"'Copied solution hash mismatch.'"'"')
    (run/'"'"'数据集'"'"').symlink_to(root/'"'"'reference'"'"'/'"'"'数据集'"'"', target_is_directory=True)
    metadata = {
        '"'"'run_id'"'"':payload['"'"'run_id'"'"'],'"'"'baseline'"'"':payload['"'"'baseline'"'"'],'"'"'source_sha256'"'"':source_sha,
        '"'"'reference_manifest_sha256'"'"':manifest_sha,'"'"'iters'"'"':payload['"'"'iters'"'"'],
        '"'"'container_run'"'"':str(run),'"'"'container_log'"'"':str(run/'"'"'run.log'"'"'),
        '"'"'command'"'"':'"'"'BENCH_ITERS='"'"'+str(payload['"'"'iters'"'"'])+'"'"' BUILD_DIR='"'"'+str(run/'"'"'build'"'"')+'"'"' bash run_all.sh'"'"',
    }
    (run/'"'"'command.json'"'"').write_text(json.dumps(metadata,ensure_ascii=False,indent=2)+'"'"'\n'"'"')
    print('"'"'P2_META '"'"'+json.dumps(metadata,ensure_ascii=False),flush=True)
except Exception as error:
    print('"'"'P2_PREFLIGHT_FAILED: '"'"'+str(error),file=sys.stderr,flush=True)
    sys.exit(1)

# This process owns flock until compile, tests and post-check complete.
shell = r'"'"''"'"''"'"'
set -o pipefail
bash run_all.sh 2>&1 | tee "$P2_RUN_DIR/run.log"
codes=("${PIPESTATUS[@]}")
rc=${codes[0]}
if [[ "$rc" == 0 && "${codes[1]}" != 0 ]]; then rc=${codes[1]}; fi
printf '"'"'%s\n'"'"' "$rc" > "$P2_RUN_DIR/exit-code.txt"
exit "$rc"
'"'"''"'"''"'"'
env = dict(os.environ, BENCH_ITERS=str(payload['"'"'iters'"'"']), BUILD_DIR=str(run/'"'"'build'"'"'), P2_RUN_DIR=str(run))
status = subprocess.run(['"'"'bash'"'"','"'"'-c'"'"',shell],cwd=code,env=env).returncode
(run/'"'"'exit-code.txt'"'"').write_text(str(status)+'"'"'\n'"'"')
try:
    _, after_sha = validate_workspace(root)
    if after_sha != manifest_sha:
        raise RuntimeError('"'"'Reference manifest changed during test.'"'"')
    if digest((code/'"'"'solution_template.hip'"'"').read_bytes()) != source_sha:
        raise RuntimeError('"'"'Run solution changed during test.'"'"')
    for name in ['"'"'CMakeLists.txt'"'"','"'"'ns_spmm.h'"'"','"'"'test_spmm.hip'"'"','"'"'run_all.sh'"'"']:
        if digest((code/name).read_bytes()) != digest(safe_path(root,'"'"'reference/测试代码/'"'"'+name).read_bytes()):
            raise RuntimeError('"'"'Run official copy changed: '"'"'+name)
except Exception as error:
    print('"'"'P2_REFERENCE_POSTCHECK_FAILED: '"'"'+str(error),file=sys.stderr,flush=True)
    status = status if status else 1
    (run/'"'"'exit-code.txt'"'"').write_text(str(status)+'"'"'\n'"'"')
print('"'"'P2_EXIT '"'"'+str(status),flush=True)
sys.exit(status if status >= 0 else 128-status)
'
