#!/usr/bin/env python3
"""CPU-only extracted top2-helper equivalence, bounds and frozen-rest checks."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def write_json(p, value):
    with p.open('x') as stream:
        json.dump(value, stream, ensure_ascii=False, indent=2)
        stream.write('\n')


def helper(source):
    start = source.index('__device__ __forceinline__ bool select_numeric_long_row(')
    end = source.index('// Identical output arithmetic and width-32 broadcasts', start)
    return source[start:end].rstrip()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--name', required=True)
    args = parser.parse_args()
    if not re.fullmatch(r'[A-Za-z0-9_-]+', args.name):
        raise SystemExit('invalid new evidence name')
    output = HERE / args.name
    output.mkdir(exist_ok=False)
    parent = ROOT / 'candidates/numeric_long_stage_p8.hip'
    candidate = ROOT / 'candidates/numeric_long_stage_p8_fresh.hip'
    inputs = [Path(__file__).resolve(), parent, candidate]
    before = {str(p.relative_to(ROOT)): sha(p) for p in inputs}
    base, fresh = parent.read_text(), candidate.read_text()
    # Restore only the explicitly allowed helper/initialization differences.
    old_comment = base[base.index('// Current row lengths determine'):base.index('// Identical output arithmetic')]
    new_start, new_end = fresh.index('// Read current row lengths directly'), fresh.index('// Identical output arithmetic')
    restored = fresh[:new_start] + old_comment + fresh[new_end:]
    init = '    // Contiguous lane indexes at fixed (output, term) avoid stride-Regs LDS reads.\n'
    restored = restored.replace(init, '    __shared__ int lengths[Rows];\n' + init, 1)
    new = '''    const size_t first_row = size_t(blockIdx.x) * Rows;
    int owner = 0;
    const bool stage = select_numeric_long_row(M, first_row, rp, owner);
'''
    old = '''    if (lane == 0) lengths[group] = end - begin;
    __syncthreads();
    int owner = 0;
    const bool stage = select_numeric_long_row(lengths, owner);
'''
    assert restored.count(new) == 1
    restored = restored.replace(new, old, 1)
    assert restored == base, 'changes outside helper/length initialization'
    assert base.count('__syncthreads();') == 3
    assert fresh.count('__syncthreads();') == 2
    assert '__shared__ int lengths' not in fresh
    assert 'int64_t(maximum) >= int64_t(second) * 4' in helper(fresh)
    old_helper = helper(base).replace('select_numeric_long_row(', 'old_select(', 1)
    fresh_helper = helper(fresh).replace('select_numeric_long_row(', 'fresh_select(', 1)
    fixture = output / 'extracted_helpers.cpp'
    fixture.write_text('''#include <algorithm>
#include <array>
#include <cassert>
#include <climits>
#include <cstddef>
#include <cstdint>
#include <iostream>
#include <numeric>
#include <random>
#include <vector>
#define __device__
#define __forceinline__ inline
constexpr int Rows=8;
''' + old_helper + '\n' + fresh_helper + r'''
uint64_t checks=0, selected=0, partial=0, empty=0;
void check(const std::vector<int>& lengths, int offset=0) {
    const int M=int(lengths.size());
    std::vector<int> rp(size_t(M)+1);
    rp[0]=offset;
    for(int r=0;r<M;++r) {
        assert(lengths[r]>=0 && int64_t(rp[r])+lengths[r]<=INT_MAX);
        rp[r+1]=rp[r]+lengths[r];
    }
    // Include an extra completely invalid block. ASan sees exact M+1 storage.
    for(size_t first=0;first<=size_t(M)+7;first+=8) {
        int old_lengths[Rows]={};
        for(int r=0;r<Rows;++r) {
            const size_t row=first+size_t(r);
            if(row<size_t(M)) old_lengths[r]=rp[row+1]-rp[row];
        }
        int owner=0;
        const bool stage=old_select(old_lengths,owner);
        const int maximum=*std::max_element(old_lengths,old_lengths+Rows);
        const int oracle_owner=int(std::find(old_lengths,old_lengths+Rows,maximum)-old_lengths);
        auto sorted=std::array<int,Rows>{};
        std::copy(old_lengths,old_lengths+Rows,sorted.begin());
        std::sort(sorted.begin(),sorted.end(),std::greater<int>());
        const bool oracle_stage=maximum>=1024 && int64_t(maximum)>=int64_t(sorted[1])*4;
        assert(stage==oracle_stage && owner==oracle_owner);
        for(int wave=0;wave<4;++wave) {
            int fresh_owner=-1;
            const bool fresh_stage=fresh_select(M,first,rp.data(),fresh_owner);
            assert(fresh_stage==stage && fresh_owner==owner);
        }
        ++checks; selected+=stage;
        partial+=first<size_t(M) && first+8>size_t(M);
        empty+=maximum==0;
        if(stage) assert(first+size_t(owner)<size_t(M));
    }
}
int main() {
    check({}); check({0}); check(std::vector<int>(17,0));
    for(int m=1;m<=17;++m) {
        auto v=std::vector<int>(m,0);
        v[m-1]=1023; check(v);
        v[m-1]=1024; check(v);
        v[m-1]=1025; check(v);
        for(int owner=0;owner<m;++owner) {
            v.assign(m,0); v[owner]=4099; check(v);
        }
    }
    check({1024,256,0,0,0,0,0,0});
    check({1024,257,0,0,0,0,0,0});
    check({0,4096,1024,0,0,0,0,0});
    check({0,4096,1025,0,0,0,0,0});
    check({1024,1024,0,0,0,0,0,0});
    check({0,1024,0,1024,0,0,0,0});
    check({INT_MAX,0,0,0,0,0,0,0});
    check({0,0,0,0,0,0,0,INT_MAX});
    check({INT_MAX/2,INT_MAX/2,0,0,0,0,0,0});
    check({1700000000,425000000,0,0,0,0,0,0});
    check({1700000000,425000001,0,0,0,0,0,0});
    check({0,0,0,0,1700000000,425000001,0,0});
    check({1024,0,0,0,0,0,0,0},INT_MAX-1024);
    std::mt19937_64 gen(0x46524553485f5038ULL);
    for(int trial=0;trial<10000;++trial) {
        const int m=int(gen()%66);
        std::vector<int> v(m,0);
        int64_t budget=INT_MAX;
        for(int r=0;r<m;++r) {
            int64_t next=trial%3==0 ? int64_t(gen()%4097) : int64_t(gen()%(uint64_t(budget)+1));
            if(trial%5==0) next=0;
            next=std::min(next,budget);
            v[r]=int(next); budget-=next;
        }
        const int offset=int(gen()%(uint64_t(budget)+1));
        check(v,offset);
    }
    std::cout<<"FRESH_HELPER_CPU_PASS checks="<<checks<<" selected="<<selected
             <<" partial="<<partial<<" empty="<<empty
             <<" waves_per_CTA=4 random_cases=10000 seed=0x46524553485f5038\n";
}
''')
    compiler = shutil.which('clang++')
    assert compiler
    binary = output / 'extracted_helpers'
    tasks = []

    def run(label, command):
        command = [str(x) for x in command]
        result = subprocess.run(command, cwd=ROOT, capture_output=True, text=True, check=False)
        stdout, stderr = output / (label+'.stdout.log'), output / (label+'.stderr.log')
        stdout.write_text(result.stdout)
        stderr.write_text(result.stderr)
        (output / (label+'.exit')).write_text(str(result.returncode)+'\n')
        entry = dict(command=command,cwd=str(ROOT),exit_code=result.returncode,
                     stdout_sha256=sha(stdout),stderr_sha256=sha(stderr))
        tasks.append(entry)
        write_json(output / (label+'.command.json'),entry)
        assert result.returncode == 0, result.stderr
        return result.stdout

    run('compiler-version',[compiler,'--version'])
    flags = ['-std=c++17','-O1','-g','-fsanitize=address,undefined','-fno-omit-frame-pointer']
    run('compile',[compiler,*flags,fixture,'-o',binary])
    result=run('run',[binary])
    assert 'FRESH_HELPER_CPU_PASS' in result
    counts=re.search(r'checks=(\d+) selected=(\d+) partial=(\d+) empty=(\d+)',result)
    assert counts
    assert before == {str(p.relative_to(ROOT)):sha(p) for p in inputs}
    evidence=dict(outcome='NUMERIC_FRESH_CPU_MODEL_PASS',GPU_executed=False,remote_called=False,
                  candidate_HIP_compiled=False, source_sha256=before,
                  restored_source_byte_exact_parent=True,barriers_before=3,barriers_after=2,
                  helper_fixture_sha256=sha(fixture),helper_binary_sha256=sha(binary),
                  helper_checks=dict(zip(('CTA_checks','selected','partial','empty'),map(int,counts.groups()))),
                  random_cases=10000,random_seed='0x46524553485f5038',physical_wave_repeats=4,
                  oracle='independent first maximum owner and sorted second maximum, int64 guard',
                  exact_rp_storage=True,sanitizers=['ASan','UBSan'],compile_flags=flags,tasks=tasks,
                  command=[sys.executable,str(Path(__file__).resolve()),'--name',args.name],
                  limitations=['Only actual extracted helpers are compiled for the host CPU; no HIP/GPU candidate kernel executes.',
                               'Identical wave decisions require immutable rp for the whole call; this is not an atomic CTA snapshot under concurrent input mutation.',
                               'Does not establish DTK resources, barrier behavior, device numerical correctness or performance.'])
    write_json(output/'evidence.json',evidence)
    print(result.strip())
    print('NUMERIC_FRESH_CPU_MODEL_PASS',output,'GPU_executed=False')


if __name__=='__main__':
    main()
