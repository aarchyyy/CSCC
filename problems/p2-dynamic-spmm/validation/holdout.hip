#define main old_stage3_main
#include "stage3_validate.hip"
#undef main
int main(){
 checker_selftest();
 std::vector<Dataset> cases;
 for(int n:{128,256,384,512}) for(int pat:{2,3}) cases.push_back(make_case("holdout_N"+std::to_string(n)+"_P"+std::to_string(pat),65,127,n,pat,90200+n+pat));
 for(int n:{3,127,260,516}) cases.push_back(make_case("tail_N"+std::to_string(n),9,17,n,2,90300+n));
 DeviceBuffers device(cases);
 for(const auto& d:cases){run_case(device,d);time_static(device,d,200);}
 std::puts("HOLDOUT_PASS cases=12");
}
