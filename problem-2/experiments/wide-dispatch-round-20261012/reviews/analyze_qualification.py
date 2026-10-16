#!/usr/bin/env python3
"""Review complete saved qualification/build bundles without executing commands.

Usage: analyze_qualification.py MEASURE/run.log --build-log BUILD/run.log --out REVIEW.json
Screening permits only two pairs x200 public+tuning without an acceptance freeze.
Final acceptance requires the freeze and twenty genuinely new holdout files.
Source, ELF, flags, validator and fixture identities come from this round's
freeze/manifests. A passing parser is evidence review, never a promotion decision.
"""
import argparse
import ast
import base64
import hashlib
import json
import math
from pathlib import Path, PurePosixPath
import re
import shlex
import statistics
import struct
import sys
import zlib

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


def dataset(path, digest, metadata=None):
    raw = regular_bytes(path, 'dataset')
    require(sha(raw) == hash_value(digest, 'dataset hash'), 'actual dataset bytes differ: ' + str(path))
    require(len(raw) >= 40, 'truncated dataset header')
    magic, version, M, K, N, nnz = struct.unpack_from('<IIqqqq', raw)
    require(magic == 0x5053534e and version == 1 and M > 0 and K >= 0 and N > 0 and nnz >= 0,
            'invalid NSSP-v1 dataset header')
    require(len(raw) == 40 + 4 * (M + 1 + 2 * nnz + K * N), 'dataset byte length differs from header')
    shape = dict(M=M, K=K, N=N, nnz=nnz)
    if metadata is not None:
        same({key: metadata[key] for key in shape}, shape, 'manifest/dataset shape')
        require(type(metadata['bytes']) is int and metadata['bytes'] == len(raw), 'manifest dataset length differs')
    return shape


def load_context():
    freeze_path = ROUND / 'acceptance-freeze.json'
    freeze_raw = regular_bytes(freeze_path, 'acceptance freeze')
    frozen = strict_json(freeze_raw.decode('utf-8'))
    require(isinstance(frozen, dict) and frozen.get('frozen') is True, 'acceptance freeze is not frozen:true')
    require(frozen['round'] == ROUND.name, 'acceptance freeze belongs to another round')
    same(frozen['fixture_counts'], dict(public=6, tuning_exposed=22, fresh_holdout=20), 'frozen fixture counts')
    additional = frozen['additional_frozen_files']
    actual_additional = {str(path.relative_to(ROUND)): sha(regular_bytes(path, 'additional frozen validator'))
                         for path in sorted((ROUND / 'validation').glob('*')) if path.is_file()}
    same(additional, actual_additional, 'additional frozen validation files')
    sources = frozen['candidates']
    require(isinstance(sources, dict) and len(sources) == 2 and 'current_control' in sources,
            'freeze must name exactly control and one candidate')
    versions = ['current_control'] + [name for name in sources if name != 'current_control']
    require(all(isinstance(v, str) and re.fullmatch('[a-zA-Z0-9_]+', v) for v in versions),
            'unsafe frozen version name')
    for version in versions:
        path = ROUND / ('control/solution_template.hip' if version == 'current_control'
                        else 'candidates/' + version + '.hip')
        require(sha(regular_bytes(path, 'frozen source')) == hash_value(sources[version], 'source'),
                'local source differs from freeze: ' + version)
    for field in ('binaries', 'flags_sha256'):
        keys(frozen[field], versions, 'freeze ' + field)
        for value in frozen[field].values():
            hash_value(value, 'freeze ' + field)
    for field in ('validator_sha256', 'compile_flags_sha256', 'matched_cmake_sha256',
                  'fixture_spec_sha256', 'protected_reference_sha256'):
        hash_value(frozen[field], 'freeze ' + field)
    protocol = frozen['protocol']
    same({key: protocol[key] for key in ('pairs', 'iters', 'panels', 'mode', 'warmups', 'output_offset_bytes')},
         dict(pairs=6, iters=200, panels=['public', 'holdout'], mode=MODE['mode'], warmups=5,
              output_offset_bytes=16), 'frozen final acceptance protocol')
    thresholds = frozen['acceptance']
    for field in ('public_gm_min', 'public_gm_without_unchanged_N40_min', 'fresh_holdout_gm_min'):
        number(thresholds[field], 'freeze threshold ' + field, positive=True)
    reference = reference_document()
    require(reference['manifest_sha256'] == frozen['protected_reference_sha256'],
            'reference manifest identity differs from freeze')
    ref_files = reference['manifest']['files']
    require(isinstance(ref_files, list) and ref_files, 'empty reference file inventory')
    require(len({entry['path'] for entry in ref_files}) == len(ref_files), 'duplicate reference path')
    protected = reference['manifest']['local_protected']
    require(isinstance(protected, list) and protected and
            len({entry['path'] for entry in protected}) == len(protected), 'invalid local protected inventory')
    for entry in protected:
        rel = PurePosixPath(entry['path'])
        require(rel.parts[0] == 'problem-2' and not rel.is_absolute() and '..' not in rel.parts,
                'unsafe local protected path')
        require(sha(regular_bytes(P2.joinpath(*rel.parts[1:]), 'protected local file')) ==
                hash_value(entry['sha256'], 'protected local hash'), 'protected local file changed: ' + str(rel))
    specs_raw = regular_bytes(ROUND / 'data/design-specifications.json', 'frozen fixture specifications')
    spec_sha = sha(specs_raw)
    require(spec_sha == frozen['fixture_spec_sha256'], 'fixture specifications differ from freeze')
    specs = strict_json(specs_raw.decode())
    require(specs['baseline_source_sha256'] == sources['current_control'], 'specifications use another control')
    generator_sha = sha(regular_bytes(ROUND / 'validation/fresh_design_data.py', 'data generator source'))
    require(specs['generator_sha256'] == generator_sha, 'generator differs from frozen specifications')
    spec_cases = specs['cases']
    require(isinstance(spec_cases, list) and len(spec_cases) == 42, 'expected 22 tuning and 20 holdout specifications')
    spec_groups = {}
    for panel, count in (('tuning', 22), ('holdout', 20)):
        selected = [entry for entry in spec_cases if entry['panel'] == panel]
        require(len(selected) == count and len({filename(e['file']) for e in selected}) == count,
                'specification case inventory differs: ' + panel)
        spec_groups[panel] = selected
    remote, remote_root, scripts = trusted_environment()
    cases = []
    metadata = {}
    excluded_hashes = set()
    for entry in ref_files:
        hash_value(entry['sha256'], 'reference file hash')
        rel = PurePosixPath(entry['path'])
        require(not rel.is_absolute() and '..' not in rel.parts, 'unsafe reference path')
        if entry['path'].startswith('reference/数据集/') and entry['path'].endswith('.bin'):
            local = P2 / '第二题' / Path(*rel.parts[1:])
            shape = dataset(local, entry['sha256'])
            excluded_hashes.add(entry['sha256'])
            if '/dynamic/' not in entry['path']:
                item = dict(panel='public', file=filename(rel.name), sha256=entry['sha256'], relative=entry['path'])
                cases.append(item)
                metadata[item['relative']] = shape
    require(len(cases) == 6, 'public final acceptance requires exactly six cases')
    manifest_hashes = {}
    for panel, count in (('tuning', 22), ('holdout', 20)):
        path = ROUND / 'data' / panel / 'manifest.json'
        manifest_raw = regular_bytes(path, panel + ' manifest')
        manifest = strict_json(manifest_raw.decode())
        require(manifest['panel'] == panel and manifest['data_only'] is True and manifest['measured_on_GPU'] is False,
                'incorrect data manifest provenance: ' + panel)
        require(manifest['frozen_specifications_sha256'] == spec_sha and manifest['generator_sha256'] == generator_sha
                and manifest['baseline_source_sha256'] == sources['current_control'], 'manifest specification/source mismatch')
        entries = manifest['cases']
        require(isinstance(entries, list) and len(entries) == count and
                len({filename(e['file']) for e in entries}) == count, panel + ' case inventory differs')
        same([e['file'] for e in entries], [e['file'] for e in spec_groups[panel]], panel + ' specification order')
        if panel == 'holdout':
            receipt = manifest['acceptance_freeze']
            keys(receipt, ('file', 'sha256', 'declaration'), 'holdout acceptance freeze receipt')
            require(receipt['file'] == freeze_path.name and receipt['sha256'] == sha(freeze_raw),
                    'holdout was generated under another acceptance freeze')
            same(receipt['declaration'], frozen, 'holdout freeze declaration')
        else:
            require(manifest['acceptance_freeze'] is None, 'old exposed inputs must remain tuning only')
        seen = set()
        for entry, spec in zip(entries, spec_groups[panel]):
            same({key: entry[key] for key in spec}, spec, panel + ' case specification')
            shape = dataset(ROUND / 'data' / panel / entry['file'], entry['sha256'], entry)
            require(entry['sha256'] not in seen, 'duplicate dataset content within ' + panel)
            seen.add(entry['sha256'])
            if panel == 'holdout':
                require(entry['sha256'] not in excluded_hashes, 'holdout reuses tuning/reference input content')
                item = dict(panel=panel, file=entry['file'], sha256=entry['sha256'],
                            relative='experiments/' + ROUND.name + '/data/' + panel + '/' + entry['file'])
                cases.append(item)
                metadata[item['relative']] = shape
        require(type(manifest['total_bytes']) is int and manifest['total_bytes'] == sum(e['bytes'] for e in entries),
                panel + ' total byte count differs')
        if panel == 'tuning':
            excluded_hashes.update(seen)
        manifest_hashes[panel] = sha(manifest_raw)
    require(len(cases) == 26 and len({c['file'] for c in cases}) == 26, 'qualification requires 26 unique case names')
    validator_raw = regular_bytes(ROUND / 'validation/matched_bench.hip', 'matched validator')
    require(sha(validator_raw) == frozen['validator_sha256'], 'local matched validator differs from freeze')
    cmake = regular_bytes(P2 / '第二题/测试代码/CMakeLists.txt', 'official CMake').decode().replace('test_spmm', 'matched_bench')
    require(sha(cmake.encode()) == frozen['matched_cmake_sha256'], 'matched CMake differs from frozen official recipe')
    return dict(scope='final_acceptance', rounds=6, iters=200, panels=['public', 'holdout'],
                frozen=frozen, freeze_raw=freeze_raw, freeze_sha256=sha(freeze_raw), versions=versions,
                sources=sources, remote=remote, remote_root=remote_root, scripts=scripts, cases=cases,
                metadata=metadata, manifest_sha256=reference['manifest_sha256'], manifest_hashes=manifest_hashes,
                validator=dict(name='matched_bench.hip', sha256=sha(validator_raw),
                               content=base64.b64encode(validator_raw).decode()),
                freshness=dict(holdout_cases=20, distinct_holdout_contents=20, excluded_tuning_cases=22,
                               excluded_reference_inputs=len([e for e in ref_files if e['path'].startswith('reference/数据集/')
                                                              and e['path'].endswith('.bin')]),
                               content_sha256_overlap=False, fixture_spec_sha256=spec_sha))


def load_screen_context(versions):
    require(isinstance(versions, list) and len(versions) == 2 and versions[0] == 'current_control'
            and len(set(versions)) == 2 and all(isinstance(v, str) and re.fullmatch('[a-zA-Z0-9_]+', v)
                                               for v in versions), 'screen requires control then one ordinary candidate')
    sources = {version: sha(regular_bytes(ROUND / ('control/solution_template.hip' if version == 'current_control'
                          else 'candidates/' + version + '.hip'), 'screen source')) for version in versions}
    reference = reference_document()
    hash_value(reference['manifest_sha256'], 'reference manifest identity')
    protected = reference['manifest']['local_protected']
    require(protected and len({e['path'] for e in protected}) == len(protected), 'invalid protected inventory')
    for entry in protected:
        rel = PurePosixPath(entry['path'])
        require(rel.parts[0] == 'problem-2' and not rel.is_absolute() and '..' not in rel.parts,
                'unsafe protected path')
        require(sha(regular_bytes(P2.joinpath(*rel.parts[1:]), 'protected file')) == hash_value(entry['sha256'], 'protected hash'),
                'protected file changed')
    specs_raw = regular_bytes(ROUND / 'data/design-specifications.json', 'fixture specifications')
    specs = strict_json(specs_raw.decode())
    generator_sha = sha(regular_bytes(ROUND / 'validation/fresh_design_data.py', 'generator source'))
    require(specs['baseline_source_sha256'] == sources['current_control'] and specs['generator_sha256'] == generator_sha,
            'screen specifications source/generator differs')
    remote, remote_root, scripts = trusted_environment()
    cases, metadata = [], {}
    ref_files = reference['manifest']['files']
    require(ref_files and len({e['path'] for e in ref_files}) == len(ref_files), 'duplicate reference path')
    for entry in ref_files:
        rel = PurePosixPath(entry['path'])
        require(not rel.is_absolute() and '..' not in rel.parts, 'unsafe reference path')
        if entry['path'].startswith('reference/数据集/') and entry['path'].endswith('.bin') and '/dynamic/' not in entry['path']:
            shape = dataset(P2 / '第二题' / Path(*rel.parts[1:]), entry['sha256'])
            cases.append(dict(panel='public', file=filename(rel.name), sha256=entry['sha256'], relative=entry['path']))
            metadata[entry['path']] = shape
    require(len(cases) == 6, 'screen requires six public cases')
    tuning_path = ROUND / 'data/tuning/manifest.json'
    tuning_raw = regular_bytes(tuning_path, 'exposed tuning manifest')
    tuning = strict_json(tuning_raw.decode())
    require(tuning['panel'] == 'tuning' and tuning['data_only'] is True and tuning['measured_on_GPU'] is False
            and tuning['acceptance_freeze'] is None, 'exposed inputs must be tuning only')
    require(tuning['frozen_specifications_sha256'] == sha(specs_raw) and tuning['generator_sha256'] == generator_sha
            and tuning['baseline_source_sha256'] == sources['current_control'], 'tuning manifest provenance differs')
    entries = tuning['cases']
    selected = [s for s in specs['cases'] if s['panel'] == 'tuning']
    require(len(entries) == len(selected) == 22 and len({filename(e['file']) for e in entries}) == 22,
            'screen requires all 22 exposed tuning cases')
    same([e['file'] for e in entries], [e['file'] for e in selected], 'screen tuning order')
    for entry, spec in zip(entries, selected):
        same({key: entry[key] for key in spec}, spec, 'tuning specification')
        shape = dataset(ROUND / 'data/tuning' / entry['file'], entry['sha256'], entry)
        relative = 'experiments/' + ROUND.name + '/data/tuning/' + entry['file']
        cases.append(dict(panel='tuning', file=entry['file'], sha256=entry['sha256'], relative=relative))
        metadata[relative] = shape
    require(len({c['file'] for c in cases}) == 28 and len({e['sha256'] for e in entries}) == 22,
            'duplicate screen case/content')
    validator_raw = regular_bytes(ROUND / 'validation/matched_bench.hip', 'screen matched validator')
    cmake = regular_bytes(P2 / '第二题/测试代码/CMakeLists.txt', 'official CMake').decode().replace('test_spmm', 'matched_bench')
    return dict(scope='combination_screen', rounds=2, iters=200, panels=['public', 'tuning'],
                frozen=None, freeze_raw=None, freeze_sha256=None, sources=sources, versions=versions,
                remote=remote, remote_root=remote_root, scripts=scripts, cases=cases, metadata=metadata,
                manifest_sha256=reference['manifest_sha256'], manifest_hashes={'tuning': sha(tuning_raw)},
                validator=dict(name='matched_bench.hip', sha256=sha(validator_raw), content=base64.b64encode(validator_raw).decode()),
                matched_cmake_sha256=sha(cmake.encode()),
                freshness=dict(scope='exposed_tuning_only', actual_fresh_holdout_reviewed=False, tuning_cases=22))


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


def paired_reports(rows, context):
    control, candidate = context['versions']
    reports = {}
    for case in context['cases']:
        name = case['file']
        pairs = []
        for pair in range(context['rounds']):
            base = rows[(pair, control, name)]['candidate_ms']
            proposed = rows[(pair, candidate, name)]['candidate_ms']
            ratio = number(base / proposed, 'derived paired ratio', positive=True)
            delay = number(proposed / base - 1, 'derived candidate delay', signed=True)
            pairs.append(dict(pair=pair, order='AB' if pair % 2 == 0 else 'BA', control_ms=base,
                              candidate_ms=proposed, control_over_candidate_ratio=ratio, candidate_delay_fraction=delay))
        median = number(statistics.median(p['control_over_candidate_ratio'] for p in pairs), 'derived median ratio', positive=True)
        median_delay = number(1 / median - 1, 'derived median delay', signed=True)
        median_delay_percent = number(100 * median_delay, 'derived median delay percent', signed=True)
        slower = [p['pair'] for p in pairs if p['candidate_delay_fraction'] > 0]
        reports[name] = dict(panel=case['panel'], median_of_paired_ratios=median, speedup_median=median,
                             raw_speedups=[p['control_over_candidate_ratio'] for p in pairs],
                             control_ms=[p['control_ms'] for p in pairs], candidate_ms=[p['candidate_ms'] for p in pairs],
                             median_delay_fraction=median_delay, median_delay_percent=median_delay_percent,
                             slower_pairs=len(slower), slower_pair_indices=slower,
                             delay_gt5_percent_pairs=sum(p['candidate_delay_fraction'] > .05 for p in pairs),
                             delay_over_10_percent_pairs=[p['pair'] for p in pairs if p['candidate_delay_fraction'] > .1],
                             delay_over_10_percent_all_pairs=all(p['candidate_delay_fraction'] > .1 for p in pairs), pairs=pairs)
    panels = {}
    groups = [('public', [c for c in context['cases'] if c['panel'] == 'public'], 'public_gm_min'),
              ('public_without_N40', [c for c in context['cases'] if c['panel'] == 'public' and
                                     context['metadata'][c['relative']]['N'] != 40], 'public_gm_without_unchanged_N40_min'),
              ('holdout', [c for c in context['cases'] if c['panel'] == 'holdout'], 'fresh_holdout_gm_min')]
    if context['scope'] == 'combination_screen':
        groups = [('public', [c for c in context['cases'] if c['panel'] == 'public'], None),
                  ('tuning', [c for c in context['cases'] if c['panel'] == 'tuning'], None)]
    for panel, cases, threshold_field in groups:
        require(cases, 'empty metric panel')
        gm = number(math.exp(sum(math.log(reports[c['file']]['median_of_paired_ratios']) for c in cases) / len(cases)),
                    'derived panel geometric mean', positive=True)
        per_pair = []
        for pair in range(context['rounds']):
            value = number(math.exp(sum(math.log(reports[c['file']]['pairs'][pair]['control_over_candidate_ratio'])
                                       for c in cases) / len(cases)), 'derived per-pair geometric mean', positive=True)
            per_pair.append(dict(pair=pair, equal_case_geometric_mean=value))
        threshold = context['frozen']['acceptance'][threshold_field] if threshold_field else None
        worst = max(cases, key=lambda case: reports[case['file']]['median_delay_percent'])['file']
        panels[panel] = dict(case_count=len(cases), equal_case_geometric_mean=gm, equal_case_gm=gm, minimum=threshold,
                             threshold_met=gm >= threshold if threshold is not None else None, per_pair=per_pair,
                             worst_case=worst, worst_median_delay_percent=reports[worst]['median_delay_percent'])
    return reports, panels


def review_measure(evidence, receipts, context):
    cursor = Cursor(evidence['lines'])
    payload = expected_payload(context, 'measure')
    same(cursor.json('QUALIFICATION_PLAN'), {key: payload[key] for key in
         ('versions', 'sources', 'rounds', 'iters', 'panels', 'cases', 'scope')}, 'measurement plan/command binding')
    rows = {}
    postchecks = {}
    reference_metrics = {}
    inventory = []
    for pair in range(context['rounds']):
        order = context['versions'] if pair % 2 == 0 else list(reversed(context['versions']))
        for position, version in enumerate(order):
            same(cursor.json('QUALIFY_PROCESS_BEGIN'), dict(pair=pair, version=version, order=position,
                 receipt=receipts[version]), 'six-pair AB/BA process/independent receipt inventory')
            command = ['timeout', '1800', context['remote'] + '/versions/' + version + '/matched_bench-build/matched_bench', str(context['iters'])]
            command += [context['remote_root'] + '/' + c['relative'] for c in context['cases']]
            same(cursor.json('COMMAND'), command, 'matched process argv')
            same(cursor.json('MATCHED_MODE'), MODE, 'matched mode/stream/offset/warmup')
            for case in context['cases']:
                path = context['remote_root'] + '/' + case['relative']
                post = cursor.json('MATCHED_POSTCHECK')
                keys(post, ('file', 'finite', 'guards', 'max_error', 'reference_norm', 'tolerance', 'pass'), 'matched postcheck')
                require(post['file'] == path and all(post[k] is True for k in ('finite', 'guards', 'pass')),
                        'postcheck case/finite/guard/pass differs')
                error = number(post['max_error'], 'postcheck error')
                norm = number(post['reference_norm'], 'postcheck norm')
                tolerance = number(post['tolerance'], 'postcheck tolerance', positive=True)
                require(math.isclose(tolerance, 1e-3 + 1e-4 * norm, rel_tol=1e-11, abs_tol=5e-16)
                        and error <= tolerance, 'postcheck original global tolerance failed')
                immutable = dict(reference_norm=norm, tolerance=tolerance)
                if case['file'] in reference_metrics:
                    same(immutable, reference_metrics[case['file']], 'immutable per-input reference across versions/pairs')
                else:
                    reference_metrics[case['file']] = immutable
                if context['metadata'][case['relative']]['nnz'] == 0:
                    require(norm == 0 and tolerance == .001, 'zero-nnz reference norm/tolerance differs')
                row = cursor.json('PRECISION')
                keys(row, ('file', 'iters', 'candidate_ms', 'baseline_ms', 'speedup', 'gflops', 'mode'), 'precision observation')
                same({key: row[key] for key in ('file', 'iters', 'baseline_ms', 'speedup', 'mode')},
                     dict(file=path, iters=context['iters'], baseline_ms=None, speedup=None, mode=MODE['mode']),
                     'precision case/iteration/scope')
                duration = number(row['candidate_ms'], 'event duration', positive=True)
                throughput = number(row['gflops'], 'throughput')
                shape = context['metadata'][case['relative']]
                expected_throughput = number((2 * shape['nnz'] * shape['N']) / (duration * 1e6), 'derived throughput')
                require(math.isclose(throughput, expected_throughput, rel_tol=2e-11, abs_tol=1e-12),
                        'throughput differs from actual input shape and duration')
                key = (pair, version, case['file'])
                require(key not in rows, 'duplicate precision observation')
                rows[key] = row
                postchecks[key] = post
            cursor.exact('MATCHED_ALL_DATASETS_PASSED')
            same(cursor.json('QUALIFY_PROCESS_END'), dict(pair=pair, version=version, exit_code=0),
                 'matched process exit/postcheck')
            inventory.append(dict(pair=pair, version=version, order=position, exit_code=0))
    cursor.exact('QUALIFICATION_PASS')
    require(cursor.index == len(cursor.lines), 'trailing/duplicate records after qualification pass')
    processes, observations = (12, 312) if context['scope'] == 'final_acceptance' else (4, 112)
    require(len(inventory) == processes and len(rows) == len(postchecks) == observations, 'qualification matrix differs')
    cases, panels = paired_reports(rows, context)
    sensitivity = panels.pop('public_without_N40', None)
    return dict(inventory=inventory, row_count=len(rows), postcheck_count=len(postchecks), cases=cases, panels=panels,
                public_without_N40=sensitivity,
                thresholds_met=(all(panel['threshold_met'] for panel in panels.values()) and sensitivity['threshold_met'])
                               if context['scope'] == 'final_acceptance' else None,
                regression_review_required=any(case['delay_over_10_percent_pairs'] for case in cases.values()),
                raw_rows=[dict(pair=p, version=v, **row, postcheck=postchecks[(p, v, name)])
                          for (p, v, name), row in rows.items()])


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


def recorded_build_receipts(context=None):
    if context is None:
        folders = [folder for folder in sorted((ROUND / 'logs').glob('*-matched-build'))
                   if (folder / 'exit-code.txt').is_file() and (folder / 'exit-code.txt').read_text().strip() == '0']
        require(folders, 'no successful matched build evidence')
        context = load_screen_context(load_payload(folders[-1] / 'run.log')['versions'])
    return recorded_build_bundle(context)[1]


def analyze(log, build_log=None, synthetic=False, require_acceptance=False):
    if require_acceptance:
        context = load_context()
    else:
        declared = load_payload(log)
        require(declared.get('scope') in ('combination_screen', 'final_acceptance'), 'unknown qualification scope')
        context = load_context() if declared['scope'] == 'final_acceptance' else load_screen_context(declared['versions'])
    if build_log is not None:
        build = bundle(build_log, 'build', context, synthetic)
        receipts = build_receipts(build, context)
    else:
        build, receipts = recorded_build_bundle(context, synthetic)
    measure = bundle(log, 'measure', context, synthetic)
    result = review_measure(measure, receipts, context)
    return dict(schema='wide_dispatch_qualification_review_v1', parser_pass=True, status='MATCHED_EVIDENCE_PASS',
                scope=context['scope'], evidence_kind='synthetic_no_GPU' if synthetic else 'saved_runner_logs',
                actual_GPU_validation_claim=False if synthetic else 'Complete supplied runner logs reviewed; no independent live rehash.',
                final_acceptance_decision=False, runtime_gate_reviewed=False,
                freeze_sha256=context['freeze_sha256'], source_sha256=context['sources'], versions=context['versions'],
                validator_sha256=context['validator']['sha256'], freshness=context['freshness'],
                manifest_sha256=context['manifest_sha256'], data_manifest_sha256=context['manifest_hashes'],
                tool_sha256=sha(regular_bytes(ROUND / 'tools/qualify_new.py', 'qualification tool')),
                command_script_sha256={mode: sha(script.encode()) for mode, script in context['scripts'].items()},
                iterations=context['iters'], pairs=context['rounds'], process_count=len(result['inventory']),
                receipts=receipts, log=str(Path(log).absolute()), log_sha256=measure['log_sha256'],
                command_sha256=measure['command_sha256'],
                build_receipts=receipts, build_evidence={k: v for k, v in build.items() if k != 'lines'},
                measure_evidence={k: v for k, v in measure.items() if k != 'lines'}, **result,
                protocol_gaps=[
                    'Separate official/static/dynamic/offset/stream/numerical/auxiliary gates are not replaced by this review.',
                    'QUALIFICATION_PASS binds the trusted tool post-run source/ELF/input/protected-manifest checks; the tool emits no separate artifact postcheck record.',
                    'The current tool does not re-read validator, flags, CMake or the acceptance-freeze file after timing.',
                    'Threshold success does not resolve material per-case/per-pair regressions or imply a hidden score/rank.',
                ])


def audit(path, require_acceptance=False, builds=None, build_log=None):
    """Compatible read-only API; externally supplied receipts cannot bypass saved build evidence."""
    result = analyze(path, build_log=build_log, require_acceptance=require_acceptance)
    if builds is not None:
        same(result['receipts'], builds, 'caller-supplied versus independently reviewed build receipts')
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('logs', type=Path, nargs='+')
    parser.add_argument('--build-log', type=Path, help='Exact separate successful build bundle; otherwise discover and verify this round.')
    parser.add_argument('--require-acceptance', action='store_true', help='Reject screening; require the pre-holdout freeze and complete final matrix.')
    parser.add_argument('--synthetic', action='store_true', help='Require explicit fabricated/no-GPU markers in both logs.')
    parser.add_argument('--out', type=Path)
    args = parser.parse_args(argv)
    try:
        reports = [analyze(path, args.build_log, args.synthetic, args.require_acceptance) for path in args.logs]
        result = dict(parser_pass=True, status='MATCHED_EVIDENCE_PASS', panels=reports)
        # Serialization is part of validation, so a derived nonfinite cannot escape as a passing result.
        output = json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False) + '\n'
    except (Rejected, OSError, ValueError, KeyError, TypeError, IndexError, SyntaxError, OverflowError,
            ZeroDivisionError, struct.error) as error:
        result = dict(schema='wide_dispatch_qualification_review_v1', parser_pass=False, status='MATCHED_EVIDENCE_FAIL',
                      evidence_kind='synthetic_no_GPU' if args.synthetic else 'incomplete_or_rejected_runner_logs',
                      actual_GPU_validation_claim=False, final_acceptance_decision=False, panels=[], error=str(error))
        output = json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False) + '\n'
    if args.out:
        args.out.write_text(output)
    print(output, end='')
    return 0 if result['parser_pass'] else 1


if __name__ == '__main__':
    sys.exit(main())
