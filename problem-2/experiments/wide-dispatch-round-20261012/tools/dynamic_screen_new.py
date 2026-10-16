#!/usr/bin/env python3
"""Two-pair N260 update-screen before freeze, using the unchanged probe."""
import shlex
import sys
from research_new import ROUND, REMOTE, REMOTE_SETUP, frozen, local_manifest, remote_call


def main():
    if (ROUND/'acceptance-freeze.json').exists() or (ROUND/'data/holdout').exists():
        raise ValueError('This exposed-data screen belongs before freeze/holdout')
    sources={v:frozen(ROUND/('control/solution_template.hip' if v=='current_control' else 'candidates/'+v+'.hip'))['sha256']
             for v in ['current_control','wave64_fp64_guarded']}
    _,ms=local_manifest()
    payload=dict(remote=REMOTE,manifest_sha256=ms,sources=sources,pairs=2,
                 validators=[frozen(ROUND/'validation'/x) for x in ['probe_dynamic_first.hip','stage3_validate.hip']])
    script=REMOTE_SETUP+r'''
target='probe_dynamic_first';receipts={}
for version,source_sha in payload['sources'].items():
    v=experiment/'versions'/version;code=v/'code';wrapper=v/(target+'-src');wrapper.mkdir(exist_ok=True)
    if digest((code/'solution_template.hip').read_bytes())!=source_sha:raise RuntimeError('Source differs')
    for name in ['CMakeLists.txt','test_spmm.hip','ns_spmm.h']:
        if (code/name).is_symlink() or (code/name).read_bytes()!=(root/'reference/测试代码'/name).read_bytes():raise RuntimeError('Protected copy differs')
    for entry in payload['validators']:put(wrapper/entry['name'],entry)
    for name in ['solution_template.hip','test_spmm.hip','ns_spmm.h']:
        link=wrapper/name
        if not link.exists():link.symlink_to(code/name)
        if not link.is_symlink() or link.resolve()!=(code/name).resolve():raise RuntimeError('Wrapper link differs')
    cm=(code/'CMakeLists.txt').read_text().replace('test_spmm',target);config=wrapper/'CMakeLists.txt'
    if config.exists() and config.read_text()!=cm:raise RuntimeError('Config differs')
    if not config.exists():config.write_text(cm)
    build=v/(target+'-build')
    run(['cmake','-S',str(wrapper),'-B',str(build)]);run(['cmake','--build',str(build),'-j2'])
    flags=(build/('CMakeFiles/'+target+'.dir/flags.make')).read_text()
    receipt=dict(version=version,target=target,source_sha256=source_sha,binary_sha256=digest((build/target).read_bytes()),
        validator_sha256=payload['validators'][0]['sha256'],stage3_sha256=payload['validators'][1]['sha256'],
        flags=flags,flags_sha256=digest(flags.encode()),compile_flags_sha256=digest(flags.replace(str(wrapper),'<PROBE_SOURCE_DIR>').encode()))
    rp=v/(target+'-receipt.json')
    if rp.exists() and json.loads(rp.read_text())!=receipt:raise RuntimeError('Receipt differs')
    if not rp.exists():rp.write_text(json.dumps(receipt,indent=2)+'\n')
    receipts[version]=receipt
    print('DYNAMIC_SCREEN_RECEIPT '+json.dumps(receipt),flush=True)
if len({x['compile_flags_sha256'] for x in receipts.values()})!=1:raise RuntimeError('Compiler flags differ')
print('DYNAMIC_SCREEN_PLAN '+json.dumps(payload),flush=True)
for pair in range(payload['pairs']):
    order=list(payload['sources'])
    if pair%2:order.reverse()
    for position,version in enumerate(order):
        print('DYNAMIC_SCREEN_PROCESS_BEGIN '+json.dumps(dict(pair=pair,order=position,version=version,receipt=receipts[version])),flush=True)
        exe=experiment/'versions'/version/(target+'-build')/target
        result=subprocess.run(['timeout','600',str(exe)],env=env)
        print('DYNAMIC_SCREEN_PROCESS_END '+json.dumps(dict(pair=pair,version=version,exit_code=result.returncode)),flush=True)
        if result.returncode:raise RuntimeError('Dynamic screen failed')
post=[]
for version,receipt in receipts.items():
    v=experiment/'versions'/version;wrapper=v/(target+'-src');build=v/(target+'-build')
    if digest((v/'code/solution_template.hip').read_bytes())!=receipt['source_sha256'] or digest((build/target).read_bytes())!=receipt['binary_sha256']:raise RuntimeError('Post-run source/ELF changed')
    for e in payload['validators']:
        if digest((wrapper/e['name']).read_bytes())!=e['sha256']:raise RuntimeError('Post-run validator changed')
    if (build/('CMakeFiles/'+target+'.dir/flags.make')).read_text()!=receipt['flags']:raise RuntimeError('Post-run flags changed')
    post.append(receipt)
if validate_workspace(root)[1]!=ms:raise RuntimeError('Reference changed')
print('DYNAMIC_SCREEN_POSTCHECK '+json.dumps(dict(sources=payload['sources'],receipts=post)),flush=True)
print('DYNAMIC_SCREEN_PASS',flush=True)
'''
    return remote_call('dynamic-screen','python3 -c '+shlex.quote('payload = '+repr(payload)+'\n'+script))[0]


if __name__=='__main__':
    sys.exit(main())
