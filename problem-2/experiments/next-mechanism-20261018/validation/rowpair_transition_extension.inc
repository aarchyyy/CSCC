// New fixtures and execution gates only: the operator is not reproduced here.
namespace {
constexpr const char* RowpairSchema = "rowpair_transition_gate_v1";

Dataset rowpair_fixture(const std::string& name, int M, int N, int degree,
                        int mode, int frame = 0) {
    Dataset d; d.name=name; d.M=M; d.N=N; d.K=61; d.rp.push_back(0);
    const int H=((M+3)/4)*2; // Fixture dimensions are bounded to M<=65.
    for(int row=0;row<M;++row) {
        int count=degree;
        if(mode==5 && row%2) count=degree ? degree-1 : 1;
        if(mode==6) count=0;
        if(mode==7) count=row<std::max(1,M/4)?std::max(4099,degree):row%3;
        if(mode==8) count=row==M-1?std::max(4099,degree):row%3;
        if(mode==10 && row<H) count=3;
        const int begin=int(d.ci.size());
        for(int p=0;p<count;++p) {
            int column=mode==0 ? (count?int(int64_t(p)*d.K/count):0)
                              : ((row/2)*13+p*17)%d.K;
            if(mode==12) column=0;
            if(mode==2 && row%2 && p==0) column=(column+1)%d.K;
            if(mode==3 && row%2 && count>=8 && p==count-4) column=(column+1)%d.K;
            if(mode==4 && row%2 && count>=5 && p==count-1) column=(column+1)%d.K;
            if(mode==9 && row>=H && row%2 && p==2) column=(column+1)%d.K;
            d.ci.push_back(column);
            if(mode==12) {
                const float cancellation[]={1024.f,0.03125f,-1024.f,0.0625f};
                d.val.push_back(cancellation[p%4]*(1.f+float(row%4)/16.f));
            } else d.val.push_back(float((row*7+p*3+frame*11)%17-8)/32.f);
        }
        if(int(d.ci.size())-begin!=count) fail("rowpair fixture count");
        d.rp.push_back(int(d.ci.size()));
    }
    d.B.resize(size_t(d.K)*N);
    for(int k=0;k<d.K;++k)for(int n=0;n<N;++n)
        d.B[size_t(k)*N+n]=mode==12?1.f:float((k*13+n*7+frame*5)%33-16)/16.f;
    validate_input(d);return d;
}

std::vector<Dataset> rowpair_static_cases() {
    std::vector<Dataset> v;
    auto add=[&](const std::string& category,int M,int N,int degree,int mode) {
        v.push_back(rowpair_fixture("rp_"+category+"_M"+std::to_string(M)+"_N"+
            std::to_string(N)+"_D"+std::to_string(degree)+"_P"+std::to_string(mode),
            M,N,degree,mode));
    };
    for(int M=0;M<=17;++M)for(int N:{128,132,256})add("tail",M,N,13,1);
    for(int M:{31,32,33,63,64,65})add("half",M,252,17,0);
    for(int M:{9,17})for(int mode:{2,3,4,5,6,9,10,12})add("structure",M,132,13,mode);
    for(int degree:{0,1,2,3,4,5,6,7,8,9,15,16,17,31,32,33,127,128,129,511})
        for(int mode:{1,4})add("degree",17,256,degree,mode);
    for(int N:{124,127,128,129,132,252,255,256,257,260})
        for(int mode:{1,4})add("dispatch",9,N,13,mode);
    add("clustered",17,128,4099,7);add("isolated_tail",9,132,16387,8);
    add("cancellation",9,256,4099,12);add("late_upper",33,132,1025,9);
    if(v.size()!=140)fail("rowpair static fixture cardinality changed");
    return v;
}

std::vector<Dataset> rowpair_frames(int M,int N) {
    const int modes[]={1,2,3,4,9,5,6,7,1,10,12,1};
    std::vector<Dataset> v;
    for(int f=0;f<12;++f)v.push_back(rowpair_fixture("rp_dynamic_M"+std::to_string(M)+
       "_N"+std::to_string(N)+"_F"+std::to_string(f)+"_P"+std::to_string(modes[f]),
       M,N,13,modes[f],f+1));
    return v;
}

void rowpair_inputs_unchanged(DeviceBuffers& dev,const Dataset& d) {
    HIP_CHECK(hipMemcpyAsync(dev.host_rp,dev.rp,d.rp.size()*sizeof(int),hipMemcpyDeviceToHost,dev.stream));
    if(!d.ci.empty()) {
        HIP_CHECK(hipMemcpyAsync(dev.host_ci,dev.ci,d.ci.size()*sizeof(int),hipMemcpyDeviceToHost,dev.stream));
        HIP_CHECK(hipMemcpyAsync(dev.host_val,dev.val,d.val.size()*sizeof(float),hipMemcpyDeviceToHost,dev.stream));
    }
    if(!d.B.empty())HIP_CHECK(hipMemcpyAsync(dev.host_B,dev.B,d.B.size()*sizeof(float),hipMemcpyDeviceToHost,dev.stream));
    HIP_CHECK(hipStreamSynchronize(dev.stream));
    if(std::memcmp(dev.host_rp,d.rp.data(),d.rp.size()*sizeof(int)) ||
       (!d.ci.empty() && (std::memcmp(dev.host_ci,d.ci.data(),d.ci.size()*sizeof(int)) ||
                          std::memcmp(dev.host_val,d.val.data(),d.val.size()*sizeof(float)))) ||
       (!d.B.empty() && std::memcmp(dev.host_B,d.B.data(),d.B.size()*sizeof(float))))
        fail("rowpair implementation modified immutable input: "+d.name);
}

void rowpair_dynamic(const std::vector<Dataset>& frames) {
    DeviceBuffers dev(frames);
    const uintptr_t identity[]={uintptr_t(dev.rp),uintptr_t(dev.ci),uintptr_t(dev.val),
                                uintptr_t(dev.B),uintptr_t(dev.output())};
    for(size_t f=0;f<frames.size();++f) {
        const auto& d=frames[f];auto ref=cpu_reference(d);
        const uintptr_t now[]={uintptr_t(dev.rp),uintptr_t(dev.ci),uintptr_t(dev.val),
                              uintptr_t(dev.B),uintptr_t(dev.output())};
        if(std::memcmp(identity,now,sizeof(identity)))fail("dynamic device addresses changed");
        dev.upload(d);dev.poison(ref.size(),f%2?-23456.5f:kPayloadValue);
        dev.launch(d,dev.stream);const auto result=dev.collect(ref);
        require_correct(d,result,"rowpair-first-after-structure-update");
        dev.launch(d,dev.stream);
        require_correct(d,dev.collect(ref),"rowpair-repeat-without-reset");
        rowpair_inputs_unchanged(dev,d);
        std::printf("ROWPAIR_DYNAMIC_PASS frame=%zu case=%s M=%d N=%d nnz=%zu addresses_unchanged=1 finite_guard=1 input_unchanged=1 max_error=%.12g tolerance=%.12g\n",
                    f,d.name.c_str(),d.M,d.N,d.ci.size(),result.max_error,result.tolerance);
    }
    std::printf("ROWPAIR_SEQUENCE_PASS M=%d N=%d frames=%zu same_device_pointers=1\n",
                frames.front().M,frames.front().N,frames.size());
}

void rowpair_alignment() {
    size_t count=0;
    for(int N:{127,128,132,256,257}) {
        const auto d=rowpair_fixture("rp_alignment_N"+std::to_string(N),17,N,13,1);
        for(size_t bo=0;bo<4;++bo)for(size_t co=0;co<4;++co) {
            DeviceBuffers dev({d},bo,co);
            if(uintptr_t(dev.B)%16!=bo*4 || uintptr_t(dev.output())%16!=co*4)
                fail("unexpected B/C offset alignment");
            run_case(dev,d);rowpair_inputs_unchanged(dev,d);++count;
            std::printf("ROWPAIR_OFFSET_PASS N=%d B_mod16=%zu C_mod16=%zu finite_guard=1 input_unchanged=1\n",N,bo*4,co*4);
        }
    }
    if(count!=80)fail("rowpair offset cardinality");
}

void rowpair_streams(const std::vector<Dataset>& af,const std::vector<Dataset>& bf) {
    DeviceBuffers a(af),b(bf);
    run_case(a,af[0]);run_case(b,bf[0]);
    for(int round=0;round<8;++round) {
        const auto& da=af[size_t(round+1)%af.size()];
        const auto& db=bf[size_t(round*3+2)%bf.size()];
        auto ra=cpu_reference(da),rb=cpu_reference(db);
        // Delay then replace CSR/B/dirty C on each nonblocking caller stream.
        // Both independent launches are submitted before either is collected.
        a.delay();a.upload(da);a.poison(ra.size());
        b.delay();b.upload(db);b.poison(rb.size());
        if(round%2){b.launch(db,b.stream);a.launch(da,a.stream);}
        else {a.launch(da,a.stream);b.launch(db,b.stream);}
        require_correct(da,a.collect(ra),"rowpair-delayed-dual-stream-A");
        require_correct(db,b.collect(rb),"rowpair-delayed-dual-stream-B");
        rowpair_inputs_unchanged(a,da);rowpair_inputs_unchanged(b,db);
        std::printf("ROWPAIR_STREAM_PAIR_PASS round=%d N_A=%d N_B=%d delayed=1 independent_buffers=1\n",round,da.N,db.N);
    }
    const auto& d=af.back();auto ref=cpu_reference(d);
    a.upload(d);a.poison(ref.size());HIP_CHECK(hipStreamSynchronize(a.stream));
    a.launch(d,nullptr);HIP_CHECK(hipStreamSynchronize(nullptr));
    require_correct(d,a.collect(ref),"rowpair-explicit-default-stream");
    rowpair_inputs_unchanged(a,d);
    std::puts("ROWPAIR_DEFAULT_STREAM_PASS");
}
} // namespace

int main(int argc,char** argv) {
    bool describe=false,checker_only=false;
    for(int i=1;i<argc;++i) {
        const std::string arg=argv[i];
        if(arg=="--describe-only")describe=true;
        else if(arg=="--checker-selftest-only")checker_only=true;
        else fail("unknown rowpair validator option: "+arg);
    }
    checker_selftest();if(checker_only){std::puts("ROWPAIR_CHECKER_SELFTEST_PASS controls=6");return 0;}
    const auto cases=rowpair_static_cases();const auto af=rowpair_frames(9,132),bf=rowpair_frames(17,256);
    if(describe) {
        size_t refs=0;
        for(const auto* panel:{&cases,&af,&bf})for(const auto& d:*panel) {
            validate_input(d);const auto ref=cpu_reference(d);
            for(float x:ref)if(!std::isfinite(x))fail("nonfinite local CPU fixture reference");
            ++refs;
            std::printf("ROWPAIR_FIXTURE case=%s M=%d K=%d N=%d nnz=%zu\n",d.name.c_str(),d.M,d.K,d.N,d.ci.size());
        }
        std::printf("ROWPAIR_DESCRIBE_PASS schema=%s static=140 dynamic=24 offset=80 stream_pairs=8 default=1 cpu_references=%zu GPU_executed=0\n",RowpairSchema,refs);
        return 0;
    }
    int devices=0;HIP_CHECK(hipGetDeviceCount(&devices));if(devices<1)fail("no HIP device");
    DeviceBuffers dev(cases);
    for(const auto& d:cases){run_case(dev,d);rowpair_inputs_unchanged(dev,d);}
    rowpair_dynamic(af);rowpair_dynamic(bf);rowpair_alignment();rowpair_streams(af,bf);
    HIP_CHECK(hipDeviceSynchronize());HIP_CHECK(hipGetLastError());
    std::printf("ROWPAIR_VALIDATION_PASS schema=%s static=140 dynamic=24 offset=80 stream_pairs=8 default=1 finite_guard=1 input_unchanged=1\n",RowpairSchema);
    return 0;
}
