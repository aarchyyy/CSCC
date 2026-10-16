#!/usr/bin/env python3
"""Inspect and test a fresh source-package archive through the new-account driver.

init creates a new check directory; build extracts and compiles without GPU work;
public directly reproduces both official evaluators (18 correctness + 6 benches).
Only an explicit CLI invocation contacts the driver.  inspect_archive is local.
"""
import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath
import shlex
import stat
import sys
import zipfile

from research_new import ROUND, REMOTE, REMOTE_SETUP, local_manifest, remote_call

SOURCES = {'current_control': '55363c42e20443d10f9149dcfa4ae9ca79e28146dcd4e721db1bb4cfdd1b64a0',
           'wave64_fp64_guarded': 'd429c2634b07251ef19c70bd63a21531747ac7d10024f625937c112065b77acc'}
FREEZE_SHA256 = '59190a775fdf61cdfc13ad43263d78903817a433b7eb771eb9359774ec559485'


def digest(data):
    return hashlib.sha256(data).hexdigest()


def strict_json(raw):
    def pairs(items):
        result = {}
        for key, value in items:
            if key in result:
                raise ValueError('Duplicate JSON field: ' + key)
            result[key] = value
        return result
    def bad(value):
        raise ValueError('Nonfinite JSON constant: ' + value)
    return json.loads(raw, object_pairs_hook=pairs, parse_constant=bad)


def inspect_archive(archive):
    if archive.is_symlink() or not archive.is_file():
        raise ValueError('Require an ordinary archive')
    archive = archive.resolve()
    if archive.parent != ROUND/'artifacts' or archive.suffix != '.zip':
        raise ValueError('Require a ZIP inside this round artifacts')
    freeze_raw = (ROUND/'acceptance-freeze.json').read_bytes()
    freeze = strict_json(freeze_raw)
    if digest(freeze_raw) != FREEZE_SHA256 or freeze['candidates'] != SOURCES:
        raise ValueError('Current acceptance freeze differs')
    prefix = 'source-package/'
    with zipfile.ZipFile(archive) as z:
        infos = z.infolist()
        names = [info.filename for info in infos]
        if len(set(names)) != len(names) or not names:
            raise ValueError('Duplicate/empty ZIP inventory')
        for info in infos:
            rel = PurePosixPath(info.filename)
            kind = stat.S_IFMT(info.external_attr >> 16)
            if (str(rel) != info.filename or rel.is_absolute() or '..' in rel.parts or
                    '\\' in info.filename or not info.filename.startswith(prefix) or
                    len(rel.parts) < 2 or info.is_dir() or kind not in (0, stat.S_IFREG) or
                    info.flag_bits & 1):
                raise ValueError('Unsafe/nonregular/encrypted ZIP member: ' + info.filename)
        if z.testzip() is not None:
            raise ValueError('ZIP CRC failure')
        files = {name[len(prefix):]: z.read(name) for name in names}
    manifest = strict_json(files['MANIFEST.json'])
    listed = {}
    for entry in manifest['files']:
        if set(entry) != {'path', 'sha256', 'size'} or entry['path'] in listed:
            raise ValueError('Manifest fields/duplicate differ')
        name = entry['path']
        if name in ('MANIFEST.json', 'SHA256SUMS') or name not in files:
            raise ValueError('Manifest file inventory differs')
        if type(entry['size']) is not int or entry['size'] != len(files[name]) or entry['sha256'] != digest(files[name]):
            raise ValueError('Manifest bytes differ: ' + name)
        listed[name] = entry['sha256']
    if set(files) != set(listed) | {'MANIFEST.json', 'SHA256SUMS'}:
        raise ValueError('Unlisted/missing ZIP file')
    sums = ''.join(value + '  ' + name + '\n' for name, value in
                   sorted(dict(listed, **{'MANIFEST.json': digest(files['MANIFEST.json'])}).items()))
    if files['SHA256SUMS'].decode() != sums:
        raise ValueError('SHA256SUMS differs')
    critical = {'测试代码/solution_template.hip': SOURCES['wave64_fp64_guarded'],
                'references/current_control.hip': SOURCES['current_control'],
                'acceptance-freeze.json': FREEZE_SHA256,
                'references/negative_fp64_ungated_v2.hip': freeze['negative_control_sources']['negative_fp64_ungated_v2'],
                'data/design-specifications.json': freeze['fixture_spec_sha256']}
    critical.update(freeze['additional_frozen_files'])
    reference = strict_json((ROUND/'reference-manifest.json').read_bytes())
    for entry in reference['manifest']['files']:
        if entry['path'].startswith('reference/测试代码/') or (entry['path'].startswith('reference/数据集/') and entry['path'].endswith('.bin')):
            critical[str(PurePosixPath(entry['path']).relative_to('reference'))] = entry['sha256']
    for name in ('data/holdout/manifest.json', 'data/tuning/manifest.json', 'protocol.json',
                 'evidence/reference-manifest.json', 'scripts/reproduce.py'):
        local = ROUND/name if not name.startswith(('evidence/', 'scripts/')) else (
            ROUND/'reference-manifest.json' if name.startswith('evidence/') else ROUND/'artifacts/source-package'/name)
        critical[name] = digest(local.read_bytes())
    for name, wanted in critical.items():
        if name not in files or digest(files[name]) != wanted:
            raise ValueError('Frozen/protected/archive script differs: ' + name)
    status = strict_json(files['STATUS.json'])
    if status['status'] != 'FROZEN_SOURCE_PENDING_FINAL_ACCEPTANCE' or status['submitted_final'] is not False or status['final_acceptance'] is not False:
        raise ValueError('This source-check archive must not claim final acceptance/submission')
    return dict(archive_sha256=digest(archive.read_bytes()), package_root='source-package',
                package_manifest_sha256=digest(files['MANIFEST.json']), reproduce_sha256=digest(files['scripts/reproduce.py']),
                freeze_sha256=FREEZE_SHA256, sources=SOURCES, critical_sha256=critical, file_count=len(files))


ARCHIVE_SCRIPT = REMOTE_SETUP + r'''
import zipfile,stat,math
def ordinary(path):
    if path.is_symlink() or not path.is_file() or path.resolve()!=path.absolute():raise RuntimeError('Nonregular archive artifact: '+str(path))
    return path
def package_identity(package):
    for name,wanted in payload['critical_sha256'].items():
        if digest(ordinary(package/name).read_bytes())!=wanted:raise RuntimeError('Package frozen/protected input differs: '+name)
    if digest(ordinary(package/'MANIFEST.json').read_bytes())!=payload['package_manifest_sha256']:raise RuntimeError('Manifest differs')
    run(['python3',str(package/'scripts/reproduce.py'),'verify'])
def exported_commands(out):
    files=sorted((out/'commands').glob('*.argv.json'));records=[]
    if not files:raise RuntimeError('No retained command evidence')
    for argvfile in files:
        name=argvfile.name[:-10];logfile=out/'commands'/(name+'.log');exitfile=out/'commands'/(name+'.exit')
        argv=json.loads(ordinary(argvfile).read_text());code=ordinary(exitfile).read_text().strip()
        if code!='0':raise RuntimeError('Nonzero retained command exit')
        raw=ordinary(logfile).read_bytes()
        record=dict(name=name,argv=argv,exit_code=0,stdout_sha256=digest(raw),stdout=raw.decode('utf-8'))
        records.append(record)
        print('ARCHIVE_COMMAND_RECEIPT '+json.dumps(record),flush=True)
    expected={p.name for p in (out/'commands').iterdir()}
    complete={r['name']+suffix for r in records for suffix in ('.argv.json','.log','.exit')}
    if expected!=complete:raise RuntimeError('Unexpected/missing command evidence file')
    return records
def receipts_at(out):
    receipts=[]
    for version,source_sha in payload['sources'].items():
        directory=out/version/'test_spmm';receipt=json.loads(ordinary(directory/'receipt.json').read_text())
        if receipt['version']!=version or receipt['target']!='test_spmm' or receipt['source_sha256']!=source_sha or receipt['acceptance_freeze_sha256']!=payload['freeze_sha256']:raise RuntimeError('Extracted source/build receipt differs')
        if digest(ordinary(directory/'source/solution_template.hip').read_bytes())!=source_sha or digest(ordinary(directory/'build/test_spmm').read_bytes())!=receipt['binary_sha256']:raise RuntimeError('Rebuilt source/ELF changed')
        flags=ordinary(directory/'build/CMakeFiles/test_spmm.dir/flags.make').read_text()
        if flags!=receipt['flags'] or digest(flags.encode())!=receipt['flags_sha256'] or flags.replace(str(directory/'source'),'<SOURCE_DIR>')!=receipt['normalized_flags']:raise RuntimeError('Actual rebuilt flags differ')
        if digest(ordinary(directory/'source/CMakeLists.txt').read_bytes())!=receipt['configured_cmake_sha256']:raise RuntimeError('Actual rebuilt CMake differs')
        for name,wanted in receipt['protected_original_sha256'].items():
            if wanted!=payload['critical_sha256']['测试代码/'+name] or digest(ordinary(directory/'source'/name).read_bytes())!=wanted:raise RuntimeError('Actual rebuilt protected copy differs')
        receipts.append(receipt)
    if len(receipts)!=2 or len({r['normalized_flags'] for r in receipts})!=1:raise RuntimeError('Two-version build configurations differ')
    return receipts
def protected_data():
    records=[]
    for name,wanted in payload['critical_sha256'].items():
        if name.startswith('数据集/'):
            path=root/'reference'/name
            if digest(ordinary(path).read_bytes())!=wanted:raise RuntimeError('Official data differs')
            records.append(dict(path=str(path),sha256=wanted))
    if len(records)!=14:raise RuntimeError('Require all 14 official input files')
    return records
parent=experiment/'package-check'
if parent.is_symlink():raise RuntimeError('Symlink package-check parent')
parent.mkdir(exist_ok=True)
folder=parent/payload['folder'];context={k:v for k,v in payload.items() if k!='mode'}
if payload['mode']=='init':
    if folder.exists() or folder.is_symlink():raise RuntimeError('Refuse existing archive check directory')
    folder.mkdir()
    with (folder/'context.json').open('x') as f:f.write(json.dumps(context,indent=2)+'\n')
    print('ARCHIVE_UPLOAD_TO '+str(Path('/root/private_data')/('p2-source-check-'+payload['archive_sha256'][:16]+'.zip')),flush=True)
    print('ARCHIVE_CHECK_DIRECTORY '+str(folder),flush=True)
else:
    if folder.is_symlink() or not folder.is_dir() or json.loads(ordinary(folder/'context.json').read_text())!=context:raise RuntimeError('Missing/different archive init context')
    archive=folder/'incoming.zip'
    if payload['mode']=='build':
        upload=Path('/root/private_data')/('p2-source-check-'+payload['archive_sha256'][:16]+'.zip')
        if archive.exists() or archive.is_symlink():raise RuntimeError('Refuse existing incoming archive')
        data=ordinary(upload).read_bytes()
        if digest(data)!=payload['archive_sha256']:raise RuntimeError('Uploaded archive differs')
        with archive.open('xb') as f:f.write(data)
    if digest(ordinary(archive).read_bytes())!=payload['archive_sha256']:raise RuntimeError('Archive differs')
    out=folder/'extracted';package=out/payload['package_root']
    if payload['mode']=='build':
        if out.exists() or out.is_symlink():raise RuntimeError('Refuse existing extraction')
        out.mkdir()
        with zipfile.ZipFile(archive) as z:
            names=set()
            for info in z.infolist():
                parts=info.filename.split('/');kind=stat.S_IFMT(info.external_attr>>16)
                if info.filename in names or len(parts)<2 or parts[0]!=payload['package_root'] or any(p in ('','.','..') for p in parts) or '\\' in info.filename or info.is_dir() or kind not in (0,stat.S_IFREG) or info.flag_bits&1:raise RuntimeError('Unsafe/duplicate archive member')
                names.add(info.filename)
            if len(names)!=payload['file_count'] or z.testzip() is not None:raise RuntimeError('Archive inventory/CRC differs')
            z.extractall(out)
        package_identity(package)
        target=folder/'build-only'
        if target.exists() or target.is_symlink():raise RuntimeError('Refuse existing build output')
        run(['python3',str(package/'scripts/reproduce.py'),'build','--out',str(target)])
        receipts=receipts_at(target);commands=exported_commands(target)
        if len(commands)!=4:raise RuntimeError('Require configure/build for each version')
        result=dict(archive_sha256=payload['archive_sha256'],package_manifest_sha256=payload['package_manifest_sha256'],freeze_sha256=payload['freeze_sha256'],sources=payload['sources'],
            scope='Fresh extracted portable source build only; no hipMalloc/kernel/test execution. Rebuilt official ELF hashes are independent of frozen matched ELF hashes.',receipts=receipts,command_count=len(commands))
        with (folder/'build-review.json').open('x') as f:f.write(json.dumps(result,indent=2)+'\n')
        print('ARCHIVE_BUILD_RECEIPT '+json.dumps(result),flush=True)
    else:
        package_identity(package)
        prior=json.loads(ordinary(folder/'build-review.json').read_text())
        if prior['archive_sha256']!=payload['archive_sha256'] or prior['freeze_sha256']!=payload['freeze_sha256'] or prior['sources']!=payload['sources']:raise RuntimeError('Fresh build not completed for this archive')
        receipts_at(folder/'build-only')
        data_before=protected_data();target=folder/'public'
        if target.exists() or target.is_symlink():raise RuntimeError('Refuse existing public output')
        run(['python3',str(package/'scripts/reproduce.py'),'public','--out',str(target),'--data-dir',str(root/'reference/数据集'),'--iters','200'])
        receipts=receipts_at(target);results=json.loads(ordinary(target/'official-public-results.json').read_text())
        if len(results)!=2 or [r['version'] for r in results]!=list(payload['sources']):raise RuntimeError('Public version inventory differs')
        for result,receipt in zip(results,receipts):
            if result['receipt']!=receipt or len(result['correctness'])!=18 or len(result['benchmarks'])!=6:raise RuntimeError('Public18+6 result/receipt differs')
            if any(row['status']!='PASS' or not math.isfinite(row['max_abs_err']) or row['max_abs_err']<0 for row in result['correctness']):raise RuntimeError('Public correctness failed')
            for row in result['benchmarks']:
                if row['iters']!=200 or not all(math.isfinite(row[k]) and row[k]>0 for k in ('ns_spmm_ms','baseline_ms','speedup','gflops')):raise RuntimeError('Public benchmark invalid')
            print('ARCHIVE_PUBLIC_VERSION_RECEIPT '+json.dumps(result),flush=True)
        commands=exported_commands(target)
        if len(commands)!=46:raise RuntimeError('Require 2 x (configure + build + 15 correctness processes + 6 benches)')
        if protected_data()!=data_before:raise RuntimeError('Post-run official data changed')
        result=dict(archive_sha256=payload['archive_sha256'],package_manifest_sha256=payload['package_manifest_sha256'],freeze_sha256=payload['freeze_sha256'],sources=payload['sources'],
            scope='Fresh extracted direct official evaluator reproduction; run_all.sh not executed; not research final acceptance or a promotion decision',iterations=200,
            version_count=2,correctness_per_version=18,benchmarks_per_version=6,command_count=len(commands),official_data=data_before,
            results_sha256=digest((target/'official-public-results.json').read_bytes()),receipts=receipts)
        with (folder/'public-review.json').open('x') as f:f.write(json.dumps(result,indent=2)+'\n')
        print('ARCHIVE_PUBLIC_RECEIPT '+json.dumps(result),flush=True)
    package_identity(package)
if validate_workspace(root)[1]!=ms:raise RuntimeError('Reference changed')
print('ARCHIVE_CHECK_PASS '+payload['mode'],flush=True)
'''


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode', choices=['init', 'build', 'public'])
    parser.add_argument('--archive', type=Path, default=ROUND/'artifacts/problem-2-source-check-20261016.zip')
    args = parser.parse_args()
    identity = inspect_archive(args.archive)
    _, manifest_sha = local_manifest()
    payload = dict(remote=REMOTE, manifest_sha256=manifest_sha, mode=args.mode,
                   folder='source-' + identity['archive_sha256'][:16], **identity)
    command = 'python3 -c ' + shlex.quote('payload = ' + repr(payload) + '\n' + ARCHIVE_SCRIPT)
    return remote_call('archive-' + args.mode, command)[0]


if __name__ == '__main__':
    sys.exit(main())
