# Frontier 阶段实验台账（截至 S11）

本台账从原始成功 PRECISION logs/command receipts/exit 文件重新解析，按同label、同file、同50 iters的 current_control.candidate_ms / trial.candidate_ms 比较，未使用naive baseline_ms作为分母。98份主/诊断日志共1008条原值、SHA和所有不利case保留在 `stage-ledger-evidence.json`。以下几何均值为等case screen摘要，不是多轮配对median或显著性结论；public6多文件、tuning16、known barrier4分别列出。原public18 run_all.sh逐文件口径只作本轮正确性门禁，不混入该性能分母，N40也不冒称宽N收益。

正式控制源SHA仍为 `55363c42e20443d10f9149dcfa4ae9ca79e28146dcd4e721db1bb4cfdd1b64a0`。所有取舍是screen阶段审计建议；主代理负责选型。q01已启动，但本台账**不读取、不填写任何q01结果，不宣称shortfast为胜者**。

## 初始工具与门禁

S01八个版本的precision wrapper build均exit2，raw error为缺少 `test_spmm.hip` include；这是harness/包装失败，没有成功计时，不能用来拒绝算法。失败原logs保留，不删改。S02只作control的包装/门禁恢复。S03/S04每版16 phases，S05/S06增加deep目标至19，S07/S08加入partial216至22，S09–S11再加barrier gate/precision至24。后续完整计数、finite/guards、source/binary/flags/rawSHA审计分别见 `independent-screen-s05-s06.md` 与各S07–S11独立报告；资格门禁随着阶段增加，不把早期16项报告写成已有partial216。

## 代码尝试与已观察到的代价

### rows4_contiguous

源码 `candidates/rows4_contiguous.hip`，SHA `6bcabe90747336db52c65c733ef63a22f6e4b61d6f32a5958c4a45c47ad46bca`。全局Rows8→4，仅行常量；影响各kernel行mapping、block128与grid，不改Group/列tile/CSR/guards/展开。

- s03 public6: GM 1.012752x；最差 `uniform_1024x1024x256_d50` 0.988726x（control 576.358616us → trial 582.930863us）。来源 `logs/rows4_contiguous-s03-public6-precision50.log` line5，raw SHA f91c3c102d1c29c3bb971e270a499f24eedfc58977c79c82af07c3085d54d381。
- s03 tuning16: GM 0.972028x；最差 `ft15_n384_shared_duplicates` 0.837038x（control 71.695961us → trial 85.654348us）。来源 `logs/rows4_contiguous-s03-tuning16-precision50.log` line15，raw SHA f9abf6abb16f8f0f79ac2f0b6ec82e60cbedeaf18bde525fadf6dacfe7169c08。

不作默认。public略正但tuning整体下降，shared-duplicates坏case明显；未证明跨模式收益。

### rows2_contiguous

源码 `candidates/rows2_contiguous.hip`，SHA `b940c8998751f93ab48360988f72487102f5ac1f2d3a81f1c0ace7055372e8f9`。全局Rows8→2，block64，其余保持；纯行配置OFAT。

- s03 public6: GM 0.984123x；最差 `block_1024x1024x256_d25` 0.852422x（control 121.015303us → trial 141.966432us）。来源 `logs/rows2_contiguous-s03-public6-precision50.log` line1，raw SHA e5516fa296172067c31d521763072672bcd14a485efaf3acee3c77430c24d11c。
- s03 tuning16: GM 0.932076x；最差 `ft15_n384_shared_duplicates` 0.783556x（control 71.695961us → trial 91.500722us）。来源 `logs/rows2_contiguous-s03-tuning16-precision50.log` line15，raw SHA b000582d7f41b63e7afbee0d381af766b98af2dc28585ab00a523c95a43e3175。

拒绝默认。public/tuning同时下降，block和duplicate pattern都出现坏case。

### rows16_contiguous

源码 `candidates/rows16_contiguous.hip`，SHA `279f3d9c0549b044f7c1bd29d788f4c5228fc766e4527c644d255320baac727b`。全局Rows8→16，launch512 threads，原其它参数保持。

- s04 public6: GM 0.932064x；最差 `longtail_1024x1024x256_d5` 0.756498x（control 165.049970us → trial 218.176275us）。来源 `logs/rows16_contiguous-s04-public6-precision50.log` line4，raw SHA 6a611730a5c373406f37fa1a5aca2cabc5c25de9a17617d02a7567d1f92fcf9b。
- s04 tuning16: GM 0.968917x；最差 `ft12_n256_shared_r8` 0.831531x（control 28.051181us → trial 33.734377us）。来源 `logs/rows16_contiguous-s04-tuning16-precision50.log` line13，raw SHA cdd94102bdeb8d4c3992a73e0956b17336de8840fd3bb4cf25874174873869a9。

拒绝。screen性能下降；自身actual max-flat仍256，尽管本机gate通过，不能声称portable512安全。

### fullcols_small

源码 `candidates/fullcols_small.hip`，SHA `f6f30bc6bb05556344ee5dfcfcf07f6238c4d7a305e20d516f35d6655a921203`。小N仅aligned完整128列tile走specialized vector4，移除列tail检查，保留M尾行检查。

- s03 public6: GM 0.984145x；最差 `misaligned_250x130x40_d30` 0.958356x（control 11.561620us → trial 12.064019us）。来源 `logs/fullcols_small-s03-public6-precision50.log` line4，raw SHA 187d1b97c40a389d8b6a7aad6be40918e38f0dc8217c11137ae19033779a9924。
- s03 tuning16: GM 0.992329x；最差 `ft03_n256_short` 0.944486x（control 8.112020us → trial 8.588820us）。来源 `logs/fullcols_small-s03-tuning16-precision50.log` line3，raw SHA 0b92b1586764e5b381eae8027c0fc1db46f3bb6160921f935da3687c5aef6d07。

不保留默认。public与tuning均未见整体收益；源码证明不能代替screen证据。

### fullcols_wide

源码 `candidates/fullcols_wide.hip`，SHA `ff2c2946d37d4dddcf912ce8f8d4a89640ef8728d58343d1e23a144757094ec5`。宽N仅aligned完整256列tile走specialized dual4，去掉列tail检查，保留M尾行检查。

- s03 public6: GM 0.995643x；最差 `longtail_1024x1024x256_d5` 0.976970x（control 163.296267us → trial 167.145655us）。来源 `logs/fullcols_wide-s03-public6-precision50.log` line3，raw SHA 135861ff465509bc293e86899e3466e639dad369097b8297152454d274a23734。
- s03 tuning16: GM 0.993111x；最差 `ft16_n260_empty_short` 0.885445x（control 7.222400us → trial 8.156801us）。来源 `logs/fullcols_wide-s03-tuning16-precision50.log` line16，raw SHA 44e6e3b51adc425552365ac56b204c047385f4bef7ee466ae53dea3ccc008bca。

不保留默认。静态instruction/寄存器更少不等于实测更快，两个主面板都略退。

### fullcols_fullrows

源码 `candidates/fullcols_fullrows.hip`，SHA `f6fcc32fb6081ead4cbb132f497c2e0e851667bb63cfcd077cd80a542d3f39d8`。合并small/wide完整列路径；只有M%Rows==0时进一步选择无行tail检查模板。

- s03 public6: GM 0.994341x；最差 `longtail_1024x1024x256_d5` 0.977644x（control 163.296267us → trial 167.030320us）。来源 `logs/fullcols_fullrows-s03-public6-precision50.log` line3，raw SHA 81dc23e60776fcc5f13d1958256fdfc49027cc0446679c8534c057df8039c378。
- s03 tuning16: GM 0.994842x；最差 `ft16_n260_empty_short` 0.931492x（control 7.222400us → trial 7.753580us）。来源 `logs/fullcols_fullrows-s03-tuning16-precision50.log` line16，raw SHA 6c37a4f3c97d38cd15fbff70b7fbfd9166d6641ef7a577f19ec52fa612068b66。

不保留默认。guard正确性通过但整体未见增益，保留为负面codegen证据。

### sharedB_p8_n128

源码 `candidates/sharedB_p8_n128.hip`，SHA `3b28155a316afbe946401bede660e120a36e593ae2d622699b6dc5dbca9692bc`。N128至256 aligned输入，对CTA R8组检查完整有序CI相同，P8 raw float4 B staging跨行复用，各行自有weights/原p顺序。

- s03 public6: GM 1.014607x；最差 `longtail_1024x1024x256_d5` 0.971872x（control 163.296267us → trial 168.022439us）。来源 `logs/sharedB_p8_n128-s03-public6-precision50.log` line3，raw SHA 51512cf4ff2b4438058a2ebeff674f02d5853c3b75bef111a270093c406e80b0。
- s03 tuning16: GM 0.952651x；最差 `ft03_n256_short` 0.653352x（control 8.112020us → trial 12.416000us）。来源 `logs/sharedB_p8_n128-s03-tuning16-precision50.log` line3，raw SHA b0409c259a63f2eb86cc2f48e23b1618541845a6f8ef58b43bb5bfea8dde0a00。

拒绝无条件默认。短行回退约35%，tuning整体下降；仅保留full ordered-match机制研究。

### sharedB_p16_n128

源码 `candidates/sharedB_p16_n128.hip`，SHA `3d584638968b15415589df63fca111b4791c65f5cb2faa2e406f6c2b342c2f51`。同exact-R8共享机制，SparseChunk16；不是只检查四项prefix，prefix仅early rejection。

- s03 public6: GM 1.070526x；最差 `uniform_1024x1024x256_d50` 0.970107x（control 576.358616us → trial 594.118655us）。来源 `logs/sharedB_p16_n128-s03-public6-precision50.log` line5，raw SHA 55ff676c443620ab8136d7bf91a6019496b51ce5fa324085b8b07a0d8316e6c6。
- s03 tuning16: GM 0.989318x；最差 `ft03_n256_short` 0.643728x（control 8.112020us → trial 12.601620us）。来源 `logs/sharedB_p16_n128-s03-tuning16-precision50.log` line3，raw SHA a6c2de9ccb2bd4447571794b681afd7cde8c64e649e974a09baecd0fbdf6c772。
- s04 public6: GM 1.066943x；最差 `uniform_1024x1024x256_d50` 0.975655x（control 579.773009us → trial 594.240069us）。来源 `logs/sharedB_p16_n128-s04-public6-precision50.log` line5，raw SHA 077677f22d04f506177702fc87d33f88c0a940a2c2c6738ef3d43eb50e099fc5。
- s04 tuning16: GM 1.001053x；最差 `ft03_n256_short` 0.730447x（control 8.636820us → trial 11.824020us）。来源 `logs/sharedB_p16_n128-s04-tuning16-precision50.log` line3，raw SHA 9c10ede1859b9322d18cc4498bb46217f1a35371b5e6a75424a8ce5cd1525c22。

不采用默认。public收益与短行的严重回退并存，S03/S04两轮保留。

### sharedB_p32_n128

源码 `candidates/sharedB_p32_n128.hip`，SHA `03b146193b1b76627469a3faef5be5ffd40bef5e1f6d6de5a2e714af2ffa7c85`。P16→P32，扩大共享raw B tile和chunk，guards不改。

- s04 public6: GM 0.978516x；最差 `uniform_1024x1024x256_d50` 0.754093x（control 579.773009us → trial 768.835366us）。来源 `logs/sharedB_p32_n128-s04-public6-precision50.log` line5，raw SHA d2bda8089e12a49420578652bbcb57f91b1b3b01782f2280ee2cf91fa867fa14。
- s04 tuning16: GM 0.989377x；最差 `ft03_n256_short` 0.717630x（control 8.636820us → trial 12.035200us）。来源 `logs/sharedB_p32_n128-s04-tuning16-precision50.log` line3，raw SHA 79fea7f9aea252ff8ca5b5820a11873d35099b2fd28483fa351575f50f5c50f5。

拒绝默认。扩大LDS没有实证整体收益，uniform256与短行回退。

### sharedB_p16_soa_n128

源码 `candidates/sharedB_p16_soa_n128.hip`，SHA `10f98541015d6280c9a8bd3cdef17f3a18a6be5eb2661b8bc99f3a0fbdbadc65`。shared tile AoS float4→component-major SoA；CI验证、guard和p顺序保持。

- s04 public6: GM 1.059073x；最差 `uniform_1024x1024x256_d50` 0.976012x（control 579.773009us → trial 594.022334us）。来源 `logs/sharedB_p16_soa_n128-s04-public6-precision50.log` line5，raw SHA aab1a892b070b9644646435e548a867ac2921cdeb2b5ad44bdb46703921fec2d。
- s04 tuning16: GM 1.003191x；最差 `ft03_n256_short` 0.725538x（control 8.636820us → trial 11.904020us）。来源 `logs/sharedB_p16_soa_n128-s04-tuning16-precision50.log` line3，raw SHA 532cb147dbf0ebc35d2854ed052ba4012ec6bfc72572d77eee146a089ba7d9e6。

拒绝默认。不是纯bank布局消融：actual DS宽度、instruction/wait同时改变；未改善P16主要坏case。

### sharedB_p16_min64

源码 `candidates/sharedB_p16_min64.hip`，SHA `a388303cb52ab4ac6a0779c8646e99893e0ad25cad870b4b0a69e66b30b94006`。P16 shared入口增加短行<64直接旧路径，避免短行online comparison/CTA votes。

- s05 public6: GM 1.078871x；最差 `uniform_1024x1024x256_d50` 0.975740x（control 579.952002us → trial 594.371378us）。来源 `logs/sharedB_p16_min64-s05-public6-precision50.log` line5，raw SHA 0cad58de890392db990a86947a647d85f2e5d19c75da3beff2acc6943e9f2564。
- s05 tuning16: GM 1.005418x；最差 `ft03_n256_short` 0.803844x（control 8.432000us → trial 10.489600us）。来源 `logs/sharedB_p16_min64-s05-tuning16-precision50.log` line3，raw SHA c86698775966b429e49233f5c9584b0ae04ed1b3942238dad4534bfeeb54e5c6。

不保留默认。ft03仍显著回退，shared匹配/CTA路径代价没有被64阈值充分消除。

### sharedB_p16_min64_full

源码 `candidates/sharedB_p16_min64_full.hip`，SHA `91a4f4ac4e634c46f8f7919d942a2ab0b7769e7cd1d6d0438540f52cc8172b9a`。min64变体再限制完整128列tile，partial-column回原路径；输入full ordered CI相等才raw共享。

- s05 public6: GM 1.070220x；最差 `misaligned_250x130x40_d30` 0.962726x（control 11.571200us → trial 12.019200us）。来源 `logs/sharedB_p16_min64_full-s05-public6-precision50.log` line4，raw SHA d884bc7f2a3285e6aa774df997674fa08a5102d79f65df772f3efefac9c80f1d。
- s05 tuning16: GM 1.008495x；最差 `ft03_n256_short` 0.812519x（control 8.432000us → trial 10.377600us）。来源 `logs/sharedB_p16_min64_full-s05-tuning16-precision50.log` line3，raw SHA ac93c1dc663bf4520bff6296378e1c001a9fbb21373f564d2b85885411999834。
- s06 public6: GM 0.900380x；最差 `longtail_1024x1024x256_d5` 0.383631x（control 164.390638us → trial 428.512812us）。来源 `logs/sharedB_p16_min64_full-s06-public6-precision50.log` line3，raw SHA 051b835393f48543a8f948ed49b4d4a43e2ca7aa9582217047b42b00a67453cb。
- s06 tuning16: GM 1.011371x；最差 `ft03_n256_short` 0.865356x（control 8.576020us → trial 9.910400us）。来源 `logs/sharedB_p16_min64_full-s06-tuning16-precision50.log` line3，raw SHA 8f3af72b830e58f6bcf1f7d7c60ba46d7394ea6ff8638a235db752e619559606。

拒绝默认。S06 longtail 0.38363x重大回退，S05同case较快不能用于丢弃S06；原因未知。

同一longtail s05：1.088772793x，164.835155010us → 151.395365596us；不作环境归因、不剔除较差轮。
同一longtail s06：0.383630627x，164.390638471us → 428.512811661us；不作环境归因、不剔除较差轮。

### sharedB_half16_min64_full

源码 `candidates/sharedB_half16_min64_full.hip`，SHA `968b38f9a6e5f5fca76ee3c703af143e639e2820fff0f2568bc88a5858cdca9b`。P16共享lower2 fp32 components，新增leader CI索引，upper2由各消费行直接global读取；不是半数行。

- s07 public6: GM 0.956559x；最差 `block_1024x1024x256_d25` 0.790240x（control 121.750861us → trial 154.068291us）。来源 `logs/sharedB_half16_min64_full-s07-public6-precision50.log` line1，raw SHA 5ec922877d108badf66650d81f43f71644c05ad9e04b1ce5b670399c014eaf80。
- s07 tuning16: GM 0.965709x；最差 `ft12_n256_shared_r8` 0.663240x（control 28.076779us → trial 42.332757us）。来源 `logs/sharedB_half16_min64_full-s07-tuning16-precision50.log` line12，raw SHA 5e0b2e61ca9a0a33ba42c03e6f92d5faef513e5f19ec6bcdab9b1a256172b2dc。

拒绝默认。ft12约0.66x、block约0.79x；减半dense LDS同时改变global/DS操作，不得只归因LDS。

### sharedB_p8_min64_full

源码 `candidates/sharedB_p8_min64_full.hip`，SHA `4fcfdb64e20a189ba7db4f84e55a7d5c28292b6ccdd06b06050fbceb228d9def`。full/min64版SparseChunk16→8，guard不变；tile/loop/barrier频率/compiler资源联动。

- s07 public6: GM 1.005843x；最差 `misaligned_250x130x40_d30` 0.956315x（control 11.488020us → trial 12.012800us）。来源 `logs/sharedB_p8_min64_full-s07-public6-precision50.log` line4，raw SHA 88037f5425ba6f3164d4f4c0a1bd794255a3301c1dac5398931a37e1d2df5492。
- s07 tuning16: GM 0.981072x；最差 `ft12_n256_shared_r8` 0.881721x（control 28.076779us → trial 31.843159us）。来源 `logs/sharedB_p8_min64_full-s07-tuning16-precision50.log` line12，raw SHA 7fa89313f381388f3fb89b46da1e6b9fa9038bb579ea407bfcb876a96b29ac88。

不保留默认。ft12约0.88x且短行仍回退；降低固定LDS/VGPR不足以证明机制有效。

### composite_shared64_stage8

源码 `candidates/composite_shared64_stage8.hip`，SHA `ccded5bf8bbe4ae7cbeeaf9fbad2fed4926a8949be2e5db6678b063439b335f6`。full/min64 shared小N路径 + numeric P8 long staging宽scalar路径；shape dispatch组合独立源码，不改变原p算术。

- s05 public6: GM 1.083513x；最差 `uniform_1024x1024x256_d50` 0.978987x（control 579.952002us → trial 592.400193us）。来源 `logs/composite_shared64_stage8-s05-public6-precision50.log` line5，raw SHA 823683e1154898ba0046f22d4b458c137bc77152cc1f9d08bcf1845725708a74。
- s05 tuning16: GM 1.116538x；最差 `ft03_n256_short` 0.817560x（control 8.432000us → trial 10.313621us）。来源 `logs/composite_shared64_stage8-s05-tuning16-precision50.log` line3，raw SHA dc3f9983142c06c563d3772337804446cf8d977b22146431de256fcd788bfbf2。
- s06 public6: GM 1.068394x；最差 `misaligned_250x130x40_d30` 0.945609x（control 11.404820us → trial 12.060820us）。来源 `logs/composite_shared64_stage8-s06-public6-precision50.log` line4，raw SHA 361124f761bee0892fe8547d0e46f6b297e02618e50275056624031cdfce0dee。
- s06 tuning16: GM 1.113590x；最差 `ft03_n256_short` 0.834371x（control 8.576020us → trial 10.278421us）。来源 `logs/composite_shared64_stage8-s06-tuning16-precision50.log` line3，raw SHA cf8c86e56680b7c0bf266222ad0ddfba7b55fde9f23cc2a10560a19235d5250b。

不进入最终默认候选。整体GM为正但ft03两轮0.82/0.83x；坏case不能被long-row收益平均遮盖。

### composite_half16_stage8

源码 `candidates/composite_half16_stage8.hip`，SHA `5d9758b3c3b20aaabe96bebc2f41bbf5615def928f5d779445037e5bc06ddee3`。half16 small共享 +原numeric P8；两实际kernel分别与单独variant/原numeric8机器字相同。

- s07 public6: GM 0.947647x；最差 `block_1024x1024x256_d25` 0.785083x（control 121.750861us → trial 155.080244us）。来源 `logs/composite_half16_stage8-s07-public6-precision50.log` line1，raw SHA e9dd5e2aee14325c2216d3e9deebdae29c5a53c3fc34cf3d0755fd89b56cfbc1。
- s07 tuning16: GM 1.061613x；最差 `ft12_n256_shared_r8` 0.667529x（control 28.076779us → trial 42.060781us）。来源 `logs/composite_half16_stage8-s07-tuning16-precision50.log` line12，raw SHA 6ca93444ea63f20d55148acc9beb235e09763cb57945e468c4fff9381f8cea77。

拒绝默认。ft12 0.66753x、block0.78508x，不因组合tuning均值略正接受。

### composite_p8shared_stage8

源码 `candidates/composite_p8shared_stage8.hip`，SHA `df94bdb61bdf13420350c2b536f1dcf4e293a4e954593ca7aa4185b1a881feae`。P8 small共享 +原numeric P8，两实际组成kernel与对应standalone同码。

- s07 public6: GM 1.007467x；最差 `longtail_1024x1024x256_d5` 0.962480x（control 162.707150us → trial 169.049829us）。来源 `logs/composite_p8shared_stage8-s07-public6-precision50.log` line3，raw SHA ff3bf37b41a8d038fab92e888ecb2b8f32fdde7565762b65c76dedd12981bad5。
- s07 tuning16: GM 1.074017x；最差 `ft12_n256_shared_r8` 0.850688x（control 28.076779us → trial 33.004779us）。来源 `logs/composite_p8shared_stage8-s07-tuning16-precision50.log` line12，raw SHA d3c683a85c9667135dc16aa83a8ce60ddf5ad98707ab59396f7aa3a6b3ffa0aa。

不保留默认。ft12 0.85069x/短行回退存在；组合收益未解决shared关键坏case。

### dual4_ntC

源码 `candidates/dual4_ntC.hip`，SHA `262ea84f251bd7ca7e02963b6d3145d6ecc3c10c9770c1dc697900e37480b279`。仅dual4两输出store采用nontemporal builtin；actual stores均出现glc slc，其余机器字/资源相同。

- s04 public6: GM 0.997776x；最差 `longtail_1024x1024x256_d5` 0.971996x（control 165.049970us → trial 169.805229us）。来源 `logs/dual4_ntC-s04-public6-precision50.log` line3，raw SHA 53b484e710f2e08de54a5617e67fc420431fd66ea5d9636a9c51cc83c9b687c7。
- s04 tuning16: GM 1.004785x；最差 `ft16_n260_empty_short` 0.925695x（control 7.215980us → trial 7.795200us）。来源 `logs/dual4_ntC-s04-tuning16-precision50.log` line16，raw SHA 298e37ce570d51430096a55dd42b5009dedbbc808fed296fa871583e54a2eec9。

不采用默认。screen几乎无整体收益且存在坏值；store hint已生效不代表cache/带宽提升。

### vector4_dynamicLDS8k

源码 `candidates/vector4_dynamicLDS8k.hip`，SHA `8bfe466171b55108860954633932aa845ed5d878d6001a13cdd06cde62af7f7c`。仅small vector4 host launch dynamic shared参数0→8448；两个完整gfx906 code object与control逐字节同。

- s07 public6: GM 0.990617x；最差 `misaligned_250x130x40_d30` 0.951750x（control 11.488020us → trial 12.070420us）。来源 `logs/vector4_dynamicLDS8k-s07-public6-precision50.log` line4，raw SHA e4036dae269e5c481fb434874246055e514791e30c8f94084ac748dd33e4d480。
- s07 tuning16: GM 0.997592x；最差 `ft16_n260_empty_short` 0.964751x（control 8.057580us → trial 8.351980us）。来源 `logs/vector4_dynamicLDS8k-s07-tuning16-precision50.log` line16，raw SHA c464f50f1615fcc15c4ae600790157d21181e8e3f7d39ab9d039ca59491307a5。
- s08 public6: GM 1.001606x；最差 `misaligned_250x130x40_d30` 0.989649x（control 11.625600us → trial 11.747200us）。来源 `logs/vector4_dynamicLDS8k-s08-public6-precision50.log` line4，raw SHA 6b815a24740cf913fd7380baa00b3381f723835426cb032a9a2b44c9e5ee29a0。
- s08 tuning16: GM 0.999620x；最差 `ft16_n260_empty_short` 0.971071x（control 8.700800us → trial 8.960000us）。来源 `logs/vector4_dynamicLDS8k-s08-tuning16-precision50.log` line16，raw SHA 46984d7e5bbe98c2c005c7f09d36ef7542d2e91b6cb4cb52ec50992807fc00ce。

保留诊断证据，非优化默认。S07/S08短case近持平是有限观察，不能绝对排除LDS原因；动态reserve与static LDS访问/barriers不同。

### wavepair_exact_min64

源码 `candidates/wavepair_exact_min64.hip`，SHA `78667e5319d77cda681fbae1a0c97abf7770d8ec1e734ef6ba1678a240ee945d`。physical wave64两Group32行全CI exact match，lower32加载raw B，width64 component shuffles广播，own weights/原p顺序；无CTA shared/barrier。

- s08 public6: GM 0.920732x；最差 `block_1024x1024x256_d25` 0.545032x（control 121.044181us → trial 222.086519us）。来源 `logs/wavepair_exact_min64-s08-public6-precision50.log` line1，raw SHA 14c17f5ee421546ceee4c37e31c145c5ccbc7f56bc53a8eee7b001832133d927。
- s08 tuning16: GM 0.964444x；最差 `ft12_n256_shared_r8` 0.484586x（control 28.067181us → trial 57.919960us）。来源 `logs/wavepair_exact_min64-s08-tuning16-precision50.log` line12，raw SHA aec831db9219f0b6228f78580176a01a9cbe2249b3a7381ad3a95629d77b3cd1。

拒绝默认。block0.54503x、ft12 0.48459x，静态LDS0/无barrier也不能证明实测收益。

### numeric_long_stage_p4

源码 `candidates/numeric_long_stage_p4.hip`，SHA `316e02ce5d914332704a727fffd07a961842b4bafa2d232c7ab162bc6001a555`。仅现有wide scalar路径，CTA选择max>=1024且>=4×second的异常长行，P4 staging raw B/weights，owner保持原p顺序，无partial sums。

- s03 public6: GM 1.001247x；最差 `uniform_1024x1024x256_d50` 0.993936x（control 576.358616us → trial 579.875052us）。来源 `logs/numeric_long_stage_p4-s03-public6-precision50.log` line5，raw SHA 2db8cd9b9b067f3cf15184ba33cf033b9fd2b153c8f3bd1a55f8a4e71c47fd7c。
- s03 tuning16: GM 1.056266x；最差 `ft03_n256_short` 0.939936x（control 8.112020us → trial 8.630400us）。来源 `logs/numeric_long_stage_p4-s03-tuning16-precision50.log` line3，raw SHA f89d893651b52d21a613ece5908926090b21ade513a47b14a40c1a1a3d34049a。

保留机制参考，优先P8。tuning收益小于P8且仍有短行坏case；不自动换版。

### numeric_long_stage_p8

源码 `candidates/numeric_long_stage_p8.hip`，SHA `dad2f2ced0c0be8cb19e7cd569dd7237e245602e547137a01cfe05c75115fe90`。同长行raw staging，Items8；正常同行保留width32 cooperative顺序，异常owner按原p消耗raw LDS。

- s03 public6: GM 0.996643x；最差 `longtail_1024x1024x256_d5` 0.990490x（control 163.296267us → trial 164.864153us）。来源 `logs/numeric_long_stage_p8-s03-public6-precision50.log` line3，raw SHA 8ca154aa5b8352cf5907baf2bf57204e4816b23c842199fabc6283f49e441c42。
- s03 tuning16: GM 1.090545x；最差 `ft16_n260_empty_short` 0.908983x（control 7.222400us → trial 7.945579us）。来源 `logs/numeric_long_stage_p8-s03-tuning16-precision50.log` line16，raw SHA 0fbbe9a3b69bf187f161a8a4110c91488603c6bd3640bedafeb90d670a2e347b。
- s04 public6: GM 0.993947x；最差 `misaligned_250x130x40_d30` 0.977400x（control 11.763220us → trial 12.035220us）。来源 `logs/numeric_long_stage_p8-s04-public6-precision50.log` line4，raw SHA 3f3cdfc9ec872000a617de861d10f8a482d2a489c53bf5b62e8ebc2b51c727ab。
- s04 tuning16: GM 1.104271x；最差 `ft16_n260_empty_short` 0.982140x（control 7.215980us → trial 7.347200us）。来源 `logs/numeric_long_stage_p8-s04-tuning16-precision50.log` line16，raw SHA 29aeb999a5e6f7f45bb8e3565d16dae3a73c25d896266ea38bb6804badbeea7d。
- s08 public6: GM 1.002492x；最差 `block_1024x1024x256_d25` 0.997390x（control 121.044181us → trial 121.360920us）。来源 `logs/numeric_long_stage_p8-s08-public6-precision50.log` line1，raw SHA a9ccf0b1cc6b77d396a316e7ca98585b24d3915f6977a79ae04d38dc8feac1d3。
- s08 tuning16: GM 1.105074x；最差 `ft08_n63_dense` 0.996495x（control 41.846398us → trial 41.993581us）。来源 `logs/numeric_long_stage_p8-s08-tuning16-precision50.log` line8，raw SHA 58bb2b077045084bc059e04a7cd515daadac3f61d1e8f53b49bdf4aee21ded1b。
- s09 barrier4: GM 0.932715x；最差 `bd_empty_n259` 0.897442x（control 3.388760us → trial 3.776020us）。来源 `logs/numeric_long_stage_p8-s09-barrier4-precision50.log` line1，raw SHA 3dd9be2954271b43efe756648b696f8bfb84d558030b9dd1063b95b259fabe06。
- s09 public6: GM 0.992577x；最差 `misaligned_250x130x40_d30` 0.964439x（control 11.542400us → trial 11.968000us）。来源 `logs/numeric_long_stage_p8-s09-public6-precision50.log` line4，raw SHA 3e547e834169a6bd55ba657de1f64f7d3443061524bcf04b294d470aaba00aad。
- s09 tuning16: GM 1.102782x；最差 `ft07_n256_multitier` 0.993101x（control 413.695782us → trial 416.569531us）。来源 `logs/numeric_long_stage_p8-s09-tuning16-precision50.log` line7，raw SHA af47a259057f7ab5796fcc2368f06d180dd5da6d2a9d4dd494946ad1a5d806ca。
- s10 barrier4: GM 0.931269x；最差 `bd_empty_n513` 0.866993x（control 3.462440us → trial 3.993620us）。来源 `logs/numeric_long_stage_p8-s10-barrier4-precision50.log` line2，raw SHA 68ed07dd4b14201b317fe58de23f981aaae8339d3275129c7774c41dcd2dcf96。
- s10 public6: GM 0.999034x；最差 `longtail_1024x1024x256_d5` 0.990786x（control 165.862605us → trial 167.405039us）。来源 `logs/numeric_long_stage_p8-s10-public6-precision50.log` line3，raw SHA 02389d60b4aca33b7b2dbab26a40c96a250a7bd63aa390a5f6bf50ba942b6484。
- s10 tuning16: GM 1.102212x；最差 `ft16_n260_empty_short` 0.976027x（control 8.076800us → trial 8.275180us）。来源 `logs/numeric_long_stage_p8-s10-tuning16-precision50.log` line16，raw SHA cab82e82a52a84087d9d4b1dd3ac8d6400c29c5761b33b069259a72ad596e34b。
- s11 barrier4: GM 0.936080x；最差 `bd_empty_n259` 0.893103x（control 3.395240us → trial 3.801620us）。来源 `logs/numeric_long_stage_p8-s11-barrier4-precision50.log` line1，raw SHA 8af1dc9e71b5657256fee7844bec2cbfff8d9157cbba159ab2a64599e03238be。
- s11 public6: GM 1.000931x；最差 `uniform_1024x1024x256_d50` 0.995859x（control 579.341292us → trial 581.750512us）。来源 `logs/numeric_long_stage_p8-s11-public6-precision50.log` line5，raw SHA ae58dbb2d477784f5ed8819a605a18dcc242742d9914e8c470613864ebea6850。
- s11 tuning16: GM 1.098663x；最差 `ft16_n260_empty_short` 0.938278x（control 8.220800us → trial 8.761580us）。来源 `logs/numeric_long_stage_p8-s11-tuning16-precision50.log` line16，raw SHA 21e884d0b3e605fae123923f47e6df0b4591bb2b64404df7931bbcadad4d4fb3。

保留有依据的long-row机制。多轮tuning约1.09–1.105x，公共路径基本持平；原版empty诊断持续较慢，作为q01 guard改进参照而非已晋升winner。

### numeric_long_stage_p8_fresh

源码 `candidates/numeric_long_stage_p8_fresh.hip`，SHA `59cba00f5db3942dd3307978d7f6238ce493f071106c138bedcb6582af308aa5`。把shared lengths初始化/首barrier替换为所有lanes直接读取当前CTA rp lengths；原owner条件/算术保持。

- s09 barrier4: GM 0.732694x；最差 `bd_empty_n513` 0.415875x（control 3.519960us → trial 8.463980us）。来源 `logs/numeric_long_stage_p8_fresh-s09-barrier4-precision50.log` line2，raw SHA f0c17a2849a61d15318d48215d8dea3c730dc8851ec3fcb3a9757783184e662f。
- s09 public6: GM 1.002182x；最差 `block_1024x1024x256_d25` 0.998449x（control 121.345118us → trial 121.533662us）。来源 `logs/numeric_long_stage_p8_fresh-s09-public6-precision50.log` line1，raw SHA 2ff62be5c152499f05984973dd1fe5a6b39e4cfec45d2e65bf08f5a78f877b09。
- s09 tuning16: GM 1.102719x；最差 `ft03_n256_short` 0.985505x（control 8.486400us → trial 8.611220us）。来源 `logs/numeric_long_stage_p8_fresh-s09-tuning16-precision50.log` line3，raw SHA 803a31e7853c1d71a14cf9e639971c96e883d13970574faba68d19dc419ab9c2。

拒绝此实现默认。确实移除32B lengths SMEM和首barrier，但保留LDS8224；empty513为0.41588x，不把编译成功当优化成功。

### numeric_long_stage_p8_emptyfast

源码 `candidates/numeric_long_stage_p8_emptyfast.hip`，SHA `627f82448729a37dbc6fe020c47c33fb393a6bb96a9ca45290041a0446b02d61`。CTA bookend rp相等⇒全空，完整写zero并在initial长度SMEM/barrier前uniform return；其余原numericP8。

- s10 barrier4: GM 0.989733x；最差 `bd_mixed_n259` 0.946087x（control 29.481899us → trial 31.161940us）。来源 `logs/numeric_long_stage_p8_emptyfast-s10-barrier4-precision50.log` line3，raw SHA 5f7a3bcd0e6b2dffb394c87f4a64aa65817bd0f79f8924f595237613e038f493。
- s10 public6: GM 1.007888x；最差 `block_1024x1024x256_d25` 0.998176x（control 121.182419us → trial 121.403821us）。来源 `logs/numeric_long_stage_p8_emptyfast-s10-public6-precision50.log` line1，raw SHA cd8ef8c5f8af7ca920e88e17348faee09667632aca407cb557207cf6f92de41e。
- s10 tuning16: GM 1.083085x；最差 `ft03_n256_short` 0.917813x（control 8.540800us → trial 9.305600us）。来源 `logs/numeric_long_stage_p8_emptyfast-s10-tuning16-precision50.log` line3，raw SHA 356e5a938883ccf0f5e411bf1d1d12bbd60f1d547fd9722808c13d0fcb998c64。
- s11 barrier4: GM 0.966345x；最差 `bd_mixed_n513` 0.913456x（control 28.432520us → trial 31.126320us）。来源 `logs/numeric_long_stage_p8_emptyfast-s11-barrier4-precision50.log` line4，raw SHA 097d7e0d02a17612535aca88707bb2634b6b45549831f6e43d82ef5e853c4f7c。
- s11 public6: GM 1.000315x；最差 `longtail_1024x1024x256_d5` 0.989760x（control 166.422188us → trial 168.144047us）。来源 `logs/numeric_long_stage_p8_emptyfast-s11-public6-precision50.log` line3，raw SHA 665dd0a6746d7f2b2ebbcebe1f58dfa27f23dc5aa650385c1590395d1e0412bc。
- s11 tuning16: GM 1.091723x；最差 `ft10_n513_multitier` 0.966981x（control 4461.136341us → trial 4613.469124us）。来源 `logs/numeric_long_stage_p8_emptyfast-s11-tuning16-precision50.log` line10，raw SHA fd4b2a06452f1c6d4cd981219531994801b16800b9576d71d5d40e673a21938b。

不选为q01候选。S10empty近1x改善但ft03 0.91781x；S11mixed513 0.91346x。留作严格充分guard的经验。

### numeric_long_stage_p8_shortfast

源码 `candidates/numeric_long_stage_p8_shortfast.hip`，SHA `9029ad106390e253887aac1dd1c2ea5b009f6d3a33983e78df267a8eca643d60`。CTA总nnz<1024⇒各行不满足原stage门槛，直接原normal helper后uniform return；总和>=1024继续原P8。

- s11 barrier4: GM 0.948390x；最差 `bd_mixed_n513` 0.928140x（control 28.432520us → trial 30.633859us）。来源 `logs/numeric_long_stage_p8_shortfast-s11-barrier4-precision50.log` line4，raw SHA a80f38bbb5df7160057e80190fc88719003732d4b7154a9125ad2819274ebc93。
- s11 public6: GM 1.000273x；最差 `longtail_1024x1024x256_d5` 0.985521x（control 166.422188us → trial 168.867201us）。来源 `logs/numeric_long_stage_p8_shortfast-s11-public6-precision50.log` line3，raw SHA c4926b5763f989e9f105488806160a2ed64b03df85d5ee1981bbd65be63f944c。
- s11 tuning16: GM 1.094583x；最差 `ft10_n513_multitier` 0.969245x（control 4461.136341us → trial 4602.691174us）。来源 `logs/numeric_long_stage_p8_shortfast-s11-tuning16-precision50.log` line10，raw SHA 7dfbfdeb67f21d84731794ff661331dd6a7e68c5ca666f6cd0a5d10e522559a8。

只保留为q01资格候选，未晋升。S11主1.00027/1.09458x，mixed513 0.92814x已明确暴露；需冻结配对验收并单列已知诊断。

## 保留的证据边界

全部候选按原CSR顺序进行数值/guards验证，不把“读取原B再乘本行权重”与被拒的rounded product/partial-sum路径混为一谈。shared原理有复用可能，但full ordered-match检查、LDS读写/barriers、VGPR/SGPR和load widths同时变化，不用cache/HBM/occupancy的未校准推测替代实测。dynamic-LDS两个code object与control全同只证明机器码等同；没有HSA dispatch packet或动态驻留/流量证据。

S03实际ISA独立覆盖sharedP8/P16、numericP4/P8、fullcols-wide、Rows4/2；fullcols-small/fullrows这里只使用源码和raw screen，不补未做的实际ISA审计。S04/后续实际ELF对应 `codegen-review-s04/s07/s08/s09/s10/s11.json/.md`；P16 min64-only保存完整实际EXE/SHA但不冒称有新ISA解码。Rows16自身max-flat256与512launch差异已明确保留，当前gate通过不消除portable限制。

S10/S11的numerical14数据字节未在本地frontier副本中出现，只核验绑定source/命令、14真实shape、finite/tolerance/marker，不冒称本地重哈希数据；原public18 checker不独立覆盖finite/guard，stage3 gate提供该保障。known barrier4是已暴露辅助数据，不能当新holdout或替换原主留出；同pattern N259/513有相同CSR/weights和逐K行B259列prefix，但N变化还改变grid/输出/stride，不能单独隔离barrier成本。

未有成功screen PRECISION receipt的原型（本台账不判实测有效/无效）：`fullcols_both`, `sharedB_p16`, `sharedB_p8`。源SHA记录在JSON，未把未测原型当新实验收益。

本次仅本地读证据并写新derived JSON/MD；没有GPU/remote/holdout计时、候选或旧证据修改。后续q01实际timed binary若与现有precision_bench的fullEXE SHA不同，必须从该实际binary另提取并核receipt，不能以source相同替代actual ELF。

证据JSON SHA256：`d5f58fc4b05a99ba389e82f8506e5fade8131b9c9eb3845e3e02ea1148f400e6`。
