#!/usr/bin/env python3
"""C++17 syntax and actual boundary generator/reference CPU checks; no HIP run."""
from pathlib import Path
import importlib.util
import hashlib
import json
import subprocess
import tempfile
ROOT=Path(__file__).resolve().parent.parent
SOURCE=ROOT/'validation/fp64_split_boundaries.hip'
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
    bool all_pass=true;
    std::printf("[");
    for(size_t index=0;index<cases.size();++index) {
        const auto& ds=cases[index]; const auto ref=reference(ds);
        const auto dispatch=expected_dispatch(ds);
        bool legal=ds.rp.size()==size_t(ds.M+1)&&ds.rp.front()==0&&ds.rp.back()==int(ds.ci.size())&&ds.ci.size()==ds.values.size();
        for(int row=0;row<ds.M;++row) legal=legal&&ds.rp[row+1]>=ds.rp[row];
        for(int column:ds.ci) legal=legal&&column>=0&&column<ds.K;
        for(float value:ds.values) legal=legal&&std::isfinite(value);
        for(float value:ds.B) legal=legal&&std::isfinite(value);
        std::vector<float> float_sequence(ref.size(),0.f);
        for(int row=0;row<ds.M;++row) for(int p=ds.rp[row];p<ds.rp[row+1];++p)
            for(int j=0;j<ds.N;++j) float_sequence[size_t(row)*ds.N+j]+=ds.values[p]*ds.B[size_t(ds.ci[p])*ds.N+j];
        bool finite=true;double norm=0.0,error=0.0;
        for(size_t i=0;i<ref.size();++i) {
            finite=finite&&std::isfinite(ref[i])&&std::isfinite(float_sequence[i]);
            norm=std::max(norm,std::fabs(double(ref[i])));
            error=std::max(error,std::fabs(double(float_sequence[i])-double(ref[i])));
        }
        const double degree=double(ds.degree);
        // Each term <=1/4; common 8-column sum_abs <=8*n/4.
        const double difference=4.0*0x1p-52*degree*(8.0*degree*.25);
        const double gate_upper=difference+0x1p-24*(2.0*degree*.25+difference)+0x1p-149;
        const bool pass=legal&&finite&&error==0.0&&dispatch.split==ds.expected_split&&(!dispatch.split||gate_upper<=.0005);
        all_pass=all_pass&&pass;
        std::printf("%s{\"name\":\"%s\",\"M\":%d,\"K\":%d,\"N\":%d,\"row\":%d,\"degree\":%d,\"maximum\":%d,\"second\":%d,\"owner\":%d,\"cta_nnz\":%d,\"expected_split\":%s,\"expected_shortfast\":%s,\"legal_inputs\":%s,\"finite\":%s,\"float_sequence_max_error\":%.17g,\"reference_norm\":%.17g,\"tolerance\":%.17g,\"heavy_first_reference\":%.17g,\"all_output_gate_upper_bound\":%.17g,\"pass\":%s}",
                    index?",":"",ds.name.c_str(),ds.M,ds.K,ds.N,ds.long_row,ds.degree,
                    dispatch.maximum,dispatch.second,dispatch.owner,dispatch.total,
                    dispatch.split?"true":"false",dispatch.total<1024?"true":"false",
                    legal?"true":"false",finite?"true":"false",error,norm,1e-3+1e-4*norm,
                    double(ref[size_t(ds.long_row)*ds.N]),gate_upper,pass?"true":"false");
    }
    std::printf("]\n");
    return all_pass?0:1;
}
'''
def run():
    with tempfile.TemporaryDirectory(prefix='fp64-boundaries-cpu-',dir=ROOT/'reviews') as directory:
        p=Path(directory);(p/'hip').mkdir();(p/'hip/hip_runtime.h').write_text(syntax.STUB)
        parsed=subprocess.run(['/usr/bin/clang++','-x','c++','-std=c++17','-fsyntax-only','-I',str(p),'-I',str(syntax.HEADER),str(SOURCE)],capture_output=True,text=True)
        wrapper=WRAPPER.replace('SOURCE_PATH',str(SOURCE)).replace('CASE_LIST',case_list)
        (p/'expected.cpp').write_text(wrapper)
        compiled=subprocess.run(['/usr/bin/clang++','-std=c++17','-O0','-I',str(p),'-I',str(syntax.HEADER),str(p/'expected.cpp'),'-o',str(p/'expected')],capture_output=True,text=True)
        if compiled.returncode: raise RuntimeError(compiled.stderr)
        expected=subprocess.run([str(p/'expected')],capture_output=True,text=True,check=True)
    rows=json.loads(expected.stdout)
    assert len(rows)==12 and all(row['pass'] for row in rows)
    assert {row['M'] for row in rows}=={7,8,9,17}
    assert {row['N'] for row in rows}=={257,511,777}
    assert {row['degree'] for row in rows}=={1023,1024,1025}
    ratio=[row for row in rows if row['name'].startswith('ratio_second')]
    assert [(row['second'],row['expected_split']) for row in ratio]==[(255,True),(256,True),(257,False)]
    return {'scope':'Fake HIP syntax and actual host generator/reference with separate float sequential CPU check; no HIP API/device execution',
            'source_sha256':hashlib.sha256(SOURCE.read_bytes()).hexdigest(),
            'origin_validator_sha256':hashlib.sha256((ROOT/'validation/fp64_split_stress_v2.hip').read_bytes()).hexdigest(),
            'syntax_exit_code':parsed.returncode,'syntax_stderr':parsed.stderr,
            'cpu_expected_cases':rows,'expected_gpu_calls':24,
            'expected_same_addresses':True,'B_offset_floats':17,'C_offset_floats':19,
            'status':'CPU_BOUNDARIES_AND_SYNTAX_PASS' if parsed.returncode==0 else 'CPU_SYNTAX_FAIL'}
if __name__=='__main__':
    result=run();print(json.dumps(result,ensure_ascii=False,indent=2))
    raise SystemExit(0 if result['status']=='CPU_BOUNDARIES_AND_SYNTAX_PASS' else 1)
