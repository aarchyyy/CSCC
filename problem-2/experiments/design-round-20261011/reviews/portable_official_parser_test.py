#!/usr/bin/env python3
"""Local saved-log parser controls and mocked orchestration; no HIP/GPU runs."""
import contextlib
import hashlib
import importlib.util
import io
import json
from pathlib import Path
import re
import sys
import tempfile
from unittest.mock import patch

sys.dont_write_bytecode=True
ROUND=Path(__file__).resolve().parents[1]
P2=ROUND.parents[1]
PACKAGE=ROUND/'artifacts/candidate-package'
SCRIPT=PACKAGE/'scripts/reproduce.py'
LOG=ROUND/'logs/20261011T093655Z-8cb4639b-official-solution_template/run.log'
OUTPUT=ROUND/'reviews/portable-official-parser-review.json'


def digest(path):return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    protected=[LOG,P2/'第二题/测试代码/solution_template.hip',
               ROUND/'candidates/wave64_fp64_guarded.hip',
               ROUND/'artifacts/problem-2-candidate-20261011.zip',
               PACKAGE/'测试代码/test_spmm.hip',PACKAGE/'MANIFEST.json']
    before={str(p):digest(p) for p in protected}
    compile(SCRIPT.read_text(),str(SCRIPT),'exec')
    spec=importlib.util.spec_from_file_location('portable_reproduction',SCRIPT)
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    full=LOG.read_text()
    meta=json.loads(next(x.split(' ',1)[1] for x in full.splitlines() if x.startswith('P2_META ')))
    if meta['iters']!=50 or (LOG.parent/'exit-code.txt').read_text().strip()!='0':raise RuntimeError('Saved positive source differs')
    correct=full.split('===== 3/4 全量正确性 =====',1)[1].split('===== 4/4 静态数据性能（50 次） =====',1)[0]
    bench=full.split('===== 4/4 静态数据性能（50 次） =====',1)[1].split('ALL PUBLIC TESTS PASSED',1)[0]
    correct_parts=[x.strip() for x in re.split(r'^----- .+? -----\s*$',correct,flags=re.M) if x.strip()]
    bench_parts=[x.strip() for x in re.split(r'^----- .+? -----\s*$',bench,flags=re.M) if x.strip()]
    if len(correct_parts)!=15 or len(bench_parts)!=6:raise RuntimeError('Saved official process inventory differs')
    inventory=json.loads((PACKAGE/'evidence/reference-manifest.json').read_text())['manifest']['files']
    static=sorted(e['path'].removeprefix('reference/') for e in inventory if e['path'].startswith('reference/数据集/') and e['path'].endswith('.bin') and '/dynamic/' not in e['path'])
    dynamic=sorted(e['path'].removeprefix('reference/') for e in inventory if e['path'].startswith('reference/数据集/dynamic/'))
    expected_files=[meta['container_run']+'/'+rel for rel in static+dynamic]
    real_results={};controls={}

    def check(name,call,expected=True):
        try:call();accepted=True;reason='accepted'
        except (RuntimeError,ValueError,KeyError,IndexError) as error:accepted=False;reason=str(error)
        if accepted!=expected:raise RuntimeError('Unexpected outcome: '+name+' '+reason)
        controls[name]=dict(accepted=accepted,expected=expected,result=reason)

    real_results['builtin']=module.official_correctness(correct_parts[0],module.BUILTIN_CASES)
    for i,expected in enumerate(expected_files):
        real_results['correct_'+str(i)]=module.official_correctness(correct_parts[i+1],[expected])
    for i,expected in enumerate(expected_files[:6]):
        # This is the argv shape in the unchanged saved run_all.sh. The evaluator
        # does not print iters, so bind to P2_META BENCH_ITERS and retained argv.
        real_results['bench_'+str(i)]=module.official_benchmark(bench_parts[i],expected,50,
            [meta['container_run']+'/build/test_spmm','--bench',expected,'--iters','50'])

    c=correct_parts[0];expected=module.BUILTIN_CASES
    lines=c.splitlines();header=next(x for x in lines if x.startswith('[case]'))
    status=next(x for x in lines if '正确性: PASS' in x);summary='正确性汇总: 4/4 通过'
    correct_faults={
        'missing_case_header':c.replace(header,'',1),
        'missing_pass_row':c.replace(status,'',1),
        'missing_summary':c.replace(summary,'',1),
        'duplicate_case_header':c.replace(header,header+'\n'+header,1),
        'duplicate_pass_row':c.replace(status,status+'\n'+status,1),
        'duplicate_summary':c+'\n'+summary,
        'fail_row':c.replace('正确性: PASS','正确性: FAIL',1),
        'wrong_summary_pass_count':c.replace('4/4 通过','3/4 通过'),
        'wrong_summary_total':c.replace('4/4 通过','4/5 通过'),
        'wrong_builtin_case':c.replace('uniform_50pct','other_builtin',1),
        'swapped_builtin_case':c.replace('uniform_50pct','extreme_99pct',1),
        'trailing_output':c+'\n'+status,
        'premature_summary':c.replace(header,summary+'\n'+header,1),
        'malformed_pass_row':c.replace('max_abs_err=','max_error=',1),
        'invalid_dimension':c.replace('M=1024','M=0',1),
        'benchmark_in_correctness':c+'\n'+bench_parts[0].splitlines()[-1],
    }
    for value in ['nan','inf','-1','not_a_number']:
        correct_faults['error_'+value]=re.sub(r'max_abs_err=\S+\)', 'max_abs_err='+value+')',c,count=1)
    for name,text in correct_faults.items():check('correct_'+name,lambda text=text:module.official_correctness(text,expected),False)
    one=correct_parts[1];file=expected_files[0]
    check('correct_wrong_file_same_basename',lambda:module.official_correctness(one.replace(file,'/wrong/'+Path(file).name),[file]),False)

    b=bench_parts[0];argv=[meta['container_run']+'/build/test_spmm','--bench','--iters','50',file]
    bench_faults={
        'missing_case':b.splitlines()[-1],
        'missing_performance':b.splitlines()[0],
        'duplicate_performance':b+'\n'+b.splitlines()[-1],
        'duplicate_case':b.splitlines()[0]+'\n'+b,
        'wrong_file_same_basename':b.replace(file,'/wrong/'+Path(file).name),
        'wrong_file_name':b.replace(file,expected_files[1]),
        'missing_numeric_field':b.replace('baseline=1.054 ms',''),
        'wrong_units':b.replace('GFLOP/s','GFLOPS'),
        'trailing_junk':b+'\nignored junk',
        'correctness_in_benchmark':b+'\n'+status,
        'invalid_density':re.sub(r'密度=\S+%','密度=nan%',b,count=1),
    }
    for field in ['ns_spmm','baseline','加速比','吞吐']:
        for value in ['0','-1','nan','inf','not_a_number']:
            pattern=re.escape(field)+r'=\S+'
            old=re.search(pattern,b).group()
            suffix='x' if field=='加速比' else ''
            bench_faults[field+'_'+value]=b.replace(old,field+'='+value+suffix,1)
    for name,text in bench_faults.items():check('bench_'+name,lambda text=text:module.official_benchmark(text,file,50,argv),False)
    argv_faults={
        'wrong_iters':[argv[0],'--bench','--iters','49',file],
        'missing_iters':[argv[0],'--bench',file],
        'duplicate_iters':argv+['--iters','50'],
        'wrong_file':[argv[0],'--bench','--iters','50',expected_files[1]],
        'wrong_mode':[argv[0],'--correctness-only','--iters','50',file],
        'extra_argument':argv+['unexpected'],
        'noncanonical_iters':[argv[0],'--bench','--iters','050',file],
    }
    for name,args in argv_faults.items():check('argv_'+name,lambda args=args:module.official_benchmark(b,file,50,args),False)
    check('requested_iters_invalid',lambda:module.official_benchmark(b,file,0,argv),False)

    # Exercise the actual main public branch with command/build stubs. Existing
    # local official inputs are read and hash-checked; no evaluator is executed.
    local_data=P2/'第二题/数据集'
    original_outputs={Path(f).name:t for f,t in zip(expected_files,correct_parts[1:])}
    bench_outputs={Path(f).name:t for f,t in zip(expected_files[:6],bench_parts)}
    orchestration={}
    with tempfile.TemporaryDirectory(prefix='p2-portable-official-controls-') as temp:
        for fault in ['unmodified_replay','empty_bench_exit_zero','nan_bench_exit_zero','wrong_correct_summary','recorded_wrong_iters','child_nonzero']:
            out=Path(temp)/fault;capture=io.StringIO()
            def fake_command(output,name,args,env):
                folder=output/'commands';folder.mkdir(exist_ok=True)
                actual=[str(x) for x in args]
                if fault=='recorded_wrong_iters' and '-performance-0' in name:actual[3]='49'
                (folder/(name+'.argv.json')).write_text(json.dumps(actual))
                if fault=='child_nonzero' and '-performance-0' in name:raise RuntimeError('Command failed; retained mocked exit 1')
                if name.endswith('-internal'):
                    return correct_parts[0].replace('4/4 通过','3/4 通过') if fault=='wrong_correct_summary' else correct_parts[0]
                path=str(args[-1]);filename=Path(path).name
                text=(bench_outputs if '--bench' in actual else original_outputs)[filename]
                remote=next(f for f in expected_files if Path(f).name==filename)
                text=text.replace(remote,path)
                if '-performance-0' in name:
                    if fault=='empty_bench_exit_zero':return ''
                    if fault=='nan_bench_exit_zero':return re.sub(r'ns_spmm=\S+','ns_spmm=nan',text,count=1)
                return text
            failed=False;reason='accepted'
            with patch.object(module,'verify',lambda:None),patch.object(module,'build',lambda *x:(Path(temp)/'mock-test_spmm',{})),patch.object(module,'command',fake_command),patch.object(sys,'argv',[str(SCRIPT),'public','--data-dir',str(local_data),'--out',str(out),'--iters','50']),contextlib.redirect_stdout(capture):
                try:module.main()
                except (RuntimeError,ValueError) as error:failed=True;reason=str(error)
            marker='REPRODUCTION_PASS' in capture.getvalue()
            expected_ok=fault=='unmodified_replay'
            if marker!=expected_ok or failed==expected_ok:raise RuntimeError('Orchestration control differs: '+fault)
            if expected_ok:
                result=json.loads((out/'official-public-results.json').read_text())
                if len(result)!=2 or any(len(x['correctness'])!=18 or len(x['benchmarks'])!=6 for x in result):raise RuntimeError('Orchestration result inventory differs')
            orchestration[fault]=dict(accepted=not failed,reproduction_pass_printed=marker,expected=expected_ok,result=reason)
    after={str(p):digest(p) for p in protected}
    if before!=after:raise RuntimeError('Protected input or saved evidence changed')
    report=dict(status='PORTABLE_OFFICIAL_PARSER_CONTROLS_PASS',scope='local saved-log parsing and mocked command replay only; no remote, HIP or GPU execution',
        parser_sha256=digest(SCRIPT),original_log=str(LOG),original_log_sha256=before[str(LOG)],
        real_positive_processes=dict(correctness=15,correctness_rows=18,benchmarks=6,iters=50),
        iteration_validation='Executed argv binding; official evaluator stdout contains no iterations or benchmark end marker',
        negative_control_count=len(controls),controls=controls,orchestration_control_count=len(orchestration),orchestration=orchestration,
        protected_hashes_before=before,protected_hashes_after=after,protected_inputs_unchanged=True)
    OUTPUT.write_text(json.dumps(report,indent=2,ensure_ascii=False)+'\n')
    print(json.dumps({k:report[k] for k in ['status','real_positive_processes','negative_control_count','orchestration_control_count','protected_inputs_unchanged']},ensure_ascii=False))


if __name__=='__main__':main()
