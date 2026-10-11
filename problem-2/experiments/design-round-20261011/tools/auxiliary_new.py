#!/usr/bin/env python3
"""Fresh-process cold/serial and same-address dynamic supplementary gates."""
import argparse, base64, json, shlex, sys
from pathlib import Path
from research_new import ROUND, REMOTE, REMOTE_SETUP, frozen, local_manifest, remote_call

def main():
    p=argparse.ArgumentParser(); p.add_argument('mode',choices=['build','measure']); a=p.parse_args()
    freeze=json.loads((ROUND/'acceptance-freeze.json').read_text()); _,ms=local_manifest()
    entries=[frozen(ROUND/'validation'/name) for name in ['probe_cold_call.hip','probe_dynamic_first.hip','stage3_validate.hip']]
    cases=[]
    ref=json.loads((ROUND/'reference-manifest.json').read_text())['manifest']['files']
    for name in ['misaligned_250x130x40_d30.bin','uniform_2048x2048x512_d10.bin']:
        e=next(x for x in ref if x['path']=='reference/数据集/'+name)
        cases.append(dict(file=name,relative=e['path'],sha256=e['sha256']))
    hold=json.loads((ROUND/'data/holdout/manifest.json').read_text())
    e=next(x for x in hold['cases'] if x['file']=='dh01_n1027_isolated24773.bin')
    cases.append(dict(file=e['file'],relative='experiments/'+ROUND.name+'/data/holdout/'+e['file'],sha256=e['sha256']))
    payload=dict(remote=REMOTE,manifest_sha256=ms,versions=list(freeze['candidates']),sources=freeze['candidates'],
                 validators=entries,mode=a.mode,cases=cases,pairs=6,freeze_sha256=__import__('hashlib').sha256((ROUND/'acceptance-freeze.json').read_bytes()).hexdigest())
    script=REMOTE_SETUP+r'''
targets=['probe_cold_call','probe_dynamic_first']; receipts={}
for version in payload['versions']:
    v=experiment/'versions'/version; code=v/'code'
    if digest((code/'solution_template.hip').read_bytes())!=payload['sources'][version]: raise RuntimeError('Source changed')
    for name in ['CMakeLists.txt','test_spmm.hip','ns_spmm.h']:
        if (code/name).is_symlink() or (code/name).read_bytes()!=(root/'reference/测试代码'/name).read_bytes(): raise RuntimeError('Official copy differs')
    for target in targets:
        wrapper=v/(target+'-src'); wrapper.mkdir(exist_ok=True)
        if payload['mode']=='build':
            for entry in payload['validators']:
                if entry['name']==target+'.hip' or entry['name']=='stage3_validate.hip': put(wrapper/entry['name'],entry)
            for name in ['solution_template.hip','test_spmm.hip','ns_spmm.h']:
                link=wrapper/name
                if not link.exists(): link.symlink_to(code/name)
            cm=(code/'CMakeLists.txt').read_text().replace('test_spmm',target)
            config=wrapper/'CMakeLists.txt'
            if config.exists() and config.read_text()!=cm: raise RuntimeError('Config changed')
            if not config.exists(): config.write_text(cm)
            run(['cmake','-S',str(wrapper),'-B',str(v/(target+'-build'))])
            run(['cmake','--build',str(v/(target+'-build')),'-j2'])
        for name in ['solution_template.hip','test_spmm.hip','ns_spmm.h']:
            link=wrapper/name
            if not link.is_symlink() or link.resolve()!=(code/name).resolve(): raise RuntimeError('Link changed')
        for entry in payload['validators']:
            if entry['name']==target+'.hip' or entry['name']=='stage3_validate.hip':
                if digest((wrapper/entry['name']).read_bytes())!=entry['sha256']: raise RuntimeError('Probe changed')
        flags=(v/(target+'-build')/('CMakeFiles/'+target+'.dir/flags.make')).read_text()
        receipt=dict(version=version,target=target,source_sha256=payload['sources'][version],binary_sha256=digest((v/(target+'-build')/target).read_bytes()),
            validator_sha256=next(e['sha256'] for e in payload['validators'] if e['name']==target+'.hip'),stage3_sha256=next(e['sha256'] for e in payload['validators'] if e['name']=='stage3_validate.hip'),
            flags=flags,flags_sha256=digest(flags.encode()),compile_flags_sha256=digest(flags.replace(str(wrapper),'<PROBE_SOURCE_DIR>').encode()))
        rp=v/(target+'-receipt.json')
        if rp.exists() and json.loads(rp.read_text())!=receipt: raise RuntimeError('Probe receipt changed')
        if not rp.exists():
            if payload['mode']!='build': raise RuntimeError('Build probes first')
            rp.write_text(json.dumps(receipt,indent=2)+'\n')
        receipts[(version,target)]=receipt
        print('AUX_BUILD_RECEIPT '+json.dumps(receipt),flush=True)
for target in targets:
    if len({receipts[(v,target)]['compile_flags_sha256'] for v in payload['versions']})!=1: raise RuntimeError('Probe compiler config differs')
if payload['mode']=='measure':
    for e in payload['cases']:
        path=root/e['relative']
        if path.is_symlink() or digest(path.read_bytes())!=e['sha256']: raise RuntimeError('Probe input changed')
    print('AUX_PLAN '+json.dumps(payload),flush=True)
    for pair in range(payload['pairs']):
        order=payload['versions'] if pair%2==0 else list(reversed(payload['versions']))
        for position,version in enumerate(order):
            for target in targets:
                groups=payload['cases'] if target=='probe_cold_call' else [None]
                for entry in groups:
                    exe=experiment/'versions'/version/(target+'-build')/target
                    r=receipts[(version,target)]
                    if digest(exe.read_bytes())!=r['binary_sha256']: raise RuntimeError('Probe binary changed')
                    record=dict(pair=pair,order=position,version=version,target=target,file=entry['file'] if entry else None,receipt=r)
                    print('AUX_PROCESS_BEGIN '+json.dumps(record),flush=True)
                    args=['timeout','600',str(exe)]+([str(root/entry['relative'])] if entry else [])
                    print('COMMAND '+json.dumps(args),flush=True)
                    result=subprocess.run(args,env=env)
                    print('AUX_PROCESS_END '+json.dumps(dict(pair=pair,version=version,target=target,file=record['file'],exit_code=result.returncode)),flush=True)
                    if result.returncode: raise RuntimeError('Probe failed')
post_receipts=[]
for version in payload['versions']:
    v=experiment/'versions'/version; code=v/'code'
    for target in targets:
        wrapper=v/(target+'-src'); build=v/(target+'-build'); expected=receipts[(version,target)]
        observed=dict(version=version,target=target,
            source_sha256=digest((code/'solution_template.hip').read_bytes()),
            binary_sha256=digest((build/target).read_bytes()),
            validator_sha256=digest((wrapper/(target+'.hip')).read_bytes()),
            stage3_sha256=digest((wrapper/'stage3_validate.hip').read_bytes()),
            flags_sha256=digest((build/('CMakeFiles/'+target+'.dir/flags.make')).read_bytes()))
        if any(observed[k]!=expected[k] for k in observed): raise RuntimeError('Probe inputs changed after action')
        post_receipts.append(observed)
post_cases=[]
if payload['mode']=='measure':
    for e in payload['cases']:
        path=root/e['relative']
        if path.is_symlink() or digest(path.read_bytes())!=e['sha256']: raise RuntimeError('Input changed after run')
        post_cases.append(dict(file=e['file'],relative=e['relative'],sha256=digest(path.read_bytes())))
after_ms=validate_workspace(root)[1]
if after_ms!=ms: raise RuntimeError('Reference changed')
print('AUX_POSTCHECK '+json.dumps(dict(mode=payload['mode'],freeze_sha256=payload['freeze_sha256'],
    reference_manifest_sha256=after_ms,receipts=post_receipts,cases=post_cases)),flush=True)
print('AUXILIARY_PASS '+payload['mode'],flush=True)
'''
    return remote_call('auxiliary-'+a.mode,'python3 -c '+shlex.quote('payload = '+repr(payload)+'\n'+script))[0]
if __name__=='__main__': sys.exit(main())
