"""Shared routing, integrity gates and parsing for the new-account DCU tools."""
from __future__ import annotations

import hashlib
import json
import math
import re
import shlex
import subprocess
import sys
from pathlib import Path

REPO = Path('/Users/renfate/Desktop/先导杯/CSCC')
SOURCE_REL = 'problem-2/第二题/测试代码/solution_template.hip'
REMOTE_HOME = '/work/home/scnuz0kitg'
REMOTE_WORKSPACE = REMOTE_HOME + '/p2-workspace-20261008'
CONTAINER_WORKSPACE = '/root/private_data/p2-workspace-20261008'
BASELINE_SHA = '1225879a6b0e39a132bc5516050121593565bbd75d61d593c054d1b3be53aad7'
STATIC_NAMES = [
    'block_1024x1024x256_d25.bin', 'extreme_2048x2048x512_d1pct.bin',
    'longtail_1024x1024x256_d5.bin', 'misaligned_250x130x40_d30.bin',
    'uniform_1024x1024x256_d50.bin', 'uniform_2048x2048x512_d10.bin',
]
BUILTIN_NAMES = ['uniform_50pct', 'extreme_99pct', 'longtail', 'misaligned']
DYNAMIC_NAMES = ['frame_%02d.bin' % i for i in range(8)]
REFERENCE_CODE = ['CMakeLists.txt', 'ns_spmm.h', 'test_spmm.hip', 'run_all.sh']
MANIFEST_REL = 'problem-2/migration/20261008/reference-manifest.json'


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def safe_relative(value):
    p = Path(value)
    if not value or p.is_absolute() or '..' in p.parts or chr(92) in value:
        raise ValueError('Unsafe relative path: ' + repr(value))
    return p


def local_source():
    result = subprocess.run(['git', '-C', str(REPO), 'rev-parse', '--show-toplevel'],
                            capture_output=True, text=True, check=True)
    if Path(result.stdout.strip()).resolve() != REPO:
        raise ValueError('Git root is not the expected CSCC repository.')
    source = REPO / SOURCE_REL
    if source.is_symlink() or source.resolve() != source or not source.is_file():
        raise ValueError('Allowed solution must be a regular file without symlink components.')
    data = source.read_bytes()  # One read freezes this invocation's source bytes.
    if not data or len(data) > 8 * 1024 * 1024:
        raise ValueError('Unexpected HIP source size.')
    patterns = [
        rb'-----BEGIN [A-Z ]*PRIVATE KEY-----',
        rb'(?:gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}|AKIA[A-Z0-9]{16}|xox[baprs]-[A-Za-z0-9-]{10,}|sk-(?:proj-)?[A-Za-z0-9_-]{24,})',
        rb'(?i)(?:password|api[_-]?key|access[_-]?token|secret[_-]?key)\s*[:=]\s*["\x27][^"\x27]{8,}["\x27]',
    ]
    if any(re.search(pattern, data) for pattern in patterns):
        raise ValueError('Possible credentials in HIP source; refusing transmission.')
    return data, sha256(data)


def verify_local_protected(manifest):
    entries = manifest.get('local_protected')
    if not isinstance(entries, list) or not entries:
        raise ValueError('Manifest has no local_protected files.')
    seen = set()
    for entry in entries:
        rel = safe_relative(entry['path'])
        if str(rel) in seen:
            raise ValueError('Duplicate local protected path.')
        seen.add(str(rel))
        path = REPO / rel
        if path.is_symlink() or path.resolve() != path or not path.is_file():
            raise ValueError('Protected local file missing/symlinked: ' + str(rel))
        if sha256(path.read_bytes()) != entry['sha256']:
            raise ValueError('Protected local file changed: ' + str(rel))


def local_manifest():
    path = REPO / MANIFEST_REL
    if path.is_symlink() or path.resolve() != path or not path.is_file():
        raise ValueError('Local reference manifest missing/symlinked.')
    raw = path.read_bytes()
    value = json.loads(raw)
    verify_local_protected(value)
    baseline = [entry for entry in value['files']
                if entry['path'] == 'baseline/solution_template.hip']
    if len(baseline) != 1 or baseline[0]['sha256'] != BASELINE_SHA:
        raise ValueError('Local manifest does not anchor the original naive baseline.')
    return value, sha256(raw)


REMOTE_LIBRARY = r'''
import base64, hashlib, json, os, re, sys
from pathlib import Path
def digest(data):
    return hashlib.sha256(data).hexdigest()
def safe_path(root, rel):
    p = Path(rel)
    if not rel or p.is_absolute() or '..' in p.parts or chr(92) in rel:
        raise RuntimeError('Unsafe manifest path: ' + repr(rel))
    path = root / p
    if path.is_symlink() or path.resolve() != path or not path.is_file():
        raise RuntimeError('Missing or symlinked protected file: ' + rel)
    return path
def validate_workspace(root):
    if not root.is_dir() or root.is_symlink() or root.resolve() != root:
        raise RuntimeError('Workspace missing or symlinked: ' + str(root))
    raw = safe_path(root, 'reference-manifest.json').read_bytes()
    manifest = json.loads(raw)
    entries = manifest.get('files')
    if not isinstance(entries, list) or not entries:
        raise RuntimeError('Manifest files missing.')
    seen = set()
    for entry in entries:
        rel, wanted = entry['path'], entry['sha256']
        if rel in seen or not re.fullmatch('[0-9a-f]{64}', wanted):
            raise RuntimeError('Invalid/duplicate manifest entry.')
        seen.add(rel)
        if digest(safe_path(root, rel).read_bytes()) != wanted:
            raise RuntimeError('Protected remote file changed: ' + rel)
    code = ['CMakeLists.txt','ns_spmm.h','test_spmm.hip','run_all.sh']
    static = ['block_1024x1024x256_d25.bin','extreme_2048x2048x512_d1pct.bin','longtail_1024x1024x256_d5.bin','misaligned_250x130x40_d30.bin','uniform_1024x1024x256_d50.bin','uniform_2048x2048x512_d10.bin']
    required = {'reference/测试代码/' + name for name in code}
    required.update('reference/数据集/' + name for name in static)
    required.update('reference/数据集/dynamic/frame_%02d.bin' % i for i in range(8))
    required.add('baseline/solution_template.hip')
    if not required.issubset(seen):
        raise RuntimeError('Manifest does not cover official tests/data and original baseline.')
    if next(entry['sha256'] for entry in entries if entry['path'] == 'baseline/solution_template.hip') != '1225879a6b0e39a132bc5516050121593565bbd75d61d593c054d1b3be53aad7':
        raise RuntimeError('Manifest baseline hash is not the original naive template.')
    return manifest, digest(raw)
'''


def sync_remote_script(payload):
    return REMOTE_LIBRARY + '\npayload = ' + repr(payload) + r'''
import pwd, tempfile
try:
    if pwd.getpwuid(os.getuid()).pw_name != 'scnuz0kitg' or os.environ.get('HOME') != '/work/home/scnuz0kitg':
        raise RuntimeError('Refusing remote identity; expected scnuz0kitg and its new-account HOME.')
    root = Path('/work/home/scnuz0kitg/p2-workspace-20261008')
    manifest, manifest_sha = validate_workspace(root)
    wanted = payload['source_sha256']
    if not re.fullmatch('[0-9a-f]{64}', wanted):
        raise RuntimeError('Invalid source hash.')
    parent = root / 'source-snapshots'
    snapshot = parent / wanted
    target = snapshot / 'solution_template.hip'
    for path in (parent, snapshot, target):
        if path.is_symlink() or (path.exists() and path.resolve() != path):
            raise RuntimeError('Snapshot destination is symlinked.')
    if (parent.exists() and not parent.is_dir()) or (snapshot.exists() and not snapshot.is_dir()):
        raise RuntimeError('Snapshot parent is not a directory.')
    if target.exists() and (not target.is_file() or digest(target.read_bytes()) != wanted):
        raise RuntimeError('Existing snapshot conflicts; refusing overwrite.')
    created = False
    if payload['action'] == 'upload':
        if manifest_sha != payload['manifest_sha256']:
            raise RuntimeError('Manifest changed after preflight.')
        content = base64.b64decode(payload['content_base64'], validate=True)
        if digest(content) != wanted:
            raise RuntimeError('Source payload hash mismatch.')
        parent.mkdir(mode=0o700, exist_ok=True)
        snapshot.mkdir(mode=0o700, exist_ok=True)
        if not target.exists():
            fd, tmp = tempfile.mkstemp(prefix='.source-', dir=snapshot)
            try:
                with os.fdopen(fd, 'wb') as stream:
                    stream.write(content)
                    stream.flush()
                    os.fsync(stream.fileno())
                try:
                    os.link(tmp, target)  # Atomic creation, never replace.
                    created = True
                except FileExistsError:
                    pass
            finally:
                os.unlink(tmp)
        if digest(target.read_bytes()) != wanted:
            raise RuntimeError('Remote source verification failed.')
        _, after_sha = validate_workspace(root)
        if after_sha != manifest_sha:
            raise RuntimeError('Manifest changed during sync.')
    elif payload['action'] != 'inspect':
        raise RuntimeError('Invalid sync action.')
    print(json.dumps({
        'source_sha256':wanted,'remote_user':'scnuz0kitg','remote_home':'/work/home/scnuz0kitg',
        'remote_workspace':str(root),'remote_snapshot':str(target),
        'container_snapshot':'/root/private_data/p2-workspace-20261008/source-snapshots/'+wanted+'/solution_template.hip',
        'reference_manifest_sha256':manifest_sha,'created':created,'manifest':manifest,
    }, ensure_ascii=False))
except Exception as error:
    print('sync-second-new: ' + str(error), file=sys.stderr)
    sys.exit(1)
'''


def ssh_sync(payload):
    result = subprocess.run([
        'ssh', '-T', '-o', 'BatchMode=yes', '-o', 'ConnectTimeout=15',
        'scnet-new', 'python3 -',
    ], input=sync_remote_script(payload), text=True, capture_output=True)
    if result.stderr:
        print(result.stderr, end='', file=sys.stderr)
    if result.returncode:
        raise subprocess.CalledProcessError(result.returncode, 'ssh scnet-new (sync)',
                                            result.stdout, result.stderr)
    try:
        value = json.loads(result.stdout)
    except json.JSONDecodeError as error:
        raise ValueError('Remote sync did not return valid JSON.') from error
    if value.get('remote_user') != 'scnuz0kitg' or value.get('remote_workspace') != REMOTE_WORKSPACE:
        raise ValueError('Remote sync routing verification failed.')
    return value


def parse_public_log(log, exit_code):
    """Require every named official case, all 18 PASS rows and six valid benches."""
    counts = [(int(a), int(b)) for a,b in
              re.findall(r'正确性汇总:\s*(\d+)/(\d+)\s*通过', log)]
    correctness = []
    cases = []
    current = None
    in_benchmark = False
    stage = 'runtime'
    for line in log.splitlines():
        if '===== 1/4' in line:
            stage = 'environment'
        elif '===== 2/4' in line:
            stage = 'compile'
        elif '===== 3/4' in line:
            stage = 'correctness'
        elif '===== 4/4' in line:
            stage, in_benchmark = 'benchmark', True
        match = re.search(r'\[case\]\s+(.+?)\s+M=(\d+)\s+K=(\d+)\s+N=(\d+)\s+nnz=(\d+)', line)
        if match:
            current = {
                'case':Path(match.group(1)).name, 'M':int(match.group(2)),
                'K':int(match.group(3)), 'N':int(match.group(4)), 'nnz':int(match.group(5)),
            }
        correct = re.search(r'正确性:\s*(PASS|FAIL)\b', line)
        if correct:
            correctness.append({'case':current['case'] if current else None,
                                'status':correct.group(1)})
        perf = re.search(r'性能:\s*ns_spmm=(\S+)\s*ms\s+baseline=(\S+)\s*ms\s+加速比=(\S+)x\s+吞吐=(\S+)\s*GFLOP/s', line)
        if perf and in_benchmark:
            row = dict(current) if current else {'case':None}
            try:
                values = list(map(float, perf.groups()))
                valid = all(math.isfinite(v) and v > 0 for v in values)
            except ValueError:
                values, valid = [None]*4, False
            row.update(zip(['ns_spmm_ms','baseline_ms','speedup','gflops'], values))
            row['valid'] = valid
            cases.append(row)
    expected = BUILTIN_NAMES + STATIC_NAMES + DYNAMIC_NAMES
    correct_ok = (
        len(counts) == 15 and counts[0] == (4,4) and counts[1:] == [(1,1)]*14
        and len(correctness) == 18 and all(c['status'] == 'PASS' for c in correctness)
        and sorted(c['case'] or '' for c in correctness) == sorted(expected)
    )
    benchmarks_ok = (
        len(cases) == 6 and all(c['valid'] for c in cases)
        and sorted(c['case'] or '' for c in cases) == sorted(STATIC_NAMES)
    )
    completed = 'ALL PUBLIC TESTS PASSED' in log
    success = exit_code == 0 and completed and correct_ok and benchmarks_ok
    failure = None if success else (stage if exit_code else 'log-validation')
    if 'P2_PREFLIGHT_FAILED:' in log:
        failure = 'preflight'
    if 'P2_REFERENCE_POSTCHECK_FAILED:' in log:
        failure = 'reference-postcheck'
    return {
        'success':success, 'exit_code':exit_code, 'failure_stage':failure,
        'correctness_passed':sum(a for a,b in counts),
        'correctness_total':sum(b for a,b in counts),
        'correctness_groups':counts, 'correctness_cases':correctness,
        'correctness_complete':correct_ok,
        'all_public_tests_passed_marker':completed,
        'benchmarks':cases, 'benchmarks_complete':benchmarks_ok,
    }


def container_run_script(payload):
    return REMOTE_LIBRARY + '\npayload = ' + repr(payload) + r"""
import fcntl, shutil, subprocess
root = Path('/root/private_data/p2-workspace-20261008')
run = root / 'runs' / payload['run_id']
try:
    if not re.fullmatch(r'[0-9]{8}T[0-9]{6}Z-[0-9a-f]{12}', payload['run_id']):
        raise RuntimeError('Invalid run identifier.')
    if not isinstance(payload['iters'], int) or not 1 <= payload['iters'] <= 1000000:
        raise RuntimeError('Invalid benchmark iterations.')
    if not root.is_dir() or root.is_symlink() or root.resolve() != root:
        raise RuntimeError('Container workspace missing or symlinked.')
    lock_path = root / '.p2-test.lock'
    if lock_path.is_symlink():
        raise RuntimeError('Workspace lock is symlinked.')
    lock_fd = os.open(lock_path, os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600)
    try:
        # The flock syscall with LOCK_NB has the semantics of flock -n.
        fcntl.flock(lock_fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        raise RuntimeError('Another p2-test-new holds the persistent workspace lock.')
    manifest, manifest_sha = validate_workspace(root)
    if manifest_sha != payload['manifest_sha256']:
        raise RuntimeError('Reference manifest differs from sync preflight.')
    if payload['baseline']:
        source = safe_path(root, 'baseline/solution_template.hip')
        expected_sha = '1225879a6b0e39a132bc5516050121593565bbd75d61d593c054d1b3be53aad7'
    else:
        source = safe_path(root, 'source-snapshots/'+payload['source_sha256']+'/solution_template.hip')
        expected_sha = payload['source_sha256']
    source_content = source.read_bytes()
    source_sha = digest(source_content)
    if source_sha != expected_sha:
        raise RuntimeError('Frozen source/baseline hash mismatch.')
    runs = root / 'runs'
    if runs.is_symlink() or (runs.exists() and not runs.is_dir()):
        raise RuntimeError('Runs destination is symlinked/not a directory.')
    runs.mkdir(mode=0o700, exist_ok=True)
    run.mkdir(mode=0o700)  # Unique runs never overwrite existing files.
    code = run / '测试代码'
    code.mkdir(mode=0o700)
    for name in ['CMakeLists.txt','ns_spmm.h','test_spmm.hip','run_all.sh']:
        original = safe_path(root, 'reference/测试代码/'+name)
        shutil.copyfile(original, code/name)
        if digest((code/name).read_bytes()) != digest(original.read_bytes()):
            raise RuntimeError('Copied official file hash mismatch: '+name)
    (code/'solution_template.hip').write_bytes(source_content)
    if digest((code/'solution_template.hip').read_bytes()) != source_sha:
        raise RuntimeError('Copied solution hash mismatch.')
    (run/'数据集').symlink_to(root/'reference'/'数据集', target_is_directory=True)
    metadata = {
        'run_id':payload['run_id'],'baseline':payload['baseline'],'source_sha256':source_sha,
        'reference_manifest_sha256':manifest_sha,'iters':payload['iters'],
        'container_run':str(run),'container_log':str(run/'run.log'),
        'command':'BENCH_ITERS='+str(payload['iters'])+' BUILD_DIR='+str(run/'build')+' bash run_all.sh',
    }
    (run/'command.json').write_text(json.dumps(metadata,ensure_ascii=False,indent=2)+'\n')
    print('P2_META '+json.dumps(metadata,ensure_ascii=False),flush=True)
except Exception as error:
    print('P2_PREFLIGHT_FAILED: '+str(error),file=sys.stderr,flush=True)
    sys.exit(1)

# This process owns flock until compile, tests and post-check complete.
shell = r'''
set -o pipefail
bash run_all.sh 2>&1 | tee "$P2_RUN_DIR/run.log"
codes=("${PIPESTATUS[@]}")
rc=${codes[0]}
if [[ "$rc" == 0 && "${codes[1]}" != 0 ]]; then rc=${codes[1]}; fi
printf '%s\n' "$rc" > "$P2_RUN_DIR/exit-code.txt"
exit "$rc"
'''
env = dict(os.environ, BENCH_ITERS=str(payload['iters']), BUILD_DIR=str(run/'build'), P2_RUN_DIR=str(run))
status = subprocess.run(['bash','-c',shell],cwd=code,env=env).returncode
(run/'exit-code.txt').write_text(str(status)+'\n')
try:
    _, after_sha = validate_workspace(root)
    if after_sha != manifest_sha:
        raise RuntimeError('Reference manifest changed during test.')
    if digest((code/'solution_template.hip').read_bytes()) != source_sha:
        raise RuntimeError('Run solution changed during test.')
    for name in ['CMakeLists.txt','ns_spmm.h','test_spmm.hip','run_all.sh']:
        if digest((code/name).read_bytes()) != digest(safe_path(root,'reference/测试代码/'+name).read_bytes()):
            raise RuntimeError('Run official copy changed: '+name)
except Exception as error:
    print('P2_REFERENCE_POSTCHECK_FAILED: '+str(error),file=sys.stderr,flush=True)
    status = status if status else 1
    (run/'exit-code.txt').write_text(str(status)+'\n')
print('P2_EXIT '+str(status),flush=True)
sys.exit(status if status >= 0 else 128-status)
"""


def container_command(payload):
    return 'python3 -c ' + shlex.quote(container_run_script(payload))
