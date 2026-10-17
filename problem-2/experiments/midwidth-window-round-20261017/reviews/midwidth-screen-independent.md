# R5 exposed screening independent review

R4已因冻结辅助动态门槛失败而被拒绝。此处只审独立R5，既不改写R4结果也不重新解释其门槛。仅运行本地严格parser、结构核验与原始观测算术复核；未运行GPU、未生成fresh数据或freeze。

## Bound actual evidence

- Build: `logs/20261017T050012Z-eda4630b-matched-build/run.log`。
- Measure: `logs/20261017T050043Z-3e52ee32-qualification/run.log`。
- 两对AB/BA ×200，4个进程，public6+exposed tuning90，共384 PRE、384 full-output POST和384 timing，实际退出均0。
- 候选624558与对照d429、命令payload/真实脚本体/runner invocation、source/official ELF/matched ELF/validator/flags/CMake receipts严格匹配；90个输入origin精确对应R4 tuning66+hold24。
- 每POST finite/guards/原始tolerance均通过；PRE与reference norm完整。独立从384 raw_rows重新计算96个case的AB/BA与median，完全一致。

## Pre-freeze screen decision

- `public` n=6: primary median-ratio GM=1.003856259779×; raw-pair GM=1.003844717474×; perpairGM=[1.004669835358893, 1.0030202772436698].
- `public_without_N40` n=5: primary median-ratio GM=1.003384447371×; raw-pair GM=1.003378309184×; perpairGM=[1.0061300106984938, 1.0006341333983515].
- `public_N40_unchanged` n=1: primary median-ratio GM=1.006218651745×; raw-pair GM=1.006180013002×; perpairGM=[0.997400684045809, 1.0150366194434597].
- `tuning` n=90: primary median-ratio GM=1.376073428045×; raw-pair GM=1.358783768253×; perpairGM=[1.363949474144775, 1.353637626514277].
- `midwidth_aligned_target` n=32: primary median-ratio GM=2.420045601545×; raw-pair GM=2.398334273963×; perpairGM=[2.3405104235004557, 2.4575867007092707].
- `midwidth_largeM_unchanged` n=11: primary median-ratio GM=0.997012721780×; raw-pair GM=0.996989131336×; perpairGM=[0.9989665832650777, 0.9950155937684944].
- `aligned_heavy_128_256_degree_ge512` n=12: primary median-ratio GM=0.997344052178×; raw-pair GM=0.997329416595×; perpairGM=[0.9956787429077889, 0.998982826831566].

- all2持续>10%延迟回退集合为空；实际target32>=1.20/public5>=.99，满足既定screen门槛，可由root独占冻结后进入全新留出。
- 筛选仅两对，所有90输入已暴露；不能作为最终promotion、公开得分大涨或隐藏集胜率证据。
- 原历史exposed里没有M<32的中宽fixture，因此本screen不提供tiny guard性能保证。新增fresh和既定aux必须直接检验M9/M17/M31边界；不能因分派回退d429而默认通过。
- 新spec `091d7aa102908d461f40f84e82b13d41422ef1797e7c57588c9ad98862b3bf18` / generator `b59eaf3a9b6092e74f0ece6b819cb667d2fc687ce18d03eb9e24bc8bb1d3de44`已strict结构核验；24新seed，16target含M32/N260 mixed、M32/N508全empty；8unchanged包含M9/M17/M31与大M guard。
- 下一步仍需独占freeze→fresh生成/实际测量→辅助动态等完整验收，禁止回溯重算R4或覆盖坏pair。

## Adverse pair observations

- 5个case存在单pair>10%延迟回退，均为源码未改路径。这些实际观察完整保留，因果未证明，不直接归结为平台、launch节奏或kernel。

- `mh17_n40_uniform.bin` ratios=[3.1440741417958336, 0.3105215241240663]; control_ms=[0.0191864445806, 0.00590960029513]; candidate_ms=[0.00610241480172, 0.0190312098712]; >10%pairs=[1]; median-ratio delay=-42.106104638%.
- `mh18_n127_mixed.bin` ratios=[1.5720158074680148, 0.5585735317613495]; control_ms=[0.0192704442888, 0.0102647999302]; candidate_ms=[0.0122584290802, 0.0183768104762]; >10%pairs=[1]; median-ratio delay=-6.129259019%.
- `mh19_n128_uniform.bin` ratios=[1.0011404442225398, 0.8879239408413714]; control_ms=[0.018957644701, 0.0166944004595]; candidate_ms=[0.0189360491931, 0.0188016109169]; >10%pairs=[1]; median-ratio delay=5.872516353%.
- `smh21_n40_uniform.bin` ratios=[0.7590093439521308, 0.9986900810769207]; control_ms=[0.0140696344897, 0.00610319990665]; candidate_ms=[0.0185368396342, 0.00611120508984]; >10%pairs=[0]; median-ratio delay=13.785097242%.
- `smh22_n127_mixed.bin` ratios=[0.5766413254886856, 1.7721730870751249]; control_ms=[0.0107712242752, 0.0191168040037]; candidate_ms=[0.0186792444438, 0.0107872104272]; >10%pairs=[0]; median-ratio delay=-14.850658728%.
- 最坏单pair延迟+222.038867618%（mh17_n40_uniform.bin pair1）。
- N40/N127多轮出现时序相关双向波动；mh19/N128 BA本次也慢12.622%。public5和target收益的可信范围须限定为该冻结计时协议，不把未改路径异常抹掉。

## Every case / all pairs

比值control_ms/candidate_ms；pair0 AB、pair1 BA；没有删除或替换观察。

- `block_1024x1024x256_d25.bin` (unchanged/public): AB=1.025018313549, BA=1.014879097525, median=1.019948705537; >10%pairs=[]; PRE/POST PASS ×4.
- `extreme_2048x2048x512_d1pct.bin` (unchanged/public): AB=0.999722539211, BA=0.992745350900, median=0.996233945056; >10%pairs=[]; PRE/POST PASS ×4.
- `longtail_1024x1024x256_d5.bin` (unchanged/public): AB=1.004603534718, BA=0.994873095591, median=0.999738315155; >10%pairs=[]; PRE/POST PASS ×4.
- `misaligned_250x130x40_d30.bin` (unchanged/public): AB=0.997400684046, BA=1.015036619443, median=1.006218651745; >10%pairs=[]; PRE/POST PASS ×4.
- `uniform_1024x1024x256_d50.bin` (unchanged/public): AB=1.001723343283, BA=1.000407305293, median=1.001065324288; >10%pairs=[]; PRE/POST PASS ×4.
- `uniform_2048x2048x512_d10.bin` (unchanged/public): AB=0.999808700460, BA=1.000414219953, median=1.000111460207; >10%pairs=[]; PRE/POST PASS ×4.
- `et_dt01_n128_dense_sorted.bin` (unchanged/public): AB=1.004090800049, BA=0.994227159415, median=0.999158979732; >10%pairs=[]; PRE/POST PASS ×4.
- `et_dt02_n192_dense_unsorted.bin` (unchanged/public): AB=0.981036461011, BA=0.988159029727, median=0.984597745369; >10%pairs=[]; PRE/POST PASS ×4.
- `et_dt03_n256_dense_sorted.bin` (unchanged/public): AB=1.006270729814, BA=0.999607676918, median=1.002939203366; >10%pairs=[]; PRE/POST PASS ×4.
- `et_dt04_n256_dense_unsorted.bin` (unchanged/public): AB=0.995078586735, BA=0.997994905173, median=0.996536745954; >10%pairs=[]; PRE/POST PASS ×4.
- `et_dt05_n256_clustered617.bin` (unchanged/public): AB=0.993437392157, BA=0.997358852808, median=0.995398122483; >10%pairs=[]; PRE/POST PASS ×4.
- `et_dt06_n257_isolated4099.bin` (unchanged/public): AB=1.000083782372, BA=1.000168715316, median=1.000126248844; >10%pairs=[]; PRE/POST PASS ×4.
- `et_dt07_n777_isolated16387.bin` (unchanged/public): AB=0.998574540007, BA=0.999331180665, median=0.998952860336; >10%pairs=[]; PRE/POST PASS ×4.
- `et_dt08_n511_empty_short.bin` (unchanged/public): AB=1.033120041370, BA=1.006479736604, median=1.019799888987; >10%pairs=[]; PRE/POST PASS ×4.
- `et_dt09_n259_all_empty.bin` (unchanged/public): AB=1.020329518831, BA=0.961478797212, median=0.990904158022; >10%pairs=[]; PRE/POST PASS ×4.
- `et_dt10_n512_Bgt4MiB.bin` (unchanged/public): AB=1.000898466659, BA=0.994632161745, median=0.997765314202; >10%pairs=[]; PRE/POST PASS ×4.
- `et_dh01_n1027_isolated24773.bin` (unchanged/public): AB=1.002026257420, BA=1.007764242734, median=1.004895250077; >10%pairs=[]; PRE/POST PASS ×4.
- `et_dh02_n259_isolated8191.bin` (unchanged/public): AB=0.999788571687, BA=1.000268900927, median=1.000028736307; >10%pairs=[]; PRE/POST PASS ×4.
- `et_dh03_n192_dense_sorted.bin` (unchanged/public): AB=1.002639091167, BA=0.999685618853, median=1.001162355010; >10%pairs=[]; PRE/POST PASS ×4.
- `et_dh04_n256_dense_unsorted.bin` (unchanged/public): AB=0.992889610841, BA=1.001739733008, median=0.997314671925; >10%pairs=[]; PRE/POST PASS ×4.
- `et_dh05_n192_dense_unsorted.bin` (unchanged/public): AB=0.999901213815, BA=1.004501325618, median=1.002201269716; >10%pairs=[]; PRE/POST PASS ×4.
- `et_dh06_n256_dense_sorted.bin` (unchanged/public): AB=1.002770262772, BA=0.993365826401, median=0.998068044586; >10%pairs=[]; PRE/POST PASS ×4.
- `et_dh07_n256_clustered701.bin` (unchanged/public): AB=0.992390248955, BA=0.993406181985, median=0.992898215470; >10%pairs=[]; PRE/POST PASS ×4.
- `et_dh08_n127_small_scalar.bin` (unchanged/public): AB=0.962424980300, BA=0.943728905819, median=0.953076943059; >10%pairs=[]; PRE/POST PASS ×4.
- `et_dh09_n320_midwidth.bin` (target): AB=2.202188280464, BA=2.209259854731, median=2.205724067597; >10%pairs=[]; PRE/POST PASS ×4.
- `et_dh10_n768_wide.bin` (unchanged/public): AB=0.997129137222, BA=0.983950777276, median=0.990539957249; >10%pairs=[]; PRE/POST PASS ×4.
- `et_dh11_n263_isolated1023.bin` (unchanged/public): AB=1.000725070409, BA=0.999891786568, median=1.000308428489; >10%pairs=[]; PRE/POST PASS ×4.
- `et_dh12_n781_isolated1024.bin` (unchanged/public): AB=0.999632985489, BA=0.996363400005, median=0.997998192747; >10%pairs=[]; PRE/POST PASS ×4.
- `eh_dh01_n1027_isolated24773.bin` (unchanged/public): AB=0.997758757585, BA=1.000794248124, median=0.999276502854; >10%pairs=[]; PRE/POST PASS ×4.
- `eh_dh02_n259_isolated8191.bin` (unchanged/public): AB=0.999910726579, BA=0.999739896948, median=0.999825311764; >10%pairs=[]; PRE/POST PASS ×4.
- `eh_dh03_n192_dense_sorted.bin` (unchanged/public): AB=1.001811150830, BA=0.999043707584, median=1.000427429207; >10%pairs=[]; PRE/POST PASS ×4.
- `eh_dh04_n256_dense_unsorted.bin` (unchanged/public): AB=0.998347544137, BA=0.984443156482, median=0.991395350310; >10%pairs=[]; PRE/POST PASS ×4.
- `eh_dh05_n192_dense_unsorted.bin` (unchanged/public): AB=0.996042587003, BA=1.004264890745, median=1.000153738874; >10%pairs=[]; PRE/POST PASS ×4.
- `eh_dh06_n256_dense_sorted.bin` (unchanged/public): AB=0.982120257947, BA=1.010743666876, median=0.996431962412; >10%pairs=[]; PRE/POST PASS ×4.
- `eh_dh07_n256_clustered701.bin` (unchanged/public): AB=0.989736973089, BA=0.994741834781, median=0.992239403935; >10%pairs=[]; PRE/POST PASS ×4.
- `eh_dh08_n127_small_scalar.bin` (unchanged/public): AB=1.017206091252, BA=0.962049688755, median=0.989627890004; >10%pairs=[]; PRE/POST PASS ×4.
- `eh_dh09_n320_midwidth.bin` (target): AB=2.203180704335, BA=2.195062454624, median=2.199121579480; >10%pairs=[]; PRE/POST PASS ×4.
- `eh_dh10_n768_wide.bin` (unchanged/public): AB=1.000886719474, BA=0.994551927748, median=0.997719323611; >10%pairs=[]; PRE/POST PASS ×4.
- `eh_dh11_n263_isolated1023.bin` (unchanged/public): AB=1.000068995148, BA=1.001153518620, median=1.000611256884; >10%pairs=[]; PRE/POST PASS ×4.
- `eh_dh12_n781_isolated1024.bin` (unchanged/public): AB=1.003946722716, BA=1.004173387600, median=1.004060055158; >10%pairs=[]; PRE/POST PASS ×4.
- `eh_dh13_n288_unsorted.bin` (target): AB=2.673709975770, BA=2.680845209021, median=2.677277592395; >10%pairs=[]; PRE/POST PASS ×4.
- `eh_dh14_n352_sorted.bin` (target): AB=2.022466347540, BA=1.988877690832, median=2.005672019186; >10%pairs=[]; PRE/POST PASS ×4.
- `eh_dh15_n384_unsorted.bin` (target): AB=1.464374425495, BA=1.466715915699, median=1.465545170597; >10%pairs=[]; PRE/POST PASS ×4.
- `eh_dh16_n448_sorted.bin` (target): AB=3.794541964944, BA=3.731741288453, median=3.763141626699; >10%pairs=[]; PRE/POST PASS ×4.
- `eh_dh17_n480_largeM.bin` (unchanged/public): AB=0.997239078036, BA=1.004756931689, median=1.000998004862; >10%pairs=[]; PRE/POST PASS ×4.
- `eh_dh18_n512_newwide.bin` (unchanged/public): AB=0.988832471908, BA=0.996341659745, median=0.992587065827; >10%pairs=[]; PRE/POST PASS ×4.
- `eh_dh19_n640_sorted.bin` (unchanged/public): AB=1.002853006451, BA=0.989620035754, median=0.996236521102; >10%pairs=[]; PRE/POST PASS ×4.
- `eh_dh20_n516_tail.bin` (unchanged/public): AB=1.004857257938, BA=1.001693612365, median=1.003275435151; >10%pairs=[]; PRE/POST PASS ×4.
- `mh01_n260_uniform.bin` (target): AB=3.283233078296, BA=2.086759929510, median=2.684996503903; >10%pairs=[]; PRE/POST PASS ×4.
- `mh02_n264_uniform.bin` (target): AB=1.328215468050, BA=2.553517803471, median=1.940866635760; >10%pairs=[]; PRE/POST PASS ×4.
- `mh03_n280_repeated.bin` (target): AB=3.075729207921, BA=3.051487715878, median=3.063608461899; >10%pairs=[]; PRE/POST PASS ×4.
- `mh04_n288_block.bin` (target): AB=2.052641916563, BA=7.845206634945, median=4.948924275754; >10%pairs=[]; PRE/POST PASS ×4.
- `mh05_n300_mixed.bin` (target): AB=2.635866439409, BA=2.659791681396, median=2.647829060402; >10%pairs=[]; PRE/POST PASS ×4.
- `mh06_n316_longtail.bin` (unchanged/public): AB=0.997681805272, BA=0.993823962249, median=0.995752883760; >10%pairs=[]; PRE/POST PASS ×4.
- `mh07_n320_uniform.bin` (unchanged/public): AB=0.997470427588, BA=1.001410723966, median=0.999440575777; >10%pairs=[]; PRE/POST PASS ×4.
- `mh08_n336_uniform.bin` (target): AB=2.340250570877, BA=2.307156624329, median=2.323703597603; >10%pairs=[]; PRE/POST PASS ×4.
- `mh09_n352_repeated.bin` (target): AB=2.408906828375, BA=2.448947389733, median=2.428927109054; >10%pairs=[]; PRE/POST PASS ×4.
- `mh10_n372_block.bin` (unchanged/public): AB=0.996045207311, BA=0.997294199686, median=0.996669703499; >10%pairs=[]; PRE/POST PASS ×4.
- `mh11_n384_longtail.bin` (unchanged/public): AB=1.003016551023, BA=0.999699587024, median=1.001358069023; >10%pairs=[]; PRE/POST PASS ×4.
- `mh12_n416_uniform.bin` (target): AB=5.137715390627, BA=5.111819606540, median=5.124767498584; >10%pairs=[]; PRE/POST PASS ×4.
- `mh13_n448_uniform.bin` (target): AB=2.981242947401, BA=2.977066943389, median=2.979154945395; >10%pairs=[]; PRE/POST PASS ×4.
- `mh14_n472_uniform.bin` (unchanged/public): AB=1.000109090236, BA=1.001625910579, median=1.000867500408; >10%pairs=[]; PRE/POST PASS ×4.
- `mh15_n480_uniform.bin` (unchanged/public): AB=0.999359836625, BA=1.000172891761, median=0.999766364193; >10%pairs=[]; PRE/POST PASS ×4.
- `mh16_n508_mixed.bin` (target): AB=3.901365389012, BA=3.908470088633, median=3.904917738823; >10%pairs=[]; PRE/POST PASS ×4.
- `mh17_n40_uniform.bin` (unchanged/public): AB=3.144074141796, BA=0.310521524124, median=1.727297832960; >10%pairs=[1]; PRE/POST PASS ×4.
- `mh18_n127_mixed.bin` (unchanged/public): AB=1.572015807468, BA=0.558573531761, median=1.065294669615; >10%pairs=[1]; PRE/POST PASS ×4.
- `mh19_n128_uniform.bin` (unchanged/public): AB=1.001140444223, BA=0.887923940841, median=0.944532192532; >10%pairs=[1]; PRE/POST PASS ×4.
- `mh20_n192_longtail.bin` (unchanged/public): AB=0.996262320444, BA=1.004766312393, median=1.000514316418; >10%pairs=[]; PRE/POST PASS ×4.
- `mh21_n256_uniform.bin` (unchanged/public): AB=0.997171504803, BA=0.998872981321, median=0.998022243062; >10%pairs=[]; PRE/POST PASS ×4.
- `mh22_n512_uniform.bin` (unchanged/public): AB=0.999137235946, BA=1.014824871539, median=1.006981053743; >10%pairs=[]; PRE/POST PASS ×4.
- `mh23_n516_block.bin` (unchanged/public): AB=0.990693267032, BA=1.019114775120, median=1.004904021076; >10%pairs=[]; PRE/POST PASS ×4.
- `mh24_n777_isolated.bin` (unchanged/public): AB=1.000695452976, BA=0.996344307773, median=0.998519880375; >10%pairs=[]; PRE/POST PASS ×4.
- `smh01_n260_uniform.bin` (target): AB=1.016290799305, BA=1.018987347500, median=1.017639073402; >10%pairs=[]; PRE/POST PASS ×4.
- `smh02_n264_uniform.bin` (target): AB=1.353977135034, BA=1.369878694369, median=1.361927914702; >10%pairs=[]; PRE/POST PASS ×4.
- `smh03_n280_repeated.bin` (target): AB=3.097100888477, BA=3.080410000463, median=3.088755444470; >10%pairs=[]; PRE/POST PASS ×4.
- `smh04_n288_block.bin` (target): AB=2.041165740648, BA=2.152612027780, median=2.096888884214; >10%pairs=[]; PRE/POST PASS ×4.
- `smh05_n300_mixed.bin` (target): AB=2.730408898381, BA=2.764814383737, median=2.747611641059; >10%pairs=[]; PRE/POST PASS ×4.
- `smh06_n316_longtail.bin` (target): AB=3.302982543626, BA=3.170108310364, median=3.236545426995; >10%pairs=[]; PRE/POST PASS ×4.
- `smh07_n320_uniform.bin` (target): AB=1.239105765039, BA=1.243406280252, median=1.241256022645; >10%pairs=[]; PRE/POST PASS ×4.
- `smh08_n336_uniform.bin` (target): AB=1.254188950405, BA=1.254460148177, median=1.254324549291; >10%pairs=[]; PRE/POST PASS ×4.
- `smh09_n352_repeated.bin` (target): AB=2.373645419835, BA=2.391301180859, median=2.382473300347; >10%pairs=[]; PRE/POST PASS ×4.
- `smh10_n372_block.bin` (target): AB=1.271671835535, BA=1.280230092050, median=1.275950963793; >10%pairs=[]; PRE/POST PASS ×4.
- `smh11_n384_longtail.bin` (target): AB=2.921252733458, BA=2.936037003038, median=2.928644868248; >10%pairs=[]; PRE/POST PASS ×4.
- `smh12_n416_uniform.bin` (target): AB=5.135509993211, BA=5.150393013690, median=5.142951503450; >10%pairs=[]; PRE/POST PASS ×4.
- `smh13_n448_uniform.bin` (target): AB=2.981229512074, BA=2.975627478381, median=2.978428495227; >10%pairs=[]; PRE/POST PASS ×4.
- `smh14_n472_uniform.bin` (target): AB=1.497061910413, BA=1.503222464412, median=1.500142187412; >10%pairs=[]; PRE/POST PASS ×4.
- `smh15_n480_uniform.bin` (target): AB=1.562522307458, BA=1.557162332299, median=1.559842319879; >10%pairs=[]; PRE/POST PASS ×4.
- `smh16_n508_emptytail.bin` (target): AB=4.792170651070, BA=4.761617897211, median=4.776894274141; >10%pairs=[]; PRE/POST PASS ×4.
- `smh17_n260_uniform.bin` (unchanged/public): AB=0.998032112295, BA=0.954816330832, median=0.976424221564; >10%pairs=[]; PRE/POST PASS ×4.
- `smh18_n320_uniform.bin` (unchanged/public): AB=0.998520311573, BA=0.994884215229, median=0.996702263401; >10%pairs=[]; PRE/POST PASS ×4.
- `smh19_n384_longtail.bin` (unchanged/public): AB=1.000886080579, BA=0.999778921357, median=1.000332500968; >10%pairs=[]; PRE/POST PASS ×4.
- `smh20_n480_uniform.bin` (unchanged/public): AB=1.000291813962, BA=0.997875255475, median=0.999083534718; >10%pairs=[]; PRE/POST PASS ×4.
- `smh21_n40_uniform.bin` (unchanged/public): AB=0.759009343952, BA=0.998690081077, median=0.878849712515; >10%pairs=[0]; PRE/POST PASS ×4.
- `smh22_n127_mixed.bin` (unchanged/public): AB=0.576641325489, BA=1.772173087075, median=1.174407206282; >10%pairs=[0]; PRE/POST PASS ×4.
- `smh23_n512_uniform.bin` (unchanged/public): AB=1.013122258285, BA=0.995150630524, median=1.004136444405; >10%pairs=[]; PRE/POST PASS ×4.
- `smh24_n777_isolated.bin` (unchanged/public): AB=0.997114087343, BA=1.000222718955, median=0.998668403149; >10%pairs=[]; PRE/POST PASS ×4.

## Stable freeze inputs

- 122个input_paths必要文件完整存在，无symlink；读取前后SHA256一致。
- tools/validation/analyze*.py未作修改；此review不创建acceptance freeze。

