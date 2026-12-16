#define main old_stage3_main
#include "stage3_validate.hip"
#undef main
int main(){
 checker_selftest();int frames=0;
 for(int m:{64,65,67,128}){
  std::vector<Dataset> cases;
  for(int pat:{3,2,0,5})cases.push_back(make_case("switch_M"+std::to_string(m)+"_P"+std::to_string(pat),m,127,256,pat,91700+m+pat));
  DeviceBuffers d(cases);for(const auto& c:cases)run_case(d,c);
  run_same_address_dynamic(cases);frames+=cases.size();
 }
 Dataset c; c.name="short_cancel_under_heavy_trigger";c.M=65;c.K=3;c.N=256;c.rp={0};
 for(int r=0;r<c.M;++r){int cnt=r==0?1024:(r==1?3:0);for(int i=0;i<cnt;++i){c.ci.push_back(r==0?0:i);c.val.push_back(r==0?0.f:1.f);}c.rp.push_back(c.ci.size());}
 c.B.resize(3*256);std::fill(c.B.begin(),c.B.begin()+256,32768.f);std::fill(c.B.begin()+256,c.B.begin()+512,0.0015f);std::fill(c.B.begin()+512,c.B.end(),-32768.f);
 validate_input(c);DeviceBuffers probe(std::vector<Dataset>{c});run_case(probe,c);
 std::printf("DYNAMIC_SWITCH_PASS frames=%d\n",frames);
}
