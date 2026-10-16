#!/usr/bin/env python3
"""Read-only audit of the two-pair, exposed N260 dynamic screen; never final acceptance."""
import argparse
import ast
import base64
import importlib.util
import json
import math
from pathlib import Path
import re
import shlex
import statistics
import zlib

HERE = Path(__file__).resolve().parent
ROUND = HERE.parent


def module(name, path):
    spec = importlib.util.spec_from_file_location(name,path)
    result = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(result)
    return result


A = module('auxiliary_grammar',HERE/'analyze_auxiliary.py')
Q = module('qualification_grammar',HERE/'analyze_qualification.py')


def command_bundle(path, payload, script):
    path = Path(path).resolve(); folder = path.parent
    exit_raw = (folder/'exit-code.txt').read_bytes()
    A.require(exit_raw.strip() == b'0','nonzero/incomplete dynamic screen outer exit')
    command_raw = (folder/'command.sh').read_bytes()
    command = command_raw.decode().rstrip('\n')
    parts = shlex.split(command)
    A.require(len(parts) == 3 and parts[:2] == ['python3','-c'],'wrong dynamic screen command layout')
    first,body = parts[2].split('\n',1)
    tree = ast.parse(first)
    A.require(len(tree.body) == 1 and isinstance(tree.body[0],ast.Assign) and
              len(tree.body[0].targets) == 1 and isinstance(tree.body[0].targets[0],ast.Name) and
              tree.body[0].targets[0].id == 'payload','missing literal dynamic payload')
    A.same(ast.literal_eval(tree.body[0].value),payload,'dynamic command payload')
    A.require(body == script,'dynamic command body differs from the current tool')
    actual = command
    if len(command) > 40000:
        packed = base64.b64encode(zlib.compress(parts[2].encode(),9)).decode()
        loader = 'import base64,zlib; exec(zlib.decompress(base64.b64decode('+repr(packed)+')).decode())'
        actual = 'python3 -c '+shlex.quote(loader)
    command_json_raw = (folder/'command.json').read_bytes()
    A.same(A.strict_json(command_json_raw),dict(runner=str(A.P2/'tools/new-account/dcu-run-new'),command=actual),
           'dynamic runner/compressed command')
    raw = path.read_bytes(); A.require(b'\0' not in raw,'NUL in dynamic raw log')
    lines = raw.decode().splitlines()
    if tuple(lines[:3]) == A.SSH_PREAMBLE: lines = lines[3:]
    A.require(not any('SYNTHETIC' in line for line in lines),'synthetic evidence cannot be a real dynamic screen')
    return dict(path=str(path),log_sha256=A.sha(raw),command_sha256=A.sha(command_raw),
                command_json_sha256=A.sha(command_json_raw),outer_exit_code=0,
                exit_file_sha256=A.sha(exit_raw),lines=lines)


def analyze(path, matched_build_log=None):
    tool = ROUND/'tools/dynamic_screen_new.py'
    source_node = Q.assignment(tool,'sources','main')
    A.require(isinstance(source_node,ast.DictComp) and len(source_node.generators) == 1,
              'unsupported dynamic tool version selector')
    versions = ast.literal_eval(source_node.generators[0].iter)
    context = Q.load_screen_context(versions)
    if matched_build_log is None:
        build,matched = Q.recorded_build_bundle(context)
    else:
        build = Q.bundle(Path(matched_build_log),'build',context)
        matched = Q.build_receipts(build,context)
    A.require(len({r['compile_flags_sha256'] for r in matched.values()}) == 1,'matched build compiler configuration differs')
    library = A.string_expr(A.literal_assignment(A.P2/'tools/new-account/p2_new_common.py','REMOTE_LIBRARY'),{})
    setup = A.string_expr(A.literal_assignment(ROUND/'tools/research_new.py','REMOTE_SETUP'),{'REMOTE_LIBRARY':library})
    script = A.string_expr(A.literal_assignment(tool,'script'),{'REMOTE_SETUP':setup})
    validator_entries = []
    for name in ('probe_dynamic_first.hip','stage3_validate.hip'):
        raw = (ROUND/'validation'/name).read_bytes()
        validator_entries.append(dict(name=name,sha256=A.sha(raw),content=base64.b64encode(raw).decode()))
    payload = dict(remote=context['remote'],manifest_sha256=context['manifest_sha256'],sources=context['sources'],
                   pairs=2,validators=validator_entries)
    evidence = command_bundle(path,payload,script)
    A.SOURCES = context['sources']; A.REMOTE = context['remote']
    A.VALIDATORS = {entry['name']:entry['sha256'] for entry in validator_entries}
    A.FROZEN_COMPILE_FLAGS_SHA = next(iter(matched.values()))['compile_flags_sha256']
    # Reuse the strict probe grammar, while binding compiler identity to the
    # independently audited pre-freeze matched build rather than a nonexistent freeze.
    records = []; plan_index = None
    for index,line in enumerate(evidence['lines']):
        if line.startswith('DYNAMIC_SCREEN_PLAN '): plan_index = index; break
        if line.startswith('COMMAND '): records.append(('COMMAND',A.strict_json(line[8:])))
        elif line.startswith('DYNAMIC_SCREEN_RECEIPT '):
            records.append(('DYNAMIC_SCREEN_RECEIPT',A.strict_json(line.split(' ',1)[1])))
        else:
            A.require(not re.search(r'\b(?:Traceback|FAIL|ERROR|Error|error:)\b|^DYNAMIC_SCREEN|^FIRST_',line),
                      'unexpected failure/protocol line during dynamic build')
    A.require(plan_index is not None,'missing dynamic screen plan')
    expected = []; receipts = {}
    for version in versions:
        wrapper = context['remote']+'/versions/'+version+'/probe_dynamic_first-src'
        directory = context['remote']+'/versions/'+version+'/probe_dynamic_first-build'
        expected.extend([('COMMAND',['cmake','-S',wrapper,'-B',directory]),
                         ('COMMAND',['cmake','--build',directory,'-j2'])])
        A.require(len(records) > len(expected),'missing integrated dynamic build receipt')
        tag,receipt = records[len(expected)]
        A.require(tag == 'DYNAMIC_SCREEN_RECEIPT','wrong integrated dynamic build order')
        A.validate_receipt(receipt,version,'probe_dynamic_first')
        receipts[version] = receipt; expected.append((tag,receipt))
    A.same(records,expected,'integrated dynamic build inventory')
    cursor = A.Cursor(evidence['lines'][plan_index:])
    A.same(cursor.json('DYNAMIC_SCREEN_PLAN'),payload,'dynamic plan/command binding')
    rows = {}; inventory = []; tolerances = {}
    for pair in range(2):
        order = versions if pair%2 == 0 else list(reversed(versions))
        for position,version in enumerate(order):
            A.same(cursor.json('DYNAMIC_SCREEN_PROCESS_BEGIN'),
                   dict(pair=pair,order=position,version=version,receipt=receipts[version]),'two-pair ABBA schedule/receipt')
            for case,record in A.dynamic_process(cursor).items():
                if case in tolerances:
                    A.require(record['reference_tolerance'] == tolerances[case],'dynamic per-frame reference differs across version/pair')
                else: tolerances[case] = record['reference_tolerance']
                rows[(pair,version,case)] = record
            A.same(cursor.json('DYNAMIC_SCREEN_PROCESS_END'),dict(pair=pair,version=version,exit_code=0),
                   'dynamic process exit')
            inventory.append(dict(pair=pair,order=position,version=version,exit_code=0))
    A.same(cursor.json('DYNAMIC_SCREEN_POSTCHECK'),dict(sources=context['sources'],receipts=list(receipts.values())),
           'dynamic post-run source/validator/ELF/flags receipt')
    cursor.exact('DYNAMIC_SCREEN_PASS')
    A.require(cursor.index == len(cursor.lines),'trailing/duplicate dynamic protocol records')
    cases = []
    for frame in A.FRAMES:
        observations = []
        for pair in range(2):
            control = rows[(pair,versions[0],frame['case'])]['first_after_update_median_wall_us']
            candidate = rows[(pair,versions[1],frame['case'])]['first_after_update_median_wall_us']
            ratio = A.number(control/candidate,'dynamic paired ratio',positive=True)
            delay = 100*(candidate/control-1)
            A.require(math.isfinite(delay),'nonfinite dynamic paired delay')
            observations.append(dict(pair=pair,order='AB' if pair%2 == 0 else 'BA',control_wall_us=control,
                                     candidate_wall_us=candidate,control_over_candidate_ratio=ratio,candidate_delay_percent=delay))
        median = A.number(statistics.median(o['control_over_candidate_ratio'] for o in observations),'dynamic two-pair median ratio',positive=True)
        cases.append(dict(**frame,pairs=observations,median_of_two_paired_ratios=median,
                          all_pairs_delay_gt10_percent=all(o['candidate_delay_percent'] > 10 for o in observations)))
    gm = A.number(math.exp(statistics.mean(math.log(c['median_of_two_paired_ratios']) for c in cases)),
                  'dynamic frame equal-case geometric mean',positive=True)
    return dict(schema='wide_dispatch_dynamic_screen_review_v1',parser_pass=True,status='DYNAMIC_SCREEN_EVIDENCE_PASS',
                scope='pre_freeze_exposed_N260_dynamic_screen',final_acceptance=False,freeze_sha256=None,
                source_sha256=context['sources'],validator_sha256=A.VALIDATORS,
                protected_reference_sha256=context['manifest_sha256'],pairs=2,process_count=4,
                selected_frames=4,repeats=200,measured_calls=3200,requested_stream='nondefault_nonblocking',
                timing_scope='first ns_spmm plus passed-stream wait after external upload/poison/sync; no HIP events',
                event_primary_metric_included=False,log=str(Path(path).resolve()),log_sha256=evidence['log_sha256'],
                command_sha256=evidence['command_sha256'],tool_sha256=A.sha(tool.read_bytes()),command_script_sha256=A.sha(script.encode()),
                receipts=receipts,matched_build_receipts=matched,matched_build_evidence={k:v for k,v in build.items() if k!='lines'},
                evidence={k:v for k,v in evidence.items() if k!='lines'},process_inventory=inventory,
                cases=cases,equal_frame_geometric_mean=gm,
                sustained_gt10_percent_cases=[c['case'] for c in cases if c['all_pairs_delay_gt10_percent']],
                protocol_gaps=['Only two exposed-data screening pairs; six-pair final auxiliary evidence remains required.',
                    'Probe argv is bound to the exact saved script; this tool does not emit a separate process COMMAND line.',
                    'Dynamic observations omit reference_inf; per-frame tolerance consistency and zero-nnz tolerance are checked, not a complete independent recomputation.',
                    'The postcheck emits full source/validator/ELF/flags receipts; protected-manifest completion is bound to exact script and final marker.'])


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('log',type=Path); p.add_argument('--matched-build-log',type=Path); p.add_argument('--out',type=Path)
    args = p.parse_args()
    try: result = analyze(args.log,args.matched_build_log)
    except (ValueError,OSError,KeyError,TypeError,IndexError,SyntaxError,OverflowError,ZeroDivisionError) as error:
        result = dict(schema='wide_dispatch_dynamic_screen_review_v1',parser_pass=False,status='DYNAMIC_SCREEN_EVIDENCE_FAIL',
                      scope='pre_freeze_exposed_N260_dynamic_screen',final_acceptance=False,error=str(error))
    output = json.dumps(result,ensure_ascii=False,indent=2,allow_nan=False)+'\n'
    if args.out: args.out.write_text(output)
    print(output,end=''); return 0 if result['parser_pass'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
