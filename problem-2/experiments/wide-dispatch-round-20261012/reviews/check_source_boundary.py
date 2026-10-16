#!/usr/bin/env python3
"""Check exact source boundary and local fake-HIP C++ syntax; no remote/GPU."""
import ast
import difflib
import hashlib
import json
from pathlib import Path
import re
import subprocess
import tempfile

ROUND=Path(__file__).resolve().parents[1]
P2=ROUND.parents[1]
PARENT=ROUND.parent/'design-round-20261011'
OLD_CONDITION='if (N >= 128 && N % 4 == 0 && aligned) {'
NEW_CONDITION='if (N >= 128 && (N <= 256 || N >= 512) && N % 4 == 0 && aligned) {'
CONTROL_SHA='55363c42e20443d10f9149dcfa4ae9ca79e28146dcd4e721db1bb4cfdd1b64a0'
PARENT_SHA='421258f87bd9b46d05bfad6c51b72f843cd5586d5c1485ee3549755f9b698144'
CANDIDATE_SHA='d429c2634b07251ef19c70bd63a21531747ac7d10024f625937c112065b77acc'


def digest(data):return hashlib.sha256(data).hexdigest()


def device_definitions(text):
    # Mask comments and literals without changing character offsets.
    pattern=r'//[^\n]*|/\*.*?\*/|"(?:\\.|[^"\\])*"|\'(?:\\.|[^\'\\])*\''
    masked=re.sub(pattern,lambda m:re.sub(r'[^\n]',' ',m.group()),text,flags=re.S)
    result={}
    for match in re.finditer(r'(?:__global__\s+void|__device__\s+__forceinline__\s+(?:void|bool))\s+(\w+)\s*\(',masked):
        begin=masked.index('{',match.end());depth=1;end=begin+1
        while depth:
            depth+=(masked[end]=='{')-(masked[end]=='}');end+=1
        result[match[1]]=digest(text[match.start():end].encode())
    return result


def dispatch(N,aligned,narrowed):
    if N<=0:return 'no_launch'
    if N>=128 and (not narrowed or N<=256 or N>=512) and N%4==0 and aligned:
        return 'wholewave_small' if N<=256 else 'wholewave_dual4'
    if N<=256 and N%4==0 and aligned:return 'control_vector4'
    if N>256 and N%4==0 and aligned:return 'control_dual4'
    return 'guarded_fp64_wide' if N>256 else 'control_regs2'


def main():
    control=ROUND/'control/solution_template.hip';candidate=ROUND/'candidates/wave64_fp64_guarded.hip'
    parent=PARENT/'candidates/wave64_fp64_guarded.hip'
    cb=control.read_bytes();pb=parent.read_bytes();nb=candidate.read_bytes()
    if digest(cb)!=CONTROL_SHA or digest(pb)!=PARENT_SHA or digest(nb)!=CANDIDATE_SHA:raise RuntimeError('Pinned source hash differs')
    old=pb.decode();new=nb.decode()
    if old.count(OLD_CONDITION)!=1 or new.count(NEW_CONDITION)!=1 or new.replace(NEW_CONDITION,OLD_CONDITION,1)!=old:raise RuntimeError('Change exceeds one host predicate')
    host='extern "C" void ns_spmm('
    old_prefix=old[:old.index(host)];new_prefix=new[:new.index(host)]
    if old_prefix!=new_prefix:raise RuntimeError('Device/helper prefix changed')
    parent_functions=device_definitions(old);candidate_functions=device_definitions(new)
    if parent_functions!=candidate_functions or len(parent_functions)!=9:raise RuntimeError('Device definitions changed')
    if candidate_functions['csr_dual4_p1']!=device_definitions(cb.decode())['csr_dual4_p1']:raise RuntimeError('Midwidth kernel is not control dual4')
    changed=set();cases=0
    for N in range(-2,4097):
        for B_mod in [0,4,8,12]:
            for C_mod in [0,4,8,12]:
                aligned=B_mod==0 and C_mod==0
                before=dispatch(N,aligned,False);after=dispatch(N,aligned,True);cases+=1
                expected_change=aligned and N%4==0 and 256<N<512
                if (before!=after)!=expected_change:raise RuntimeError('Dispatch change outside authorized band')
                if expected_change:
                    if (before,after)!=('wholewave_dual4','control_dual4'):raise RuntimeError('Unexpected midwidth dispatch')
                    changed.add(N)
                if N>256 and (not aligned or N%4):
                    if before!='guarded_fp64_wide' or after!='guarded_fp64_wide':raise RuntimeError('Wide scalar fallback changed')
    copied={};generator_design=None
    files=[Path('reference-manifest.json')]+[Path('tools')/x for x in ['research_new.py','qualify_new.py','auxiliary_new.py']]+[Path('validation')/p.name for p in sorted((PARENT/'validation').iterdir())]
    for rel in files:
        data=(ROUND/rel).read_bytes()
        previous=(PARENT/rel).read_bytes()
        if rel==Path('validation/fresh_design_data.py'):
            design=ROUND/'reviews/new-data-design.json'
            if not design.is_file():raise RuntimeError('New generator design declaration missing')
            generator_design=dict(parent_sha256=digest(previous),new_sha256=digest(data),
                changed=data!=previous,design_declaration_sha256=digest(design.read_bytes()),
                scope='Explicit new data specifications/seeds and original-p sequential double metadata; no operator or validation kernel change')
        elif data!=previous:raise RuntimeError('Copied input changed: '+str(rel))
        copied[str(rel)]=digest(data)
        if rel.suffix=='.py':compile(data,str(ROUND/rel),'exec')
    compile(Path(__file__).read_text(),__file__,'exec')
    stub_tree=ast.parse((PARENT/'reviews/fp64_syntax_check.py').read_text())
    stub=next(n.value.value for n in stub_tree.body if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='STUB' for t in n.targets))
    stub+='\n#define __builtin_amdgcn_readfirstlane(x) (x)\n'
    syntax=[]
    with tempfile.TemporaryDirectory(prefix='fake-hip-syntax-',dir=ROUND/'reviews') as directory:
        include=Path(directory);(include/'hip').mkdir();(include/'hip/hip_runtime.h').write_text(stub)
        for source in [control,candidate]:
            command=['/usr/bin/clang++','-x','c++','-std=c++17','-fsyntax-only','-I',str(include),'-I',str(P2/'第二题/测试代码'),str(source)]
            result=subprocess.run(command,capture_output=True,text=True)
            syntax.append(dict(source=str(source.relative_to(ROUND)),command=command,exit_code=result.returncode,stdout=result.stdout,stderr=result.stderr))
    if any(x['exit_code'] for x in syntax):raise RuntimeError('Local fake-HIP C++ syntax failed: '+json.dumps(syntax))
    report=dict(status='SOURCE_BOUNDARY_AND_LOCAL_CXX_SYNTAX_PASS',
        control_sha256=CONTROL_SHA,parent_candidate_sha256=PARENT_SHA,candidate_sha256=CANDIDATE_SHA,
        old_host_predicate=OLD_CONDITION,new_host_predicate=NEW_CONDITION,exact_single_predicate_change=True,
        unchanged_device_prefix_sha256=digest(old_prefix.encode()),device_definition_hashes=candidate_functions,
        device_definition_count=len(candidate_functions),control_dual4_definition_equal=True,
        dispatch_cases_checked=cases,enumerated_N_range=[-2,4096],B_C_mod16_offsets=[0,4,8,12],changed_aligned_N_values=sorted(changed),
        wide_scalar_fallback_unchanged=True,dispatch_scope='Source predicate model bound to exact one-line diff; no kernel trace or performance claim',
        copied_file_hashes=copied,new_data_generator_design=generator_design,
        unchanged_numeric_bench_probe_validation=True,python_ast_compile='PASS',local_cpp_syntax=syntax,
        syntax_scope='Mac clang++ C++17 -fsyntax-only with fake HIP declarations; no device codegen, ISA, numerical/runtime/GPU claim',
        local_compiler_executed=True,remote_compiler_executed=False,GPU_or_binary_execution=False,
        unified_diff='\n'.join(difflib.unified_diff(old.splitlines(),new.splitlines(),fromfile='parent421',tofile='newd429',lineterm='')))
    (ROUND/'reviews/source-boundary-review.json').write_text(json.dumps(report,indent=2,ensure_ascii=False)+'\n')
    print(json.dumps({k:report[k] for k in ['status','candidate_sha256','device_definition_count','dispatch_cases_checked','wide_scalar_fallback_unchanged','python_ast_compile','remote_compiler_executed','GPU_or_binary_execution']}))


if __name__=='__main__':main()
