#define main old_stage3_main
#include "stage3_validate.hip"
#undef main
int main(){
 checker_selftest();std::vector<Dataset> frames;
 for(int m:{255,256,257})for(int n:{128,256,384})for(int pattern:{2,3,5,6}){
  Dataset d=make_case("boundary_M"+std::to_string(m)+"_N"+std::to_string(n)+"_P"+std::to_string(pattern),m,127,n,pattern==6?3:pattern,95001+m+n+pattern);
  if(pattern==6){Dataset t=d;t.rp={0};t.ci.clear();t.val.clear();for(int row=0;row<m;++row){int from=row==0?m-1:(row==m-1?0:row);t.ci.insert(t.ci.end(),d.ci.begin()+d.rp[from],d.ci.begin()+d.rp[from+1]);t.val.insert(t.val.end(),d.val.begin()+d.rp[from],d.val.begin()+d.rp[from+1]);t.rp.push_back(t.ci.size());}d=std::move(t);}
  validate_input(d);frames.push_back(std::move(d));
 }
 DeviceBuffers dev(frames);for(const auto& d:frames)run_case(dev,d);
 run_same_address_dynamic(frames);
 std::printf("BOUNDARY_PASS cases=%zu dynamic_frames=%zu M=255,256,257\n",frames.size(),frames.size());
}
