#include <algorithm>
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
__device__ __forceinline__ bool old_select(
    const int* lengths, int& owner) {
    owner = 0;
    int maximum = lengths[0];
    int second = 0;
    #pragma unroll
    for (int r = 1; r < Rows; ++r) {
        const int count = lengths[r];
        if (count > maximum) {
            second = maximum;
            maximum = count;
            owner = r;
        } else if (count > second) {
            second = count;
        }
    }
    return maximum >= 1024 && int64_t(maximum) >= int64_t(second) * 4;
}
__device__ __forceinline__ bool fresh_select(
    int M, size_t first_row, const int* __restrict__ rp, int& owner) {
    owner = 0;
    int maximum = first_row < size_t(M) ? rp[first_row + 1] - rp[first_row] : 0;
    int second = 0;
    #pragma unroll
    for (int r = 1; r < Rows; ++r) {
        const size_t row = first_row + size_t(r);
        const int count = row < size_t(M) ? rp[row + 1] - rp[row] : 0;
        if (count > maximum) {
            second = maximum;
            maximum = count;
            owner = r;
        } else if (count > second) {
            second = count;
        }
    }
    return maximum >= 1024 && int64_t(maximum) >= int64_t(second) * 4;
}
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
