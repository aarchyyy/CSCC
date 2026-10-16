#!/usr/bin/env python3
"""Freeze reviewed sources before fresh data, after auditing saved screen bundles.

This command reads local evidence only.  Preparing a freeze is neither final GPU
acceptance nor permission to change a source after holdout exposure.
"""
import ast
import datetime
import hashlib
import importlib.util
import json
from pathlib import Path
import sys

# The imported evidence reviewers are read-only; do not create cache artifacts.
sys.dont_write_bytecode = True

ROUND = Path(__file__).resolve().parents[1]
SOURCES = {'current_control': '55363c42e20443d10f9149dcfa4ae9ca79e28146dcd4e721db1bb4cfdd1b64a0',
           'wave64_fp64_guarded': 'd429c2634b07251ef19c70bd63a21531747ac7d10024f625937c112065b77acc'}
REVIEWED_SPEC_SHA256 = '658a8e329934fdb986c72a5e967d48015c10afd2f061725ae7bab369c14937af'
REVIEWED_GENERATOR_SHA256 = 'd6d51f4e9cbd6fa88762c480a12c8c70e74276df3046886633a045db7ccad5f6'
REVIEWED_PROTOCOL_SHA256 = 'eb334b222429b172999ffef095aa52ee1684192670963c97022980cf4f119701'
NEGATIVE_SOURCE_SHA256 = '4ba2d7882df0c6b6d430c84594f38dbe8cc168a72351f266be3bb6efd51dd497'


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def require(condition, message):
    if not condition:
        raise ValueError(message)


def regular(path):
    path = Path(path).absolute()
    require(path.is_file() and not path.is_symlink() and path.resolve() == path,
            'Missing/nonregular/symlinked frozen input: ' + str(path))
    return path


def reviewer(name):
    path = regular(ROUND/'reviews'/('analyze_' + name + '.py'))
    spec = importlib.util.spec_from_file_location('_freeze_' + name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def closed_holdout():
    # exists() alone misses a dangling symlink.  Even an empty holdout directory
    # is disallowed: this declaration must precede every fresh-data write.
    for path in (ROUND/'acceptance-freeze.json', ROUND/'data/holdout'):
        if path.exists() or path.is_symlink():
            raise ValueError('Source/protocol must freeze before any fresh holdout; no overwrite')
    data = ROUND/'data'
    require(data.is_dir() and not data.is_symlink() and data.resolve() == data.absolute(),
            'Data directory is missing or symlinked')
    tuning = data/'tuning'
    require(tuning.is_dir() and not tuning.is_symlink() and tuning.resolve() == tuning.absolute(),
            'Tuning directory is missing or symlinked')
    require(all(path.parent == tuning for path in data.rglob('*.bin')),
            'Input data already exists outside the exposed tuning panel')


def log_path(value, suffix):
    require(isinstance(value, str), 'Evidence log path must be a string')
    path = Path(value)
    require(path.is_absolute() and path.name == 'run.log' and
            path.parent.parent == (ROUND/'logs').absolute() and
            path.parent.name.endswith('-' + suffix), 'Evidence log is outside this round/scope')
    return regular(path)


def bundle_paths(path):
    return [path.parent/name for name in ('run.log', 'command.sh', 'command.json', 'exit-code.txt')]


def data_gate(q):
    """Inspect declared specifications and existing bytes; never call a generator."""
    specs_path = regular(ROUND/'data/design-specifications.json')
    generator = regular(ROUND/'validation/fresh_design_data.py')
    protocol_path = regular(ROUND/'protocol.json')
    require(sha(specs_path) == REVIEWED_SPEC_SHA256 and sha(generator) == REVIEWED_GENERATOR_SHA256,
            'Reviewed data specifications/generator changed')
    require(sha(protocol_path) == REVIEWED_PROTOCOL_SHA256, 'Reviewed design protocol changed')
    specs = q.strict_json(specs_path.read_text())
    protocol = q.strict_json(protocol_path.read_text())
    q.same({key: protocol[key] for key in ('round', 'status', 'formal_source_sha256', 'candidate_source_sha256')},
           dict(round=ROUND.name, status='NEW_DESIGN_ROUND_NOT_FROZEN',
                formal_source_sha256=SOURCES['current_control'],
                candidate_source_sha256=SOURCES['wave64_fp64_guarded']), 'reviewed design declaration')
    require(specs['generator_sha256'] == sha(generator) and
            specs['baseline_source_sha256'] == SOURCES['current_control'], 'Data provenance differs')
    # specifications() is a literal return.  Read its AST rather than importing
    # or executing the data generator (including --verify-existing).
    tree = ast.parse(generator.read_text())
    functions = [node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name == 'specifications']
    require(len(functions) == 1 and len(functions[0].body) == 1 and
            isinstance(functions[0].body[0], ast.Return), 'Generator specifications are no longer literal')
    q.same(specs['cases'], ast.literal_eval(functions[0].body[0].value), 'generator/specification cases')
    cases = specs['cases']
    require(isinstance(cases, list) and len(cases) == 42, 'Expected exactly 22 tuning plus 20 fresh specifications')
    groups = {panel: [entry for entry in cases if entry['panel'] == panel] for panel in ('tuning', 'holdout')}
    for panel, count in (('tuning', 22), ('holdout', 20)):
        require(len(groups[panel]) == count and len({q.filename(e['file']) for e in groups[panel]}) == count,
                'Specification inventory differs: ' + panel)
    for field in ('seed', 'columns_seed', 'values_seed', 'dense_seed'):
        exposed = [entry[field] for entry in groups['tuning']]
        fresh = [entry[field] for entry in groups['holdout']]
        require(all(type(value) is int for value in exposed + fresh) and
                len(set(fresh)) == 20 and not set(fresh).intersection(exposed),
                'Fresh seed independence failed: ' + field)
    require([entry['seed'] for entry in groups['holdout']] == list(range(20261012901, 20261012921)),
            'Fresh holdout seed schedule differs')
    # The qualification context rehashes every protected/public/tuning file,
    # validates NSSP headers/shapes and checks each tuning entry against specs.
    context = q.load_screen_context(list(SOURCES))
    q.same(context['sources'], SOURCES, 'reviewed current screen sources')
    tuning_path = regular(ROUND/'data/tuning/manifest.json')
    tuning = q.strict_json(tuning_path.read_text())
    require(type(tuning['total_bytes']) is int and tuning['total_bytes'] ==
            sum(entry['bytes'] for entry in tuning['cases']) == specs['expected_panel_bytes']['tuning'],
            'Tuning panel total bytes differ')
    require({path.name for path in (ROUND/'data/tuning').glob('*.bin')} ==
            {entry['file'] for entry in groups['tuning']}, 'Unexpected/missing tuning dataset')
    return context, dict(fixture_spec_sha256=sha(specs_path), generator_sha256=sha(generator),
                        design_protocol_sha256=sha(protocol_path), tuning_manifest_sha256=sha(tuning_path),
                        fresh_holdout_specifications=20, fresh_holdout_seeds_independent=True,
                        fresh_holdout_generated_at_freeze=False)


def screen_gate(q, context):
    path = regular(ROUND/'reviews/screen-independent.json')
    saved = q.strict_json(path.read_text())
    q.keys(saved, ('parser_pass', 'status', 'panels'), 'screen review')
    require(saved['parser_pass'] is True and saved['status'] == 'MATCHED_EVIDENCE_PASS' and
            isinstance(saved['panels'], list) and len(saved['panels']) == 1,
            'Missing one complete independent public+tuning screen')
    declared = saved['panels'][0]
    log = log_path(declared['log'], 'qualification')
    build = log_path(declared['build_evidence']['path'], 'matched-build')
    paths = [path] + bundle_paths(log) + bundle_paths(build)
    before = fingerprints(paths)
    current = q.analyze(log, build_log=build)
    q.same(saved, dict(parser_pass=True, status='MATCHED_EVIDENCE_PASS', panels=[current]),
           'saved versus freshly audited screen review')
    require(current['parser_pass'] is True and current['scope'] == 'combination_screen' and
            current['evidence_kind'] == 'saved_runner_logs' and current['freeze_sha256'] is None,
            'Screen is not real pre-freeze evidence')
    q.same({key: current[key] for key in ('pairs', 'iterations', 'process_count', 'row_count', 'postcheck_count')},
           dict(pairs=2, iterations=200, process_count=4, row_count=112, postcheck_count=112),
           'two-pair full screen matrix')
    q.same(current['source_sha256'], SOURCES, 'screen source identities')
    q.same(current['versions'], list(SOURCES), 'screen versions/order')
    q.same(current['manifest_sha256'], context['manifest_sha256'], 'screen protected reference')
    q.keys(current['panels'], ('public', 'tuning'), 'screen metric panels')
    for panel, count in (('public', 6), ('tuning', 22)):
        metrics = current['panels'][panel]
        require(type(metrics['case_count']) is int and metrics['case_count'] == count,
                'Incomplete screen panel: ' + panel)
        require(q.number(metrics['equal_case_gm'], panel + ' screen GM', positive=True) >= 1.05,
                'Screen does not justify fresh acceptance: ' + panel)
    require(not any(case['delay_over_10_percent_all_pairs'] for case in current['cases'].values()),
            'Screen contains a sustained >10% per-case regression; review before fresh data')
    require(before == fingerprints(paths), 'Screen evidence changed during audit')
    return current, paths


def dynamic_gate(q, screen):
    path = regular(ROUND/'reviews/dynamic-screen-independent.json')
    saved = q.strict_json(path.read_text())
    require(saved['schema'] == 'wide_dispatch_dynamic_screen_review_v1' and saved['parser_pass'] is True and
            saved['status'] == 'DYNAMIC_SCREEN_EVIDENCE_PASS' and
            saved['scope'] == 'pre_freeze_exposed_N260_dynamic_screen' and saved['final_acceptance'] is False,
            'Missing complete independent pre-freeze dynamic screen')
    log = log_path(saved['log'], 'dynamic-screen')
    build = log_path(saved['matched_build_evidence']['path'], 'matched-build')
    paths = [path] + bundle_paths(log) + bundle_paths(build)
    before = fingerprints(paths)
    dynamic = reviewer('dynamic_screen')
    current = dynamic.analyze(log, matched_build_log=build)
    q.same(saved, current, 'saved versus freshly audited dynamic screen review')
    q.same(current['source_sha256'], SOURCES, 'dynamic source identities')
    q.same(current['matched_build_receipts'], screen['build_receipts'], 'screen/dynamic matched ELF and flags')
    q.same(current['matched_build_evidence'], screen['build_evidence'], 'screen/dynamic independent build bundle')
    q.same({key: current[key] for key in ('pairs', 'process_count', 'selected_frames', 'repeats', 'measured_calls')},
           dict(pairs=2, process_count=4, selected_frames=4, repeats=200, measured_calls=3200),
           'two-pair N260 dynamic screen matrix')
    require(current['freeze_sha256'] is None and current['sustained_gt10_percent_cases'] == [],
            'Dynamic screen contains a sustained >10% frame regression; review before fresh data')
    require(before == fingerprints(paths), 'Dynamic evidence changed during audit')
    return current, paths


def fingerprints(paths):
    return {str(regular(path).relative_to(ROUND)): sha(path) for path in sorted(set(paths))}


def prepare_freeze():
    """Return the declaration after local re-audit; this function writes nothing."""
    closed_holdout()
    for version, wanted in SOURCES.items():
        source = regular(ROUND/('control/solution_template.hip' if version == 'current_control'
                                else 'candidates/' + version + '.hip'))
        require(sha(source) == wanted, 'Reviewed source changed: ' + version)
    negative = regular(ROUND/'candidates/negative_fp64_ungated_v2.hip')
    require(sha(negative) == NEGATIVE_SOURCE_SHA256, 'Reviewed negative-control source changed')
    q = reviewer('qualification')
    initial = [ROUND/'protocol.json', ROUND/'reference-manifest.json', ROUND/'data/design-specifications.json',
               ROUND/'data/tuning/manifest.json', ROUND/'control/solution_template.hip',
               ROUND/'candidates/wave64_fp64_guarded.hip', negative, Path(__file__).absolute()]
    initial += list((ROUND/'validation').glob('*')) + list((ROUND/'data/tuning').glob('*.bin'))
    initial += [ROUND/'reviews'/name for name in ('analyze_qualification.py', 'analyze_dynamic_screen.py',
                                                'analyze_auxiliary.py', 'screen-independent.json',
                                                'dynamic-screen-independent.json')]
    initial += [ROUND/'tools'/name for name in ('research_new.py', 'qualify_new.py', 'dynamic_screen_new.py')]
    before = fingerprints(initial)
    context, data_evidence = data_gate(q)
    screen, screen_paths = screen_gate(q, context)
    dynamic, dynamic_paths = dynamic_gate(q, screen)
    receipts = screen['build_receipts']
    evidence = fingerprints(screen_paths + dynamic_paths)
    require(before == fingerprints(initial), 'A local source/protocol/data/reviewer changed during freeze review')
    closed_holdout()
    return dict(data_evidence=data_evidence, screen=screen, dynamic=dynamic, receipts=receipts,
                input_sha256={**before, **evidence})


def main():
    checked = prepare_freeze()
    receipts = checked['receipts']
    screen = checked['screen']
    dynamic = checked['dynamic']
    if (ROUND/'acceptance-freeze.json').exists() or (ROUND/'data/holdout').exists():
        raise ValueError('Source/protocol must freeze before any fresh holdout; no overwrite')
    freeze=dict(frozen=True,created_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),
        round=ROUND.name,candidates=SOURCES,
        validator_sha256=sha(ROUND/'validation/matched_bench.hip'),
        flags_sha256={v:r['flags_sha256'] for v,r in receipts.items()},
        compile_flags_sha256=next(iter(receipts.values()))['compile_flags_sha256'],
        matched_cmake_sha256=next(iter(receipts.values()))['cmake_sha256'],
        binaries={v:r['binary_sha256'] for v,r in receipts.items()},
        fixture_spec_sha256=sha(ROUND/'data/design-specifications.json'),
        protected_reference_sha256=json.loads((ROUND/'reference-manifest.json').read_text())['manifest_sha256'],
        protocol=dict(pairs=6,iters=200,panels=['public','holdout'],mode='matched_ns_only_event_v1',
            order='AB BA AB BA AB BA; two separate processes per pair; fixed identical case order',
            warmups=5,output_offset_bytes=16,summary='median six paired control/candidate ratios per case, equal-case geometric mean',
            scope='complete ns_spmm event call; initial/post full-output validation; no naive baseline timed'),
        acceptance=dict(public_gm_min=1.05,public_gm_without_unchanged_N40_min=1.05,fresh_holdout_gm_min=1.05,
            correctness='official18/18 both; expanded static/dynamic/offset/streams; numerical22, negative controls6 expected failures, boundaries24',
            regressions='Review every case and pair. Reject unexplained >10% delay in all six pairs; also reject persistent >10% N260 dynamic-frame delay. Report cold first-call costs separately; no unknown hidden weights used to excuse a regression.',
            stop='No source/guard/dispatch tuning after fresh holdout generation; failure keeps formal553.'),
        fixture_counts=dict(public=6,tuning_exposed=22,fresh_holdout=20),
        fresh_holdout_generated_at_freeze=False,
        source_boundary='Aligned N%4==0: wholewave only 128<=N<=256 or N>=512; aligned256<N<512 uses original control dual4.',
        prior_round='421 rejected; old holdout12 is exposed tuning in this round, not fresh acceptance.',
        negative_control_sources={'negative_fp64_ungated_v2': NEGATIVE_SOURCE_SHA256},
        screening_evidence_log_sha256=screen['log_sha256'],
        screening_review_sha256=sha(ROUND/'reviews/screen-independent.json'),
        screening_build_evidence=screen['build_evidence'],
        dynamic_screen_evidence_log_sha256=dynamic['log_sha256'],
        dynamic_screen_review_sha256=sha(ROUND/'reviews/dynamic-screen-independent.json'),
        dynamic_screen_receipts=dynamic['receipts'],
        dynamic_screen_evidence=dynamic['evidence'],
        pre_holdout_data_review=checked['data_evidence'],
        pre_holdout_input_sha256=checked['input_sha256'],
        additional_frozen_files={str(p.relative_to(ROUND)):sha(p) for p in sorted((ROUND/'validation').glob('*')) if p.is_file()},
        limitations=['Public block showed a small slowdown in the parent round; review current actual pairs.',
                     'N40 arithmetic is unchanged; larger module can still cost first-call latency.',
                     'Fresh20 is a declared research panel, not the hidden scoring distribution or proof of award odds.'])
    # Recheck immediately before the exclusive create.  The frozen declaration
    # includes the raw logs, saved commands, reviewers and exposed input hashes.
    require(checked['input_sha256'] == fingerprints([ROUND/path for path in checked['input_sha256']]),
            'An input changed after evidence review')
    closed_holdout()
    encoded = json.dumps(freeze, indent=2, allow_nan=False) + '\n'
    with (ROUND/'acceptance-freeze.json').open('x') as f:
        f.write(encoded)
    print(json.dumps(dict(status='PRE_HOLDOUT_FROZEN',sha256=sha(ROUND/'acceptance-freeze.json'),candidates=SOURCES)))


if __name__=='__main__':
    main()
