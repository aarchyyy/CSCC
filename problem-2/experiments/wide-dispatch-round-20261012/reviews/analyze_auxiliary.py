#!/usr/bin/env python3
"""Strict, CPU-only review of the frozen auxiliary build and measurement logs.

Usage: analyze_auxiliary.py MEASURE/run.log --build-log BUILD/run.log --out REVIEW.json
Both bundles must retain command.sh, command.json and exit-code.txt. No remote
commands are executed. Synthetic fixtures require --synthetic and a log marker.
These wall-clock scopes are supplementary and never enter the event metric.
This round's freeze, 22 exposed tuning inputs and 20 fresh holdout inputs must
exist and agree before build or measurement evidence is accepted. --preflight
checks those local prerequisites without executing or generating anything.
"""
import argparse
import ast
import base64
import hashlib
import json
import math
import re
import shlex
import statistics
import struct
import sys
import zlib
from pathlib import Path

ROUND = Path(__file__).resolve().parents[1]
P2 = ROUND.parents[1]
# Identities are loaded only from this round's complete acceptance freeze and
# manifests. Import and --help remain available before a freeze exists.
REMOTE_ROOT = None
REMOTE = None
FREEZE_SHA = None
PROTECTED_SHA = None
FROZEN_COMPILE_FLAGS_SHA = None
SOURCES = {}
VALIDATORS = {}
CASES = []
TARGETS = ('probe_cold_call', 'probe_dynamic_first')
POLICY = {}
# Original frozen dynamic_cases order: 16 N65 + 16 N777 + four N127
# frames, then these four N260 frames. nnz agrees with both saved suite logs.
FRAMES = [dict(frame=36+i, case='deep_dynamic_N260_'+str(i), M=9, K=43, N=260, nnz=n)
          for i,n in enumerate((0,341,16505,506))]
SELFTEST = 'PASS checker_selftest: correct/global-tolerance accepted; wrong/NaN/Inf/unwritten/both-guards rejected'
SYNTHETIC = 'SYNTHETIC_AUXILIARY_EVIDENCE no_GPU=1 fabricated_timings=1'
SSH_PREAMBLE = (
    '** WARNING: connection is not using a post-quantum key exchange algorithm.',
    '** This session may be vulnerable to "store now, decrypt later" attacks.',
    '** The server may need to be upgraded. See https://openssh.com/pq.html',
)


class Rejected(ValueError):
    pass


def require(condition, message):
    if not condition:
        raise Rejected(message)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def same(got, expected, label):
    # json equality alone treats 0 == False and 1 == True as equal.
    require(json.dumps(got, sort_keys=True, allow_nan=False) ==
            json.dumps(expected, sort_keys=True, allow_nan=False), label+' differs')


def keys(obj, names, label):
    require(isinstance(obj, dict) and set(obj) == set(names), label+' field inventory differs')


def number(value, label, positive=False):
    require(type(value) in (int, float) and math.isfinite(value), label+' is nonfinite/non-numeric')
    require(value > 0 if positive else value >= 0, label+' is outside its range')
    return value


def strict_json(text):
    def hook(pairs):
        out = {}
        for key,value in pairs:
            require(key not in out, 'duplicate JSON field '+key)
            out[key] = value
        return out
    def constant(value):
        raise Rejected('nonfinite JSON constant '+value)
    def real(value):
        result = float(value)
        require(math.isfinite(result),'nonfinite JSON number '+value)
        return result
    return json.loads(text, object_pairs_hook=hook, parse_constant=constant,parse_float=real)


def literal_assignment(path, name):
    nodes = ast.walk(ast.parse(path.read_text()))
    found = [n.value for n in nodes if isinstance(n, ast.Assign) and
             any(isinstance(t, ast.Name) and t.id == name for t in n.targets)]
    require(len(found) == 1, 'cannot bind script assignment '+name)
    return found[0]


def string_expr(node, environment):
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return node.value
    if isinstance(node, ast.Name):
        require(node.id in environment, 'unknown script dependency '+node.id)
        return environment[node.id]
    if isinstance(node, ast.Attribute) and isinstance(node.value,ast.Name) and node.value.id == 'ROUND' and node.attr == 'name':
        return ROUND.name
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
        return string_expr(node.left, environment) + string_expr(node.right, environment)
    raise Rejected('nonliteral script dependency')


def trusted_script():
    library = string_expr(literal_assignment(P2/'tools/new-account/p2_new_common.py', 'REMOTE_LIBRARY'), {})
    setup = string_expr(literal_assignment(ROUND/'tools/research_new.py', 'REMOTE_SETUP'), {'REMOTE_LIBRARY':library})
    return string_expr(literal_assignment(ROUND/'tools/auxiliary_new.py', 'script'), {'REMOTE_SETUP':setup})


def hash_value(value):
    return isinstance(value,str) and re.fullmatch('[0-9a-f]{64}',value) is not None


def safe_local(root, relative):
    path = Path(relative)
    require(isinstance(relative,str) and relative and not path.is_absolute() and '..' not in path.parts and '\\' not in relative,
            'unsafe local relative path')
    result = root/path
    require(result.is_file() and not result.is_symlink() and result.resolve() == result,
            'missing/nonordinary local file '+str(result))
    return result


def unique_files(entries, label):
    require(isinstance(entries,list),label+' is not a list')
    result = {}
    for entry in entries:
        name = entry['file']
        require(isinstance(name,str) and Path(name).name == name and name.endswith('.bin') and name not in result,
                label+' duplicate/unsafe file')
        require(hash_value(entry['sha256']),label+' invalid content SHA')
        result[name] = entry
    return result


def dataset(path, entry):
    raw = path.read_bytes()
    require(sha(raw) == entry['sha256'],'local dataset content differs '+path.name)
    require(len(raw) >= 40,'truncated dataset header '+path.name)
    magic,version,M,K,N,nnz = struct.unpack('<IIqqqq',raw[:40])
    require(magic == 0x5053534e and version == 1 and min(M,K,N,nnz) >= 0,'invalid dataset header '+path.name)
    require(len(raw) == 40+4*(M+1)+8*nnz+4*K*N,'dataset length/header mismatch '+path.name)
    for key,value in zip(('M','K','N','nnz'),(M,K,N,nnz)):
        if key in entry: require(type(entry[key]) is int and entry[key] == value,'dataset metadata/header mismatch '+key)
    return (M,K,N,nnz)


def load_policy():
    """Fail closed until this round's real freeze and all 20 fresh inputs exist.

    This reads already-generated bytes only. It never imports a generator,
    creates a freeze, generates an input or executes the measured commands.
    """
    global REMOTE_ROOT,REMOTE,FREEZE_SHA,PROTECTED_SHA,FROZEN_COMPILE_FLAGS_SHA,SOURCES,VALIDATORS,CASES,POLICY
    freeze_path = ROUND/'acceptance-freeze.json'
    require(freeze_path.is_file() and not freeze_path.is_symlink(),'missing current-round acceptance-freeze.json; acceptance evidence is incomplete')
    raw = freeze_path.read_bytes(); freeze = strict_json(raw); freeze_sha = sha(raw)
    require(freeze.get('frozen') is True,'current-round freeze is not frozen')
    sources = freeze.get('candidates')
    require(isinstance(sources,dict) and len(sources) == 2 and list(sources)[0] == 'current_control','freeze must order control then exactly one candidate')
    require(all(re.fullmatch('[A-Za-z0-9_]+',v) and hash_value(s) for v,s in sources.items()),'invalid frozen source identity')
    protocol = freeze.get('protocol',{})
    same({k:protocol.get(k) for k in ('pairs','iters','panels','mode')},
         dict(pairs=6,iters=200,panels=['public','holdout'],mode='matched_ns_only_event_v1'),'frozen final protocol')
    for field in ('compile_flags_sha256','matched_cmake_sha256','validator_sha256','protected_reference_sha256','fixture_spec_sha256'):
        require(hash_value(freeze.get(field)),'missing/invalid frozen '+field)
    for field in ('binaries','flags_sha256'):
        require(isinstance(freeze.get(field),dict) and set(freeze[field]) == set(sources) and
                all(hash_value(x) for x in freeze[field].values()),'missing/incomplete frozen '+field)
    if 'round' in freeze: require(freeze['round'] == ROUND.name,'freeze belongs to a different round')
    same(freeze.get('fixture_counts'),dict(public=6,tuning_exposed=22,fresh_holdout=20),'frozen fixture counts')
    additional = freeze.get('additional_frozen_files')
    required_validation = {'validation/'+name for name in
        ('matched_bench.hip','probe_cold_call.hip','probe_dynamic_first.hip','stage3_validate.hip','fresh_design_data.py')}
    require(isinstance(additional,dict) and required_validation <= set(additional),'missing frozen auxiliary/validation input identities')
    for relative,digest in additional.items():
        require(relative.startswith('validation/') and hash_value(digest),'invalid additional frozen validation identity')
        require(sha(safe_local(ROUND,relative).read_bytes()) == digest,'additional frozen validation input changed '+relative)
    for version,digest in sources.items():
        relative = 'control/solution_template.hip' if version == 'current_control' else 'candidates/'+version+'.hip'
        require(sha(safe_local(ROUND,relative).read_bytes()) == digest,'current source differs from freeze '+version)
    require(sha(safe_local(ROUND,'validation/matched_bench.hip').read_bytes()) == freeze['validator_sha256'],'matched validator differs from freeze')

    common = P2/'tools/new-account/p2_new_common.py'
    root = string_expr(literal_assignment(common,'CONTAINER_WORKSPACE'),{})
    remote = string_expr(literal_assignment(ROUND/'tools/research_new.py','REMOTE'),{})
    require(remote == root+'/experiments/'+ROUND.name,'remote path does not name this isolated round')
    reference = strict_json(safe_local(ROUND,'reference-manifest.json').read_bytes())
    migration_rel = string_expr(literal_assignment(common,'MANIFEST_REL'),{})
    migration = safe_local(P2.parent,migration_rel).read_bytes()
    protected_sha = sha(migration)
    require(reference['manifest_sha256'] == protected_sha == freeze['protected_reference_sha256'],'protected reference identity differs')
    same(reference['manifest'],strict_json(migration),'round reference manifest')
    for entry in reference['manifest']['local_protected']:
        require(sha(safe_local(P2.parent,entry['path']).read_bytes()) == entry['sha256'],'local protected input changed')
    ref_entries = reference['manifest']['files']
    require(len({x['path'] for x in ref_entries}) == len(ref_entries),'duplicate protected reference path')
    ref = {x['path']:x for x in ref_entries}
    cmake = safe_local(P2,'第二题/测试代码/CMakeLists.txt').read_text().replace('test_spmm','matched_bench')
    require(sha(cmake.encode()) == freeze['matched_cmake_sha256'],'frozen matched CMake differs from protected recipe')

    spec_raw = safe_local(ROUND,'data/design-specifications.json').read_bytes(); specs = strict_json(spec_raw)
    spec_sha = sha(spec_raw)
    require(spec_sha == freeze['fixture_spec_sha256'],'specifications differ from freeze')
    generator_sha = sha(safe_local(ROUND,'validation/fresh_design_data.py').read_bytes())
    require(specs['generator_sha256'] == generator_sha,'data generator/specification identity differs')
    spec_panels = {panel:{x['file']:x for x in specs['cases'] if x['panel'] == panel} for panel in ('tuning','holdout')}
    require(len(specs['cases']) == sum(len(x) for x in spec_panels.values()),'duplicate/unknown specification panel')
    require(len(spec_panels['tuning']) == 22 and len(spec_panels['holdout']) == 20,'this round requires 22 exposed tuning and 20 fresh holdout specifications')
    manifests = {}; actual_shapes = {}
    for panel in ('tuning','holdout'):
        manifest = strict_json(safe_local(ROUND,'data/'+panel+'/manifest.json').read_bytes())
        require(manifest['panel'] == panel and manifest['data_only'] is True,'wrong data manifest scope')
        require(manifest['frozen_specifications_sha256'] == spec_sha and manifest['generator_sha256'] == generator_sha,'data manifest/specification/generator mismatch')
        require(manifest['baseline_source_sha256'] == sources['current_control'],'data manifest control identity differs')
        entries = unique_files(manifest['cases'],panel)
        require(set(entries) == set(spec_panels[panel]),'manifest specification inventory differs '+panel)
        for name,entry in entries.items():
            spec = spec_panels[panel][name]
            require(entry['panel'] == panel,'incorrect case panel '+name)
            same({k:entry[k] for k in ('M','K','N','seed','columns_seed','values_seed','dense_seed','pattern','parameters')},
                 {k:spec[k] for k in ('M','K','N','seed','columns_seed','values_seed','dense_seed','pattern','parameters')},'manifest case specification '+name)
            actual_shapes[(panel,name)] = dataset(safe_local(ROUND,'data/'+panel+'/'+name),entry)
        if panel == 'holdout':
            same(manifest.get('acceptance_freeze'),dict(file=freeze_path.name,sha256=freeze_sha,declaration=freeze),
                 'fresh holdout acceptance receipt/full declaration')
        manifests[panel] = entries
    tuning_hashes = {x['sha256'] for x in manifests['tuning'].values()}
    reference_hashes = {x['sha256'] for x in ref_entries if x['path'].endswith('.bin')}
    holdout_hashes = [x['sha256'] for x in manifests['holdout'].values()]
    require(len(set(holdout_hashes)) == 20 and not set(holdout_hashes)&(tuning_hashes|reference_hashes),
            'fresh holdout contains duplicate or exposed/reference input bytes')
    for seed in ('seed','columns_seed','values_seed','dense_seed'):
        require(not {x[seed] for x in manifests['holdout'].values()} & {x[seed] for x in manifests['tuning'].values()},
                'fresh holdout reuses exposed '+seed)

    cases = []
    # These three names are the current auxiliary tool's selectors, not old
    # input identities. Both SHA and shape come from the current manifests.
    for name in ('misaligned_250x130x40_d30.bin','uniform_2048x2048x512_d10.bin'):
        entry = ref['reference/数据集/'+name]
        shape = dataset(safe_local(P2,'第二题/数据集/'+name),entry)
        cases.append(dict(file=name,relative=entry['path'],sha256=entry['sha256'],shape=shape))
    name = 'dh01_n1027_isolated24773.bin'; entry = manifests['holdout'][name]
    cases.append(dict(file=name,relative='experiments/'+ROUND.name+'/data/holdout/'+name,
                      sha256=entry['sha256'],shape=actual_shapes[('holdout',name)]))
    validators = {}; entries = []
    for name in ('probe_cold_call.hip','probe_dynamic_first.hip','stage3_validate.hip'):
        data = safe_local(ROUND,'validation/'+name).read_bytes(); digest = sha(data)
        validators[name] = digest
        entries.append(dict(name=name,sha256=digest,content=base64.b64encode(data).decode()))
    REMOTE_ROOT,REMOTE,FREEZE_SHA,PROTECTED_SHA = root,remote,freeze_sha,protected_sha
    FROZEN_COMPILE_FLAGS_SHA = freeze['compile_flags_sha256']
    SOURCES,VALIDATORS,CASES = sources,validators,cases
    POLICY = dict(pairs=protocol['pairs'],validator_entries=entries,holdout_cases=20,tuning_cases=22,
                  fresh_hashes_disjoint=True,freeze=freeze,fixture_spec_sha256=spec_sha)
    return POLICY


def expected_payload(mode):
    if not POLICY: load_policy()
    require(sha((ROUND/'acceptance-freeze.json').read_bytes()) == FREEZE_SHA,'current freeze changed during review')
    return dict(remote=REMOTE,manifest_sha256=PROTECTED_SHA,versions=list(SOURCES),sources=SOURCES,
                validators=POLICY['validator_entries'],mode=mode,
                cases=[{k:c[k] for k in ('file','relative','sha256')} for c in CASES],
                pairs=POLICY['pairs'],freeze_sha256=FREEZE_SHA)


def bundle(path, mode, synthetic=False, exit_path=None):
    path = Path(path).resolve()
    folder = path.parent
    exit_path = Path(exit_path).resolve() if exit_path else folder/'exit-code.txt'
    exit_text = exit_path.read_text().strip()
    require(re.fullmatch(r'-?\d+', exit_text) is not None, 'invalid outer exit-code file')
    require(int(exit_text) == 0, mode+' outer process exit is '+exit_text)
    command = (folder/'command.sh').read_text().rstrip('\n')
    parts = shlex.split(command)
    require(len(parts) == 3 and parts[:2] == ['python3','-c'], 'wrong command.sh invocation')
    payload_line, script = parts[2].split('\n', 1)
    tree = ast.parse(payload_line)
    require(len(tree.body) == 1 and isinstance(tree.body[0], ast.Assign) and
            len(tree.body[0].targets) == 1 and isinstance(tree.body[0].targets[0], ast.Name) and
            tree.body[0].targets[0].id == 'payload', 'command payload missing')
    payload = ast.literal_eval(tree.body[0].value)
    same(payload, expected_payload(mode), mode+' command payload')
    require(script == trusted_script(), mode+' command script differs from current auxiliary tool')
    invocation = command
    if len(command) > 40000:
        packed = base64.b64encode(zlib.compress(parts[2].encode(),9)).decode()
        shell_script = 'import base64,zlib; exec(zlib.decompress(base64.b64decode('+repr(packed)+')).decode())'
        invocation = 'python3 -c '+shlex.quote(shell_script)
    command_json = strict_json((folder/'command.json').read_text())
    same(command_json, dict(runner=str(P2/'tools/new-account/dcu-run-new'), command=invocation), mode+' runner command')
    raw = path.read_bytes()
    require(b'\0' not in raw, 'NUL in raw log')
    lines = raw.decode('utf-8').splitlines()
    marked = SYNTHETIC in lines
    require(marked == synthetic, 'synthetic marker requires --synthetic; --synthetic requires marker')
    if synthetic:
        require(lines.count(SYNTHETIC) == 1 and lines[0] == SYNTHETIC, 'misplaced/duplicate synthetic marker')
        lines = lines[1:]
    if tuple(lines[:3]) == SSH_PREAMBLE:
        lines = lines[3:]
    require(not any('SYNTHETIC' in line for line in lines), 'unexpected synthetic marker')
    return dict(path=str(path), log_sha256=sha(raw), outer_exit_code=0,
                command_sha256=sha(command.encode()), command_json_sha256=sha((folder/'command.json').read_bytes()),
                exit_file=str(exit_path), exit_file_sha256=sha(exit_path.read_bytes()), payload=payload, lines=lines)


def validate_receipt(receipt, version, target):
    fields = ('version','target','source_sha256','binary_sha256','validator_sha256','stage3_sha256',
              'flags','flags_sha256','compile_flags_sha256')
    keys(receipt, fields, 'build receipt')
    require(receipt['version'] == version and receipt['target'] == target, 'wrong receipt identity')
    require(receipt['source_sha256'] == SOURCES[version], 'wrong receipt source')
    require(receipt['validator_sha256'] == VALIDATORS[target+'.hip'], 'wrong receipt validator')
    require(receipt['stage3_sha256'] == VALIDATORS['stage3_validate.hip'], 'wrong stage3 receipt')
    require(isinstance(receipt['binary_sha256'],str) and re.fullmatch('[0-9a-f]{64}',receipt['binary_sha256']), 'invalid ELF receipt')
    flags = receipt['flags']
    require(isinstance(flags,str) and flags.strip(), 'missing actual compiler flags')
    wrapper = REMOTE+'/versions/'+version+'/'+target+'-src'
    require(wrapper in flags, 'actual compiler flags do not name the expected wrapper')
    require(receipt['flags_sha256'] == sha(flags.encode()), 'flags hash does not bind actual text')
    require(receipt['compile_flags_sha256'] == sha(flags.replace(wrapper,'<PROBE_SOURCE_DIR>').encode()), 'normalized flags hash differs')
    require(sha(flags.replace(wrapper,'<MATCHED_SOURCE_DIR>').encode()) == FROZEN_COMPILE_FLAGS_SHA,
            'actual auxiliary flags differ from frozen common compiler configuration')
    require('-O3' in flags and '--offload-arch=gfx906' in flags, 'unexpected optimization/target flags')
    require(not any(x in flags for x in ('--use_fast_math','-ffast-math','-Ofast','-fassociative-math',
                '-funsafe-math-optimizations','-fno-signed-zeros','-ffinite-math-only')), 'unexpected unsafe math flags')


def build_receipts(evidence):
    records = []
    passed = 0
    for line in evidence['lines']:
        if line.startswith('COMMAND '):
            records.append(('COMMAND', strict_json(line[8:])))
        elif line.startswith('AUX_BUILD_RECEIPT '):
            records.append(('AUX_BUILD_RECEIPT', strict_json(line[18:])))
        elif line.startswith('AUX_POSTCHECK '):
            records.append(('AUX_POSTCHECK', strict_json(line[14:])))
        elif line == 'AUXILIARY_PASS build':
            records.append(('AUXILIARY_PASS','build')); passed += 1
        else:
            require(not re.search(r'\b(?:Traceback|FAIL|ERROR|Error|error:)\b|^AUX|^FIRST_|^COLD_|^STEADY_|^WARMUP_',line), 'unexpected failure/protocol line in build log')
    expected = []
    receipts = {}
    for version in SOURCES:
        for target in TARGETS:
            wrapper = REMOTE+'/versions/'+version+'/'+target+'-src'
            build = REMOTE+'/versions/'+version+'/'+target+'-build'
            expected.extend([('COMMAND',['cmake','-S',wrapper,'-B',build]),
                             ('COMMAND',['cmake','--build',build,'-j2'])])
            require(len(records) > len(expected), 'missing build receipt')
            tag,receipt = records[len(expected)]
            require(tag == 'AUX_BUILD_RECEIPT', 'build receipt order differs')
            validate_receipt(receipt,version,target)
            receipts[(version,target)] = receipt
            expected.append((tag,receipt))
    expected.append(('AUX_POSTCHECK', expected_postcheck(receipts,'build')))
    expected.append(('AUXILIARY_PASS','build'))
    same(records,expected,'build command/receipt inventory')
    require(passed == 1, 'missing/duplicate build postcheck marker')
    for target in TARGETS:
        require(len({receipts[(v,target)]['compile_flags_sha256'] for v in SOURCES}) == 1, 'unmatched auxiliary compile flags')
    return receipts


def expected_postcheck(receipts, mode):
    fields = ('version','target','source_sha256','binary_sha256','validator_sha256','stage3_sha256','flags_sha256')
    return dict(mode=mode,freeze_sha256=FREEZE_SHA,reference_manifest_sha256=PROTECTED_SHA,
                receipts=[{k:receipts[(version,target)][k] for k in fields}
                          for version in SOURCES for target in TARGETS],
                cases=[{k:c[k] for k in ('file','relative','sha256')} for c in CASES] if mode == 'measure' else [])


class Cursor:
    def __init__(self, lines):
        self.lines = lines
        self.index = 0

    def line(self):
        require(self.index < len(self.lines), 'truncated process inventory')
        line = self.lines[self.index]; self.index += 1
        return line

    def exact(self, expected):
        require(self.line() == expected, 'unexpected line at '+str(self.index)+'; expected '+expected[:70])

    def json(self, tag):
        line = self.line()
        require(line.startswith(tag+' '), 'wrong/missing '+tag+' at line '+str(self.index))
        return strict_json(line[len(tag)+1:])

    def kv(self, tag):
        line = self.line()
        require(line.startswith(tag+' '), 'wrong/missing '+tag+' at line '+str(self.index))
        result = {}
        for item in line[len(tag)+1:].split():
            require(item.count('=') == 1, 'malformed '+tag+' field')
            key,value = item.split('=')
            require(key not in result, 'duplicate '+tag+' field '+key)
            result[key] = value
        return result


def close(got, expected, label):
    number(got,label)
    require(math.isclose(got,expected,rel_tol=2e-12,abs_tol=1e-9), label+' does not match raw observations')


def call_record(cursor, tag, iteration, reference_metrics):
    record = cursor.json(tag)
    keys(record, ('iteration','call_wait_us','finite','guards','max_abs_error','reference_inf','tolerance'),tag)
    require(type(record['iteration']) is int and record['iteration'] == iteration, 'duplicate/out-of-order '+tag+' iteration')
    require(record['finite'] is True and record['guards'] is True, tag+' finite/guard failure')
    duration = number(record['call_wait_us'],tag+' duration',positive=True)
    error = number(record['max_abs_error'],tag+' error')
    norm = number(record['reference_inf'],tag+' norm')
    tolerance = number(record['tolerance'],tag+' tolerance',positive=True)
    close(tolerance,1e-3+1e-4*norm,tag+' global tolerance')
    observed = dict(reference_inf=norm,tolerance=tolerance)
    if not reference_metrics:
        reference_metrics.update(observed)
    else:
        same(observed,reference_metrics,tag+' immutable CPU-reference norm/tolerance')
    require(error <= tolerance, tag+' correctness failed')
    return duration


def cold_process(cursor, case):
    path = REMOTE_ROOT+'/'+case['relative']
    prep = cursor.json('COLD_PREPARATION')
    fields = ('file','M','K','N','nnz','host_load_and_reference_us','runtime_and_stream_init_us',
              'device_allocation_us','external_H2D_and_dirty_C_us','warmup','steady_iterations',
              'nondefault_nonblocking_stream','no_prior_operator_launch')
    keys(prep,fields,'cold preparation')
    same({k:prep[k] for k in ('file','M','K','N','nnz','warmup','steady_iterations','nondefault_nonblocking_stream','no_prior_operator_launch')},
         dict(file=path,**dict(zip(('M','K','N','nnz'),case['shape'])),warmup=5,steady_iterations=200,
              nondefault_nonblocking_stream=True,no_prior_operator_launch=True),'cold requested-stream/first-call protocol')
    for field in ('host_load_and_reference_us','runtime_and_stream_init_us','device_allocation_us','external_H2D_and_dirty_C_us'):
        number(prep[field],field)
    reference_metrics = {}
    first = call_record(cursor,'FIRST_CALL',0,reference_metrics)
    for i in range(5): call_record(cursor,'WARMUP_CALL',i,reference_metrics)
    steady = [call_record(cursor,'STEADY_CALL',i,reference_metrics) for i in range(200)]
    summary = cursor.json('COLD_SUMMARY')
    keys(summary,('file','first_call_wait_us','steady_median_call_wait_us','steady_mean_call_wait_us',
                  'steady_min_call_wait_us','steady_max_call_wait_us','validated_calls','pass'),'cold summary')
    same({k:summary[k] for k in ('file','validated_calls','pass')},dict(file=path,validated_calls=206,**{'pass':True}),'cold post-validation summary')
    for field,value in [('first_call_wait_us',first),('steady_median_call_wait_us',statistics.median(steady)),
                        ('steady_mean_call_wait_us',sum(steady)/200),('steady_min_call_wait_us',min(steady)),
                        ('steady_max_call_wait_us',max(steady))]: close(summary[field],value,field)
    return dict(first_call_wall_us=first, steady_serial_median_wall_us=statistics.median(steady),
                validated_calls=206, reference_metrics=reference_metrics,preparation_outside_scope=prep)


def dynamic_process(cursor):
    cursor.exact(SELFTEST)
    protocol = cursor.kv('FIRST_DYNAMIC_PROTOCOL')
    same(protocol,dict(source_frames='56',selected_frames='4',repeats='200',warmup='5',source_order='frozen_original',
                       allocation_capacities='all56',nondefault_nonblocking_stream='1',
                       scope='first_ns_spmm_plus_passed_stream_wait_after_external_upload_poison_sync',
                       no_HIP_events='1',external_prepare_and_validation_outside='1'),'dynamic requested-stream/scope protocol')
    for frame in FRAMES:
        same(cursor.kv('FIRST_DYNAMIC_FRAME'),{k:str(v) for k,v in frame.items()},'dynamic frame inventory')
    same(cursor.kv('FIRST_DYNAMIC_WARMUP'),dict(frame='36',calls='5',finite='1',guards='1',reference='1'),'dynamic warmup checks')
    times = {f['case']:[] for f in FRAMES}
    tolerances = {}
    for repeat in range(200):
        for frame in FRAMES:
            row = cursor.kv('FIRST_DYNAMIC')
            keys(row,('repeat','frame','case','nnz','call_wait_us','finite','guards','max_error','tolerance'),'dynamic observation')
            same({k:row[k] for k in ('repeat','frame','case','nnz','finite','guards')},
                 dict(repeat=str(repeat),frame=str(frame['frame']),case=frame['case'],nnz=str(frame['nnz']),finite='1',guards='1'),
                 'dynamic repeat/frame/case/guard inventory')
            duration = number(float(row['call_wait_us']),'dynamic duration',positive=True)
            error = number(float(row['max_error']),'dynamic error')
            tolerance = number(float(row['tolerance']),'dynamic tolerance',positive=True)
            require(tolerance >= 1e-3 and error <= tolerance, 'dynamic correctness failed')
            if frame['nnz'] == 0:
                require(tolerance == 1e-3, 'zero-nnz dynamic CPU reference requires tolerance 0.001')
            if frame['case'] in tolerances:
                require(tolerances[frame['case']] == tolerance, 'dynamic immutable per-frame tolerance differs')
            else:
                tolerances[frame['case']] = tolerance
            times[frame['case']].append(duration)
    same(cursor.kv('FIRST_DYNAMIC_PASS'),dict(selected_frames='4',repeats='200',measured_calls='800',finite='1',guards='1',reference='1',no_dropped_observations='1'),'dynamic postcheck')
    return {case:dict(first_after_update_median_wall_us=statistics.median(values),
                      min_wall_us=min(values),max_wall_us=max(values),measured_calls=len(values),
                      reference_tolerance=tolerances[case]) for case,values in times.items()}


def paired_scope(processes, metric, case_names, scope):
    per_case = []
    for case in case_names:
        pairs = []
        for pair in range(6):
            base = processes[(pair,list(SOURCES)[0],case)][metric]
            candidate = processes[(pair,list(SOURCES)[1],case)][metric]
            ratio = base/candidate
            number(ratio,'derived paired ratio',positive=True)
            delay = candidate/base-1
            require(math.isfinite(delay), 'derived candidate delay fraction is nonfinite')
            pairs.append(dict(pair=pair,order='AB' if pair%2 == 0 else 'BA',control_wall_us=base,
                              candidate_wall_us=candidate,control_over_candidate_ratio=ratio,
                              candidate_delay_fraction=delay))
        ratios = [p['control_over_candidate_ratio'] for p in pairs]
        median_ratio = number(statistics.median(ratios),'derived median of paired ratios',positive=True)
        per_case.append(dict(case=case,median_of_six_paired_ratios=median_ratio,
                             pairs=pairs,delay_over_10_percent_pairs=[p['pair'] for p in pairs if p['candidate_delay_fraction'] > .1]))
    gm = math.exp(sum(math.log(c['median_of_six_paired_ratios']) for c in per_case)/len(per_case))
    number(gm,'derived equal-case geometric mean',positive=True)
    per_pair = [dict(pair=pair,order='AB' if pair%2 == 0 else 'BA',
                     equal_case_geometric_mean=math.exp(sum(math.log(case['pairs'][pair]['control_over_candidate_ratio'])
                                                           for case in per_case)/len(per_case))) for pair in range(6)]
    for pair in per_pair: number(pair['equal_case_geometric_mean'],'derived per-pair geometric mean',positive=True)
    return dict(scope=scope,aggregation='median of six paired process-level ratios per case; equal-case geometric mean',
                equal_case_geometric_mean=gm,per_case=per_case,per_pair=per_pair)


def analyze(measure, build, synthetic=False, exit_file=None, build_exit_file=None):
    load_policy()
    build_evidence = bundle(build,'build',synthetic,build_exit_file)
    receipts = build_receipts(build_evidence)
    evidence = bundle(measure,'measure',synthetic,exit_file)
    cursor = Cursor(evidence['lines'])
    for version in SOURCES:
        for target in TARGETS:
            same(cursor.json('AUX_BUILD_RECEIPT'),receipts[(version,target)],'measure/build ELF receipt binding')
    same(cursor.json('AUX_PLAN'),evidence['payload'],'measurement plan/command binding')
    cold = {}; dynamic = {}; inventory = []; reference_metrics = {}; reference_tolerances = {}
    for pair in range(6):
        order = list(SOURCES) if pair%2 == 0 else list(reversed(SOURCES))
        for position,version in enumerate(order):
            for target in TARGETS:
                for case in CASES if target == 'probe_cold_call' else [None]:
                    filename = case['file'] if case else None
                    begin = dict(pair=pair,order=position,version=version,target=target,file=filename,receipt=receipts[(version,target)])
                    same(cursor.json('AUX_PROCESS_BEGIN'),begin,'six-pair ABBA process inventory')
                    args = ['timeout','600',REMOTE+'/versions/'+version+'/'+target+'-build/'+target]
                    if case: args.append(REMOTE_ROOT+'/'+case['relative'])
                    same(cursor.json('COMMAND'),args,'probe execution command')
                    if case:
                        result = cold_process(cursor,case)
                        if filename in reference_metrics:
                            same(result['reference_metrics'],reference_metrics[filename],'cold per-case CPU reference across process/version/pair')
                        else:
                            reference_metrics[filename] = result['reference_metrics']
                        cold[(pair,version,filename)] = result
                    else:
                        for name,record in dynamic_process(cursor).items():
                            if name in reference_tolerances:
                                require(record['reference_tolerance'] == reference_tolerances[name],
                                        'dynamic per-frame CPU tolerance across process/version/pair differs')
                            else:
                                reference_tolerances[name] = record['reference_tolerance']
                            dynamic[(pair,version,name)] = record
                    same(cursor.json('AUX_PROCESS_END'),dict(pair=pair,version=version,target=target,file=filename,exit_code=0),'process exit/postcheck')
                    inventory.append(dict(pair=pair,order=position,version=version,target=target,file=filename,exit_code=0))
    same(cursor.json('AUX_POSTCHECK'),expected_postcheck(receipts,'measure'),'source/validator/ELF/flags/input/protected postcheck')
    cursor.exact('AUXILIARY_PASS measure')
    require(cursor.index == len(cursor.lines),'trailing/duplicate records after postchecks')
    require(sha((ROUND/'acceptance-freeze.json').read_bytes()) == FREEZE_SHA,'freeze changed during review')
    cold_cases = [c['file'] for c in CASES]
    return dict(schema='frozen_auxiliary_independent_review_v1',parser_pass=True,
                evidence_kind='synthetic_no_GPU' if synthetic else 'saved_runner_logs',
                actual_GPU_validation_claim=False if synthetic else 'Only complete supplied runner logs reviewed; current runtime qualification remains separate.',
                event_primary_metric_included=False,source_sha256=SOURCES,freeze_sha256=FREEZE_SHA,
                frozen_acceptance_policy=POLICY['freeze'].get('acceptance'),
                auxiliary_tool_sha256=sha((ROUND/'tools/auxiliary_new.py').read_bytes()),
                frozen_common_compile_flags_sha256=FROZEN_COMPILE_FLAGS_SHA,
                freshness=dict(tuning_cases=POLICY['tuning_cases'],fresh_holdout_cases=POLICY['holdout_cases'],
                               content_hashes_disjoint_from_tuning_and_reference=POLICY['fresh_hashes_disjoint'],
                               fixture_spec_sha256=POLICY['fixture_spec_sha256']),
                command_script_sha256=sha(trusted_script().encode()),
                runtime_gate_reviewed=False,final_acceptance_decision=False,
                validator_sha256=VALIDATORS,build_receipts=list(receipts.values()),
                measure_evidence={k:v for k,v in evidence.items() if k not in ('lines','payload')},
                build_evidence={k:v for k,v in build_evidence.items() if k not in ('lines','payload')},
                inventory=dict(pairs=6,processes=48,cold_processes=36,dynamic_processes=12,
                               cold_validated_calls=7416,dynamic_measured_validated_calls=9600,entries=inventory),
                cold_first_call_wall=paired_scope(cold,'first_call_wall_us',cold_cases,
                    'fresh-process first ns_spmm plus requested nondefault stream wait; loading/init/allocation/upload/validation outside'),
                steady_serial_wall=paired_scope(cold,'steady_serial_median_wall_us',cold_cases,
                    'median of 200 serial ns_spmm plus requested-stream waits after first call and 5 warmups; external poison/copy/checks outside'),
                dynamic_first_after_update_wall=paired_scope(dynamic,'first_after_update_median_wall_us',[f['case'] for f in FRAMES],
                    'same addresses; first ns_spmm plus requested-stream wait after each external upload/poison/sync; 200 observations per frame; no HIP events'),
                postcheck_evidence=dict(process_checks='Every cold/dynamic observation, final probe summary/pass and process exit checked.',
                    input_and_protected_manifest_checks='Unique AUX_POSTCHECK binds actual re-read source, validator, stage3, ELF, flags, three inputs and protected workspace manifest to the pre-run receipts.',
                    requested_stream='Bound validator source plus explicit nondefault_nonblocking_stream protocol; functional stream dependency validation is a separate stage3 gate.'),
                protocol_gaps=[
                    'Auxiliary ELF hashes are not in acceptance-freeze.json; this review pins them to the separate successful build bundle and identical measure receipts.',
                    'Dynamic observations omit reference_inf; the bound stage3 validator checks its original tolerance, while the parser checks finite error <= emitted tolerance.',
                    'These diagnostics synchronize the passed stream but do not replace the adversarial stage3 requested-stream dependency gate.',
                    'Regression disposition follows the current freeze acceptance policy; auxiliary wall ratios remain separate from the event primary metric.',
                    'AUX_POSTCHECK.freeze_sha256 echoes the bound payload identity; it is not a remote re-read of acceptance-freeze.json.',
                ])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('log',type=Path,nargs='?')
    parser.add_argument('--build-log',type=Path)
    parser.add_argument('--exit-file',type=Path)
    parser.add_argument('--build-exit-file',type=Path)
    parser.add_argument('--synthetic',action='store_true',help='Only explicitly marked fabricated CPU fixtures.')
    parser.add_argument('--preflight',action='store_true',help='Read-only check of the current freeze/manifests; never a GPU acceptance.')
    parser.add_argument('--out',type=Path)
    args = parser.parse_args()
    if not args.preflight and (args.log is None or args.build_log is None):
        parser.error('measurement log and --build-log are required unless --preflight is used')
    try:
        if args.preflight:
            load_policy()
            result = dict(schema='frozen_auxiliary_independent_review_v1',parser_pass=True,
                          preflight_only=True,actual_GPU_validation_claim=False,freeze_sha256=FREEZE_SHA,
                          source_sha256=SOURCES,auxiliary_cases=[{k:c[k] for k in ('file','relative','sha256')} for c in CASES],
                          fresh_holdout_cases=POLICY['holdout_cases'],tuning_cases=POLICY['tuning_cases'])
        else:
            result = analyze(args.log,args.build_log,args.synthetic,args.exit_file,args.build_exit_file)
    except (Rejected,OSError,ValueError,KeyError,TypeError,IndexError,SyntaxError,OverflowError) as error:
        result = dict(schema='frozen_auxiliary_independent_review_v1',parser_pass=False,
                      evidence_kind='synthetic_no_GPU' if args.synthetic else 'incomplete_or_rejected_runner_logs',
                      actual_GPU_validation_claim=False,error=str(error))
    output = json.dumps(result,ensure_ascii=False,indent=2,allow_nan=False)+'\n'
    if args.out: args.out.write_text(output)
    print(output,end='')
    return 0 if result['parser_pass'] else 1


if __name__ == '__main__':
    sys.exit(main())
