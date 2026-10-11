#!/usr/bin/env python3
"""Expected arithmetic outcomes from the exact v2 host generator/reference.
Uses fake HIP solely to compile host source; no HIP API or kernel is executed.
Predicts heavy-first output and guard selection, not complete GPU correctness.
"""
from pathlib import Path
import importlib.util
import json
import subprocess
import tempfile
import hashlib
ROOT=Path(__file__).resolve().parent.parent
SOURCE=ROOT/'validation/fp64_split_stress_v2.hip'
spec=importlib.util.spec_from_file_location('syntax',ROOT/'reviews/fp64_syntax_check.py')
syntax=importlib.util.module_from_spec(spec);spec.loader.exec_module(syntax)
text=SOURCE.read_text()
case_list=text[text.index('    std::vector<Case> cases;'):text.index('    size_t maximum_nnz = 0')]
WRAPPER=r'''
#define main unused_gpu_main
#include "SOURCE_PATH"
#undef main
extern "C" void ns_spmm(int,int,int,const int*,const int*,const float*,const float*,float*,hipStream_t) {}
int main() {
CASE_LIST
    std::printf("[");
    for(size_t i=0;i<cases.size();++i) {
        const auto& ds=cases[i]; const auto ref=reference(ds);
        const int first_row=(ds.long_row/8)*8;
        int maximum=0,second=0;
        for(int row=first_row;row<std::min(first_row+8,ds.M);++row) {
            const int n=ds.rp[row+1]-ds.rp[row];
            if(n>maximum) {second=maximum;maximum=n;} else if(n>second) second=n;
        }
        const bool selected=maximum>=1024&&int64_t(maximum)>=4*int64_t(second);
        double partial[8][8]={}; double absolute[8]={};
        const int begin=ds.rp[ds.long_row];const int n=ds.rp[ds.long_row+1]-begin;
        for(int segment=0;segment<8;++segment) {
            const int start=begin+n*segment/8, end=begin+n*(segment+1)/8;
            for(int p=start;p<end;++p) for(int q=0;q<8;++q) {
                const int j=q*32;
                if(j<ds.N) {
                    const double term=double(ds.values[p])*double(ds.B[size_t(ds.ci[p])*ds.N+j]);
                    partial[segment][q]+=term;absolute[segment]+=std::fabs(term);
                }
            }
        }
        double total=0.0, sum_abs=0.0;
        for(int segment=0;segment<8;++segment) {total+=partial[segment][0];sum_abs+=absolute[segment];}
        const double diff=4.0*0x1p-52*double(n)*sum_abs;
        const double bound=diff+0x1p-24*(2.0*std::fabs(total)+diff)+0x1p-149;
        double norm=0.0;for(float value:ref) norm=std::max(norm,std::fabs(double(value)));
        const double tol=1e-3+1e-4*norm;
        const float expected=ref[size_t(ds.long_row)*ds.N];
        const float ungated=float(total);
        const double error=std::fabs(double(ungated)-double(expected));
        std::printf("%s{\"name\":\"%s\",\"degree\":%d,\"N\":%d,\"owner\":%d,\"guard_selected\":%s,\"reference_first\":%.17g,\"matrix_reference_norm\":%.17g,\"tolerance\":%.17g,\"ungated_split_first\":%.17g,\"ungated_error_first\":%.17g,\"ungated_must_fail\":%s,\"bound_first\":%.17g,\"bound_gate_accepts_first\":%s,\"expected_recompute_first\":%s}",
                    i?",":"",ds.name.c_str(),n,ds.N,ds.long_row-first_row,selected?"true":"false",
                    double(expected),norm,tol,double(ungated),error,(selected&&error>tol)?"true":"false",bound,
                    bound<=.0005?"true":"false",(selected&&!(bound<=.0005))?"true":"false");
    }
    std::printf("]\n");
}
'''
def run():
    with tempfile.TemporaryDirectory(prefix='numeric-plan-',dir=ROOT/'reviews') as directory:
        p=Path(directory);(p/'hip').mkdir();(p/'hip/hip_runtime.h').write_text(syntax.STUB)
        wrapper=WRAPPER.replace('SOURCE_PATH',str(SOURCE)).replace('CASE_LIST',case_list)
        (p/'expected.cpp').write_text(wrapper)
        compile_result=subprocess.run(['/usr/bin/clang++','-std=c++17','-O0','-I',str(p),'-I',str(syntax.HEADER),str(p/'expected.cpp'),'-o',str(p/'expected')],capture_output=True,text=True)
        if compile_result.returncode:
            raise RuntimeError(compile_result.stderr)
        result=subprocess.run([str(p/'expected')],capture_output=True,text=True,check=True)
    rows=json.loads(result.stdout)
    failures=[row['name'] for row in rows if row['ungated_must_fail']]
    assert failures==['fp64_loss_2p100','fp64_loss_tail_4097','large_exact_double_product']
    assert len(rows)==11
    return {'scope':'CPU heavy-first prediction from exact v2 host generator/reference; not HIP execution or full matrix GPU equivalence',
            'validator_sha256':hashlib.sha256(SOURCE.read_bytes()).hexdigest(),
            'rows':rows,'expected_ungated_failing_case_names':failures,
            'expected_ungated_failed_calls_with_two_orders':6,'expected_fixed_calls':22,
            'status':'CPU_EXPECTED_ARITHMETIC_PASS'}
if __name__=='__main__':
    print(json.dumps(run(),ensure_ascii=False,indent=2))
