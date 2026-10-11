set -euo pipefail
test "$(id -un)" = scnuz0kitg
test "$HOME" = /work/home/scnuz0kitg
NS=account-1501687613687808-95ca83b5
KC="$HOME/.kube/20078-k8s1/$NS/config"
POD=$(kubectl --kubeconfig="$KC" get pods -n "$NS" --no-headers -o custom-columns=NAME:.metadata.name,PHASE:.status.phase | awk '$1 ~ /^cgrp-pb390dgk-/ && $2 == "Running" {print $1}')
test "$(printf '%s\n' "$POD" | wc -l)" -eq 1
WS="$HOME/p2-workspace-20261008"
test ! -e "$WS"
mkdir "$WS"
PROBE=$(mktemp "$WS/.mount-probe.XXXXXX")
TOKEN="p2-public-mount-check-$(date +%s)-$$"
trap 'rm -f -- "$PROBE"' EXIT
printf '%s\n' "$TOKEN" > "$PROBE"
CPROBE="/root/private_data/p2-workspace-20261008/${PROBE##*/}"
READBACK=$(kubectl --kubeconfig="$KC" exec -n "$NS" -c xiandaobei "$POD" -- cat "$CPROBE")
test "$READBACK" = "$TOKEN"
printf 'MOUNT_PROBE=PASS %s -> %s\n' "$WS" /root/private_data/p2-workspace-20261008
rm -f -- "$PROBE"
trap - EXIT
python3 - <<'PY'
import collections,json,tarfile,pathlib,time
archive=pathlib.Path('/work/home/scnuz0kitg/CSCC/CSCC.tar.gz')
ws=pathlib.Path('/work/home/scnuz0kitg/p2-workspace-20261008')
targets={'run_all.sh','test_spmm.hip','solution_template.hip','CMakeLists.txt','ns_spmm.h','赛题说明.md','generate_dataset.py'}
entries=[]; tops=collections.Counter(); count=0; unsafe=[]; nested=[]
start=time.time()
with tarfile.open(archive,'r|gz') as tf:
 for m in tf:
  count+=1; p=pathlib.PurePosixPath(m.name)
  tops['/'.join(p.parts[:3])]+=1
  if p.is_absolute() or '..' in p.parts: unsafe.append(m.name)
  if p.name in targets or (p.suffix=='.bin' and '数据集' in p.parts):
   entries.append({'name':m.name,'size':m.size,'type':m.type.decode(errors='replace'),'link':m.linkname})
  if p.name.endswith(('.tar.gz','.tgz','.zip')): nested.append({'name':m.name,'size':m.size})
result=dict(archive=str(archive),archive_bytes=archive.stat().st_size,member_count=count,scan_seconds=round(time.time()-start,2),top_directories=tops.most_common(30),unsafe=unsafe,relevant=entries,nested_archives=nested)
(ws/'archive-inventory.json').write_text(json.dumps(result,ensure_ascii=False,indent=2))
print(json.dumps(dict(member_count=count,scan_seconds=result['scan_seconds'],top_directories=result['top_directories'],unsafe=unsafe,relevant_count=len(entries),canonical_candidates=[e for e in entries if 'experiments' not in e['name'] and 'teammate-audit' not in e['name'] and '交付包' not in e['name'] and 'final-delivery' not in e['name']],nested_archives=nested[:25]),ensure_ascii=False,indent=2))
PY
