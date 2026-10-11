#!/usr/bin/env python3
"""Parse v2 with fake HIP, then execute only its actual CPU case/reference code.
No HIP API or GPU kernel is executed. Checks both subnormal operands, matrix
reference norm, and that flushing the operand to zero would fail original atol.
"""
from pathlib import Path
import importlib.util
import json
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location('fp64_fake_hip', ROOT/'reviews/fp64_syntax_check.py')
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
SOURCE = ROOT/'validation/fp64_split_stress_v2.hip'
WRAPPER = r'''
#define main unused_gpu_validation_main
#include "SOURCE_PATH"
#undef main
#include <cstring>
extern "C" void ns_spmm(int,int,int,const int*,const int*,const float*,const float*,float*,hipStream_t) {}
int main() {
    bool pass = true;
    for (int mode=8;mode<=9;++mode) {
        const Case ds=make_case(mode==8 ? "weight_subnormal_double_conversion" : "dense_subnormal_double_conversion",
                                mode==8?257:777, mode==8?13:16, 16387, mode, false);
        const auto expected=reference(ds);
        const float exact=float(ds.degree)*0x1p-22f;
        double norm=0.0; bool finite=true, other_zero=true, heavy_exact=true;
        for (int row=0;row<ds.M;++row) for(int j=0;j<ds.N;++j) {
            const float value=expected[size_t(row)*ds.N+j];
            finite=finite&&std::isfinite(value);
            norm=std::max(norm,std::fabs(double(value)));
            if(row==ds.long_row) heavy_exact=heavy_exact&&value==exact;
            else other_zero=other_zero&&value==0.f;
        }
        uint32_t weight_bits=0,dense_bits=0;
        const int begin=ds.rp[ds.long_row];
        std::memcpy(&weight_bits,&ds.values[begin],sizeof(uint32_t));
        std::memcpy(&dense_bits,&ds.B[size_t(ds.ci[begin])*ds.N],sizeof(uint32_t));
        const double tolerance=1e-3+1e-4*norm;
        const bool ftz_detected=norm>tolerance;
        const bool bits=mode==8 ? (weight_bits==1&&dense_bits==0x7f000000u)
                                 : (weight_bits==0x7f000000u&&dense_bits==1);
        const bool row_pass=finite&&other_zero&&heavy_exact&&ftz_detected&&bits;
        pass=pass&&row_pass;
        std::printf("CPU_CASE name=%s degree=%d N=%d weight_bits=%08x dense_bits=%08x expected=%.17g norm=%.17g tolerance=%.17g ftz_error=%.17g other_zero=%d finite=%d pass=%d\n",
                    ds.name.c_str(),ds.degree,ds.N,weight_bits,dense_bits,double(exact),norm,tolerance,norm,int(other_zero),int(finite),int(row_pass));
    }
    std::printf("%s\n",pass?"CPU_SUBNORMAL_REFERENCE_PASS":"CPU_SUBNORMAL_REFERENCE_FAIL");
    return pass?0:1;
}
'''

def run():
    with tempfile.TemporaryDirectory(prefix='fp64-v2-cpu-',dir=ROOT/'reviews') as directory:
        temporary=Path(directory);(temporary/'hip').mkdir()
        (temporary/'hip/hip_runtime.h').write_text(module.STUB)
        syntax=subprocess.run(['/usr/bin/clang++','-x','c++','-std=c++17','-fsyntax-only','-I',str(temporary),'-I',str(module.HEADER),str(SOURCE)],capture_output=True,text=True)
        (temporary/'reference_check.cpp').write_text(WRAPPER.replace('SOURCE_PATH',str(SOURCE)))
        compile_result=subprocess.run(['/usr/bin/clang++','-std=c++17','-O0','-I',str(temporary),'-I',str(module.HEADER),str(temporary/'reference_check.cpp'),'-o',str(temporary/'reference_check')],capture_output=True,text=True)
        reference_check=subprocess.run([str(temporary/'reference_check')],capture_output=True,text=True) if compile_result.returncode==0 else None
    result={'scope':'Fake HIP syntax and actual v2 host generation/CPU double reference only; no HIP API/device execution',
            'syntax_exit_code':syntax.returncode,'syntax_stderr':syntax.stderr,
            'host_compile_exit_code':compile_result.returncode,'host_compile_stderr':compile_result.stderr,
            'cpu_reference_exit_code':None if reference_check is None else reference_check.returncode,
            'cpu_reference_output':None if reference_check is None else reference_check.stdout,
            'status':'CPU_SUBNORMAL_AND_SYNTAX_PASS' if syntax.returncode==0 and compile_result.returncode==0 and reference_check.returncode==0 else 'CPU_CHECK_FAIL'}
    print(json.dumps(result,ensure_ascii=False,indent=2))
    return 0 if result['status']=='CPU_SUBNORMAL_AND_SYNTAX_PASS' else 1

if __name__=='__main__':
    raise SystemExit(run())
