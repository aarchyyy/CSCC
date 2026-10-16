#!/usr/bin/env python3
"""CPU-only in-memory fault injection over a saved real log; never alters raw evidence."""
import argparse
import copy
import importlib.util
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location('dynamic_screen_review',HERE/'analyze_dynamic_screen.py')
D = importlib.util.module_from_spec(spec); spec.loader.exec_module(D)


def index(lines,tag):
    return next(i for i,line in enumerate(lines) if line.startswith(tag+' ') or line == tag)


def drop(lines,tag): del lines[index(lines,tag)]


def duplicate(lines,tag):
    i=index(lines,tag);lines.insert(i+1,lines[i])


def replace(lines,old,new):
    i=next(i for i,line in enumerate(lines) if old in line);lines[i]=lines[i].replace(old,new)


def change(lines,tag,func):
    i=index(lines,tag);row=json.loads(lines[i].split(' ',1)[1]);func(row)
    lines[i]=tag+' '+json.dumps(row)


def kvchange(lines,tag,field,value):
    i=index(lines,tag);row=dict(part.split('=') for part in lines[i].split()[1:]);row[field]=value
    lines[i]=tag+' '+' '.join(k+'='+v for k,v in row.items())


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('log',type=Path);parser.add_argument('--out',type=Path)
    args=parser.parse_args();before=D.A.sha(args.log.read_bytes())
    positive=D.analyze(args.log)
    original=D.command_bundle
    faults=[]
    def run(name,mutation):
        applied=[]
        def injected(*arguments,**keywords):
            result=copy.deepcopy(original(*arguments,**keywords));mutation(result['lines']);applied.append(True);return result
        D.command_bundle=injected
        try:
            try:D.analyze(args.log)
            except (ValueError,OSError,KeyError,TypeError,IndexError,OverflowError,ZeroDivisionError) as error:
                faults.append(dict(name=name,rejected=bool(applied),reason=str(error)))
            else:faults.append(dict(name=name,rejected=False,reason='incorrect accept'))
        finally:D.command_bundle=original
    tests=[
      ('missing_observation',lambda x:drop(x,'FIRST_DYNAMIC')),
      ('duplicate_observation',lambda x:duplicate(x,'FIRST_DYNAMIC')),
      ('wrong_frame_inventory',lambda x:replace(x,'frame=36 case=','frame=35 case=')),
      ('wrong_case',lambda x:replace(x,'case=deep_dynamic_N260_0','case=wrong_case')),
      ('wrong_nnz',lambda x:replace(x,'N=260 nnz=0','N=260 nnz=1')),
      ('wrong_repeat',lambda x:replace(x,'repeat=0 frame=','repeat=1 frame=')),
      ('nan_duration',lambda x:kvchange(x,'FIRST_DYNAMIC','call_wait_us','nan')),
      ('infinite_duration',lambda x:kvchange(x,'FIRST_DYNAMIC','call_wait_us','inf')),
      ('zero_duration',lambda x:kvchange(x,'FIRST_DYNAMIC','call_wait_us','0')),
      ('negative_duration',lambda x:kvchange(x,'FIRST_DYNAMIC','call_wait_us','-1')),
      ('wrong_requested_stream',lambda x:replace(x,'nondefault_nonblocking_stream=1','nondefault_nonblocking_stream=0')),
      ('wrong_timing_scope',lambda x:replace(x,'no_HIP_events=1','no_HIP_events=0')),
      ('guard_failure',lambda x:replace(x,'finite=1 guards=1 max_error=','finite=1 guards=0 max_error=')),
      ('inflated_zero_frame_tolerance',lambda x:replace(x,'max_error=0 tolerance=0.001','max_error=1 tolerance=100')),
      ('missing_selftest',lambda x:x.remove(D.A.SELFTEST)),
      ('missing_probe_pass',lambda x:drop(x,'FIRST_DYNAMIC_PASS')),
      ('wrong_process_order',lambda x:change(x,'DYNAMIC_SCREEN_PROCESS_BEGIN',lambda d:d.__setitem__('order',1))),
      ('wrong_process_pair',lambda x:change(x,'DYNAMIC_SCREEN_PROCESS_BEGIN',lambda d:d.__setitem__('pair',1))),
      ('nonzero_process_exit',lambda x:change(x,'DYNAMIC_SCREEN_PROCESS_END',lambda d:d.__setitem__('exit_code',139))),
      ('wrong_receipt_source',lambda x:change(x,'DYNAMIC_SCREEN_RECEIPT',lambda d:d.__setitem__('source_sha256','0'*64))),
      ('wrong_receipt_ELF_process',lambda x:change(x,'DYNAMIC_SCREEN_PROCESS_BEGIN',lambda d:d['receipt'].__setitem__('binary_sha256','0'*64))),
      ('wrong_receipt_flags',lambda x:change(x,'DYNAMIC_SCREEN_RECEIPT',lambda d:d.__setitem__('flags_sha256','0'*64))),
      ('wrong_plan_source',lambda x:change(x,'DYNAMIC_SCREEN_PLAN',lambda d:d['sources'].__setitem__('current_control','0'*64))),
      ('wrong_post_source',lambda x:change(x,'DYNAMIC_SCREEN_POSTCHECK',lambda d:d['sources'].__setitem__('current_control','0'*64))),
      ('wrong_post_ELF',lambda x:change(x,'DYNAMIC_SCREEN_POSTCHECK',lambda d:d['receipts'][0].__setitem__('binary_sha256','0'*64))),
      ('missing_postcheck',lambda x:drop(x,'DYNAMIC_SCREEN_POSTCHECK')),
      ('duplicate_postcheck',lambda x:duplicate(x,'DYNAMIC_SCREEN_POSTCHECK')),
      ('missing_final_marker',lambda x:drop(x,'DYNAMIC_SCREEN_PASS')),
      ('trailing_duplicate_marker',lambda x:x.append('DYNAMIC_SCREEN_PASS')),
    ]
    for name,mutation in tests:run(name,mutation)
    after=D.A.sha(args.log.read_bytes());assert before==after
    result=dict(scope='CPU_in_memory_fault_injection_only',real_log_positive_pass=positive['parser_pass'],
                negative_controls=len(faults),rejected=sum(f['rejected'] for f in faults),
                all_expected=all(f['rejected'] for f in faults),raw_sha256=before,raw_unchanged=True,
                remote_or_GPU_executed=False,holdout_generated=False,faults=faults)
    text=json.dumps(result,ensure_ascii=False,indent=2)+'\n'
    if args.out:args.out.write_text(text)
    print(json.dumps({k:v for k,v in result.items() if k!='faults'},indent=2))
    return 0 if result['all_expected'] else 1


if __name__=='__main__':raise SystemExit(main())
