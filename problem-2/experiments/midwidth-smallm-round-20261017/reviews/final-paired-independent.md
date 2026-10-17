# R4 final matched measurement independent review

本审读仅使用冻结 parser 与实际保存的 build/measurement runner bundles，不运行额外 GPU 工作、不修改任何冻结输入、不改写 R3 失败结论。

## Identity and completeness

- Build: `logs/20261017T044717Z-c570924e-matched-build/run.log`。
- Measurement: `logs/20261017T045000Z-70813e26-qualification/run.log`。
- Acceptance freeze: `42f73e54f1e8330ab1960a0f07be3d7fa6c85aba3cd9b4f7632d414ce74cc72b`。
- 六对 AB/BA × 200；12 个实际进程、public6 + fresh24，共 360 PRE、360 全输出 POST、360 timing，全部通过。
- 原始命令 payload、脚本体、runner 命令、原始冻结 build、源代码、official/matched ELF、validator、实际/归一化 flags、CMake 与 receipt 全部匹配。
- 两版本完整 FINAL_POST_IDENTITY、30 输入 FINAL_POST_FIXTURES、freeze、protected reference 及本地 frozen-input POST receipt 均通过。
- final fresh24 的生成顺序绑定事前 spec/generator/freeze；所有66旧输入已暴露，仅属调参，不计入新留出。

## Predeclared estimators and thresholds

- 事前主估计：每 case 的六个 control_ms/candidate_ms 比值取中位数，再对 case 等权求几何平均；没有删除或修剪任何 pair。
- 同时保留每 case raw-pair GM、每个 pair 与各 panel 的每 pair GM。新估计规则仅用于独立 R4；R3 不作追溯重算。

- `public` n=6: primary median-ratio GM=0.999295754773×; raw-pair GM=0.987117625145×; threshold=None; met=None; pair GM=[1.001326927553, 1.006837810749, 0.921192254642, 1.007099242664, 0.999378030552, 0.989750388884].
- `public_without_N40` n=5: primary median-ratio GM=0.999291634600×; raw-pair GM=1.001143359322×; threshold=0.99; met=True; pair GM=[0.999217946493, 1.006569357008, 0.994741655302, 1.009767424551, 0.998303313501, 0.998342413411].
- `public_N40_unchanged` n=1: primary median-ratio GM=0.999316355889×; raw-pair GM=0.919881920602×; threshold=None; met=None; pair GM=[1.011938790287, 1.008181153794, 0.627408132185, 0.993863716342, 1.004768995436, 0.947886802046].
- `holdout` n=24: primary median-ratio GM=1.706036493080×; raw-pair GM=1.712317702111×; threshold=1.05; met=True; pair GM=[1.594240865277, 1.858486733117, 1.682427769895, 1.744693377099, 1.690972486776, 1.713959653434].
- `target_midwidth` n=16: primary median-ratio GM=2.233196023716×; raw-pair GM=2.282143802374×; threshold=1.2; met=True; pair GM=[2.228574760696, 2.445249861247, 2.31609576409, 2.241397307325, 2.235856574848, 2.233512000735].
- `unchanged_control` n=8: primary median-ratio GM=0.995660454896×; raw-pair GM=0.963977785917×; threshold=0.99; met=True; pair GM=[0.815844511705, 1.073573813707, 0.887761403917, 1.057108696656, 0.96721214681, 1.009311456081].

## Regression disposition needed

- 四个事前主门槛均通过；all6 持续 >10% 延迟回退集合为空。这只是主测允许进入 root 综合审查，不是 promotion。
- 必须明确处理 fresh N40 `smh21_n40_uniform.bin`：三个 AB pair 的候选分别约18.247/15.226/12.790 us，而控制约6.094/6.090/6.090 us；三个 BA pair 两版均约6.1 us。AB 比值0.333992/0.399958/0.476107，BA比值1.002102/0.986106/0.992818。主 median-ratio GM0.731106对应等效延迟+36.779%；raw-pair GM同样明显回退。
- 这是三个同顺序异常，不能称单个离群点或因未触发 all6 规则而忽略；主分派的 N40 arithmetic 虽然未改，但因果尚未证实。不能断言是 kernel、launch 节奏、模块或平台导致。
- fresh N127 `smh22_n127_mixed.bin` 同样为未改路径，pair0延迟+69.296%，其余若干pair看似显著更快；控制10.78–20.53 us/候选10.74–19.25 us明显变动。其median1.363814会在unchanged8中抵消N40退化，因此不能把组均值0.99566当成每个control已稳定。
- public N40 pair2 延迟+59.386%，其余五对接近持平；该观察完整保留，public5事前排除此形状。
- 其余六个 fresh controls（仅作诊断、不是修改主指标）median-ratio GM=0.994700590317×。
- M513/N260 fresh control 典型延迟+3.153%（4/6变慢，0个pair>10%），需作为真实记录保留；N320/N384/N480大M controls基本持平。
- Root 在提升前应结合既定 cold/dynamic 辅助验收与独立、清楚标记的顺序诊断判定 N40 成本，保留现有主测，禁止以重跑覆盖主测或事后排除该 case。

## R3 rejected failure-point recovery

- R3原失败为 `mh07_n320_uniform.bin`，M1025 K1031 N320、nnz105575：六对均持续>10%延迟，median ratio0.865399954（R3原数据不改）。
- R4暴露screen复用该完全相同输入时，比值[1.0049307889076236, 1.0007931613569985]，两对median1.002861975132×；这是旧输入筛选恢复证据，不冒充fresh六对。
- R4fresh大M controls另测M769/N320、M1025/N384和M4097/N480；median分别约1.000509、1.001026和0.999619×。新分派以M<=512限制触发，与这些case回退到d429的代码边界一致。
- 全部16 fresh target的全部96个pair都快于控制；最小比值1.225237×。16个case median范围1.230853–5.155366×，表明小M中宽收益并非单个大比值驱动。
- 这些新分布不代表未知比赛权重；public5总体持平，不能把target2.233×宣称为整体赛题2.233×。

## Every case and every pair

比值均为control_ms/candidate_ms，时间单位ms；未改写任何观察。

### block_1024x1024x256_d25.bin

- shape={'M': 1024, 'K': 1024, 'N': 256, 'nnz': 267520, 'max_degree': 368, 'bytes': 3192876}; median=0.992608736044×; rawGM=1.001928957517×; equivalent median-ratio delay=0.744630154%; >10% pairs=[].
- All PRE/POST PASS ×12; AB/BA order alternates pair0..5.
- pair0 AB: control=0.120271570981, candidate=0.12107565254, ratio=0.993358850090, delay=0.668554965%.
- pair1 BA: control=0.123059004545, candidate=0.119614221156, ratio=1.028799112310, delay=-2.799294047%.
- pair2 AB: control=0.120511122048, candidate=0.122734479606, ratio=0.981884817004, delay=1.844939720%.
- pair3 BA: control=0.125946834683, candidate=0.121617294848, ratio=1.035599705128, delay=-3.437593208%.
- pair4 AB: control=0.122724033892, candidate=0.125039443374, ratio=0.981482567264, delay=1.886679739%.
- pair5 BA: control=0.119584836066, candidate=0.120566412807, ratio=0.991858621998, delay=0.820820409%.

### extreme_2048x2048x512_d1pct.bin

- shape={'M': 2048, 'K': 2048, 'N': 512, 'nnz': 41943, 'max_degree': 21, 'bytes': 4538084}; median=0.997934736385×; rawGM=0.999253005417×; equivalent median-ratio delay=0.206953776%; >10% pairs=[].
- All PRE/POST PASS ×12; AB/BA order alternates pair0..5.
- pair0 AB: control=0.0785237178206, candidate=0.0782938301563, ratio=1.002936216862, delay=-0.292762073%.
- pair1 BA: control=0.0784421563148, candidate=0.07866435498, ratio=0.997175357692, delay=0.283264351%.
- pair2 AB: control=0.0782712772489, candidate=0.0784892588854, ratio=0.997222783861, delay=0.278495055%.
- pair3 BA: control=0.0783157870173, candidate=0.0780916586518, ratio=1.002870067935, delay=-0.286185422%.
- pair4 AB: control=0.0781704932451, candidate=0.0782764256001, ratio=0.998646688908, delay=0.135514502%.
- pair5 BA: control=0.0781070962548, candidate=0.0783666521311, ratio=0.996687929505, delay=0.332307676%.

### longtail_1024x1024x256_d5.bin

- shape={'M': 1024, 'K': 1024, 'N': 256, 'nnz': 52428, 'max_degree': 617, 'bytes': 1472140}; median=1.005993477525×; rawGM=1.004461874078×; equivalent median-ratio delay=-0.595776977%; >10% pairs=[].
- All PRE/POST PASS ×12; AB/BA order alternates pair0..5.
- pair0 AB: control=0.120253324509, candidate=0.120531767607, ratio=0.997689877917, delay=0.231547110%.
- pair1 BA: control=0.120721794665, candidate=0.119971603155, ratio=1.006253075647, delay=-0.621421767%.
- pair2 AB: control=0.120252124965, candidate=0.120791196823, ratio=0.995537159394, delay=0.448284684%.
- pair3 BA: control=0.120464496315, candidate=0.119276240468, ratio=1.009962217474, delay=-0.986395065%.
- pair4 AB: control=0.120771996677, candidate=0.119375161827, ratio=1.011701218483, delay=-1.156588355%.
- pair5 BA: control=0.120608881116, candidate=0.119921267033, ratio=1.005733879403, delay=-0.570118947%.

### misaligned_250x130x40_d30.bin

- shape={'M': 250, 'K': 130, 'N': 40, 'nnz': 9750, 'max_degree': 39, 'bytes': 99844}; median=0.999316355889×; rawGM=0.919881920602×; equivalent median-ratio delay=0.068411180%; >10% pairs=[2].
- All PRE/POST PASS ×12; AB/BA order alternates pair0..5.
- pair0 AB: control=0.0114528499544, candidate=0.01131772995, ratio=1.011938790287, delay=-1.179793719%.
- pair1 BA: control=0.0114433756098, candidate=0.0113505152985, ratio=1.008181153794, delay=-0.811476565%.
- pair2 AB: control=0.0115448907018, candidate=0.0184009261429, ratio=0.627408132185, delay=59.385884355%.
- pair3 BA: control=0.0112808505073, candidate=0.0113505003974, ratio=0.993863716342, delay=0.617417012%.
- pair4 AB: control=0.0112929502502, candidate=0.0112393498421, ratio=1.004768995436, delay=-0.474636007%.
- pair5 BA: control=0.0112640848383, candidate=0.0118833649904, ratio=0.947886802046, delay=5.497829260%.

### uniform_1024x1024x256_d50.bin

- shape={'M': 1024, 'K': 1024, 'N': 256, 'nnz': 524288, 'max_degree': 512, 'bytes': 5247020}; median=1.000100892353×; rawGM=1.000239010413×; equivalent median-ratio delay=-0.010088217%; >10% pairs=[].
- All PRE/POST PASS ×12; AB/BA order alternates pair0..5.
- pair0 AB: control=0.493820041418, candidate=0.493261516094, ratio=1.001132310764, delay=-0.113103009%.
- pair1 BA: control=0.494197010994, candidate=0.493680268526, ratio=1.001046714850, delay=-0.104562038%.
- pair2 AB: control=0.49369058013, candidate=0.493632555008, ratio=1.000117547195, delay=-0.011753338%.
- pair3 BA: control=0.493149995804, candidate=0.493244707584, ratio=0.999807982167, delay=0.019205471%.
- pair4 AB: control=0.493223696947, candidate=0.49318215251, ratio=1.000084237511, delay=-0.008423042%.
- pair5 BA: control=0.492984175682, candidate=0.493355870247, ratio=0.999246599488, delay=0.075396855%.

### uniform_2048x2048x512_d10.bin

- shape={'M': 2048, 'K': 2048, 'N': 512, 'nnz': 419430, 'max_degree': 205, 'bytes': 7557980}; median=0.999866565421×; rawGM=0.999842786255×; equivalent median-ratio delay=0.013345239%; >10% pairs=[].
- All PRE/POST PASS ×12; AB/BA order alternates pair0..5.
- pair0 AB: control=0.682447493076, candidate=0.681764900684, ratio=1.001001213749, delay=-0.100021232%.
- pair1 BA: control=0.681523263454, candidate=0.681594133377, ratio=0.999896023279, delay=0.010398753%.
- pair2 AB: control=0.681549668312, candidate=0.682192981243, ratio=0.999056992744, delay=0.094389736%.
- pair3 BA: control=0.682096302509, candidate=0.68139231205, ratio=1.001033164664, delay=-0.103209834%.
- pair4 AB: control=0.68158698082, candidate=0.681698024273, ratio=0.999837107562, delay=0.016291898%.
- pair5 BA: control=0.681134581566, candidate=0.682338774204, ratio=0.998235198286, delay=0.176792174%.

### smh01_n260_uniform.bin

- shape={'M': 33, 'K': 127, 'N': 260, 'nnz': 561, 'max_degree': 17, 'bytes': 136744}; median=2.079020205646×; rawGM=2.079704244846×; equivalent median-ratio delay=-51.900419376%; >10% pairs=[].
- All PRE/POST PASS ×12; AB/BA order alternates pair0..5.
- pair0 AB: control=0.0126040494069, candidate=0.00606964528561, ratio=2.076571004369, delay=-51.843688567%.
- pair1 BA: control=0.0125961052254, candidate=0.00605042977259, ratio=2.081852975546, delay=-51.965868304%.
- pair2 AB: control=0.0126592759043, candidate=0.00605524005368, ratio=2.090631550867, delay=-52.167563931%.
- pair3 BA: control=0.0125736799091, candidate=0.00604483485222, ratio=2.080070045997, delay=-51.924695905%.
- pair4 AB: control=0.0125792846084, candidate=0.0060536400415, ratio=2.077970365295, delay=-51.876118317%.
- pair5 BA: control=0.0125696798787, candidate=0.00606884993613, ratio=2.071179879382, delay=-51.718341321%.

### smh02_n264_uniform.bin

- shape={'M': 65, 'K': 263, 'N': 264, 'nnz': 2405, 'max_degree': 37, 'bytes': 297272}; median=1.345787637847×; rawGM=1.663167816095×; equivalent median-ratio delay=-25.694071496%; >10% pairs=[].
- All PRE/POST PASS ×12; AB/BA order alternates pair0..5.
- pair0 AB: control=0.0239536948502, candidate=0.0184945296496, ratio=1.295177293180, delay=-22.790493219%.
- pair1 BA: control=0.0249826088548, candidate=0.00965204462409, ratio=2.588322974849, delay=-61.364945190%.
- pair2 AB: control=0.025059344247, candidate=0.00967125967145, ratio=2.591114818370, delay=-61.406573228%.
- pair3 BA: control=0.02515136078, candidate=0.018695300445, ratio=1.345330654300, delay=-25.668831168%.
- pair4 AB: control=0.0248649641871, candidate=0.0184801202267, ratio=1.345497966576, delay=-25.678074227%.
- pair5 BA: control=0.0249521546066, candidate=0.018536940217, ratio=1.346077309119, delay=-25.710061879%.

### smh03_n280_repeated.bin

- shape={'M': 127, 'K': 521, 'N': 280, 'nnz': 82931, 'max_degree': 653, 'bytes': 1247520}; median=3.072092465060×; rawGM=3.071610905854×; equivalent median-ratio delay=-67.448896432%; >10% pairs=[].
- All PRE/POST PASS ×12; AB/BA order alternates pair0..5.
- pair0 AB: control=0.370786637068, candidate=0.120715051889, ratio=3.071585782102, delay=-67.443526864%.
- pair1 BA: control=0.369706869125, candidate=0.121001377702, ratio=3.055393881841, delay=-67.270995535%.
- pair2 AB: control=0.369246870279, candidate=0.120802909136, ratio=3.056605779777, delay=-67.283972090%.
- pair3 BA: control=0.36897957325, candidate=0.120087116957, ratio=3.072599148018, delay=-67.454264230%.
- pair4 AB: control=0.371183633804, candidate=0.119963213801, ratio=3.094145463790, delay=-67.680898920%.
- pair5 BA: control=0.371119856834, candidate=0.120512723923, ratio=3.079507663200, delay=-67.527276780%.

### smh04_n288_block.bin

- shape={'M': 193, 'K': 1031, 'N': 288, 'nnz': 9264, 'max_degree': 48, 'bytes': 1262640}; median=2.152270843166×; rawGM=2.147234792197×; equivalent median-ratio delay=-53.537446127%; >10% pairs=[].
- All PRE/POST PASS ×12; AB/BA order alternates pair0..5.
- pair0 AB: control=0.0247969254851, candidate=0.0114416601136, ratio=2.167248916582, delay=-53.858553471%.
- pair1 BA: control=0.024816935882, candidate=0.0115560553968, ratio=2.147526559008, delay=-53.434801735%.
- pair2 AB: control=0.0247721411288, candidate=0.011656049639, ratio=2.125260435226, delay=-52.946943188%.
- pair3 BA: control=0.0247057303786, candidate=0.0114536657929, ratio=2.157015127324, delay=-53.639638993%.
- pair4 AB: control=0.0247424785048, candidate=0.0114512797445, ratio=2.160673658914, delay=-53.718138050%.
- pair5 BA: control=0.0247848946601, candidate=0.0116576692089, ratio=2.126059181811, delay=-52.964620714%.

### smh05_n300_mixed.bin

- shape={'M': 257, 'K': 263, 'N': 300, 'nnz': 4540, 'max_degree': 67, 'bytes': 352992}; median=2.703358805672×; rawGM=2.631554647037×; equivalent median-ratio delay=-63.008979870%; >10% pairs=[].
- All PRE/POST PASS ×12; AB/BA order alternates pair0..5.
- pair0 AB: control=0.0415706112981, candidate=0.0152272842824, ratio=2.730008222553, delay=-63.370073697%.
- pair1 BA: control=0.041365031153, candidate=0.0154328756034, ratio=2.680319093863, delay=-62.691009354%.
- pair2 AB: control=0.0411746315658, candidate=0.0180184748024, ratio=2.285134120248, delay=-56.238892451%.
- pair3 BA: control=0.0411274209619, candidate=0.0150848897174, ratio=2.726398517482, delay=-63.321576300%.
- pair4 AB: control=0.0415161401033, candidate=0.0158065110445, ratio=2.626521437047, delay=-61.926828927%.
- pair5 BA: control=0.0416617579758, candidate=0.0150208901614, ratio=2.773587818574, delay=-63.945616097%.

### smh06_n316_longtail.bin

- shape={'M': 383, 'K': 521, 'N': 316, 'nnz': 14271, 'max_degree': 617, 'bytes': 774288}; median=3.275771457413×; rawGM=3.287663469620×; equivalent median-ratio delay=-69.472839818%; >10% pairs=[].
- All PRE/POST PASS ×12; AB/BA order alternates pair0..5.
- pair0 AB: control=0.362936377525, candidate=0.111008681357, ratio=3.269441390424, delay=-69.413735235%.
- pair1 BA: control=0.364260405302, candidate=0.110983893275, ratio=3.282101524402, delay=-69.531716415%.
- pair2 AB: control=0.358185380697, candidate=0.110726960003, ratio=3.234852475741, delay=-69.086689192%.
- pair3 BA: control=0.36203032732, candidate=0.111114196479, ratio=3.258182471656, delay=-69.308041870%.
- pair4 AB: control=0.365436434746, candidate=0.108130179346, ratio=3.379597046414, delay=-70.410673632%.
- pair5 BA: control=0.35941490531, candidate=0.108790837228, ratio=3.303724049451, delay=-69.731128114%.

### smh07_n320_uniform.bin

- shape={'M': 511, 'K': 1031, 'N': 320, 'nnz': 52633, 'max_degree': 103, 'bytes': 1742832}; median=1.230852790069×; rawGM=1.232500966978×; equivalent median-ratio delay=-18.755515845%; >10% pairs=[].
- All PRE/POST PASS ×12; AB/BA order alternates pair0..5.
- pair0 AB: control=0.0697154924273, candidate=0.0566315688193, ratio=1.231035867111, delay=-18.767598352%.
- pair1 BA: control=0.0698347315192, candidate=0.0562834851444, ratio=1.240767719697, delay=-19.404737557%.
- pair2 AB: control=0.0699604153633, candidate=0.0570994913578, ratio=1.225237102813, delay=-18.383144152%.
- pair3 BA: control=0.0696755126119, candidate=0.056239515543, ratio=1.238906700016, delay=-19.283671645%.
- pair4 AB: control=0.0696267485619, candidate=0.056576307863, ratio=1.230669713027, delay=-18.743429743%.
- pair5 BA: control=0.0694251731038, candidate=0.05651383847, ratio=1.228463239860, delay=-18.597482810%.

### smh08_n336_uniform.bin

- shape={'M': 512, 'K': 2053, 'N': 336, 'nnz': 104960, 'max_degree': 205, 'bytes': 3601004}; median=1.259211869952×; rawGM=1.257458808090×; equivalent median-ratio delay=-20.585246704%; >10% pairs=[].
- All PRE/POST PASS ×12; AB/BA order alternates pair0..5.
- pair0 AB: control=0.148310139775, candidate=0.119150951505, ratio=1.244724762175, delay=-19.660953940%.
- pair1 BA: control=0.150307178497, candidate=0.118729352951, ratio=1.265964774179, delay=-21.008860563%.
- pair2 AB: control=0.149579763412, candidate=0.118753299117, ratio=1.259584066499, delay=-20.608713099%.
- pair3 BA: control=0.149143859744, candidate=0.118477247655, ratio=1.258839673405, delay=-20.561766433%.
- pair4 AB: control=0.149217352271, candidate=0.118806123734, ratio=1.255973577634, delay=-20.380490656%.
- pair5 BA: control=0.149419754744, candidate=0.11860921979, ratio=1.259765092533, delay=-20.620121487%.

### smh09_n352_repeated.bin

- shape={'M': 257, 'K': 127, 'N': 352, 'nnz': 66049, 'max_degree': 257, 'bytes': 708280}; median=2.388845801559×; rawGM=2.385691372766×; equivalent median-ratio delay=-58.138779851%; >10% pairs=[].
- All PRE/POST PASS ×12; AB/BA order alternates pair0..5.
- pair0 AB: control=0.118577234447, candidate=0.0491210334003, ratio=2.413980859903, delay=-58.574650835%.
- pair1 BA: control=0.11737421155, candidate=0.0498378276825, ratio=2.355122945923, delay=-57.539371703%.
- pair2 AB: control=0.117489241064, candidate=0.0491322055459, ratio=2.391287746166, delay=-58.181527857%.
- pair3 BA: control=0.117059715092, candidate=0.0490217842162, ratio=2.387912169327, delay=-58.122412841%.
- pair4 AB: control=0.11737883836, candidate=0.0491170175374, ratio=2.389779433790, delay=-58.155134074%.
- pair5 BA: control=0.117367036641, candidate=0.0493873804808, ratio=2.376458024264, delay=-57.920569613%.

### smh10_n372_block.bin

- shape={'M': 383, 'K': 263, 'N': 372, 'nnz': 18384, 'max_degree': 48, 'bytes': 539992}; median=1.272823269789×; rawGM=1.507829385728×; equivalent median-ratio delay=-21.434497331%; >10% pairs=[].
- All PRE/POST PASS ×12; AB/BA order alternates pair0..5.
- pair0 AB: control=0.0335697680712, candidate=0.0263913199306, ratio=1.272000345548, delay=-21.383669155%.
- pair1 BA: control=0.0952581241727, candidate=0.0263817235827, ratio=3.610761968379, delay=-72.305014599%.
- pair2 AB: control=0.0335785746574, candidate=0.0263120960444, ratio=1.276164947131, delay=-21.640223527%.
- pair3 BA: control=0.0337377749383, candidate=0.0266337394714, ratio=1.266730681004, delay=-21.056621191%.
- pair4 AB: control=0.0336865596473, candidate=0.0264489147812, ratio=1.273646194030, delay=-21.485259824%.
- pair5 BA: control=0.0328417867422, candidate=0.0264264941216, ratio=1.242759882983, delay=-19.533933007%.

### smh11_n384_longtail.bin

- shape={'M': 511, 'K': 521, 'N': 384, 'nnz': 23843, 'max_degree': 701, 'bytes': 993088}; median=2.870337839157×; rawGM=2.893322952537×; equivalent median-ratio delay=-65.160895475%; >10% pairs=[].
- All PRE/POST PASS ×12; AB/BA order alternates pair0..5.
- pair0 AB: control=0.392449468374, candidate=0.138643160462, ratio=2.830644274598, delay=-64.672353606%.
- pair1 BA: control=0.411827862263, candidate=0.138344779611, ratio=2.976822569099, delay=-66.407134561%.
- pair2 AB: control=0.401267588139, candidate=0.139672577381, ratio=2.872916041668, delay=-65.192160665%.
- pair3 BA: control=0.409834325314, candidate=0.138502314687, ratio=2.959043148414, delay=-66.205291716%.
- pair4 AB: control=0.396081060171, candidate=0.138115152717, ratio=2.867759636646, delay=-65.129574068%.
- pair5 BA: control=0.395220518112, candidate=0.138392716646, ratio=2.855789868790, delay=-64.983418040%.

### smh12_n416_uniform.bin

- shape={'M': 65, 'K': 1031, 'N': 416, 'nnz': 33540, 'max_degree': 516, 'bytes': 1984208}; median=5.155366331516×; rawGM=5.263971890428×; equivalent median-ratio delay=-80.602736339%; >10% pairs=[].
- All PRE/POST PASS ×12; AB/BA order alternates pair0..5.
- pair0 AB: control=0.454955905676, candidate=0.0882947817445, ratio=5.152693020891, delay=-80.592672687%.
- pair1 BA: control=0.45507311821, candidate=0.0882259830832, ratio=5.158039642141, delay=-80.612789560%.
- pair2 AB: control=0.519629716873, candidate=0.0885427668691, ratio=5.868686232058, delay=-82.960411232%.
- pair3 BA: control=0.453704565763, candidate=0.0880596637726, ratio=5.152240496110, delay=-80.590968128%.
- pair4 AB: control=0.455097347498, candidate=0.0881428420544, ratio=5.163179866802, delay=-80.632090576%.
- pair5 BA: control=0.45504796505, candidate=0.0887460485101, ratio=5.127529311891, delay=-80.497429870%.

### smh13_n448_uniform.bin

- shape={'M': 257, 'K': 2053, 'N': 448, 'nnz': 158569, 'max_degree': 617, 'bytes': 4948600}; median=2.964981022906×; rawGM=2.964004069468×; equivalent median-ratio delay=-66.272971318%; >10% pairs=[].
- All PRE/POST PASS ×12; AB/BA order alternates pair0..5.
- pair0 AB: control=0.729795396328, candidate=0.246707439423, ratio=2.958141019318, delay=-66.194985517%.
- pair1 BA: control=0.731454849243, candidate=0.247463554144, ratio=2.955808388727, delay=-66.168307668%.
- pair2 AB: control=0.731021285057, candidate=0.246628209949, ratio=2.964061918173, delay=-66.262513146%.
- pair3 BA: control=0.730674982071, candidate=0.246000409126, ratio=2.970218564542, delay=-66.332443951%.
- pair4 AB: control=0.73092263937, candidate=0.246442094445, ratio=2.965900127639, delay=-66.283423009%.
- pair5 BA: control=0.730526983738, candidate=0.245974928141, ratio=2.969924574261, delay=-66.329111228%.

### smh14_n472_uniform.bin

- shape={'M': 512, 'K': 1031, 'N': 472, 'nnz': 42496, 'max_degree': 83, 'bytes': 2288588}; median=1.501666727201×; rawGM=1.503405524039×; equivalent median-ratio delay=-33.407327879%; >10% pairs=[].
- All PRE/POST PASS ×12; AB/BA order alternates pair0..5.
- pair0 AB: control=0.106313273311, candidate=0.0704947263002, ratio=1.508102504835, delay=-33.691509908%.
- pair1 BA: control=0.106604501605, candidate=0.0705026984215, ratio=1.512062715212, delay=-33.865177023%.
- pair2 AB: control=0.106478139758, candidate=0.0709170848131, ratio=1.501445526683, delay=-33.397517111%.
- pair3 BA: control=0.106241360307, candidate=0.0710059776902, ratio=1.496231215498, delay=-33.165409888%.
- pair4 AB: control=0.106228455901, candidate=0.0707299485803, ratio=1.501887927720, delay=-33.417135757%.
- pair5 BA: control=0.106141284108, candidate=0.0707251653075, ratio=1.500756960362, delay=-33.366959047%.

### smh15_n480_uniform.bin

- shape={'M': 511, 'K': 2053, 'N': 480, 'nnz': 20951, 'max_degree': 41, 'bytes': 4111456}; median=1.566594074509×; rawGM=1.565708214838×; equivalent median-ratio delay=-36.167255049%; >10% pairs=[].
- All PRE/POST PASS ×12; AB/BA order alternates pair0..5.
- pair0 AB: control=0.0606506764889, candidate=0.038569778204, ratio=1.572492228711, delay=-36.406680953%.
- pair1 BA: control=0.0609058886766, candidate=0.0387713611126, ratio=1.570898903954, delay=-36.342179787%.
- pair2 AB: control=0.0598611012101, candidate=0.0384609550238, ratio=1.556412241273, delay=-35.749670076%.
- pair3 BA: control=0.0600434690714, candidate=0.0384330041707, ratio=1.562289245064, delay=-35.991366313%.
- pair4 AB: control=0.060818657279, candidate=0.0383881889284, ratio=1.584306500951, delay=-36.880900293%.
- pair5 BA: control=0.0598082728684, candidate=0.0386329889297, ratio=1.548114047744, delay=-35.405275764%.

### smh16_n508_emptytail.bin

- shape={'M': 33, 'K': 521, 'N': 508, 'nnz': 1536, 'max_degree': 64, 'bytes': 1071136}; median=4.802198945936×; rawGM=4.630002555935×; equivalent median-ratio delay=-79.176206333%; >10% pairs=[].
- All PRE/POST PASS ×12; AB/BA order alternates pair0..5.
- pair0 AB: control=0.068092353642, candidate=0.0141504704952, ratio=4.812020467100, delay=-79.218708506%.
- pair1 BA: control=0.0673634558916, candidate=0.0184680800885, ratio=3.647561390723, delay=-72.584423046%.
- pair2 AB: control=0.0677491426468, candidate=0.0141368545592, ratio=4.792377424772, delay=-79.133529950%.
- pair3 BA: control=0.0677051097155, candidate=0.0137264551595, ratio=4.932454077092, delay=-79.726116364%.
- pair4 AB: control=0.0673650279641, candidate=0.0140880700201, ratio=4.781707350119, delay=-79.086967755%.
- pair5 BA: control=0.0691395327449, candidate=0.0139240697026, ratio=4.965468733038, delay=-79.860914372%.

### smh17_n260_uniform.bin

- shape={'M': 513, 'K': 263, 'N': 260, 'nnz': 18981, 'max_degree': 37, 'bytes': 427464}; median=0.969436225772×; rawGM=0.976014527377×; equivalent median-ratio delay=3.152736964%; >10% pairs=[].
- All PRE/POST PASS ×12; AB/BA order alternates pair0..5.
- pair0 AB: control=0.0276777464896, candidate=0.0275905244052, ratio=1.003161305785, delay=-0.315134342%.
- pair1 BA: control=0.0269049052149, candidate=0.0275881141424, ratio=0.975235388545, delay=2.539347089%.
- pair2 AB: control=0.0269249398261, candidate=0.027940955013, ratio=0.963637062998, delay=3.773509592%.
- pair3 BA: control=0.0263425204903, candidate=0.0275761149824, ratio=0.955265834477, delay=4.682902278%.
- pair4 AB: control=0.0263568907976, candidate=0.0275569334626, ratio=0.956452242169, delay=4.553050943%.
- pair5 BA: control=0.0277297347784, candidate=0.027630534023, ratio=1.003590258347, delay=-0.357741450%.

### smh18_n320_uniform.bin

- shape={'M': 769, 'K': 521, 'N': 320, 'nnz': 79207, 'max_degree': 103, 'bytes': 1303656}; median=1.000509193163×; rawGM=1.000071539358×; equivalent median-ratio delay=-0.050893402%; >10% pairs=[].
- All PRE/POST PASS ×12; AB/BA order alternates pair0..5.
- pair0 AB: control=0.0908627584577, candidate=0.0911092087626, ratio=0.997295001150, delay=0.271233571%.
- pair1 BA: control=0.0908371657133, candidate=0.0907332152128, ratio=1.001145671960, delay=-0.114436090%.
- pair2 AB: control=0.0911428332329, candidate=0.0911093205214, ratio=1.000367829672, delay=-0.036769442%.
- pair3 BA: control=0.0909947752953, candidate=0.0911619737744, ratio=0.998165918615, delay=0.183745142%.
- pair4 AB: control=0.0910388305783, candidate=0.0909796431661, ratio=1.000650556654, delay=-0.065013370%.
- pair5 BA: control=0.0912308096886, candidate=0.0909747630358, ratio=1.002814480019, delay=-0.280658095%.

### smh19_n384_longtail.bin

- shape={'M': 1025, 'K': 1031, 'N': 384, 'nnz': 48413, 'max_degree': 701, 'bytes': 1975064}; median=1.001025529190×; rawGM=1.001312014649×; equivalent median-ratio delay=-0.102447856%; >10% pairs=[].
- All PRE/POST PASS ×12; AB/BA order alternates pair0..5.
- pair0 AB: control=0.416666060686, candidate=0.417152017355, ratio=0.998835060964, delay=0.116629770%.
- pair1 BA: control=0.419086009264, candidate=0.416946321726, ratio=1.005131805766, delay=-0.510560479%.
- pair2 AB: control=0.416156381369, candidate=0.416186153889, ratio=0.999928463454, delay=0.007154166%.
- pair3 BA: control=0.417543709278, candidate=0.416637986898, ratio=1.002173883344, delay=-0.216916783%.
- pair4 AB: control=0.419154703617, candidate=0.418266892433, ratio=1.002122594927, delay=-0.211809906%.
- pair5 BA: control=0.417602777481, candidate=0.417730778456, ratio=0.999693580216, delay=0.030651371%.

### smh20_n480_uniform.bin

- shape={'M': 4097, 'K': 2053, 'N': 480, 'nnz': 167977, 'max_degree': 41, 'bytes': 5302008}; median=0.999619289794×; rawGM=0.999605967342×; equivalent median-ratio delay=0.038085520%; >10% pairs=[].
- All PRE/POST PASS ×12; AB/BA order alternates pair0..5.
- pair0 AB: control=0.345933765173, candidate=0.345992475748, ratio=0.999830312567, delay=0.016971623%.
- pair1 BA: control=0.346028506756, candidate=0.346008181572, ratio=1.000058741917, delay=-0.005873847%.
- pair2 AB: control=0.345535188913, candidate=0.345839738846, ratio=0.999119389998, delay=0.088138616%.
- pair3 BA: control=0.345880895853, candidate=0.345991224051, ratio=0.999681124288, delay=0.031897743%.
- pair4 AB: control=0.345740586519, candidate=0.34595194459, ratio=0.999389053670, delay=0.061131981%.
- pair5 BA: control=0.345586359501, candidate=0.345739364624, ratio=0.999557455301, delay=0.044274063%.

### smh21_n40_uniform.bin

- shape={'M': 193, 'K': 263, 'N': 40, 'nnz': 2509, 'max_degree': 13, 'bytes': 62968}; median=0.731106303101×; rawGM=0.629786429939×; equivalent median-ratio delay=36.779015002%; >10% pairs=[0, 2, 4].
- All PRE/POST PASS ×12; AB/BA order alternates pair0..5.
- pair0 AB: control=0.00609443476424, candidate=0.0182472653687, ratio=0.333991677169, delay=199.408658466%.
- pair1 BA: control=0.00610082503408, candidate=0.00608802959323, ratio=1.002101737624, delay=-0.209732959%.
- pair2 AB: control=0.00608963007107, candidate=0.0152256600559, ratio=0.399958362968, delay=150.026025854%.
- pair3 BA: control=0.00607523042709, candidate=0.00616083014756, ratio=0.986105813921, delay=1.408995453%.
- pair4 AB: control=0.0060896249488, candidate=0.0127904601395, ratio=0.476106792280, delay=110.036911091%.
- pair5 BA: control=0.00608243001625, candidate=0.00612642988563, ratio=0.992818024494, delay=0.723392941%.

### smh22_n127_mixed.bin

- shape={'M': 65, 'K': 127, 'N': 127, 'nnz': 546, 'max_degree': 31, 'bytes': 69188}; median=1.363814441793×; rawGM=1.209583667455×; equivalent median-ratio delay=-26.676242064%; >10% pairs=[0].
- All PRE/POST PASS ×12; AB/BA order alternates pair0..5.
- pair0 AB: control=0.0107792541385, candidate=0.0182488709688, ratio=0.590680604676, delay=69.296230837%.
- pair1 BA: control=0.0191024690866, candidate=0.0107448557392, ratio=1.777824621406, delay=-43.751482123%.
- pair2 AB: control=0.0107816504315, candidate=0.010773640126, ratio=1.000743509659, delay=-0.074295726%.
- pair3 BA: control=0.0179360862821, candidate=0.0107960496098, ratio=1.661356415574, delay=-39.808219920%.
- pair4 AB: control=0.0181184746325, candidate=0.0107696494088, ratio=1.682364387618, delay=-40.559844980%.
- pair5 BA: control=0.0205296892673, candidate=0.019253699109, ratio=1.066272468011, delay=-6.215340825%.

### smh23_n512_uniform.bin

- shape={'M': 193, 'K': 2053, 'N': 512, 'nnz': 19879, 'max_degree': 103, 'bytes': 4364392}; median=0.997988266041×; rawGM=0.998700080017×; equivalent median-ratio delay=0.201578919%; >10% pairs=[].
- All PRE/POST PASS ×12; AB/BA order alternates pair0..5.
- pair0 AB: control=0.0518218651414, candidate=0.0520170070231, ratio=0.996248498465, delay=0.376562830%.
- pair1 BA: control=0.0519378334284, candidate=0.0520978681743, ratio=0.996928190125, delay=0.308127497%.
- pair2 AB: control=0.0520690381527, candidate=0.0519954077899, ratio=1.001416093573, delay=-0.141409109%.
- pair3 BA: control=0.0519330054522, candidate=0.0521474219859, ratio=0.995888262055, delay=0.412871414%.
- pair4 AB: control=0.0521530248225, candidate=0.0520130395889, ratio=1.002691348837, delay=-0.268412492%.
- pair5 BA: control=0.0520762242377, candidate=0.0521258302033, ratio=0.999048341956, delay=0.095256456%.

### smh24_n777_isolated.bin

- shape={'M': 33, 'K': 127, 'N': 777, 'nnz': 4195, 'max_degree': 4099, 'bytes': 428452}; median=1.000020054673×; rawGM=1.003197159450×; equivalent median-ratio delay=-0.002005427%; >10% pairs=[].
- All PRE/POST PASS ×12; AB/BA order alternates pair0..5.
- pair0 AB: control=1.23718798161, candidate=1.23779022694, ratio=0.999513451216, delay=0.048678563%.
- pair1 BA: control=1.23531484604, candidate=1.22023153305, ratio=1.012361025413, delay=-1.221009610%.
- pair2 AB: control=1.2295422554, candidate=1.23022639751, ratio=0.999443889262, delay=0.055642017%.
- pair3 BA: control=1.22565364838, candidate=1.2250084877, ratio=1.000526658131, delay=-0.052638091%.
- pair4 AB: control=1.23130786419, candidate=1.23761510849, ratio=0.994903710971, delay=0.512239423%.
- pair5 BA: control=1.23859262466, candidate=1.22321534157, ratio=1.012571198682, delay=-1.241512567%.

## Remaining gates

- Runtime/Pod与同实例前后确认另审；本parser不声称独立 live device rehash。
- official18+6、extended static/dynamic/offset/stream、新路径数值、cold/dynamic辅助、每case regression处置与root最终结论仍需分别完成。
- 本审读结论：主测完整且满足预声明数值条件；N40顺序相关实测退化必须单独解决或量化接受后才可做最终决定。
