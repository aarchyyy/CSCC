#define main old_stage3_main
#include "stage3_validate.hip"
#undef main
int main(){
 checker_selftest();int count=0;
 for(int m:{65,67,128})for(int n:{256,384,513}){
  std::vector<Dataset> frames;
  for(int target:{0,m/2,m-1}){
   Dataset d=make_case("movingheavy_M"+std::to_string(m)+"_N"+std::to_string(n)+"_R"+std::to_string(target),m,127,n,3,92801+m+n);
   Dataset t=d;t.rp={0};t.ci.clear();t.val.clear();
   for(int r=0;r<m;r++){int src=r==target?0:(r==0?target:r);t.ci.insert(t.ci.end(),d.ci.begin()+d.rp[src],d.ci.begin()+d.rp[src+1]);t.val.insert(t.val.end(),d.val.begin()+d.rp[src],d.val.begin()+d.rp[src+1]);t.rp.push_back(t.ci.size());}
   validate_input(t);frames.push_back(std::move(t));
  }
  DeviceBuffers dev(frames);for(const auto& d:frames){run_case(dev,d);++count;}
  run_same_address_dynamic(frames);
 }
 std::printf("EXTENDED_PASS cases=%d moving_frames=%d\n",count,count);
}
