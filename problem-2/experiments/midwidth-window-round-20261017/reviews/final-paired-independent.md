# R5 frozen final matched independent review

**结论：主测证据完整通过解析，但冻结性能验收失败；本候选不能按原门槛晋级。** 本审读不修分、不改门槛、不剔除不利case/pair，也不重跑覆盖结果。

## Evidence and immutable identity

- Build: `logs/20261017T050012Z-eda4630b-matched-build/run.log`。
- Measurement: `logs/20261017T100045Z-48363c4a-qualification/run.log`。
- Freeze: `b3528c21c07abd4544bb615802d6d05cd537e737bda64143662584d2a6bcd5fb`，130冻结输入在解析后再次完整复验通过。
- 六对AB/BA ×200，12实际进程，public6+fresh24，共360 PRE/360 full-output POST/360 timing，全部退出0并通过原始数值容差与guards。
- 原命令payload、真实工具脚本体、runner invocation、原冻结build、对照d429/候选624558、official与matched ELF、validator、flags、CMake全部身份匹配。
- 两版本远程完整FINAL_POST_IDENTITY、30fixture SHA、freeze、protected reference与本地POST冻结输入receipt完整通过。
- 独立从360 raw_rows重新计算全部30case的六pair比值、median及rawGM；再重新计算所有panel主GM，均与冻结parser输出一致。

## Frozen thresholds

- 事前主估计：每case六个配对control/candidate比值取中位数，再按case等权求GM；所有原始pair及raw-pair GM完整保留。

- `public` n=6: primary median-ratio GM=0.996675941057×; raw-pair GM=0.986451097654×; minimum=None; threshold_met=None; perpairGM=[1.0090566230916402, 0.9946300509225945, 0.9234895759257294, 0.9213689748244344, 1.084728762744821, 0.9946940283690412].
- `public_without_N40` n=5: primary median-ratio GM=0.997738190397×; raw-pair GM=0.998953946197×; minimum=0.99; threshold_met=True; perpairGM=[1.0124486252978437, 0.9914944975130856, 0.9966199828631754, 0.9954769209870782, 1.002286606441069, 0.9955355751926651].
- `public_N40_unchanged` n=1: primary median-ratio GM=0.991381634270×; raw-pair GM=0.926245323379×; minimum=None; threshold_met=None; perpairGM=[0.992266315654736, 1.0104571871800805, 0.630876037119137, 0.6258143624145345, 1.6105243742246, 0.990496952885889].
- `holdout` n=24: primary median-ratio GM=1.602339163093×; raw-pair GM=1.593910320207×; minimum=1.05; threshold_met=True; perpairGM=[1.6313488081577427, 1.3589905651176026, 1.561540805022781, 1.644721321717065, 1.8545195953125073, 1.5528980246019195].
- `target_midwidth` n=16: primary median-ratio GM=2.068439789483×; raw-pair GM=2.140733946695×; minimum=1.2; threshold_met=True; perpairGM=[2.0632075308708737, 2.0533667141561653, 2.0974706942243615, 2.090614464663622, 2.3849904217964824, 2.1722522309507015].
- `unchanged_control` n=8: primary median-ratio GM=0.961562627567×; raw-pair GM=0.883621462273×; minimum=0.99; threshold_met=False; perpairGM=[1.0198931180434758, 0.5952731438985502, 0.865502265351419, 1.0179561389918252, 1.1212978803401594, 0.793612150948379].

- public5>=.99、target16>=1.20、hold24>=1.05通过；**unchanged8=.961562628<.99失败**。all6持续>10%集合为空不抵消此独立失败条件。
- `numerical_thresholds_met=false`和`matched_measurement_eligible_for_root_review=false`是冻结parser的实际结果；parser_pass=true仅说明测量证据完整，绝非优化验收通过。
- 即使其他组有大收益，也不能事后排除N40/N127、放宽unchanged阈值、改变估计或用重跑取代原始主测。root应保留正式d429与既有提交包；任何下一候选必须新独立轮次。

## Window and tiny boundaries

- M32/N260 mixed（wmh01）全部六对约2.083–2.113×，median2.099123×，PRE/POST全部通过。
- M32/N508全empty（wmh16，文件名仍mixed，实际nnz=0/max_degree=0）六对ratio=[1.035471275, .955624845, .943473464, 1.107029779, 5.501293790, 1.097654251]。candidate约3.16–3.53us；control pair4约18.60us，其余约3.15–3.70us。主median1.066563×，不能把rawGM放大的结果当作稳定大收益；pair1/2分别约4.64%/5.99%延迟。数值POST为真实全零参考/tolerance.001，finite/guards通过。
- M9/N260全empty guard（wmh17，nnz0）主median1.079728×；但是pair1 control3.446us、candidate48.088us，ratio.071653、约1295.6%延迟，必须保留。这一单pair不是all6持续失败，但证明tiny路径仍有巨大计时异常，不能声称M>=32 guard已消除所有问题。
- M17/N320 guard主median.993286×（等效延迟+.676%）；M31/N508 guard主median.990619×（+.947%）。这两case无>10%延迟pair。
- 所有16target的case median均>1；只有M32全空存在个别慢pair，其余15target的六pair都提速。这个特定窗口的潜力仍有证据，但本轮综合验收失败。

## N40 / N127 adverse observations

- Fresh N40 wmh23是unchanged组主要失败来源：candidate六次都约18.09–18.99us，而control约5.92–18.84us；ratio=[.991583152,.436938931,.334675094,1.013712058,.992414994,.315275978]。主median.714261041×，等效延迟+40.004836%；pair1/2/5分别约+128.9%/+198.8%/+217.2%。
- Fresh N127 wmh24主median.973645839×（+2.70675%），pair1/5分别ratio.541256/.557785，显著回退；其余pair接近持平。
- Public N40 pair2/3候选约18us/control11us显著回退，pair4则control18us/candidate11us反向变化；主median.991382×，rawGM.926245×。该case事前不计public5，但完整保留。
- 这些路径的设备kernel源码未改；测量仍实际反映退化。造成波动的具体原因未经验证，不能直接归因为平台、模块、host launch、GPU频率或缓存。
- 诊断性地除N40/N127后的其余6 controls主GM约1.008309×，仅帮助定位；**不是**重新定义通过指标或替换unchanged8失败。

## Every case, every pair

时间单位ms；ratio=control_ms/candidate_ms，delay=(candidate/control-1)。未移除任何case/pair。

### block_1024x1024x256_d25.bin

- shape={'M': 1024, 'K': 1024, 'N': 256, 'nnz': 267520, 'max_degree': 368, 'bytes': 3192876}; median=0.991356378647×; rawGM=1.002577021956×; median-ratio equivalent delay=0.871898496%; >10%pairs=[].
- PRE/POST PASS ×12; AB/BA order alternates pair0..5.
- pair0 AB: control=0.126073524356, candidate=0.11852017045, ratio=1.063730535295, delay=-5.991229280%.
- pair1 BA: control=0.120481938124, candidate=0.122985713184, ratio=0.979641740531, delay=2.078133120%.
- pair2 AB: control=0.123016394675, candidate=0.12310243398, ratio=0.999301075517, delay=0.069941332%.
- pair3 BA: control=0.121552780271, candidate=0.123674452305, ratio=0.982844702407, delay=1.745473883%.
- pair4 AB: control=0.123221561313, candidate=0.122122518718, ratio=1.008999508089, delay=-0.891923932%.
- pair5 BA: control=0.120413742959, candidate=0.12244489789, ratio=0.983411681777, delay=1.686813217%.

### extreme_2048x2048x512_d1pct.bin

- shape={'M': 2048, 'K': 2048, 'N': 512, 'nnz': 41943, 'max_degree': 21, 'bytes': 4538084}; median=1.001232191375×; rawGM=1.000652626687×; median-ratio equivalent delay=-0.123067495%; >10%pairs=[].
- PRE/POST PASS ×12; AB/BA order alternates pair0..5.
- pair0 AB: control=0.0786688029766, candidate=0.0785366520286, ratio=1.001682665922, delay=-0.167983931%.
- pair1 BA: control=0.0783610567451, candidate=0.0783591270447, ratio=1.000024626364, delay=-0.002462576%.
- pair2 AB: control=0.0785105526447, candidate=0.078351020813, ratio=1.002036116825, delay=-0.203197948%.
- pair3 BA: control=0.0783206000924, candidate=0.0785000249743, ratio=0.997714333442, delay=0.229090280%.
- pair4 AB: control=0.0785137936473, candidate=0.078429505229, ratio=1.001074702920, delay=-0.107354917%.
- pair5 BA: control=0.078529663384, candidate=0.0784206837416, ratio=1.001389679829, delay=-0.138775130%.

### longtail_1024x1024x256_d5.bin

- shape={'M': 1024, 'K': 1024, 'N': 256, 'nnz': 52428, 'max_degree': 617, 'bytes': 1472140}; median=0.996323616143×; rawGM=0.992121032857×; median-ratio equivalent delay=0.368994953%; >10%pairs=[].
- PRE/POST PASS ×12; AB/BA order alternates pair0..5.
- pair0 AB: control=0.120255194604, candidate=0.120209909976, ratio=1.000376712935, delay=-0.037657108%.
- pair1 BA: control=0.118233889341, candidate=0.120856940746, ratio=0.978296228675, delay=2.218527547%.
- pair2 AB: control=0.118764325976, candidate=0.121005341411, ratio=0.981480028825, delay=1.886943252%.
- pair3 BA: control=0.121057145298, candidate=0.121036097407, ratio=1.000173897634, delay=-0.017386740%.
- pair4 AB: control=0.120937749743, candidate=0.121023900807, ratio=0.999288148346, delay=0.071235875%.
- pair5 BA: control=0.11995152384, candidate=0.120753437281, ratio=0.993359083939, delay=0.668531266%.

### misaligned_250x130x40_d30.bin

- shape={'M': 250, 'K': 130, 'N': 40, 'nnz': 9750, 'max_degree': 39, 'bytes': 99844}; median=0.991381634270×; rawGM=0.926245323379×; median-ratio equivalent delay=0.869328766%; >10%pairs=[2, 3].
- PRE/POST PASS ×12; AB/BA order alternates pair0..5.
- pair0 AB: control=0.0112850246951, candidate=0.0113729797304, ratio=0.992266315655, delay=0.779396037%.
- pair1 BA: control=0.0113721797243, candidate=0.0112544894218, ratio=1.010457187180, delay=-1.034896610%.
- pair2 AB: control=0.0115073053166, candidate=0.0182402003556, ratio=0.630876037119, delay=58.509745364%.
- pair3 BA: control=0.0113113792613, candidate=0.0180746559054, ratio=0.625814362415, delay=59.791794509%.
- pair4 AB: control=0.0181178599596, candidate=0.0112496651709, ratio=1.610524374225, delay=-37.908421878%.
- pair5 BA: control=0.0112593853846, candidate=0.0113674104214, ratio=0.990496952886, delay=0.959422145%.

### uniform_1024x1024x256_d50.bin

- shape={'M': 1024, 'K': 1024, 'N': 256, 'nnz': 524288, 'max_degree': 512, 'bytes': 5247020}; median=0.999609380595×; rawGM=0.999511068916×; median-ratio equivalent delay=0.039077205%; >10%pairs=[].
- PRE/POST PASS ×12; AB/BA order alternates pair0..5.
- pair0 AB: control=0.493209481239, candidate=0.494059026241, ratio=0.998280478735, delay=0.172248311%.
- pair1 BA: control=0.493740200996, candidate=0.493758231401, ratio=0.999963483333, delay=0.003651800%.
- pair2 AB: control=0.493408977985, candidate=0.493487805128, ratio=0.999840265267, delay=0.015976025%.
- pair3 BA: control=0.493789643049, candidate=0.494096726179, ratio=0.999378495922, delay=0.062189059%.
- pair4 AB: control=0.494162470102, candidate=0.493673473597, ratio=1.000990526190, delay=-0.098954602%.
- pair5 BA: control=0.492844313383, candidate=0.493527561426, ratio=0.998615582803, delay=0.138633646%.

### uniform_2048x2048x512_d10.bin

- shape={'M': 2048, 'K': 2048, 'N': 512, 'nnz': 419430, 'max_degree': 205, 'bytes': 7557980}; median=1.000201778914×; rawGM=0.999940095215×; median-ratio equivalent delay=-0.020173821%; >10%pairs=[].
- PRE/POST PASS ×12; AB/BA order alternates pair0..5.
- pair0 AB: control=0.681195855141, candidate=0.68137305975, ratio=0.999739930121, delay=0.026013753%.
- pair1 BA: control=0.681663513184, candidate=0.681790590286, ratio=0.999813612708, delay=0.018642204%.
- pair2 AB: control=0.682080030441, candidate=0.681677877903, ratio=1.000589945121, delay=-0.058959729%.
- pair3 BA: control=0.681650400162, candidate=0.683443069458, ratio=0.997377002744, delay=0.262989546%.
- pair4 AB: control=0.682460308075, candidate=0.681704103947, ratio=1.001109284987, delay=-0.110805584%.
- pair5 BA: control=0.681905388832, candidate=0.68121355772, ratio=1.001015586235, delay=-0.101455587%.

### wmh01_n260_mixed.bin

- shape={'M': 32, 'K': 127, 'N': 260, 'nnz': 176, 'max_degree': 17, 'bytes': 133660}; median=2.099122821262×; rawGM=2.097371726912×; median-ratio equivalent delay=-52.361053395%; >10%pairs=[].
- PRE/POST PASS ×12; AB/BA order alternates pair0..5.
- pair0 AB: control=0.012686515227, candidate=0.00608805473894, ratio=2.083837247036, delay=-52.011607364%.
- pair1 BA: control=0.0127185406163, candidate=0.00610646465793, ratio=2.082799349339, delay=-51.987693855%.
- pair2 AB: control=0.0127048902214, candidate=0.00606486992911, ratio=2.094833091213, delay=-52.263499933%.
- pair3 BA: control=0.0127737196162, candidate=0.00607285508886, ratio=2.103412551311, delay=-52.458208953%.
- pair4 AB: control=0.0128497257829, candidate=0.00610086508095, ratio=2.106213727464, delay=-52.521437546%.
- pair5 BA: control=0.0127865150571, candidate=0.00605044467375, ratio=2.113318234703, delay=-52.681049944%.

### wmh02_n264_uniform.bin

- shape={'M': 33, 'K': 263, 'N': 264, 'nnz': 1221, 'max_degree': 37, 'bytes': 287672}; median=1.380751404609×; rawGM=1.633729542295×; median-ratio equivalent delay=-27.575666651%; >10%pairs=[].
- PRE/POST PASS ×12; AB/BA order alternates pair0..5.
- pair0 AB: control=0.0252426285297, candidate=0.0183689538389, ratio=1.374200662220, delay=-27.230423657%.
- pair1 BA: control=0.0252546742558, candidate=0.0183010008186, ratio=1.379961375125, delay=-27.534203636%.
- pair2 AB: control=0.0248129740357, candidate=0.0123577294871, ratio=2.007891017650, delay=-50.196500148%.
- pair3 BA: control=0.0253874398768, candidate=0.0183761697263, ratio=1.381541434093, delay=-27.617082244%.
- pair4 AB: control=0.0252874493599, candidate=0.00959450472146, ratio=2.635618001557, delay=-62.058234562%.
- pair5 BA: control=0.0251842308789, candidate=0.0183633249253, ratio=1.371441772192, delay=-27.084035190%.

### wmh03_n280_repeated.bin

- shape={'M': 63, 'K': 521, 'N': 280, 'nnz': 41139, 'max_degree': 653, 'bytes': 912928}; median=3.283463607188×; rawGM=3.285084625186×; median-ratio equivalent delay=-69.544355606%; >10%pairs=[].
- PRE/POST PASS ×12; AB/BA order alternates pair0..5.
- pair0 AB: control=0.372496157885, candidate=0.113504342735, ratio=3.281778907391, delay=-69.528721214%.
- pair1 BA: control=0.372365772724, candidate=0.11334823817, ratio=3.285148306986, delay=-69.559973963%.
- pair2 AB: control=0.369100958109, candidate=0.113613024354, ratio=3.248755679269, delay=-69.218984167%.
- pair3 BA: control=0.376626700163, candidate=0.113132327795, ratio=3.329081152166, delay=-69.961681488%.
- pair4 AB: control=0.372829079628, candidate=0.113478638232, ratio=3.285456059719, delay=-69.562825318%.
- pair5 BA: control=0.372018426657, candidate=0.113393060863, ratio=3.280786529843, delay=-69.519504213%.

### wmh04_n288_block.bin

- shape={'M': 65, 'K': 1031, 'N': 288, 'nnz': 3120, 'max_degree': 48, 'bytes': 1212976}; median=1.345020521891×; rawGM=1.499867569185×; median-ratio equivalent delay=-25.651692021%; >10%pairs=[].
- PRE/POST PASS ×12; AB/BA order alternates pair0..5.
- pair0 AB: control=0.0248682182282, candidate=0.0184857901186, ratio=1.345261309831, delay=-25.664999603%.
- pair1 BA: control=0.0248850248754, candidate=0.0186681747437, ratio=1.333018638247, delay=-24.982294222%.
- pair2 AB: control=0.024866623804, candidate=0.0185801703483, ratio=1.338342078563, delay=-25.280687500%.
- pair3 BA: control=0.0247650295496, candidate=0.0160793606192, ratio=1.540175019150, delay=-35.072314018%.
- pair4 AB: control=0.0248442292213, candidate=0.0184745714068, ratio=1.344779733951, delay=-25.638379673%.
- pair5 BA: control=0.0248762145638, candidate=0.0108617059886, ratio=2.290267715763, delay=-56.336982218%.

### wmh05_n300_mixed.bin

- shape={'M': 127, 'K': 263, 'N': 300, 'nnz': 2226, 'max_degree': 67, 'bytes': 333960}; median=2.272205134512×; rawGM=2.338151435613×; median-ratio equivalent delay=-55.989889081%; >10%pairs=[].
- PRE/POST PASS ×12; AB/BA order alternates pair0..5.
- pair0 AB: control=0.0415811724961, candidate=0.0182729847729, ratio=2.275554487287, delay=-56.054666870%.
- pair1 BA: control=0.0419147759676, candidate=0.0183441694826, ratio=2.284909982289, delay=-56.234599711%.
- pair2 AB: control=0.0417899787426, candidate=0.0185281652957, ratio=2.255483911961, delay=-55.663616366%.
- pair3 BA: control=0.0414171852171, candidate=0.018439380452, ratio=2.246126724535, delay=-55.478914476%.
- pair4 AB: control=0.0418507903814, candidate=0.0184457693249, ratio=2.268855781738, delay=-55.924920039%.
- pair5 BA: control=0.0414259582758, candidate=0.0151521395892, ratio=2.734000570146, delay=-63.423562858%.

### wmh06_n316_longtail.bin

- shape={'M': 128, 'K': 521, 'N': 316, 'nnz': 5166, 'max_degree': 617, 'bytes': 700428}; median=3.239872151234×; rawGM=3.252761363527×; median-ratio equivalent delay=-69.134584535%; >10%pairs=[].
- PRE/POST PASS ×12; AB/BA order alternates pair0..5.
- pair0 AB: control=0.361222296953, candidate=0.110950604081, ratio=3.255703742625, delay=-69.284674557%.
- pair1 BA: control=0.36656871438, candidate=0.112390622497, ratio=3.261559605560, delay=-69.339821406%.
- pair2 AB: control=0.361771225929, candidate=0.112952023745, ratio=3.202875114002, delay=-68.778052081%.
- pair3 BA: control=0.36493358016, candidate=0.108503319323, ratio=3.363340240990, delay=-70.267652740%.
- pair4 AB: control=0.36013764143, candidate=0.112133868039, ratio=3.211675898889, delay=-68.863607927%.
- pair5 BA: control=0.358183950186, candidate=0.111097842455, ratio=3.224040559843, delay=-68.983020485%.

### wmh07_n320_uniform.bin

- shape={'M': 193, 'K': 1031, 'N': 320, 'nnz': 19879, 'max_degree': 103, 'bytes': 1479528}; median=2.160649019299×; rawGM=2.171201037388×; median-ratio equivalent delay=-53.717610261%; >10%pairs=[].
- PRE/POST PASS ×12; AB/BA order alternates pair0..5.
- pair0 AB: control=0.0622365362942, candidate=0.0287082605064, ratio=2.167896458942, delay=-53.872335744%.
- pair1 BA: control=0.0618653297424, candidate=0.0286866594106, ratio=2.156588846993, delay=-53.630475211%.
- pair2 AB: control=0.061633348465, candidate=0.0285362061113, ratio=2.159829804446, delay=-53.700055535%.
- pair3 BA: control=0.061974145472, candidate=0.0286722443998, ratio=2.161468234152, delay=-53.735151681%.
- pair4 AB: control=0.061806153506, candidate=0.0286402702332, ratio=2.158015724110, delay=-53.661134679%.
- pair5 BA: control=0.06351095438, candidate=0.0285546798259, ratio=2.224187235410, delay=-55.039756362%.

### wmh08_n336_emptytail.bin

- shape={'M': 257, 'K': 2053, 'N': 336, 'nnz': 50840, 'max_degree': 205, 'bytes': 3167024}; median=2.019675113258×; rawGM=2.012955479388×; median-ratio equivalent delay=-50.487086094%; >10%pairs=[].
- PRE/POST PASS ×12; AB/BA order alternates pair0..5.
- pair0 AB: control=0.132577240467, candidate=0.0652005746961, ratio=2.033375335799, delay=-50.820688026%.
- pair1 BA: control=0.132429942489, candidate=0.0655342042446, ratio=2.020775929387, delay=-50.514058216%.
- pair2 AB: control=0.132412970066, candidate=0.0655972734094, ratio=2.018574297130, delay=-50.460084555%.
- pair3 BA: control=0.132289111614, candidate=0.0665284842253, ratio=1.988458224390, delay=-49.709780787%.
- pair4 AB: control=0.132443547249, candidate=0.0664533004165, ratio=1.993031894863, delay=-49.825188318%.
- pair5 BA: control=0.132101923227, candidate=0.0652702525258, ratio=2.023922355361, delay=-50.590989948%.

### wmh09_n352_repeated.bin

- shape={'M': 383, 'K': 127, 'N': 352, 'nnz': 98431, 'max_degree': 257, 'bytes': 967840}; median=2.231631795231×; rawGM=2.235662455999×; median-ratio equivalent delay=-55.189740434%; >10%pairs=[].
- PRE/POST PASS ×12; AB/BA order alternates pair0..5.
- pair0 AB: control=0.124436885118, candidate=0.0557756945491, ratio=2.231023497313, delay=-55.177522729%.
- pair1 BA: control=0.125257849693, candidate=0.0553837157786, ratio=2.261636799411, delay=-55.784235547%.
- pair2 AB: control=0.124537713826, candidate=0.0559100918472, ratio=2.227463946336, delay=-55.105895130%.
- pair3 BA: control=0.124026663601, candidate=0.0559476129711, ratio=2.216835661337, delay=-54.890657100%.
- pair4 AB: control=0.124761722982, candidate=0.0558908171952, ratio=2.232240093149, delay=-55.201951481%.
- pair5 BA: control=0.124902687967, candidate=0.0556347928941, ratio=2.245046336467, delay=-55.457489507%.

### wmh10_n372_block.bin

- shape={'M': 511, 'K': 263, 'N': 372, 'nnz': 24528, 'max_degree': 48, 'bytes': 589656}; median=1.092948124059×; rawGM=1.092930158348×; median-ratio equivalent delay=-8.504349110%; >10%pairs=[].
- PRE/POST PASS ×12; AB/BA order alternates pair0..5.
- pair0 AB: control=0.0367706604302, candidate=0.0335834249854, ratio=1.094905014786, delay=-8.667876528%.
- pair1 BA: control=0.0366267114878, candidate=0.033533859998, ratio=1.092230703235, delay=-8.444251106%.
- pair2 AB: control=0.0367362685502, candidate=0.0335650928319, ratio=1.094478383664, delay=-8.632274979%.
- pair3 BA: control=0.0366739146411, candidate=0.033533025533, ratio=1.093665544882, delay=-8.564368268%.
- pair4 AB: control=0.03676507622, candidate=0.0337034501135, ratio=1.090840139398, delay=-8.327539125%.
- pair5 BA: control=0.036792319268, candidate=0.033709038049, ratio=1.091467493511, delay=-8.380230658%.

### wmh11_n384_longtail.bin

- shape={'M': 512, 'K': 521, 'N': 384, 'nnz': 23856, 'max_degree': 701, 'bytes': 993196}; median=2.941934245358×; rawGM=2.933046543860×; median-ratio equivalent delay=-66.008757620%; >10%pairs=[].
- PRE/POST PASS ×12; AB/BA order alternates pair0..5.
- pair0 AB: control=0.403860121965, candidate=0.13863773644, ratio=2.913060558658, delay=-65.671843071%.
- pair1 BA: control=0.408450692892, candidate=0.138269767165, ratio=2.954013022996, delay=-66.147745720%.
- pair2 AB: control=0.409741133451, candidate=0.13784918189, ratio=2.972387125068, delay=-66.357006745%.
- pair3 BA: control=0.40273052454, candidate=0.140097737312, ratio=2.874639749842, delay=-65.213032344%.
- pair4 AB: control=0.406860947609, candidate=0.137666791677, ratio=2.955403715397, delay=-66.163675210%.
- pair5 BA: control=0.4039041996, candidate=0.137858062983, ratio=2.929855467720, delay=-65.868623520%.

### wmh12_n416_uniform.bin

- shape={'M': 65, 'K': 1031, 'N': 416, 'nnz': 33540, 'max_degree': 516, 'bytes': 1984208}; median=5.156006761221×; rawGM=5.158306942945×; median-ratio equivalent delay=-80.605145681%; >10%pairs=[].
- PRE/POST PASS ×12; AB/BA order alternates pair0..5.
- pair0 AB: control=0.453554302454, candidate=0.0879391878843, ratio=5.157590300365, delay=-80.611100499%.
- pair1 BA: control=0.453732639551, candidate=0.0880278199911, ratio=5.154423222078, delay=-80.599187205%.
- pair2 AB: control=0.453456968069, candidate=0.0879919454455, ratio=5.153391776636, delay=-80.595304154%.
- pair3 BA: control=0.45352101326, candidate=0.0876854211092, ratio=5.172137027148, delay=-80.665632122%.
- pair4 AB: control=0.453611016273, candidate=0.0880415067077, ratio=5.152240496962, delay=-80.590968131%.
- pair5 BA: control=0.4538436234, candidate=0.0879527404904, ratio=5.160085073751, delay=-80.620474552%.

### wmh13_n448_uniform.bin

- shape={'M': 257, 'K': 2053, 'N': 448, 'nnz': 158569, 'max_degree': 617, 'bytes': 4948600}; median=2.965825950778×; rawGM=2.964386920264×; median-ratio equivalent delay=-66.282579740%; >10%pairs=[].
- PRE/POST PASS ×12; AB/BA order alternates pair0..5.
- pair0 AB: control=0.730876147747, candidate=0.247787430882, ratio=2.949609450106, delay=-66.097206531%.
- pair1 BA: control=0.731896042824, candidate=0.246810361743, ratio=2.965418622035, delay=-66.277948328%.
- pair2 AB: control=0.731357216835, candidate=0.246155530214, ratio=2.971118366503, delay=-66.342640156%.
- pair3 BA: control=0.731588959694, candidate=0.246843397617, ratio=2.963777709903, delay=-66.259277926%.
- pair4 AB: control=0.731693029404, candidate=0.246674135327, ratio=2.966233279521, delay=-66.287209880%.
- pair5 BA: control=0.731736302376, candidate=0.246358007193, ratio=2.970215219361, delay=-66.332406033%.

### wmh14_n472_uniform.bin

- shape={'M': 512, 'K': 1031, 'N': 472, 'nnz': 42496, 'max_degree': 83, 'bytes': 2288588}; median=1.499424389065×; rawGM=1.494163098677×; median-ratio equivalent delay=-33.307740804%; >10%pairs=[].
- PRE/POST PASS ×12; AB/BA order alternates pair0..5.
- pair0 AB: control=0.106407918036, candidate=0.0709557086229, ratio=1.499638578786, delay=-33.317266297%.
- pair1 BA: control=0.106028035283, candidate=0.0720862224698, ratio=1.470850207575, delay=-32.012111441%.
- pair2 AB: control=0.106337659061, candidate=0.070924565196, ratio=1.499306464088, delay=-33.302495257%.
- pair3 BA: control=0.106445640326, candidate=0.0709189102054, ratio=1.500948618890, delay=-33.375467527%.
- pair4 AB: control=0.106308847666, candidate=0.0708941966295, ratio=1.499542314043, delay=-33.312985527%.
- pair5 BA: control=0.106214344501, candidate=0.0710501745343, ratio=1.494920247518, delay=-33.106799399%.

### wmh15_n480_uniform.bin

- shape={'M': 511, 'K': 2053, 'N': 480, 'nnz': 20951, 'max_degree': 41, 'bytes': 4111456}; median=1.555984789759×; rawGM=1.560236927902×; median-ratio equivalent delay=-35.732019581%; >10%pairs=[].
- PRE/POST PASS ×12; AB/BA order alternates pair0..5.
- pair0 AB: control=0.0601084567606, candidate=0.0386930704117, ratio=1.553468259847, delay=-35.627909121%.
- pair1 BA: control=0.060110040009, candidate=0.0385691300035, ratio=1.558501319671, delay=-35.835793825%.
- pair2 AB: control=0.0597196854651, candidate=0.038473110646, ratio=1.552244787654, delay=-35.577171336%.
- pair3 BA: control=0.0599412806332, candidate=0.038657899946, ratio=1.550557084501, delay=-35.507050337%.
- pair4 AB: control=0.0600780397654, candidate=0.0382307246327, ratio=1.571459613769, delay=-36.364893425%.
- pair5 BA: control=0.0599716715515, candidate=0.0380683094263, ratio=1.575369971908, delay=-36.522847469%.

### wmh16_n508_mixed.bin

- shape={'M': 32, 'K': 521, 'N': 508, 'nnz': 0, 'max_degree': 0, 'bytes': 1058844}; median=1.066562763288×; rawGM=1.356878040641×; median-ratio equivalent delay=-6.240866977%; >10%pairs=[].
- PRE/POST PASS ×12; AB/BA order alternates pair0..5.
- pair0 AB: control=0.00326962489635, candidate=0.0031576200854, ratio=1.035471275176, delay=-3.425616531%.
- pair1 BA: control=0.0033768247813, candidate=0.0035336301662, ratio=0.955624845407, delay=4.643574809%.
- pair2 AB: control=0.00315122492611, candidate=0.00334002496675, ratio=0.943473464265, delay=5.991322266%.
- pair3 BA: control=0.00361602986231, candidate=0.00326642510481, ratio=1.107029779126, delay=-9.668193317%.
- pair4 AB: control=0.0186033397913, candidate=0.00338162994012, ratio=5.501293790485, delay=-81.822457806%.
- pair5 BA: control=0.00370483007282, candidate=0.00337522500195, ratio=1.097654251399, delay=-8.896631273%.

### wmh17_n260_mixed.bin

- shape={'M': 9, 'K': 43, 'N': 260, 'nnz': 0, 'max_degree': 0, 'bytes': 44800}; median=1.079728442738×; rawGM=0.781104914070×; median-ratio equivalent delay=-7.384119894%; >10%pairs=[1].
- PRE/POST PASS ×12; AB/BA order alternates pair0..5.
- pair0 AB: control=0.00371522991918, candidate=0.00315681984648, ratio=1.176890066540, delay=-15.030296505%.
- pair1 BA: control=0.00344562507235, candidate=0.0480876192451, ratio=0.071653060111, delay=1295.613806940%.
- pair2 AB: control=0.00369762978517, candidate=0.00376323494129, ratio=0.982566818935, delay=1.774248909%.
- pair3 BA: control=0.00380322989076, candidate=0.00311522511765, ratio=1.220852345216, delay=-18.090012775%.
- pair4 AB: control=0.00846966542304, candidate=0.0036720300559, ratio=2.306534885092, delay=-56.644921936%.
- pair5 BA: control=0.00366242509335, candidate=0.00376243004575, ratio=0.973420116472, delay=2.730566492%.

### wmh18_n320_uniform.bin

- shape={'M': 17, 'K': 127, 'N': 320, 'nnz': 289, 'max_degree': 17, 'bytes': 164984}; median=0.993286155541×; rawGM=0.993754086320×; median-ratio equivalent delay=0.675922484%; >10%pairs=[].
- PRE/POST PASS ×12; AB/BA order alternates pair0..5.
- pair0 AB: control=0.0126977004111, candidate=0.0123480847105, ratio=1.028313354564, delay=-2.753378086%.
- pair1 BA: control=0.0127384951338, candidate=0.0130353150889, ratio=0.977229552713, delay=2.330102198%.
- pair2 AB: control=0.0124457003549, candidate=0.0123304994777, ratio=1.009342758370, delay=-0.925627919%.
- pair3 BA: control=0.0123385004699, candidate=0.013028905727, ratio=0.947009728095, delay=5.595536174%.
- pair4 AB: control=0.013033695519, candidate=0.0124065103009, ratio=1.050552911567, delay=-4.812029076%.
- pair5 BA: control=0.0124136945233, candidate=0.0130065046251, ratio=0.954422028140, delay=4.775452632%.

### wmh19_n508_mixed.bin

- shape={'M': 31, 'K': 127, 'N': 508, 'nnz': 159, 'max_degree': 17, 'bytes': 259504}; median=0.990619483664×; rawGM=0.986733180189×; median-ratio equivalent delay=0.946934367%; >10%pairs=[].
- PRE/POST PASS ×12; AB/BA order alternates pair0..5.
- pair0 AB: control=0.0193001497537, candidate=0.019342539832, ratio=0.997808453354, delay=0.219636007%.
- pair1 BA: control=0.019334545359, candidate=0.0204353816807, ratio=0.946130865628, delay=5.693624035%.
- pair2 AB: control=0.0193913560361, candidate=0.0193369612098, ratio=1.002812997643, delay=-0.280510688%.
- pair3 BA: control=0.0193169601262, candidate=0.0202297586948, ratio=0.954878425276, delay=4.725373778%.
- pair4 AB: control=0.0203849505633, candidate=0.0196345690638, ratio=1.038217365355, delay=-3.681056263%.
- pair5 BA: control=0.0192777551711, candidate=0.0196025595069, ratio=0.983430513975, delay=1.684865966%.

### wmh20_n260_uniform.bin

- shape={'M': 513, 'K': 263, 'N': 260, 'nnz': 18981, 'max_degree': 37, 'bytes': 427464}; median=0.986546201025×; rawGM=0.989994641195×; median-ratio equivalent delay=1.363727209%; >10%pairs=[].
- PRE/POST PASS ×12; AB/BA order alternates pair0..5.
- pair0 AB: control=0.0275426097214, candidate=0.027659393847, ratio=0.995777777118, delay=0.424012564%.
- pair1 BA: control=0.0276450067759, candidate=0.0276234392077, ratio=1.000780770564, delay=-0.078016144%.
- pair2 AB: control=0.0268650054932, candidate=0.0276794247329, ratio=0.970576728109, delay=3.031524560%.
- pair3 BA: control=0.0267114136368, candidate=0.0276618152857, ratio=0.965642108478, delay=3.558035759%.
- pair4 AB: control=0.0277466066182, candidate=0.0269026253372, ratio=1.031371707052, delay=-3.041745943%.
- pair5 BA: control=0.0270210150629, candidate=0.0276482254267, ratio=0.977314624931, delay=2.321194679%.

### wmh21_n320_uniform.bin

- shape={'M': 769, 'K': 521, 'N': 320, 'nnz': 79207, 'max_degree': 103, 'bytes': 1303656}; median=1.001378636987×; rawGM=1.001220741992×; median-ratio equivalent delay=-0.137673896%; >10%pairs=[].
- PRE/POST PASS ×12; AB/BA order alternates pair0..5.
- pair0 AB: control=0.0894470214844, candidate=0.0893718823791, ratio=1.000840746589, delay=-0.084004033%.
- pair1 BA: control=0.0896774232388, candidate=0.0892183557153, ratio=1.005145438064, delay=-0.511909806%.
- pair2 AB: control=0.0893167033792, candidate=0.0895389914513, ratio=0.997517415949, delay=0.248876261%.
- pair3 BA: control=0.0897070243955, candidate=0.0894710049033, ratio=1.002637943907, delay=-0.263100347%.
- pair4 AB: control=0.0894991382957, candidate=0.0893279388547, ratio=1.001916527384, delay=-0.191286133%.
- pair5 BA: control=0.0894606113434, candidate=0.0895247012377, ratio=0.999284109375, delay=0.071640349%.

### wmh22_n384_longtail.bin

- shape={'M': 1025, 'K': 1031, 'N': 384, 'nnz': 48413, 'max_degree': 701, 'bytes': 1975064}; median=1.001269734945×; rawGM=1.001012997854×; median-ratio equivalent delay=-0.126812476%; >10%pairs=[].
- PRE/POST PASS ×12; AB/BA order alternates pair0..5.
- pair0 AB: control=0.416875243187, candidate=0.417080968618, ratio=0.999506749417, delay=0.049349400%.
- pair1 BA: control=0.416664928198, candidate=0.416514635086, ratio=1.000360835129, delay=-0.036070497%.
- pair2 AB: control=0.418060809374, candidate=0.417151987553, ratio=1.002178634762, delay=-0.217389863%.
- pair3 BA: control=0.419008225203, candidate=0.416907310486, ratio=1.005039284906, delay=-0.501401784%.
- pair4 AB: control=0.417305409908, candidate=0.418877899647, ratio=0.996245947231, delay=0.376819879%.
- pair5 BA: control=0.417839050293, candidate=0.416685014963, ratio=1.002769562832, delay=-0.276191354%.

### wmh23_n40_uniform.bin

- shape={'M': 193, 'K': 263, 'N': 40, 'nnz': 2509, 'max_degree': 13, 'bytes': 62968}; median=0.714261041219×; rawGM=0.598565958518×; median-ratio equivalent delay=40.004836088%; >10%pairs=[1, 2, 5].
- PRE/POST PASS ×12; AB/BA order alternates pair0..5.
- pair0 AB: control=0.0184737388045, candidate=0.0186305493116, ratio=0.991583151711, delay=0.848829296%.
- pair1 BA: control=0.00814006477594, candidate=0.0186297539622, ratio=0.436938930726, delay=128.864935047%.
- pair2 AB: control=0.00612004986033, candidate=0.0182865411043, ratio=0.334675093853, delay=198.797256912%.
- pair3 BA: control=0.0183345489204, candidate=0.0180865451694, ratio=1.013712057702, delay=-1.352658045%.
- pair4 AB: control=0.0188441351056, candidate=0.0189881604165, ratio=0.992414993989, delay=0.764297805%.
- pair5 BA: control=0.00592244509608, candidate=0.0187849551439, ratio=0.315275977542, delay=217.182427851%.

### wmh24_n127_mixed.bin

- shape={'M': 65, 'K': 127, 'N': 127, 'nnz': 546, 'max_degree': 31, 'bytes': 69188}; median=0.973645839412×; rawGM=0.817010437410×; median-ratio equivalent delay=2.706750188%; >10%pairs=[1, 5].
- PRE/POST PASS ×12; AB/BA order alternates pair0..5.
- pair0 AB: control=0.0189633499831, candidate=0.0193209555, ratio=0.981491313051, delay=1.885771856%.
- pair1 BA: control=0.0102280853316, candidate=0.0188969559968, ratio=0.541255709826, delay=84.755556726%.
- pair2 AB: control=0.0180985406041, candidate=0.0185625441372, ratio=0.975003236104, delay=2.563762147%.
- pair3 BA: control=0.0194225590676, candidate=0.0183441489935, ratio=1.058787686171, delay=-5.552358319%.
- pair4 AB: control=0.0192001350224, candidate=0.0197473652661, ratio=0.972288442720, delay=2.850137476%.
- pair5 BA: control=0.0104520795867, candidate=0.0187385547906, ratio=0.557784722648, delay=79.280636309%.

## Scope and remaining evidence

- 本审读未运行额外GPU工作，仅本地解析真实保存的runner evidence。未声称独立live设备rehash。
- runtime/Pod、official18+6、extended numerical/static/dynamic/offset/stream与cold/dynamic辅助另审。即使辅助全部通过，也不能抹去本主门槛失败。
- R3与R4原有拒绝结果不重算；本R5 freeze/fresh原样保存；未知比赛权重、排名与得奖概率无可证结论。
