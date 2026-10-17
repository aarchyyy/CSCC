#!/usr/bin/env python3
"""Read-only R5 screening log audit; two AB/BA pairs x200, public6+tuning90.
No remote execution and no final-acceptance/promotion claim. Example:
  analyze_screen.py MEASURE/run.log --build-log BUILD/run.log --out REVIEW.json
"""
import argparse, ast, base64, hashlib, json, math, re, shlex, statistics, struct, sys, zlib
from pathlib import Path, PurePosixPath
ROUND = Path(__file__).resolve().parents[1]
P2 = ROUND.parents[1]
MODE = dict(mode='matched_ns_only_event_v1', warmups=5, caller_stream=0,
            output_offset_bytes=16, guard_floats_each_end=4, naive_baseline_timed=False)
SYNTHETIC = 'SYNTHETIC_QUALIFICATION_EVIDENCE no_GPU=1 fabricated_timings=1'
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
    # Preserve bool/int/float distinctions when comparing protocol identities.
    require(json.dumps(got, sort_keys=True, allow_nan=False) ==
            json.dumps(expected, sort_keys=True, allow_nan=False), label + ' differs')


def keys(value, names, label):
    require(isinstance(value, dict) and set(value) == set(names), label + ' field inventory differs')


def number(value, label, positive=False, signed=False):
    require(type(value) in (int, float) and math.isfinite(value), label + ' is nonfinite/non-numeric')
    require(signed or (value > 0 if positive else value >= 0), label + ' is outside its range')
    return value


def hash_value(value, label):
    require(isinstance(value, str) and re.fullmatch('[0-9a-f]{64}', value) is not None,
            label + ' is not a SHA256 identity')
    return value


def strict_json(text):
    def pairs(items):
        result = {}
        for key, value in items:
            require(key not in result, 'duplicate JSON field ' + key)
            result[key] = value
        return result
    def constant(value):
        raise Rejected('nonfinite JSON constant ' + value)
    def floating(value):
        return number(float(value), 'JSON number', signed=True)
    return json.loads(text, object_pairs_hook=pairs, parse_constant=constant, parse_float=floating)


def regular_bytes(path, label):
    path = Path(path).absolute()
    require(path.is_file() and not path.is_symlink() and path.resolve() == path,
            label + ' missing/not regular/symlinked: ' + str(path))
    return path.read_bytes()


def read_json(path, label):
    return strict_json(regular_bytes(path, label).decode('utf-8'))


def filename(value):
    require(isinstance(value, str) and value == PurePosixPath(value).name and
            value not in ('', '.', '..') and '\\' not in value and value.endswith('.bin'),
            'unsafe dataset filename')
    return value


def assignment(path, name, function=None):
    body = ast.parse(regular_bytes(path, 'trusted tool').decode()).body
    if function:
        matches = [node for node in body if isinstance(node, ast.FunctionDef) and node.name == function]
        require(len(matches) == 1, 'cannot bind tool function ' + function)
        body = matches[0].body
    found = [node.value for node in body if isinstance(node, ast.Assign) and
             any(isinstance(target, ast.Name) and target.id == name for target in node.targets)]
    require(len(found) == 1, 'cannot bind tool assignment ' + name)
    return found[0]


def string_expr(node, environment):
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return node.value
    if isinstance(node, ast.Name) and node.id in environment:
        return environment[node.id]
    if isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name):
        key = node.value.id + '.' + node.attr
        if key in environment:
            return environment[key]
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
        return string_expr(node.left, environment) + string_expr(node.right, environment)
    raise Rejected('nonliteral trusted tool dependency')


def trusted_environment():
    library = string_expr(assignment(P2 / 'tools/new-account/p2_new_common.py', 'REMOTE_LIBRARY'), {})
    tool = ROUND / 'tools/research_new.py'
    setup = string_expr(assignment(tool, 'REMOTE_SETUP'), {'REMOTE_LIBRARY': library})
    remote = string_expr(assignment(tool, 'REMOTE'), {'ROUND.name': ROUND.name})
    parsed = PurePosixPath(remote)
    require(parsed.is_absolute() and '..' not in parsed.parts and parsed.name == ROUND.name
            and parsed.parent.name == 'experiments', 'tool remote path is not this isolated round')
    scripts = {mode: string_expr(assignment(ROUND / 'tools/qualify_new.py', 'script', mode),
                                {'REMOTE_SETUP': setup}) for mode in ('build', 'measure')}
    return remote, str(parsed.parent.parent), scripts


def reference_document():
    relative = string_expr(assignment(P2 / 'tools/new-account/p2_new_common.py', 'MANIFEST_REL'), {})
    rel = PurePosixPath(relative)
    require(not rel.is_absolute() and '..' not in rel.parts and rel.parts[0] == 'problem-2',
            'unsafe authoritative reference manifest location')
    authoritative = regular_bytes(P2.parent.joinpath(*rel.parts), 'authoritative reference manifest')
    reference = read_json(ROUND / 'reference-manifest.json', 'round reference manifest')
    require(reference['manifest_sha256'] == sha(authoritative), 'round reference identity differs from authoritative bytes')
    same(reference['manifest'], strict_json(authoritative.decode()), 'round versus authoritative reference manifest')
    return reference


def expected_payload(context, mode):
    value = {key: context[key] for key in ('remote', 'manifest_sha256', 'versions', 'sources', 'validator')}
    if mode == 'measure':
        value.update(rounds=context['rounds'], iters=context['iters'], panels=context['panels'], cases=context['cases'],
                     scope=context['scope'], freeze=dict(sha256=context['freeze_sha256'],
                         content=base64.b64encode(context['freeze_raw']).decode()) if context['freeze_raw'] is not None else None)
    return value


def bundle(path, mode, context, synthetic=False):
    path = Path(path).absolute()
    folder = path.parent
    exit_raw = regular_bytes(folder / 'exit-code.txt', mode + ' exit code')
    exit_text = exit_raw.decode().strip()
    require(re.fullmatch(r'-?\d+', exit_text) is not None and int(exit_text) == 0,
            mode + ' outer process is incomplete or nonzero')
    command_raw = regular_bytes(folder / 'command.sh', mode + ' original command')
    command = command_raw.decode().rstrip('\n')
    parts = shlex.split(command)
    require(len(parts) == 3 and parts[:2] == ['python3', '-c'], 'unexpected saved command invocation')
    payload_line, script = parts[2].split('\n', 1)
    tree = ast.parse(payload_line)
    require(len(tree.body) == 1 and isinstance(tree.body[0], ast.Assign) and
            len(tree.body[0].targets) == 1 and isinstance(tree.body[0].targets[0], ast.Name) and
            tree.body[0].targets[0].id == 'payload', 'missing literal command payload')
    same(ast.literal_eval(tree.body[0].value), expected_payload(context, mode), mode + ' original command payload')
    require(script == context['scripts'][mode], mode + ' command script differs from current trusted tool')
    invocation = command
    if len(command) > 40000:
        packed = base64.b64encode(zlib.compress(parts[2].encode(), 9)).decode()
        loader = 'import base64,zlib; exec(zlib.decompress(base64.b64decode(' + repr(packed) + ')).decode())'
        invocation = 'python3 -c ' + shlex.quote(loader)
    command_json_raw = regular_bytes(folder / 'command.json', mode + ' runner command')
    same(strict_json(command_json_raw.decode()),
         dict(runner=str(P2 / 'tools/new-account/dcu-run-new'), command=invocation), mode + ' runner invocation')
    raw = regular_bytes(path, mode + ' raw log')
    require(b'\0' not in raw, 'NUL in raw log')
    lines = raw.decode('utf-8').splitlines()
    require((SYNTHETIC in lines) == synthetic, 'synthetic evidence requires matching explicit marker and --synthetic')
    if synthetic:
        require(lines.count(SYNTHETIC) == 1 and lines[0] == SYNTHETIC, 'misplaced/duplicate synthetic marker')
        lines = lines[1:]
    if tuple(lines[:3]) == SSH_PREAMBLE:
        lines = lines[3:]
    require(not any('SYNTHETIC' in line for line in lines), 'unexpected synthetic marker')
    return dict(lines=lines, path=str(path), log_sha256=sha(raw), command_sha256=sha(command_raw),
                command_json_sha256=sha(command_json_raw), exit_file_sha256=sha(exit_raw), outer_exit_code=0)


def validate_receipt(receipt, version, context):
    fields = ('version', 'source_sha256', 'official_sha256', 'validator_sha256', 'binary_sha256',
              'flags', 'flags_sha256', 'compile_flags_sha256', 'cmake_sha256')
    keys(receipt, fields, 'matched build receipt')
    require(receipt['version'] == version and receipt['source_sha256'] == context['sources'][version]
            and receipt['validator_sha256'] == context['validator']['sha256'], 'receipt source/version/validator differs')
    for field in fields:
        if field.endswith('sha256'):
            hash_value(receipt[field], 'receipt ' + field)
    flags = receipt['flags']
    wrapper = context['remote'] + '/versions/' + version + '/matched_bench-src'
    require(isinstance(flags, str) and wrapper in flags and sha(flags.encode()) == receipt['flags_sha256'],
            'flags actual text/directory/hash mismatch')
    require(sha(flags.replace(wrapper, '<MATCHED_SOURCE_DIR>').encode()) == receipt['compile_flags_sha256'],
            'compile flags normalization differs')
    frozen = context['frozen']
    if frozen is not None:
        require(receipt['binary_sha256'] == frozen['binaries'][version] and
                receipt['flags_sha256'] == frozen['flags_sha256'][version] and
                receipt['compile_flags_sha256'] == frozen['compile_flags_sha256'] and
                receipt['cmake_sha256'] == frozen['matched_cmake_sha256'], 'receipt ELF/flags/CMake differs from freeze')
    else:
        require(receipt['cmake_sha256'] == context['matched_cmake_sha256'], 'screen matched CMake differs from official recipe')
        require('-O3' in flags and '--offload-arch=gfx906' in flags, 'screen compiler flags omit expected optimization/target')
    require(not any(flag in flags for flag in ('--use_fast_math', '-ffast-math', '-Ofast', '-fassociative-math',
                '-funsafe-math-optimizations', '-fno-signed-zeros', '-ffinite-math-only')), 'unsafe compiler flags')


def build_receipts(evidence, context):
    records = []
    for line in evidence['lines']:
        if line.startswith('COMMAND '):
            records.append(('COMMAND', strict_json(line[8:])))
        elif line.startswith('MATCHED_BUILD_RECEIPT '):
            records.append(('MATCHED_BUILD_RECEIPT', strict_json(line[22:])))
        elif line == 'MATCHED_BUILD_PASS':
            records.append(('MATCHED_BUILD_PASS', None))
        else:
            require(not re.search(r'\b(?:Traceback|FAIL(?:ED)?|ERROR|Error)\b|\berror:|^(?:MATCHED_|QUALIFY_|QUALIFICATION_|PRECISION|COMMAND)', line),
                    'unexpected failure/protocol line in build log')
    expected = []
    receipts = {}
    for version in context['versions']:
        root = context['remote'] + '/versions/' + version
        expected.extend([('COMMAND', ['cmake', '-S', root + '/matched_bench-src', '-B', root + '/matched_bench-build']),
                         ('COMMAND', ['cmake', '--build', root + '/matched_bench-build', '-j2'])])
        require(len(records) > len(expected), 'missing independent matched build receipt')
        tag, receipt = records[len(expected)]
        require(tag == 'MATCHED_BUILD_RECEIPT', 'build receipt order differs')
        validate_receipt(receipt, version, context)
        receipts[version] = receipt
        expected.append((tag, receipt))
    expected.append(('MATCHED_BUILD_PASS', None))
    same(records, expected, 'independent build command/receipt/pass inventory')
    require(len({r['compile_flags_sha256'] for r in receipts.values()}) == 1 and
            len({r['cmake_sha256'] for r in receipts.values()}) == 1, 'comparison build configurations differ')
    return receipts


class Cursor:
    def __init__(self, lines):
        self.lines = lines
        self.index = 0

    def line(self):
        require(self.index < len(self.lines), 'truncated qualification inventory')
        value = self.lines[self.index]
        self.index += 1
        return value

    def exact(self, expected):
        require(self.line() == expected, 'unexpected line at ' + str(self.index) + '; expected ' + expected[:60])

    def json(self, tag):
        line = self.line()
        require(line.startswith(tag + ' '), 'wrong/missing ' + tag + ' at line ' + str(self.index))
        return strict_json(line[len(tag) + 1:])


def load_payload(path):
    raw = regular_bytes(Path(path).absolute().parent / 'command.sh', 'original command').decode().rstrip('\n')
    command = shlex.split(raw)
    require(len(command) == 3 and command[:2] == ['python3', '-c'], 'unexpected saved command invocation')
    first, _ = command[2].split('\n', 1)
    tree = ast.parse(first)
    require(len(tree.body) == 1 and isinstance(tree.body[0], ast.Assign) and len(tree.body[0].targets) == 1
            and isinstance(tree.body[0].targets[0], ast.Name) and tree.body[0].targets[0].id == 'payload',
            'missing original literal command payload')
    return ast.literal_eval(tree.body[0].value)


def recorded_build_bundle(context, synthetic=False):
    matching = []
    for folder in sorted((ROUND / 'logs').glob('*-matched-build')):
        exit_path = folder / 'exit-code.txt'
        if not exit_path.is_file() or exit_path.read_text().strip() != '0':
            continue
        payload = load_payload(folder / 'run.log')
        if payload.get('sources') != context['sources'] or payload.get('versions') != context['versions']:
            continue
        evidence = bundle(folder / 'run.log', 'build', context, synthetic)
        receipts = build_receipts(evidence, context)
        if matching:
            same(receipts, matching[-1][1], 'contradictory independent build receipts')
        matching.append((evidence, receipts))
    require(matching, 'no complete independent matched build bundle for these current sources')
    return matching[-1]

def dataset(path, digest, metadata=None):
    raw = regular_bytes(path, 'dataset')
    require(sha(raw) == hash_value(digest, 'dataset hash'), 'actual dataset bytes differ: ' + str(path))
    require(len(raw) >= 40, 'truncated dataset header')
    magic, version, M, K, N, nnz = struct.unpack_from('<IIqqqq', raw)
    require(magic == 0x5053534e and version == 1 and 0 < M <= 2147483647 and 0 <= K <= 2147483647
            and 0 < N <= 2147483647 and 0 <= nnz <= 2147483647, 'invalid NSSP-v1 dataset header')
    require(len(raw) == 40 + 4 * (M + 1 + 2 * nnz + K * N), 'dataset byte length differs from header')
    rp_end = 40 + 4 * (M + 1)
    rp = [x[0] for x in struct.iter_unpack('<i', memoryview(raw)[40:rp_end])]
    require(rp[0] == 0 and rp[-1] == nnz and all(0 <= a <= b <= nnz for a,b in zip(rp,rp[1:])),
            'invalid CSR row offsets')
    ci_end = rp_end + 4 * nnz
    require(all(0 <= v[0] < K for v in struct.iter_unpack('<i', memoryview(raw)[rp_end:ci_end])),
            'CSR column out of range')
    require(all(math.isfinite(v[0]) for v in struct.iter_unpack('<f', memoryview(raw)[ci_end:])),
            'nonfinite CSR value/dense input')
    shape = dict(M=M, K=K, N=N, nnz=nnz)
    if metadata is not None:
        same({key: metadata[key] for key in shape}, shape, 'manifest/dataset shape')
        require(type(metadata['bytes']) is int and metadata['bytes'] == len(raw), 'manifest dataset length differs')
    return dict(**shape, max_degree=max(b-a for a,b in zip(rp,rp[1:])), bytes=len(raw))


def load_screen_context(versions):
    require(isinstance(versions,list) and len(versions)==2 and versions[0]=='current_control'
            and len(set(versions))==2 and all(isinstance(v,str) and re.fullmatch('[a-zA-Z0-9_]+',v) for v in versions),
            'screen requires current_control then exactly one safe candidate')
    sources = {v:sha(regular_bytes(ROUND / ('control/solution_template.hip' if v=='current_control'
                else 'candidates/'+v+'.hip'), 'R5 source')) for v in versions}
    initial = read_json(ROUND/'initial-state.json','initial state')
    require(initial['control_sha256']==sources['current_control'], 'control differs from R5 initial state')
    require(versions==['current_control','midwidth_tile256_window'] and
            initial['candidate_sha256']==sources['midwidth_tile256_window'], 'screen candidate differs from reviewed R5 initial state')
    reference=reference_document()
    ref_files=reference['manifest']['files']
    require(isinstance(ref_files,list) and len({e['path'] for e in ref_files})==len(ref_files), 'duplicate reference path')
    for e in reference['manifest']['local_protected']:
        rel=PurePosixPath(e['path'])
        require(not rel.is_absolute() and '..' not in rel.parts and rel.parts[0]=='problem-2', 'unsafe protected local path')
        require(sha(regular_bytes(P2.joinpath(*rel.parts[1:]),'local protected file'))==hash_value(e['sha256'],'protected hash'),
                'local protected file differs: '+str(rel))
    remote,remote_root,scripts=trusted_environment()
    require("fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)" in scripts['build']
            and "fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)" in scripts['measure'], 'missing trusted GPU serialization lock')
    cases=[];metadata={}
    for e in ref_files:
        rel=PurePosixPath(e['path'])
        require(not rel.is_absolute() and '..' not in rel.parts,'unsafe reference path')
        if e['path'].startswith('reference/数据集/') and e['path'].endswith('.bin') and '/dynamic/' not in e['path']:
            shape=dataset(P2/'第二题'/Path(*rel.parts[1:]),e['sha256'])
            cases.append(dict(panel='public',file=filename(rel.name),sha256=e['sha256'],relative=e['path']))
            metadata[e['path']]=shape
    require(len(cases)==6,'screen requires exactly six public cases')
    tuning_raw=regular_bytes(ROUND/'data/tuning/manifest.json','tuning manifest')
    tuning=strict_json(tuning_raw.decode())
    require(tuning['panel']=='tuning' and tuning['all_exposed'] is True,'R5 tuning must be declared exposed')
    source_round=tuning['source_round']
    require(isinstance(source_round,str) and re.fullmatch('[a-zA-Z0-9_-]+',source_round)
            and initial['prior_round']==source_round,'unsafe/mismatched prior round')
    prior= P2/'experiments'/source_round
    require(sha(regular_bytes(prior/'acceptance-freeze.json','prior rejected freeze'))==
            initial['prior_rejected_freeze_sha256'],'prior rejected freeze identity changed')
    origin={};origin_hashes={}
    for panel,count in [('tuning',66),('holdout',24)]:
        raw=regular_bytes(prior/'data'/panel/'manifest.json','origin '+panel+' manifest')
        entries=strict_json(raw.decode())['cases']
        require(len(entries)==count and len({e['file'] for e in entries})==count,'origin inventory mismatch')
        origin_hashes[panel]=sha(raw)
        for e in entries:
            key=(source_round,panel,filename(e['file']))
            require(key not in origin,'duplicate origin fixture')
            origin[key]=e
    entries=tuning['cases']
    require(isinstance(entries,list) and len(entries)==90 and len({e['file'] for e in entries})==90,
            'screen requires all90 exposed cases once')
    require(len({e['sha256'] for e in entries})==90,'duplicate tuning content')
    seen=set()
    for e in entries:
        filename(e['file'])
        key=(e['origin_round'],e['origin_panel'],filename(e['origin_file']))
        require(key in origin and key not in seen,'unknown/duplicate origin fixture');seen.add(key)
        old=origin[key]
        require(e['now_exposed'] is True,'all previous fixtures must be declared exposed now')
        same({k:e[k] for k in old if k not in ('file','now_exposed','origin_round','origin_panel','origin_file')},
             {k:old[k] for k in old if k not in ('file','now_exposed','origin_round','origin_panel','origin_file')},'complete origin fixture metadata')
        source=prior/'data'/key[1]/key[2]
        require(sha(regular_bytes(source,'origin bytes'))==e['sha256'],'origin bytes changed')
        shape=dataset(ROUND/'data/tuning'/e['file'],e['sha256'],e)
        relative='experiments/'+ROUND.name+'/data/tuning/'+e['file']
        cases.append(dict(panel='tuning',file=e['file'],sha256=e['sha256'],relative=relative));metadata[relative]=shape
    require(seen==set(origin),'not every previous tuning/holdout case exposed exactly once')
    require(len({e['file'] for e in cases})==96 and len({e['sha256'] for e in cases})==96,'duplicate screen cases/content')
    validator_raw=regular_bytes(ROUND/'validation/matched_bench.hip','R5 matched validator')
    require(b'MATCHED_PRECHECK' in validator_raw and b'MATCHED_POSTCHECK' in validator_raw,'R5 explicit PRE/POST validator required')
    cmake=regular_bytes(P2/'第二题/测试代码/CMakeLists.txt','official CMake').decode().replace('test_spmm','matched_bench')
    return dict(scope='combination_screen',rounds=2,iters=200,panels=['public','tuning'],frozen=None,
                freeze_raw=None,freeze_sha256=None,sources=sources,versions=versions,remote=remote,
                remote_root=remote_root,scripts=scripts,cases=cases,metadata=metadata,
                manifest_sha256=reference['manifest_sha256'],manifest_hashes=dict(tuning=sha(tuning_raw),**{'origin_'+k:v for k,v in origin_hashes.items()}),
                validator=dict(name='matched_bench.hip',sha256=sha(validator_raw),content=base64.b64encode(validator_raw).decode()),
                matched_cmake_sha256=sha(cmake.encode()),freshness=dict(scope='exposed_tuning_only',
                    actual_fresh_holdout_reviewed=False,tuning_cases=90,previous_tuning=66,previous_holdout=24))


def gm(values):
    require(values,'empty geometric mean')
    return number(math.exp(sum(math.log(number(v,'GM input',positive=True)) for v in values)/len(values)),
                  'derived geometric mean',positive=True)


def paired_reports(rows,context):
    control,candidate=context['versions'];reports={}
    for case in context['cases']:
        name=case['file']; pairs=[]
        for pair in range(context['rounds']):
            a=rows[(pair,control,name)]['candidate_ms'];b=rows[(pair,candidate,name)]['candidate_ms']
            pairs.append(dict(pair=pair,order='AB' if pair%2==0 else 'BA',control_ms=a,candidate_ms=b,
                control_over_candidate_ratio=number(a/b,'pair ratio',positive=True),
                candidate_delay_fraction=number(b/a-1,'pair delay',signed=True)))
        ratios=[p['control_over_candidate_ratio'] for p in pairs]; ratio_gm=gm(ratios)
        median=statistics.median(ratios)
        reports[name]=dict(panel=case['panel'],shape=context['metadata'][case['relative']],
            paired_ratio_geometric_mean=ratio_gm,median_of_paired_ratios=median,speedup_median=median,
            geometric_latency_delay_percent=100*(1/ratio_gm-1),median_delay_percent=100*(1/median-1),
            raw_speedups=ratios,control_ms=[p['control_ms'] for p in pairs],candidate_ms=[p['candidate_ms'] for p in pairs],
            slower_pair_indices=[p['pair'] for p in pairs if p['candidate_delay_fraction']>0],
            delay_over_10_percent_pairs=[p['pair'] for p in pairs if p['candidate_delay_fraction']>.1],
            delay_over_10_percent_all_pairs=all(p['candidate_delay_fraction']>.1 for p in pairs),pairs=pairs)
    groups={
        'public':[c for c in context['cases'] if c['panel']=='public'],
        'public_without_N40':[c for c in context['cases'] if c['panel']=='public' and context['metadata'][c['relative']]['N']!=40],
        'public_N40_unchanged':[c for c in context['cases'] if c['panel']=='public' and context['metadata'][c['relative']]['N']==40],
        'tuning':[c for c in context['cases'] if c['panel']=='tuning'],
        'midwidth_aligned_target':[c for c in context['cases'] if c['panel']=='tuning' and 32<=context['metadata'][c['relative']]['M']<=512 and 256<context['metadata'][c['relative']]['N']<512 and context['metadata'][c['relative']]['N']%4==0],
        'midwidth_tinyM_unchanged':[c for c in context['cases'] if c['panel']=='tuning' and context['metadata'][c['relative']]['M']<32 and 256<context['metadata'][c['relative']]['N']<512 and context['metadata'][c['relative']]['N']%4==0],
        'midwidth_largeM_unchanged':[c for c in context['cases'] if c['panel']=='tuning' and context['metadata'][c['relative']]['M']>512 and 256<context['metadata'][c['relative']]['N']<512 and context['metadata'][c['relative']]['N']%4==0],
        'aligned_heavy_128_256_degree_ge512':[c for c in context['cases'] if c['panel']=='tuning' and 128<=context['metadata'][c['relative']]['N']<=256 and context['metadata'][c['relative']]['N']%4==0 and context['metadata'][c['relative']]['max_degree']>=512],
    }
    panels={}
    for label,cases in groups.items():
        if not cases:continue
        value=gm([reports[c['file']]['median_of_paired_ratios'] for c in cases])
        raw_pair_gm=gm([reports[c['file']]['paired_ratio_geometric_mean'] for c in cases])
        worst=max(cases,key=lambda c:reports[c['file']]['median_delay_percent'])['file']
        panels[label]=dict(case_count=len(cases),case_files=[c['file'] for c in cases],equal_case_geometric_mean=value,
            equal_case_gm=value,latency_delay_percent=100*(1/value-1),
            aggregation='per_case_median_of_paired_ratios_then_equal_case_geometric_mean',
            raw_pair_ratio_equal_case_geometric_mean=raw_pair_gm,
            median_ratio_equal_case_geometric_mean=gm([reports[c['file']]['median_of_paired_ratios'] for c in cases]),
            per_pair=[dict(pair=p,order='AB' if p%2==0 else 'BA',equal_case_geometric_mean=gm([reports[c['file']]['pairs'][p]['control_over_candidate_ratio'] for c in cases])) for p in range(context['rounds'])],
            worst_case=worst,worst_median_latency_delay_percent=reports[worst]['median_delay_percent'],
            worst_geometric_latency_delay_percent=reports[worst]['geometric_latency_delay_percent'])
    return reports,panels


def review_measure(evidence,receipts,context):
    cursor=Cursor(evidence['lines']);payload=expected_payload(context,'measure')
    same(cursor.json('QUALIFICATION_PLAN'),{k:payload[k] for k in ('versions','sources','rounds','iters','panels','cases','scope')},'measurement plan/command binding')
    rows={};prechecks={};postchecks={};reference_metrics={};inventory=[]
    for pair in range(context['rounds']):
        order=context['versions'] if pair%2==0 else list(reversed(context['versions']))
        for position,version in enumerate(order):
            same(cursor.json('QUALIFY_PROCESS_BEGIN'),dict(pair=pair,version=version,order=position,receipt=receipts[version]),'AB/BA process/receipt identity')
            command=['timeout','1800',context['remote']+'/versions/'+version+'/matched_bench-build/matched_bench',str(context['iters'])]
            command += [context['remote_root']+'/'+c['relative'] for c in context['cases']]
            same(cursor.json('COMMAND'),command,'actual matched argv')
            same(cursor.json('MATCHED_MODE'),MODE,'matched stream/offset/warmups/no naive timing')
            for case in context['cases']:
                path=context['remote_root']+'/'+case['relative']
                pre=cursor.json('MATCHED_PRECHECK');keys(pre,('file','pass'),'original precheck')
                require(pre['file']==path and pre['pass'] is True,'original correctness PRE failed/mismatched')
                post=cursor.json('MATCHED_POSTCHECK')
                keys(post,('file','finite','guards','max_error','reference_norm','tolerance','pass'),'postcheck')
                require(post['file']==path and all(post[k] is True for k in ('finite','guards','pass')),'POST finite/guards/pass failed')
                error=number(post['max_error'],'POST error');norm=number(post['reference_norm'],'POST norm')
                tolerance=number(post['tolerance'],'POST tolerance',positive=True)
                require(math.isclose(tolerance,1e-3+1e-4*norm,rel_tol=1e-11,abs_tol=5e-16) and error<=tolerance,'original global tolerance mismatch/failure')
                immutable=dict(reference_norm=norm,tolerance=tolerance)
                if case['file'] in reference_metrics:same(immutable,reference_metrics[case['file']],'input reference across versions/pairs')
                else:reference_metrics[case['file']]=immutable
                shape=context['metadata'][case['relative']]
                if shape['nnz']==0:require(norm==0 and tolerance==.001,'zero nnz reference mismatch')
                row=cursor.json('PRECISION')
                keys(row,('file','iters','candidate_ms','baseline_ms','speedup','gflops','mode'),'timing observation')
                same({k:row[k] for k in ('file','iters','baseline_ms','speedup','mode')},
                     dict(file=path,iters=context['iters'],baseline_ms=None,speedup=None,mode=MODE['mode']),'timing case/iters/scope')
                duration=number(row['candidate_ms'],'event duration',positive=True)
                throughput=number(row['gflops'],'throughput')
                require(math.isclose(throughput,2*shape['nnz']*shape['N']/(duration*1e6),rel_tol=2e-11,abs_tol=1e-12),'GFLOPs inconsistent with actual input/duration')
                key=(pair,version,case['file']);require(key not in rows,'duplicate timing record')
                rows[key]=row;prechecks[key]=pre;postchecks[key]=post
            cursor.exact('MATCHED_ALL_DATASETS_PASSED')
            same(cursor.json('QUALIFY_PROCESS_END'),dict(pair=pair,version=version,exit_code=0),'process exit inventory')
            inventory.append(dict(pair=pair,version=version,order=position,exit_code=0))
    cursor.exact('QUALIFICATION_PASS');require(cursor.index==len(cursor.lines),'extra/trailing records after PASS')
    expected=4*96
    require(len(inventory)==4 and len(rows)==len(prechecks)==len(postchecks)==expected,'expected4processes/384 PRE+POST+timings')
    cases,panels=paired_reports(rows,context)
    return dict(inventory=inventory,row_count=len(rows),precheck_count=len(prechecks),postcheck_count=len(postchecks),
        cases=cases,panels=panels,regression_review_required=any(c['delay_over_10_percent_pairs'] for c in cases.values()),
        raw_rows=[dict(pair=p,version=v,**row,precheck=prechecks[(p,v,name)],postcheck=postchecks[(p,v,name)]) for (p,v,name),row in rows.items()])


def analyze(log,build_log=None):
    declared=load_payload(log)
    require(declared.get('scope')=='combination_screen','this parser accepts R5 screening only')
    context=load_screen_context(declared['versions'])
    if build_log:
        build=bundle(build_log,'build',context);receipts=build_receipts(build,context)
    else:build,receipts=recorded_build_bundle(context)
    measure=bundle(log,'measure',context);result=review_measure(measure,receipts,context)
    return dict(schema='window_midwidth_r5_screen_review_v1',parser_pass=True,status='MATCHED_SCREEN_EVIDENCE_PASS',
        scope=context['scope'],evidence_kind='saved_runner_logs',
        actual_GPU_validation_claim='Complete supplied runner logs reviewed; no independent live device rehash.',
        final_acceptance_decision=False,runtime_gate_reviewed=False,versions=context['versions'],
        source_sha256=context['sources'],validator_sha256=context['validator']['sha256'],
        protected_manifest_sha256=context['manifest_sha256'],data_manifest_sha256=context['manifest_hashes'],
        freshness=context['freshness'],iterations=200,pairs=2,process_count=4,
        parser_sha256=sha(regular_bytes(Path(__file__).absolute(),'parser source')),
        tool_sha256=sha(regular_bytes(ROUND/'tools/qualify_new.py','qualification tool')),
        command_script_sha256={k:sha(v.encode()) for k,v in context['scripts'].items()},
        receipts=receipts,build_evidence={k:v for k,v in build.items() if k!='lines'},
        measure_evidence={k:v for k,v in measure.items() if k!='lines'},**result,
        protocol_gaps=[
            'PRE emits the actual official run_correct pass, without numeric error details; POST separately checks timed output full finite/guards/tolerance.',
            'Runtime/Pod UID and official18+6/static/dynamic/offset/stream/numerical/auxiliary gates are separate reviews.',
            'QUALIFICATION_PASS binds actual trusted-tool pre/post source/ELF/input/protected-manifest checks; no separate per-artifact POST record is emitted.',
            'Validator/flags/CMake checked before timing; current tool does not reread them after timing.',
            'Two pairs on exposed tuning do not constitute six-pair final acceptance, hidden-score prediction or promotion.',
        ])


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('log',type=Path)
    p.add_argument('--build-log',type=Path);p.add_argument('--out',type=Path);args=p.parse_args(argv)
    try:
        result=analyze(args.log,args.build_log)
        output=json.dumps(result,ensure_ascii=False,indent=2,allow_nan=False)+'\n'
    except (Rejected,OSError,ValueError,KeyError,TypeError,IndexError,SyntaxError,OverflowError,ZeroDivisionError,struct.error) as e:
        result=dict(schema='window_midwidth_r5_screen_review_v1',parser_pass=False,status='MATCHED_SCREEN_EVIDENCE_FAIL',
                    evidence_kind='incomplete_or_rejected_runner_logs',actual_GPU_validation_claim=False,final_acceptance_decision=False,error=str(e))
        output=json.dumps(result,ensure_ascii=False,indent=2,allow_nan=False)+'\n'
    if args.out:
        if args.out.exists():
            require(args.out.read_text()==output,'refusing to overwrite changed review evidence')
        else:args.out.write_text(output)
    print(output,end='');return 0 if result['parser_pass'] else 1


if __name__=='__main__':sys.exit(main())
