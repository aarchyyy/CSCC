#!/usr/bin/env python3
"""Final-only matched qualification with complete explicit post-run identities."""
import argparse, hashlib, importlib.util, json, re, shlex, sys
sys.dont_write_bytecode=True
from pathlib import Path
from research_new import ROUND, REMOTE, REMOTE_SETUP, frozen, local_manifest, remote_call

def valid_versions(versions):
    if len(versions)!=2 or versions[0]!='current_control' or len(set(versions))!=2:
        raise ValueError('Exactly control then one candidate required')
    if any(not re.fullmatch('[a-zA-Z0-9_]+',v) for v in versions): raise ValueError('Invalid version')

def sources(versions):
    return {v:frozen(ROUND/('control/solution_template.hip' if v=='current_control' else 'candidates/'+v+'.hip'))['sha256'] for v in versions}

def build(versions):
    valid_versions(versions); _,ms=local_manifest()
    payload=dict(remote=REMOTE,manifest_sha256=ms,versions=versions,
                 sources=sources(versions),validator=frozen(ROUND/'validation/matched_bench.hip'))
    script=REMOTE_SETUP+r'''
for version in payload['versions']:
    v=experiment/'versions'/version; code=v/'code'
    receipt=json.loads((v/'build-receipt.json').read_text())
    for name in ['CMakeLists.txt','ns_spmm.h','test_spmm.hip','run_all.sh']:
        if (code/name).is_symlink() or (code/name).read_bytes()!=(root/'reference/测试代码'/name).read_bytes(): raise RuntimeError('Official code copy differs')
    if digest((code/'solution_template.hip').read_bytes())!=payload['sources'][version]: raise RuntimeError('Source changed')
    if receipt['source_sha256']!=payload['sources'][version]: raise RuntimeError('Source receipt differs')
    if digest((v/'build/test_spmm').read_bytes())!=receipt['official_sha256']: raise RuntimeError('Official binary changed')
    wrapper=v/'matched_bench-src'; wrapper.mkdir(exist_ok=True)
    put(wrapper/'matched_bench.hip',payload['validator'])
    for name in ['solution_template.hip','ns_spmm.h','test_spmm.hip']:
        link=wrapper/name
        if not link.exists(): link.symlink_to(code/name)
        if not link.is_symlink() or link.resolve()!=(code/name).resolve(): raise RuntimeError('Wrapper link differs')
    cm=(code/'CMakeLists.txt').read_text().replace('test_spmm','matched_bench')
    config=wrapper/'CMakeLists.txt'
    if config.exists() and config.read_text()!=cm: raise RuntimeError('Config changed')
    if not config.exists(): config.write_text(cm)
    build=v/'matched_bench-build'
    run(['cmake','-S',str(wrapper),'-B',str(build)])
    run(['cmake','--build',str(build),'-j2'])
    flags=(build/'CMakeFiles/matched_bench.dir/flags.make').read_text()
    actual=dict(version=version,source_sha256=receipt['source_sha256'],official_sha256=receipt['official_sha256'],
        validator_sha256=payload['validator']['sha256'],binary_sha256=digest((build/'matched_bench').read_bytes()),
        flags=flags,flags_sha256=digest(flags.encode()),compile_flags_sha256=digest(flags.replace(str(wrapper),'<MATCHED_SOURCE_DIR>').encode()),cmake_sha256=digest(config.read_bytes()))
    target=v/'matched-receipt-v2.json'
    if target.exists() and json.loads(target.read_text())!=actual: raise RuntimeError('Existing matched receipt differs')
    if not target.exists(): target.write_text(json.dumps(actual,indent=2)+'\n')
    print('MATCHED_BUILD_RECEIPT '+json.dumps(actual),flush=True)
if validate_workspace(root)[1]!=ms: raise RuntimeError('Reference changed')
print('MATCHED_BUILD_PASS',flush=True)
'''
    return remote_call('matched-build','python3 -c '+shlex.quote('payload = '+repr(payload)+'\n'+script))[0]

def measure(versions,panels,rounds,iters,acceptance):
    valid_versions(versions)
    if not acceptance: raise ValueError('Final tool requires --acceptance')
    if rounds!=6 or iters!=200 or panels!=['public','holdout']: raise ValueError('Final tool requires6pairs x200 public+holdout')
    review=load_final_reviewer(); context=review.load_final_context()
    if versions!=context['versions']: raise ValueError('Versions differ from exact reviewed source freeze')
    _,ms=local_manifest()
    if ms!=context['manifest_sha256']: raise ValueError('Protected manifest differs from final reviewed context')
    cases=context['cases']
    # The actual payload includes the whole freeze. Its source/tool/script/input
    # fingerprints are independently checked before and after the remote call.
    payload=review.base.expected_payload(context,'measure')
    script=REMOTE_SETUP+r'''
datasets=[]
for entry in payload['cases']:
    path=root/entry['relative']
    if path.is_symlink() or digest(path.read_bytes())!=entry['sha256']: raise RuntimeError('Fixture changed')
    datasets.append(path)
if payload['freeze']: put(experiment/'acceptance-freeze.json',payload['freeze'])
receipts={}
for version in payload['versions']:
    v=experiment/'versions'/version
    code=v/'code'; wrapper=v/'matched_bench-src'
    for name in ['CMakeLists.txt','ns_spmm.h','test_spmm.hip','run_all.sh']:
        if (code/name).is_symlink() or (code/name).read_bytes()!=(root/'reference/测试代码'/name).read_bytes(): raise RuntimeError('Official code copy differs')
    for name in ['solution_template.hip','ns_spmm.h','test_spmm.hip']:
        link=wrapper/name
        if not link.is_symlink() or link.resolve()!=(code/name).resolve(): raise RuntimeError('Wrapper link differs')
    receipt=json.loads((v/'matched-receipt-v2.json').read_text())
    if digest((v/'code/solution_template.hip').read_bytes())!=payload['sources'][version] or receipt['source_sha256']!=payload['sources'][version]: raise RuntimeError('Source changed')
    if digest((v/'matched_bench-build/matched_bench').read_bytes())!=receipt['binary_sha256']: raise RuntimeError('Matched binary changed')
    if digest((v/'build/test_spmm').read_bytes())!=receipt['official_sha256']: raise RuntimeError('Official binary changed')
    if digest((v/'matched_bench-src/matched_bench.hip').read_bytes())!=payload['validator']['sha256'] or receipt['validator_sha256']!=payload['validator']['sha256']: raise RuntimeError('Wrapper changed')
    flags=(v/'matched_bench-build/CMakeFiles/matched_bench.dir/flags.make').read_text()
    if digest(flags.encode())!=receipt['flags_sha256'] or flags!=receipt['flags']: raise RuntimeError('Flags changed')
    if digest(flags.replace(str(wrapper),'<MATCHED_SOURCE_DIR>').encode())!=receipt['compile_flags_sha256']: raise RuntimeError('Compile config changed')
    cm=(root/'reference/测试代码/CMakeLists.txt').read_text().replace('test_spmm','matched_bench')
    if (wrapper/'CMakeLists.txt').read_text()!=cm or digest(cm.encode())!=receipt['cmake_sha256']: raise RuntimeError('Matched CMake differs')
    if payload['freeze']:
        freeze=json.loads(base64.b64decode(payload['freeze']['content'],validate=True))
        if digest(base64.b64decode(payload['freeze']['content'],validate=True))!=payload['freeze']['sha256']: raise RuntimeError('Acceptance freeze payload hash differs')
        if receipt['source_sha256']!=freeze['candidates'][version] or receipt['official_sha256']!=freeze['official_binaries'][version]: raise RuntimeError('Source/official binary differs from pre-holdout freeze')
        if receipt['validator_sha256']!=freeze['validator_sha256']: raise RuntimeError('Validator differs from pre-holdout freeze')
        if receipt['binary_sha256']!=freeze['binaries'][version]: raise RuntimeError('Matched binary differs from pre-holdout freeze')
        if receipt['flags_sha256']!=freeze['flags_sha256'][version] or receipt['compile_flags_sha256']!=freeze['compile_flags_sha256'] or receipt['cmake_sha256']!=freeze['matched_cmake_sha256']: raise RuntimeError('Frozen build configuration differs')
    receipts[version]=receipt
if len({r['compile_flags_sha256'] for r in receipts.values()})!=1: raise RuntimeError('Compiler flags not identical after source directory normalization')
print('QUALIFICATION_PLAN '+json.dumps({k:payload[k] for k in ['versions','sources','rounds','iters','panels','cases','scope']}),flush=True)
for pair in range(payload['rounds']):
    order=payload['versions'] if pair%2==0 else list(reversed(payload['versions']))
    for position,version in enumerate(order):
        print('QUALIFY_PROCESS_BEGIN '+json.dumps(dict(pair=pair,version=version,order=position,receipt=receipts[version])),flush=True)
        exe=experiment/'versions'/version/'matched_bench-build/matched_bench'
        args=['timeout','1800',str(exe),str(payload['iters'])]+[str(p) for p in datasets]
        print('COMMAND '+json.dumps(args),flush=True)
        result=subprocess.run(args,env=env)
        print('QUALIFY_PROCESS_END '+json.dumps(dict(pair=pair,version=version,exit_code=result.returncode)),flush=True)
        if result.returncode: raise RuntimeError('Matched process failed')
for version,receipt in receipts.items():
    v=experiment/'versions'/version; code=v/'code'; wrapper=v/'matched_bench-src'
    for name in ['CMakeLists.txt','ns_spmm.h','test_spmm.hip','run_all.sh']:
        if (code/name).is_symlink() or (code/name).read_bytes()!=(root/'reference/测试代码'/name).read_bytes(): raise RuntimeError('Post-run official code copy differs')
    for name in ['solution_template.hip','ns_spmm.h','test_spmm.hip']:
        link=wrapper/name
        if not link.is_symlink() or link.resolve()!=(code/name).resolve(): raise RuntimeError('Post-run wrapper link differs')
    for path in [code/'solution_template.hip',v/'build/test_spmm',v/'matched_bench-build/matched_bench',wrapper/'matched_bench.hip',wrapper/'CMakeLists.txt',v/'matched_bench-build/CMakeFiles/matched_bench.dir/flags.make']:
        if path.is_symlink() or not path.is_file(): raise RuntimeError('Post-run identity path is not regular')
    flags=(v/'matched_bench-build/CMakeFiles/matched_bench.dir/flags.make').read_text()
    cm=(root/'reference/测试代码/CMakeLists.txt').read_text().replace('test_spmm','matched_bench')
    if (wrapper/'CMakeLists.txt').read_text()!=cm: raise RuntimeError('Post-run matched CMake differs from official recipe')
    post=dict(version=version,source_sha256=digest((code/'solution_template.hip').read_bytes()),
        official_sha256=digest((v/'build/test_spmm').read_bytes()),
        binary_sha256=digest((v/'matched_bench-build/matched_bench').read_bytes()),
        validator_sha256=digest((wrapper/'matched_bench.hip').read_bytes()),
        flags_sha256=digest(flags.encode()),
        compile_flags_sha256=digest(flags.replace(str(wrapper),'<MATCHED_SOURCE_DIR>').encode()),
        cmake_sha256=digest((wrapper/'CMakeLists.txt').read_bytes()),
        official_copies_identical=True,wrapper_links_identical=True)
    for key in ['version','source_sha256','official_sha256','binary_sha256','validator_sha256','flags_sha256','compile_flags_sha256','cmake_sha256']:
        if post[key]!=receipt[key]: raise RuntimeError('Post-run identity differs: '+version+' '+key)
    if flags!=receipt['flags']: raise RuntimeError('Post-run actual flags differ')
    print('FINAL_POST_IDENTITY '+json.dumps(post),flush=True)
post_fixtures=[]
for entry,path in zip(payload['cases'],datasets):
    if path.is_symlink() or not path.is_file(): raise RuntimeError('Post-run input is not regular')
    actual=digest(path.read_bytes())
    if actual!=entry['sha256']: raise RuntimeError('Post-run input changed')
    post_fixtures.append(dict(panel=entry['panel'],file=entry['file'],relative=entry['relative'],sha256=actual))
print('FINAL_POST_FIXTURES '+json.dumps(post_fixtures),flush=True)
if payload['freeze']:
    path=experiment/'acceptance-freeze.json'
    if path.is_symlink() or digest(path.read_bytes())!=payload['freeze']['sha256'] or path.read_bytes()!=base64.b64decode(payload['freeze']['content'],validate=True): raise RuntimeError('Post-run acceptance freeze changed')
    print('FINAL_POST_FREEZE '+json.dumps(dict(sha256=digest(path.read_bytes()),bytes_identical=True)),flush=True)
if validate_workspace(root)[1]!=ms: raise RuntimeError('Post-run protected reference changed')
print('FINAL_POST_PROTECTED '+json.dumps(dict(manifest_sha256=ms,unchanged=True)),flush=True)
print('QUALIFICATION_PASS',flush=True)
'''
    rc,folder=remote_call('qualification','python3 -c '+shlex.quote('payload = '+repr(payload)+'\n'+script))
    if rc:return rc
    # Explicit local post receipt supplements the actual remote post identities;
    # it does not claim any extra live device or Pod query.
    after=review.load_final_context()
    review.same(after['freeze_sha256'],context['freeze_sha256'],'local freeze after remote measurement')
    review.same(after['cases'],context['cases'],'local datasets after remote measurement')
    record=review.local_post_record(after)
    with (folder/'local-post-identity.json').open('x') as output:
        output.write(json.dumps(record,indent=2,allow_nan=False)+'\n')
    print('LOCAL_FROZEN_INPUT_POSTCHECK_PASS '+json.dumps(dict(freeze_sha256=after['freeze_sha256'],
        frozen_input_count=len(after['frozen']['inputs']),record=str(folder/'local-post-identity.json'))),flush=True)
    return 0


def load_final_reviewer():
    path=ROUND/'reviews/analyze_final.py'
    spec=importlib.util.spec_from_file_location('r5_frozen_final_context',path)
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    return module


def main():
    p=argparse.ArgumentParser(); sub=p.add_subparsers(dest='mode',required=True)
    b=sub.add_parser('build'); b.add_argument('versions',nargs='+')
    m=sub.add_parser('measure'); m.add_argument('versions',nargs='+'); m.add_argument('--panels',nargs='+',choices=['public','tuning','holdout'],required=True); m.add_argument('--rounds',type=int,default=6); m.add_argument('--iters',type=int,default=200); m.add_argument('--acceptance',action='store_true')
    a=p.parse_args()
    return build(a.versions) if a.mode=='build' else measure(a.versions,a.panels,a.rounds,a.iters,a.acceptance)
if __name__=='__main__': sys.exit(main())
