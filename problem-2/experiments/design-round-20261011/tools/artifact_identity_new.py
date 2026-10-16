#!/usr/bin/env python3
"""Read-only frozen artifact snapshots; never execute compilers or GPU programs."""
import argparse
import hashlib
import json
import shlex
import sys
from research_new import ROUND, REMOTE, REMOTE_SETUP, frozen, local_manifest, remote_call

SOURCES={
    'current_control':'55363c42e20443d10f9149dcfa4ae9ca79e28146dcd4e721db1bb4cfdd1b64a0',
    'wave64_fp64_guarded':'421258f87bd9b46d05bfad6c51b72f843cd5586d5c1485ee3549755f9b698144',
}
STAGE3_SHA='e9156bfffe730b79849f0a364e1d506e973415b3ec3484be5b19b8d3286c926a'


def recorded_snapshot(folder):
    if (folder/'exit-code.txt').read_text().strip()!='0':raise ValueError('Snapshot command failed')
    lines=(folder/'run.log').read_text().splitlines()
    records=[json.loads(line.split(' ',1)[1]) for line in lines if line.startswith('ARTIFACT_IDENTITY_SNAPSHOT ')]
    if len(records)!=1 or lines.count('ARTIFACT_IDENTITY_PASS')!=1:raise ValueError('Incomplete artifact snapshot')
    return records[0]


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode',choices=['snapshot'])
    parser.add_argument('--label',choices=['before','after'],required=True)
    args=parser.parse_args()
    freeze_raw=(ROUND/'acceptance-freeze.json').read_bytes()
    freeze=json.loads(freeze_raw)
    if freeze['frozen'] is not True or freeze['candidates']!=SOURCES:raise ValueError('Frozen sources differ')
    for version,wanted in SOURCES.items():
        source=ROUND/('control/solution_template.hip' if version=='current_control' else 'candidates/'+version+'.hip')
        if frozen(source)['sha256']!=wanted:raise ValueError('Local source differs')
    validator=frozen(ROUND/'validation/stage3_validate.hip')
    if validator['sha256']!=STAGE3_SHA:raise ValueError('Frozen stage3 validator differs')
    _,manifest_sha=local_manifest()
    if freeze['protected_reference_sha256']!=manifest_sha:raise ValueError('Frozen protected reference differs')
    payload=dict(remote=REMOTE,manifest_sha256=manifest_sha,label=args.label,
                 freeze_sha256=hashlib.sha256(freeze_raw).hexdigest(),
                 freeze=freeze,
                 stage3_sha256=validator['sha256'])
    script=REMOTE_SETUP+r'''
import datetime,socket
if digest((experiment/'acceptance-freeze.json').read_bytes())!=payload['freeze_sha256']:
    raise RuntimeError('Remote acceptance freeze differs')
snapshots={}
for version,source_sha in payload['freeze']['candidates'].items():
    v=experiment/'versions'/version;code=v/'code';wrapper=v/'suite-src';build=v/'suite-build'
    for name in ['CMakeLists.txt','ns_spmm.h','test_spmm.hip','run_all.sh']:
        file=code/name
        if file.is_symlink() or file.read_bytes()!=(root/'reference/测试代码'/name).read_bytes():
            raise RuntimeError('Protected code copy differs: '+version+'/'+name)
    source=code/'solution_template.hip'
    if source.is_symlink() or digest(source.read_bytes())!=source_sha:raise RuntimeError('Suite source differs')
    links={}
    for name in ['solution_template.hip','ns_spmm.h']:
        link=wrapper/name
        if not link.is_symlink() or link.resolve()!=(code/name).resolve():raise RuntimeError('Suite link differs')
        links[name]=str(link.resolve())
    validator=wrapper/'stage3_validate.hip'
    if validator.is_symlink() or digest(validator.read_bytes())!=payload['stage3_sha256']:
        raise RuntimeError('Suite validator differs')
    config=wrapper/'CMakeLists.txt'
    cm=(root/'reference/测试代码/CMakeLists.txt').read_text().replace('test_spmm','stage3_validate')
    if config.is_symlink() or config.read_text()!=cm:raise RuntimeError('Suite CMake differs')
    flags_file=build/'CMakeFiles/stage3_validate.dir/flags.make'
    if flags_file.is_symlink():raise RuntimeError('Suite flags symlink')
    flags=flags_file.read_text();normalized=flags.replace(str(wrapper),'<MATCHED_SOURCE_DIR>')
    if digest(normalized.encode())!=payload['freeze']['compile_flags_sha256']:
        raise RuntimeError('Suite compiler configuration differs from freeze')
    exe=build/'stage3_validate'
    if exe.is_symlink() or not exe.is_file():raise RuntimeError('Suite ELF missing or symlinked')
    suite=dict(source_sha256=digest(source.read_bytes()),links=links,
        validator_sha256=digest(validator.read_bytes()),binary_sha256=digest(exe.read_bytes()),
        flags=flags,flags_sha256=digest(flags.encode()),
        compile_flags_sha256=digest(normalized.encode()),cmake_sha256=digest(config.read_bytes()))
    matched=None;receipt_path=v/'matched-receipt-v2.json'
    if receipt_path.exists():
        if receipt_path.is_symlink():raise RuntimeError('Matched receipt symlink')
        receipt=json.loads(receipt_path.read_text());mw=v/'matched_bench-src';mb=v/'matched_bench-build'
        for name in ['solution_template.hip','ns_spmm.h','test_spmm.hip']:
            link=mw/name
            if not link.is_symlink() or link.resolve()!=(code/name).resolve():raise RuntimeError('Matched link differs')
        mf=(mb/'CMakeFiles/matched_bench.dir/flags.make').read_text()
        mc=(root/'reference/测试代码/CMakeLists.txt').read_text().replace('test_spmm','matched_bench')
        if (mb/'matched_bench').is_symlink() or (v/'build/test_spmm').is_symlink():
            raise RuntimeError('Matched or official ELF symlink')
        binary_sha=digest((mb/'matched_bench').read_bytes())
        if receipt['version']!=version or receipt['source_sha256']!=source_sha:
            raise RuntimeError('Matched receipt source differs')
        if binary_sha!=receipt['binary_sha256'] or binary_sha!=payload['freeze']['binaries'][version]:
            raise RuntimeError('Matched ELF differs from freeze')
        if receipt['official_sha256']!=digest((v/'build/test_spmm').read_bytes()):
            raise RuntimeError('Official ELF differs from matched receipt')
        if digest((mw/'matched_bench.hip').read_bytes())!=receipt['validator_sha256'] or receipt['validator_sha256']!=payload['freeze']['validator_sha256']:
            raise RuntimeError('Matched validator differs')
        if mf!=receipt['flags'] or digest(mf.encode())!=receipt['flags_sha256'] or receipt['flags_sha256']!=payload['freeze']['flags_sha256'][version]:
            raise RuntimeError('Matched raw compiler flags differ')
        if digest(mf.replace(str(mw),'<MATCHED_SOURCE_DIR>').encode())!=receipt['compile_flags_sha256'] or receipt['compile_flags_sha256']!=payload['freeze']['compile_flags_sha256']:
            raise RuntimeError('Matched normalized compiler flags differ')
        if (mw/'CMakeLists.txt').read_text()!=mc or digest(mc.encode())!=receipt['cmake_sha256'] or receipt['cmake_sha256']!=payload['freeze']['matched_cmake_sha256']:
            raise RuntimeError('Matched CMake differs')
        matched=dict(receipt_sha256=digest(receipt_path.read_bytes()),receipt=receipt)
    snapshots[version]=dict(suite=suite,matched=matched)
after_manifest_sha=validate_workspace(root)[1]
if after_manifest_sha!=ms:raise RuntimeError('Protected reference changed')
if digest((experiment/'acceptance-freeze.json').read_bytes())!=payload['freeze_sha256']:
    raise RuntimeError('Remote acceptance freeze changed')
snapshot=dict(label=payload['label'],utc=str(datetime.datetime.now(datetime.timezone.utc)),
    hostname=socket.gethostname(),freeze_sha256=payload['freeze_sha256'],
    reference_manifest_sha256=after_manifest_sha,versions=snapshots,
    scope='read-only source/link/validator/ELF/flags/CMake metadata; no compiler/GPU execution')
print('ARTIFACT_IDENTITY_SNAPSHOT '+json.dumps(snapshot),flush=True)
print('ARTIFACT_IDENTITY_PASS',flush=True)
'''
    rc,folder=remote_call('artifact-identity-'+args.label,'python3 -c '+shlex.quote('payload = '+repr(payload)+'\n'+script))
    if rc:return rc
    observed=recorded_snapshot(folder)
    if observed['label']!=args.label or observed['freeze_sha256']!=payload['freeze_sha256']:
        raise ValueError('Snapshot identity differs')
    if args.label=='after':
        previous=[p for p in sorted((ROUND/'logs').glob('*-artifact-identity-before'))
                  if (p/'exit-code.txt').exists() and (p/'exit-code.txt').read_text().strip()=='0']
        if not previous:raise ValueError('No successful before snapshot to compare')
        baseline=recorded_snapshot(previous[-1])
        keys=['hostname','freeze_sha256','reference_manifest_sha256','versions']
        if any(observed[k]!=baseline[k] for k in keys):raise ValueError('Artifact identity changed after acceptance')
        comparison=dict(status='ARTIFACT_IDENTITY_BEFORE_AFTER_PASS',before_log=str(previous[-1]/'run.log'),
            after_log=str(folder/'run.log'),compared_fields=keys,scope='artifact identity and hostname; physical device/Pod UID require separate environment evidence')
        (folder/'comparison.json').write_text(json.dumps(comparison,indent=2)+'\n')
        print(json.dumps(comparison),flush=True)
    return 0


if __name__=='__main__':sys.exit(main())
