#!/usr/bin/env python3
"""Generate clearly synthetic auxiliary bundles and exercise fail-closed review.

No HIP compiler, GPU, SSH or remote runner is called. All timings and ELF
receipts below are fabricated. The generated positive is parser evidence only.
"""
import argparse
import copy
import importlib.util
import json
import shlex
import subprocess
import sys
import zlib
import base64
from pathlib import Path

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location('auxiliary_parser',HERE/'analyze_auxiliary.py')
A = importlib.util.module_from_spec(spec)
spec.loader.exec_module(A)


def jline(tag, value):
    return tag+' '+json.dumps(value,ensure_ascii=False)


def kvline(tag, value):
    return tag+' '+' '.join(k+'='+str(v) for k,v in value.items())


def receipts():
    saved = A.ROUND/'logs/20261011T101750Z-a9b74808-matched-build/run.log'
    matched = [A.strict_json(line.split(' ',1)[1]) for line in saved.read_text().splitlines()
               if 'RECEIPT ' in line]
    control = next(r for r in matched if r['version'] == 'current_control')
    A.require(control['source_sha256'] == A.SOURCES['current_control'],'saved matched flag source differs')
    matched_wrapper = A.REMOTE+'/versions/current_control/matched_bench-src'
    A.require(A.sha(control['flags'].replace(matched_wrapper,'<MATCHED_SOURCE_DIR>').encode()) == A.FROZEN_COMPILE_FLAGS_SHA,
              'saved matched flags differ from frozen common configuration')
    result = {}
    for version in A.SOURCES:
        for target in A.TARGETS:
            wrapper = A.REMOTE+'/versions/'+version+'/'+target+'-src'
            flags = control['flags'].replace(matched_wrapper,wrapper)
            result[(version,target)] = dict(version=version,target=target,source_sha256=A.SOURCES[version],
                binary_sha256=A.sha(('SYNTHETIC_NO_GPU_ELF '+version+' '+target).encode()),
                validator_sha256=A.VALIDATORS[target+'.hip'],stage3_sha256=A.VALIDATORS['stage3_validate.hip'],
                flags=flags,flags_sha256=A.sha(flags.encode()),
                compile_flags_sha256=A.sha(flags.replace(wrapper,'<PROBE_SOURCE_DIR>').encode()))
    return result


def contaminate_all_flags(lines, option):
    def rewrite(receipt):
        receipt['flags'] = receipt['flags'].replace('HIP_FLAGS = ','HIP_FLAGS = '+option+' ')
        wrapper = A.REMOTE+'/versions/'+receipt['version']+'/'+receipt['target']+'-src'
        receipt['flags_sha256'] = A.sha(receipt['flags'].encode())
        receipt['compile_flags_sha256'] = A.sha(receipt['flags'].replace(wrapper,'<PROBE_SOURCE_DIR>').encode())
    contaminated = receipts()
    for r in contaminated.values(): rewrite(r)
    for index,line in enumerate(lines):
        if line.startswith('AUX_BUILD_RECEIPT '):
            r = json.loads(line.split(' ',1)[1]); rewrite(r)
            lines[index] = jline('AUX_BUILD_RECEIPT',r)
        elif line.startswith('AUX_PROCESS_BEGIN '):
            r = json.loads(line.split(' ',1)[1]); rewrite(r['receipt'])
            lines[index] = jline('AUX_PROCESS_BEGIN',r)
        elif line.startswith('AUX_POSTCHECK '):
            r = json.loads(line.split(' ',1)[1])
            for entry in r['receipts']:
                entry['flags_sha256'] = contaminated[(entry['version'],entry['target'])]['flags_sha256']
            lines[index] = jline('AUX_POSTCHECK',r)


def cold_lines(case, scale):
    path = A.REMOTE_ROOT+'/'+case['relative']
    prep = dict(file=path,**dict(zip(('M','K','N','nnz'),case['shape'])),host_load_and_reference_us=100,
                runtime_and_stream_init_us=100,device_allocation_us=100,external_H2D_and_dirty_C_us=100,
                warmup=5,steady_iterations=200,nondefault_nonblocking_stream=True,no_prior_operator_launch=True)
    result = [jline('COLD_PREPARATION',prep)]
    def call(tag, iteration, duration):
        return jline(tag,dict(iteration=iteration,call_wait_us=duration,finite=True,guards=True,
                             max_abs_error=0,reference_inf=0,tolerance=.001))
    first = 80*scale
    result.append(call('FIRST_CALL',0,first))
    result.extend(call('WARMUP_CALL',i,40*scale) for i in range(5))
    result.extend(call('STEADY_CALL',i,20*scale) for i in range(200))
    result.append(jline('COLD_SUMMARY',dict(file=path,first_call_wait_us=first,
        steady_median_call_wait_us=20*scale,steady_mean_call_wait_us=20*scale,
        steady_min_call_wait_us=20*scale,steady_max_call_wait_us=20*scale,validated_calls=206,**{'pass':True})))
    return result


def dynamic_lines(scale):
    result = [A.SELFTEST,kvline('FIRST_DYNAMIC_PROTOCOL',dict(source_frames=56,selected_frames=4,repeats=200,warmup=5,
        source_order='frozen_original',allocation_capacities='all56',nondefault_nonblocking_stream=1,
        scope='first_ns_spmm_plus_passed_stream_wait_after_external_upload_poison_sync',no_HIP_events=1,
        external_prepare_and_validation_outside=1))]
    result.extend(kvline('FIRST_DYNAMIC_FRAME',frame) for frame in A.FRAMES)
    result.append(kvline('FIRST_DYNAMIC_WARMUP',dict(frame=36,calls=5,finite=1,guards=1,reference=1)))
    for repeat in range(200):
        for frame in A.FRAMES:
            result.append(kvline('FIRST_DYNAMIC',dict(repeat=repeat,frame=frame['frame'],case=frame['case'],nnz=frame['nnz'],
                call_wait_us=30*scale,finite=1,guards=1,max_error=0,tolerance=.001)))
    result.append(kvline('FIRST_DYNAMIC_PASS',dict(selected_frames=4,repeats=200,measured_calls=800,
        finite=1,guards=1,reference=1,no_dropped_observations=1)))
    return result


def synthetic_lines(mode, receipt):
    lines = [A.SYNTHETIC]
    for version in A.SOURCES:
        for target in A.TARGETS:
            if mode == 'build':
                wrapper = A.REMOTE+'/versions/'+version+'/'+target+'-src'
                build = A.REMOTE+'/versions/'+version+'/'+target+'-build'
                lines.extend([jline('COMMAND',['cmake','-S',wrapper,'-B',build]),
                              jline('COMMAND',['cmake','--build',build,'-j2']),
                              '[100%] Built target '+target])
            lines.append(jline('AUX_BUILD_RECEIPT',receipt[(version,target)]))
    if mode == 'measure':
        lines.append(jline('AUX_PLAN',A.expected_payload(mode)))
        for pair in range(6):
            order = list(A.SOURCES) if pair%2 == 0 else list(reversed(A.SOURCES))
            for position,version in enumerate(order):
                scale = 1.0 if version == 'current_control' else .8
                for target in A.TARGETS:
                    for case in A.CASES if target == 'probe_cold_call' else [None]:
                        filename = case['file'] if case else None
                        begin = dict(pair=pair,order=position,version=version,target=target,file=filename,receipt=receipt[(version,target)])
                        lines.append(jline('AUX_PROCESS_BEGIN',begin))
                        command = ['timeout','600',A.REMOTE+'/versions/'+version+'/'+target+'-build/'+target]
                        if case: command.append(A.REMOTE_ROOT+'/'+case['relative'])
                        lines.append(jline('COMMAND',command))
                        lines.extend(cold_lines(case,scale) if case else dynamic_lines(scale))
                        lines.append(jline('AUX_PROCESS_END',dict(pair=pair,version=version,target=target,file=filename,exit_code=0)))
    lines.extend([jline('AUX_POSTCHECK',A.expected_postcheck(receipt,mode)),'AUXILIARY_PASS '+mode])
    return lines


def write_bundle(folder, mode, lines):
    folder.mkdir(parents=True,exist_ok=True)
    code = 'payload = '+repr(A.expected_payload(mode))+'\n'+A.trusted_script()
    command = 'python3 -c '+shlex.quote(code)
    (folder/'command.sh').write_text(command+'\n')
    invocation = command
    if len(command) > 40000:
        packed = base64.b64encode(zlib.compress(code.encode(),9)).decode()
        loader = 'import base64,zlib; exec(zlib.decompress(base64.b64decode('+repr(packed)+')).decode())'
        invocation = 'python3 -c '+shlex.quote(loader)
    (folder/'command.json').write_text(json.dumps(dict(runner=str(A.P2/'tools/new-account/dcu-run-new'),command=invocation),indent=2)+'\n')
    (folder/'exit-code.txt').write_text('0\n')
    (folder/'run.log').write_text('\n'.join(lines)+'\n')
    return folder/'run.log'


def mutate_json(lines, tag, func, occurrence=0):
    matches = [i for i,line in enumerate(lines) if line.startswith(tag+' ')]
    i = matches[occurrence]
    obj = json.loads(lines[i][len(tag)+1:])
    func(obj)
    lines[i] = jline(tag,obj)


def set_json(lines, tag, field, value, occurrence=0):
    mutate_json(lines,tag,lambda obj:obj.__setitem__(field,value),occurrence)


def replace_text(lines, old, new):
    i = next(i for i,line in enumerate(lines) if old in line)
    lines[i] = lines[i].replace(old,new)


def drop(lines, tag):
    i = next(i for i,line in enumerate(lines) if line.startswith(tag+' ') or line == tag)
    del lines[i]


def duplicate(lines, tag):
    i = next(i for i,line in enumerate(lines) if line.startswith(tag+' ') or line == tag)
    lines.insert(i+1,lines[i])


def inflate_first_cold_process_reference(lines):
    inside = False
    for i,line in enumerate(lines):
        if line.startswith('AUX_PROCESS_BEGIN '): inside = True
        if inside and any(line.startswith(tag+' ') for tag in ('FIRST_CALL','WARMUP_CALL','STEADY_CALL')):
            tag,text = line.split(' ',1); row = json.loads(text)
            row.update(reference_inf=1000,tolerance=.101,max_abs_error=0)
            lines[i] = jline(tag,row)
        if inside and line.startswith('AUX_PROCESS_END '): break


def inflate_dynamic_tolerance(lines, frame, whole_first_process=False):
    found = False
    for i,line in enumerate(lines):
        if line.startswith('FIRST_DYNAMIC '):
            found = True
            row = dict(part.split('=') for part in line.split()[1:])
            if row['frame'] == str(frame):
                row['tolerance'] = '100'
                row['max_error'] = '1'
                lines[i] = kvline('FIRST_DYNAMIC',row)
                if not whole_first_process: break
        elif found and line.startswith('AUX_PROCESS_END '): break


def extreme_first_durations(lines, control, candidate):
    version = None
    for i,line in enumerate(lines):
        if line.startswith('AUX_PROCESS_BEGIN '): version = json.loads(line.split(' ',1)[1])['version']
        elif line.startswith('FIRST_CALL ') or line.startswith('COLD_SUMMARY '):
            tag,text = line.split(' ',1); row = json.loads(text)
            row['call_wait_us' if tag == 'FIRST_CALL' else 'first_call_wait_us'] = control if version == 'current_control' else candidate
            lines[i] = jline(tag,row)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--out-dir',type=Path,default=HERE/'auxiliary-synthetic-proof-20261012')
    args = p.parse_args(); output = args.out_dir.resolve(); output.mkdir(parents=True,exist_ok=True)
    receipt = receipts()
    build_lines = synthetic_lines('build',receipt)
    measure_lines = synthetic_lines('measure',receipt)
    build = write_bundle(output/'build','build',build_lines)
    measure = write_bundle(output/'measure','measure',measure_lines)
    positive = A.analyze(measure,build,True)
    require_ratio = [scope['equal_case_geometric_mean'] for key,scope in positive.items()
                     if key in ('cold_first_call_wall','steady_serial_wall','dynamic_first_after_update_wall')]
    A.require(all(abs(x-1.25) < 1e-12 for x in require_ratio),'synthetic expected ratio differs')
    (output/'positive-review.json').write_text(json.dumps(positive,ensure_ascii=False,indent=2)+'\n')
    faults = []
    def exercise(name, mutate_measure=None, mutate_build=None, special=None):
        m = list(measure_lines); b = list(build_lines)
        if mutate_measure: mutate_measure(m)
        if mutate_build: mutate_build(b)
        ml = write_bundle(output/'negative-work/measure','measure',m)
        bl = write_bundle(output/'negative-work/build','build',b)
        synthetic = True
        if special == 'outer_exit': (ml.parent/'exit-code.txt').write_text('139\n')
        if special == 'build_outer_exit': (bl.parent/'exit-code.txt').write_text('1\n')
        if special == 'missing_exit': (ml.parent/'exit-code.txt').unlink()
        if special == 'missing_command': (ml.parent/'command.sh').unlink()
        if special == 'runner_changed':
            d=json.loads((ml.parent/'command.json').read_text());d['runner']='legacy-old-runner'
            (ml.parent/'command.json').write_text(json.dumps(d))
        if special == 'without_synthetic_optin': synthetic=False
        try:
            A.analyze(ml,bl,synthetic)
        except (A.Rejected,OSError,ValueError,KeyError,TypeError,IndexError,SyntaxError,OverflowError) as error:
            faults.append(dict(name=name,expected='reject',actual='reject',error=str(error),
                               mutated_measure_sha256=A.sha(ml.read_bytes()),mutated_build_sha256=A.sha(bl.read_bytes())))
        else:
            faults.append(dict(name=name,expected='reject',actual='INCORRECT_ACCEPT'))

    tests = [
      ('missing_process_begin',lambda x:drop(x,'AUX_PROCESS_BEGIN')),
      ('duplicate_process_begin',lambda x:duplicate(x,'AUX_PROCESS_BEGIN')),
      ('wrong_pair',lambda x:set_json(x,'AUX_PROCESS_BEGIN','pair',5)),
      ('wrong_ABBA_order',lambda x:set_json(x,'AUX_PROCESS_BEGIN','order',1)),
      ('wrong_version',lambda x:set_json(x,'AUX_PROCESS_BEGIN','version','wave64_fp64_guarded')),
      ('wrong_process_case',lambda x:set_json(x,'AUX_PROCESS_BEGIN','file','wrong.bin')),
      ('wrong_process_target',lambda x:set_json(x,'AUX_PROCESS_BEGIN','target','probe_dynamic_first')),
      ('nonzero_process_exit',lambda x:set_json(x,'AUX_PROCESS_END','exit_code',139)),
      ('missing_process_end',lambda x:drop(x,'AUX_PROCESS_END')),
      ('duplicate_process_end',lambda x:duplicate(x,'AUX_PROCESS_END')),
      ('missing_first_call',lambda x:drop(x,'FIRST_CALL')),
      ('missing_steady_call',lambda x:drop(x,'STEADY_CALL')),
      ('duplicate_steady_call',lambda x:duplicate(x,'STEADY_CALL')),
      ('wrong_steady_iteration',lambda x:set_json(x,'STEADY_CALL','iteration',199)),
      ('zero_timing',lambda x:set_json(x,'FIRST_CALL','call_wait_us',0)),
      ('negative_timing',lambda x:set_json(x,'FIRST_CALL','call_wait_us',-1)),
      ('nonfinite_json_timing',lambda x:set_json(x,'FIRST_CALL','call_wait_us',float('nan'))),
      ('nonfinite_json_error',lambda x:set_json(x,'STEADY_CALL','max_abs_error',float('inf'))),
      ('finite_flag_false',lambda x:set_json(x,'STEADY_CALL','finite',False)),
      ('guard_flag_false',lambda x:set_json(x,'STEADY_CALL','guards',False)),
      ('cold_error_exceeds_tolerance',lambda x:set_json(x,'FIRST_CALL','max_abs_error',1)),
      ('cold_wrong_tolerance',lambda x:set_json(x,'FIRST_CALL','tolerance',1)),
      ('cold_summary_mismatch',lambda x:set_json(x,'COLD_SUMMARY','steady_median_call_wait_us',21)),
      ('cold_wrong_shape',lambda x:set_json(x,'COLD_PREPARATION','N',41)),
      ('cold_wrong_input_path',lambda x:set_json(x,'COLD_PREPARATION','file','/wrong/input.bin')),
      ('cold_wrong_requested_stream',lambda x:set_json(x,'COLD_PREPARATION','nondefault_nonblocking_stream',False)),
      ('cold_prior_launch',lambda x:set_json(x,'COLD_PREPARATION','no_prior_operator_launch',False)),
      ('cold_summary_failed',lambda x:set_json(x,'COLD_SUMMARY','pass',False)),
      ('missing_dynamic_observation',lambda x:drop(x,'FIRST_DYNAMIC')),
      ('duplicate_dynamic_observation',lambda x:duplicate(x,'FIRST_DYNAMIC')),
      ('wrong_dynamic_case',lambda x:replace_text(x,'case=deep_dynamic_N260_0','case=other_case')),
      ('wrong_dynamic_frame',lambda x:replace_text(x,'frame=36 case=','frame=37 case=')),
      ('wrong_dynamic_nnz',lambda x:replace_text(x,'N=260 nnz=0','N=260 nnz=1')),
      ('wrong_dynamic_repeat',lambda x:replace_text(x,'repeat=0 frame=','repeat=1 frame=')),
      ('dynamic_nonfinite_timing',lambda x:replace_text(x,'call_wait_us=30.0','call_wait_us=nan')),
      ('dynamic_error_exceeds_tolerance',lambda x:replace_text(x,'max_error=0 tolerance=0.001','max_error=1 tolerance=0.001')),
      ('dynamic_guard_fail',lambda x:replace_text(x,'finite=1 guards=1 max_error=','finite=1 guards=0 max_error=')),
      ('dynamic_wrong_requested_stream',lambda x:replace_text(x,'nondefault_nonblocking_stream=1','nondefault_nonblocking_stream=0')),
      ('dynamic_wrong_scope',lambda x:replace_text(x,'no_HIP_events=1','no_HIP_events=0')),
      ('missing_dynamic_pass',lambda x:drop(x,'FIRST_DYNAMIC_PASS')),
      ('missing_checker_selftest',lambda x:x.remove(A.SELFTEST)),
      ('duplicate_json_field',lambda x:replace_text(x,'"iteration": 0','"iteration": 0, "iteration": 0')),
      ('measure_receipt_ELF_mismatch',lambda x:mutate_json(x,'AUX_BUILD_RECEIPT',lambda d:d.__setitem__('binary_sha256','0'*64))),
      ('wrong_plan_pairs',lambda x:set_json(x,'AUX_PLAN','pairs',5)),
      ('missing_postcheck',lambda x:drop(x,'AUX_POSTCHECK')),
      ('duplicate_postcheck',lambda x:duplicate(x,'AUX_POSTCHECK')),
      ('wrong_protected_posthash',lambda x:set_json(x,'AUX_POSTCHECK','reference_manifest_sha256','0'*64)),
      ('wrong_post_source_hash',lambda x:mutate_json(x,'AUX_POSTCHECK',lambda d:d['receipts'][0].__setitem__('source_sha256','0'*64))),
      ('wrong_post_validator_hash',lambda x:mutate_json(x,'AUX_POSTCHECK',lambda d:d['receipts'][0].__setitem__('validator_sha256','0'*64))),
      ('wrong_post_ELF_hash',lambda x:mutate_json(x,'AUX_POSTCHECK',lambda d:d['receipts'][0].__setitem__('binary_sha256','0'*64))),
      ('wrong_post_flags_hash',lambda x:mutate_json(x,'AUX_POSTCHECK',lambda d:d['receipts'][0].__setitem__('flags_sha256','0'*64))),
      ('wrong_post_input_hash',lambda x:mutate_json(x,'AUX_POSTCHECK',lambda d:d['cases'][0].__setitem__('sha256','0'*64))),
      ('missing_post_input',lambda x:mutate_json(x,'AUX_POSTCHECK',lambda d:d['cases'].pop())),
      ('missing_final_marker',lambda x:drop(x,'AUXILIARY_PASS measure')),
      ('duplicate_final_marker',lambda x:duplicate(x,'AUXILIARY_PASS measure')),
      ('trailing_extra_observation',lambda x:x.append('FIRST_DYNAMIC repeat=200')),
      ('missing_synthetic_marker',lambda x:x.remove(A.SYNTHETIC)),
    ]
    for name,mutate in tests: exercise(name,mutate_measure=mutate)
    exercise('build_source_mismatch',mutate_build=lambda x:set_json(x,'AUX_BUILD_RECEIPT','source_sha256','0'*64))
    exercise('build_validator_mismatch',mutate_build=lambda x:set_json(x,'AUX_BUILD_RECEIPT','validator_sha256','0'*64))
    exercise('build_flags_hash_mismatch',mutate_build=lambda x:set_json(x,'AUX_BUILD_RECEIPT','flags_sha256','0'*64))
    exercise('missing_build_postcheck',mutate_build=lambda x:drop(x,'AUX_POSTCHECK'))
    exercise('duplicate_build_receipt',mutate_build=lambda x:duplicate(x,'AUX_BUILD_RECEIPT'))
    exercise('cold_single_call_inflated_reference_and_tolerance',mutate_measure=lambda x:mutate_json(x,'FIRST_CALL',
             lambda d:d.update(reference_inf=1000,tolerance=.101,max_abs_error=.1)))
    exercise('cold_whole_process_reference_differs_across_versions',mutate_measure=inflate_first_cold_process_reference)
    exercise('dynamic_zero_nnz_inflated_tolerance',mutate_measure=lambda x:inflate_dynamic_tolerance(x,36))
    exercise('dynamic_single_nonzero_frame_inflated_tolerance',mutate_measure=lambda x:inflate_dynamic_tolerance(x,37))
    exercise('dynamic_whole_frame_tolerance_differs_across_versions',mutate_measure=lambda x:inflate_dynamic_tolerance(x,37,True))
    exercise('finite_extreme_timings_ratio_overflow',mutate_measure=lambda x:extreme_first_durations(x,1e308,.1))
    exercise('finite_extreme_ratios_median_overflow',mutate_measure=lambda x:extreme_first_durations(x,1e307,.1))
    exercise('finite_extreme_timings_delay_overflow',mutate_measure=lambda x:extreme_first_durations(x,.1,1e308))
    exercise('finite_extreme_timings_ratio_underflow',mutate_measure=lambda x:extreme_first_durations(x,5e-324,1e308))
    for option in ('-O0','-Ofast','-ffast-math','-fassociative-math','-funsafe-math-optimizations',
                   '-fno-signed-zeros','-ffinite-math-only','--use_fast_math'):
        exercise('both_sides_contaminated_flags_'+option,
                 mutate_measure=lambda x,o=option:contaminate_all_flags(x,o),
                 mutate_build=lambda x,o=option:contaminate_all_flags(x,o))
    for special in ('outer_exit','build_outer_exit','missing_exit','missing_command','runner_changed','without_synthetic_optin'):
        exercise(special,special=special)
    cli = subprocess.run([sys.executable,str(HERE/'analyze_auxiliary.py'),str(measure),'--build-log',str(build),
                          '--synthetic','--out',str(output/'positive-cli-review.json')],capture_output=True,text=True)
    cli_positive = cli.returncode == 0 and json.loads(cli.stdout)['parser_pass']
    results = dict(evidence_kind='synthetic_no_GPU',actual_GPU_validation_claim=False,
                   positive_pass=positive['parser_pass'],positive_cli_pass=cli_positive,
                   negative_controls=len(faults),negative_controls_rejected=sum(f['actual']=='reject' for f in faults),
                   all_expected=cli_positive and all(f['actual']=='reject' for f in faults),faults=faults,
                   positive_measure_log_sha256=A.sha(measure.read_bytes()),positive_build_log_sha256=A.sha(build.read_bytes()),
                   synthetic_ratios=1.25,meaning='Parser behavior only; no GPU correctness or performance result.')
    (output/'fault-injection-results.json').write_text(json.dumps(results,ensure_ascii=False,indent=2)+'\n')
    print(json.dumps({k:v for k,v in results.items() if k!='faults'},ensure_ascii=False,indent=2))
    return 0 if results['all_expected'] else 1


if __name__ == '__main__':
    sys.exit(main())
