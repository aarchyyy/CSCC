#!/usr/bin/env python3
"""Fresh-process cold/serial and same-address dynamic supplementary gates."""
import argparse, base64, json, shlex, sys
from pathlib import Path
from research_new import ROUND, REMOTE, REMOTE_SETUP, frozen, local_manifest, remote_call

def main():
    p=argparse.ArgumentParser(); p.add_argument('mode',choices=['build','measure']); a=p.parse_args()
    # Read-only final-context validation rehashes every frozen input and fresh24.
    import importlib.util, hashlib
    spec=importlib.util.spec_from_file_location('r3_final_review',ROUND/'reviews/analyze_final.py')
    review=importlib.util.module_from_spec(spec); spec.loader.exec_module(review)
    context=review.load_final_context();freeze=context['frozen']; _,ms=local_manifest()
    policy_raw=(ROUND/'tools/auxiliary-policy.json').read_bytes(); policy=json.loads(policy_raw)
    if policy['schema']!='aligned_midwidth_r3_auxiliary_policy_v1' or policy['round']!=ROUND.name or policy['pairs']!=6:
        raise ValueError('Wrong frozen auxiliary policy')
    entries=[frozen(ROUND/'validation'/name) for name in ['probe_cold_call.hip','probe_dynamic_first.hip','stage3_validate.hip']]
    cases=[{k:e[k] for k in ('file','relative','sha256')} for e in policy['cases']]
    payload=dict(remote=REMOTE,manifest_sha256=ms,versions=list(freeze['candidates']),sources=freeze['candidates'],
                 validators=entries,mode=a.mode,cases=cases,pairs=6,
                 freeze_sha256=context['freeze_sha256'],freeze_content=base64.b64encode(context['freeze_raw']).decode(),
                 auxiliary_policy=policy,auxiliary_policy_sha256=hashlib.sha256(policy_raw).hexdigest())
    script=REMOTE_SETUP+r'''
freeze_bytes=base64.b64decode(payload['freeze_content'],validate=True)
if digest(freeze_bytes)!=payload['freeze_sha256']: raise RuntimeError('Freeze payload changed')
put(experiment/'acceptance-freeze.json',dict(content=payload['freeze_content'],sha256=payload['freeze_sha256']))
freeze=json.loads(freeze_bytes)
if freeze['candidates']!=payload['sources'] or freeze['protocol']['pairs']!=payload['pairs']: raise RuntimeError('Frozen identities differ')
policy_bytes=(json.dumps(payload['auxiliary_policy'],ensure_ascii=False,indent=2,allow_nan=False)+'\n').encode()
if digest(policy_bytes)!=payload['auxiliary_policy_sha256'] or freeze['inputs']['tools/auxiliary-policy.json']!=payload['auxiliary_policy_sha256']: raise RuntimeError('Frozen auxiliary policy differs')
if payload['auxiliary_policy']['pairs']!=6 or payload['auxiliary_policy']['targets']!=['probe_cold_call','probe_dynamic_first']: raise RuntimeError('Wrong auxiliary protocol')
for entry in payload['validators']:
    if freeze['inputs']['validation/'+entry['name']]!=entry['sha256']: raise RuntimeError('Validator differs from freeze')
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
        expected_cm=(code/'CMakeLists.txt').read_text().replace('test_spmm',target)
        if (wrapper/'CMakeLists.txt').is_symlink() or (wrapper/'CMakeLists.txt').read_text()!=expected_cm: raise RuntimeError('Probe CMake changed')
        flags=(v/(target+'-build')/('CMakeFiles/'+target+'.dir/flags.make')).read_text()
        if digest(flags.replace(str(wrapper),'<MATCHED_SOURCE_DIR>').encode())!=freeze['compile_flags_sha256']: raise RuntimeError('Probe flags differ from freeze')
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
        for name in ['CMakeLists.txt','test_spmm.hip','ns_spmm.h','run_all.sh']:
            if (code/name).is_symlink() or (code/name).read_bytes()!=(root/'reference/测试代码'/name).read_bytes(): raise RuntimeError('Post official copy differs')
        for name in ['solution_template.hip','test_spmm.hip','ns_spmm.h']:
            if not (wrapper/name).is_symlink() or (wrapper/name).resolve()!=(code/name).resolve(): raise RuntimeError('Post probe link differs')
        if (wrapper/'CMakeLists.txt').is_symlink() or (wrapper/'CMakeLists.txt').read_text()!=(code/'CMakeLists.txt').read_text().replace('test_spmm',target): raise RuntimeError('Post probe CMake differs')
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
if (experiment/'acceptance-freeze.json').is_symlink() or (experiment/'acceptance-freeze.json').read_bytes()!=freeze_bytes: raise RuntimeError('Freeze changed after action')
after_ms=validate_workspace(root)[1]
if after_ms!=ms: raise RuntimeError('Reference changed')
print('AUX_POSTCHECK '+json.dumps(dict(mode=payload['mode'],freeze_sha256=payload['freeze_sha256'],
    reference_manifest_sha256=after_ms,receipts=post_receipts,cases=post_cases,
    freeze_bytes_reread_identical=True,auxiliary_policy_sha256=payload['auxiliary_policy_sha256'],official_copies_identical=True,wrapper_links_identical=True,cmake_identical=True)),flush=True)
print('AUXILIARY_PASS '+payload['mode'],flush=True)
'''
    return remote_call('auxiliary-'+a.mode,'python3 -c '+shlex.quote('payload = '+repr(payload)+'\n'+script))[0]
if __name__=='__main__': sys.exit(main())
