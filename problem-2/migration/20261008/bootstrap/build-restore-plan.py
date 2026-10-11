import pathlib,hashlib,json,base64
repo=pathlib.Path('/Users/renfate/Desktop/先导杯/CSCC')
current=repo/'problem-2/第二题'
original=repo/'problem-2/experiments/20261003-113747/original'
prefix='CSCC/cscc-problem2-20261003-113747/package/'
final='CSCC/cscc-p2-final-submission-20261005-v1/submission/测试代码/'
files=[]; protected=[]
def add(local,member,dest):
 data=local.read_bytes(); digest=hashlib.sha256(data).hexdigest()
 files.append(dict(member=member,path=dest,sha256=digest,size=len(data)))
 protected.append(dict(path=str(local.relative_to(repo)),sha256=digest))
for name in ['CMakeLists.txt','ns_spmm.h','run_all.sh','test_spmm.hip']:
 add(current/'测试代码'/name,final+name,'reference/测试代码/'+name)
for p in sorted((current/'数据集').rglob('*.bin')):
 rel=str(p.relative_to(current/'数据集'))
 add(p,prefix+'数据集/'+rel,'reference/数据集/'+rel)
add(original/'solution_template.hip',prefix+'测试代码/solution_template.hip','baseline/solution_template.hip')
add(current/'赛题说明.md',prefix+'赛题说明.md','provenance/赛题说明.md')
add(current/'数据集/generate_dataset.py',prefix+'数据集/generate_dataset.py','provenance/generate_dataset.py')
manifest=dict(files=[{k:v for k,v in e.items() if k!='member'} for e in files],local_protected=protected)
plan=dict(archive='/work/home/scnuz0kitg/CSCC/CSCC.tar.gz',workspace='/work/home/scnuz0kitg/p2-workspace-20261008',files=files,manifest=manifest)
out=repo/'problem-2/migration/20261008'
(out/'restore-plan.json').write_text(json.dumps(plan,ensure_ascii=False,indent=2))
(out/'reference-manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2))
payload=base64.b64encode(json.dumps(plan,ensure_ascii=False).encode()).decode()
script='''set -euo pipefail
test "$(id -un)" = scnuz0kitg
test "$HOME" = /work/home/scnuz0kitg
python3 - <<'PY'
import base64,json,pathlib,tarfile,hashlib,shutil,os,time
plan=json.loads(base64.b64decode('PAYLOAD'))
ws=pathlib.Path(plan['workspace']); archive=pathlib.Path(plan['archive'])
assert ws.is_dir() and not ws.is_symlink()
requested={e['member']:e for e in plan['files']}
assert len(requested)==len(plan['files'])
required=sum(e['size'] for e in requested.values())
assert shutil.disk_usage(ws).free>required*3+1024**3
for e in requested.values():
 p=pathlib.PurePosixPath(e['path']); m=pathlib.PurePosixPath(e['member'])
 assert not p.is_absolute() and '..' not in p.parts
 assert not m.is_absolute() and '..' not in m.parts and m.parts[0]=='CSCC'
 assert not (ws/p).exists()
found=set(); restored=[]; start=time.time()
archive_stat=archive.stat()
with tarfile.open(archive,'r|gz') as tf:
 for m in tf:
  if m.name not in requested: continue
  assert m.name not in found, 'duplicate requested archive member'
  e=requested[m.name]; assert m.isfile() and not m.issym() and not m.islnk()
  assert m.size==e['size']
  data=tf.extractfile(m).read(); digest=hashlib.sha256(data).hexdigest()
  assert digest==e['sha256'], ('hash mismatch',m.name,digest)
  target=ws/e['path']; target.parent.mkdir(parents=True,exist_ok=True)
  assert target.resolve().is_relative_to(ws.resolve())
  with target.open('xb') as f: f.write(data)
  found.add(m.name); restored.append(dict(member=m.name,path=e['path'],sha256=digest,size=len(data)))
assert found==set(requested), ('missing',set(requested)-found)
assert archive.stat().st_size==archive_stat.st_size and archive.stat().st_mtime_ns==archive_stat.st_mtime_ns
with (ws/'reference-manifest.json').open('x') as f: json.dump(plan['manifest'],f,ensure_ascii=False,indent=2)
with archive.open('rb') as f:
 h=hashlib.sha256()
 for b in iter(lambda:f.read(8*1024*1024),b''): h.update(b)
result=dict(restored=restored,restored_bytes=required,archive_bytes=archive_stat.st_size,archive_sha256=h.hexdigest(),archive_preserved=True,seconds=round(time.time()-start,2))
with (ws/'restore-result.json').open('x') as f: json.dump(result,f,ensure_ascii=False,indent=2)
print(json.dumps(result,ensure_ascii=False,indent=2))
PY
'''.replace('PAYLOAD',payload)
pathlib.Path('/tmp/p2_restore_remote.sh').write_text(script)
print(f'Prepared {len(files)} files / {sum(e["size"] for e in files)} bytes; 14 public dataset files; exact SHA checks')
