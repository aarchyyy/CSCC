#define main old_stage3_main
#include "stage3_validate.hip"
#undef main
int main() {
 checker_selftest();
 std::vector<Dataset> cases;
 for(int m:{32,64,128,256,511,512,513,1024}) for(int n:{128,256,320,384}) for(int p:{2,3})
  cases.push_back(make_case("shape_M"+std::to_string(m)+"_N"+std::to_string(n)+"_P"+std::to_string(p),m,127,n,p,94601+m+n+p));
 DeviceBuffers device(cases);
 for(const auto& d:cases){run_case(device,d);time_static(device,d,50);}
 std::printf("SHAPE_PROBE_PASS cases=%zu\n",cases.size());
}
