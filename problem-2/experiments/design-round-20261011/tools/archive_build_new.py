#!/usr/bin/env python3
"""Fresh candidate archive build audit only. Never executes a GPU operator."""
import argparse,hashlib,json,shlex,sys
from pathlib import Path
from research_new import ROUND,REMOTE,REMOTE_SETUP,local_manifest,remote_call
p=argparse.ArgumentParser();p.add_argument('mode',choices=['init','build']);p.add_argument('--archive',type=Path);a=p.parse_args()
archive=a.archive if a.archive else ROUND/'artifacts/problem-2-candidate-20261011.zip'
if archive.is_symlink():raise ValueError('Refuse symlink archive')
archive=archive.resolve()
if archive.parent!=ROUND/'artifacts' or archive.suffix!='.zip':raise ValueError('Require ordinary candidate archive in round artifacts')
archive_sha=hashlib.sha256(archive.read_bytes()).hexdigest();_,ms=local_manifest()
payload=dict(remote=REMOTE,manifest_sha256=ms,mode=a.mode,archive_sha256=archive_sha,folder='candidate-'+archive_sha[:16])
script=REMOTE_SETUP+r'''
import zipfile,stat
parent=experiment/'package-check';parent.mkdir(exist_ok=True)
folder=parent/payload['folder']
if payload['mode']=='init':
    if folder.exists():raise RuntimeError('Refuse existing archive check')
    folder.mkdir()
    print('ARCHIVE_UPLOAD_TO '+str(folder/'incoming.zip'),flush=True)
else:
    archive=folder/'incoming.zip'
    upload=Path('/root/private_data')/('p2-candidate-'+payload['archive_sha256'][:16]+'.zip')
    if not archive.exists():
        if upload.is_symlink() or digest(upload.read_bytes())!=payload['archive_sha256']:raise RuntimeError('Uploaded archive differs')
        with archive.open('xb') as f:f.write(upload.read_bytes())
    if archive.is_symlink() or digest(archive.read_bytes())!=payload['archive_sha256']:raise RuntimeError('Archive differs')
    out=folder/'extracted'
    if out.exists():raise RuntimeError('Refuse existing extraction')
    out.mkdir()
    with zipfile.ZipFile(archive) as z:
        for info in z.infolist():
            parts=Path(info.filename).parts
            if Path(info.filename).is_absolute() or '..' in parts or not parts or parts[0]!='candidate-package':raise RuntimeError('Unsafe archive path')
            if stat.S_ISLNK(info.external_attr>>16):raise RuntimeError('Archive symlink')
        if z.testzip():raise RuntimeError('ZIP CRC failure')
        z.extractall(out)
    package=out/'candidate-package'
    run(['python3',str(package/'scripts/reproduce.py'),'verify'])
    run(['python3',str(package/'scripts/reproduce.py'),'build','--out',str(folder/'build-only')])
    receipts=[]
    for version,source_sha in [('current_control','55363c42e20443d10f9149dcfa4ae9ca79e28146dcd4e721db1bb4cfdd1b64a0'),('wave64_fp64_guarded','421258f87bd9b46d05bfad6c51b72f843cd5586d5c1485ee3549755f9b698144')]:
        r=json.loads((folder/'build-only'/version/'test_spmm/receipt.json').read_text())
        if r['source_sha256']!=source_sha:raise RuntimeError('Extracted source differs')
        receipts.append(r)
    if len({r['normalized_flags'] for r in receipts})!=1:raise RuntimeError('Compile config differs')
    print('ARCHIVE_BUILD_RECEIPT '+json.dumps(dict(archive_sha256=payload['archive_sha256'],scope='fresh extracted portable build only; no hipMalloc/kernel/test execution',receipts=receipts)),flush=True)
if validate_workspace(root)[1]!=ms:raise RuntimeError('Reference changed')
print('ARCHIVE_CHECK_PASS '+payload['mode'],flush=True)
'''
sys.exit(remote_call('archive-'+a.mode,'python3 -c '+shlex.quote('payload = '+repr(payload)+'\n'+script))[0])
