#!/usr/bin/env python3
"""Extract actual built binaries without changing them or claiming GPU timing."""
import base64,json,shlex,sys
from pathlib import Path
from research_new import ROUND,P2,REMOTE,REMOTE_SETUP,remote_call,local_manifest
_,ms=local_manifest()
helper=P2/'experiments/frontier-round-20261004-052536/tools/split_actual_bundle.py'
payload=dict(remote=REMOTE,manifest_sha256=ms,splitter=base64.b64encode(helper.read_bytes()).decode(),
             versions=['current_control','csr_nt_load','n_tile_phases','coop_float4','ordered_prefetch8','dense_k_reuse','fp64_heavy_split'])
script=REMOTE_SETUP+r'''
import re,struct
tools=experiment/'tools'; tools.mkdir(exist_ok=True)
split=tools/'split_actual_bundle.py'
data=base64.b64decode(payload['splitter'])
if split.exists() and split.read_bytes()!=data: raise RuntimeError('Helper changed')
if not split.exists(): split.write_bytes(data)
outroot=experiment/'codegen-actual'; outroot.mkdir()
llvm=Path('/opt/dtk/llvm/bin')
summaries=[]
for version in payload['versions']:
    v=experiment/'versions'/version
    receipt=json.loads((v/'build-receipt.json').read_text())
    exe=v/'precision-build/precision_bench'; before=digest(exe.read_bytes())
    if before!=receipt['precision_sha256']: raise RuntimeError('Binary differs from build receipt')
    out=outroot/version; out.mkdir()
    copy=out/'precision_bench.actual'; shutil.copyfile(exe,copy)
    run([str(llvm/'llvm-objcopy'),'--dump-section','.hip_fatbin='+str(out/'hip-fatbin.raw'),str(copy),str(out/'objcopy-output.tmp')])
    if digest(copy.read_bytes())!=before: raise RuntimeError('Frozen copy modified')
    run(['python3',str(split),str(out/'hip-fatbin.raw'),str(out/'bundles')])
    manifest=json.loads((out/'bundles/manifest.json').read_text())
    kernels=[]
    for n,bundle in enumerate(manifest['bundles']):
        for e in bundle['entries']:
            if 'amdgcn' not in e['target'] or 'gfx906' not in e['target']: continue
            obj=out/('gfx906-'+str(n)+'.co')
            run([str(llvm/'clang-offload-bundler'),'-type=o','-unbundle','-targets='+e['target'],'-inputs='+str(out/'bundles'/bundle['file']),'-outputs='+str(obj)])
            if obj.read_bytes()[:4]!=b'\x7fELF': raise RuntimeError('Not ELF')
            asm=subprocess.check_output([str(llvm/'llvm-objdump'),'--disassemble','--mcpu=gfx906',str(obj)],text=True)
            notes=subprocess.check_output([str(llvm/'llvm-readobj'),'--notes',str(obj)],text=True)
            (out/('gfx906-'+str(n)+'.asm')).write_text(asm)
            (out/('gfx906-'+str(n)+'.notes')).write_text(notes)
            sections=re.split(r'(?m)^([0-9a-f]+) <([^>]+)>:\n',asm)
            for k in range(1,len(sections),3):
                name,body=sections[k+1],sections[k+2]
                if 'csr_' not in name: continue
                opcodes=re.findall(r'(?m)^\s+([a-z][a-z0-9_]+)\s',body)
                counts={op:opcodes.count(op) for op in sorted(set(opcodes))}
                kernels.append(dict(name=name,instruction_counts=counts,static_instructions=len(opcodes)))
    flags=(v/'precision-build/CMakeFiles/precision_bench.dir/flags.make').read_text()
    (out/'flags.make').write_text(flags)
    if digest(exe.read_bytes())!=before: raise RuntimeError('Original binary modified')
    s=dict(version=version,receipt=receipt,kernels=kernels,scope='actual built executable; static resources do not prove dynamic occupancy')
    print('ISA_NOTES '+json.dumps(dict(version=version,notes=[p.read_text() for p in sorted(out.glob('*.notes'))])),flush=True)
    (out/'summary.json').write_text(json.dumps(s,indent=2)); summaries.append(s)
    print('ISA_SUMMARY '+json.dumps(s),flush=True)
if validate_workspace(root)[1]!=ms: raise RuntimeError('Reference changed')
print('INSPECT_PASS',flush=True)
'''
sys.exit(remote_call('actual-isa','python3 -c '+shlex.quote('payload = '+repr(payload)+'\n'+script))[0])
