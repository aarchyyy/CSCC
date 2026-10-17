# R4 exposed screening independent review

仅审阅 R4 实际保存的 runner 原始日志；未运行新 GPU 工作，未生成 fresh holdout 或 acceptance freeze。R3 拒绝结论和冻结输入保持原样。

## Evidence and inventory

- Build: `logs/20261017T044717Z-c570924e-matched-build/run.log`。
- Measure: `logs/20261017T044748Z-ac4fbb89-qualification/run.log`。
- 两对 AB/BA × 200；4 个进程，public6 + exposed tuning66，共 288 PRE、288 全输出 POST、288 timing；全部退出 0。
- 严格绑定保存命令、实际脚本体、runner 命令、source/official ELF/matched ELF/validator/flags/CMake receipt；实际数据 SHA、NSSP-v1 header/CSR/finite 全检。
- 每个 POST 均通过 finite/guard/原始 tolerance；reference norm 在所有进程中一致。
- 该筛选没有独立 live Pod/设备复验声明；运行环境、official18+6、扩展动态/offset/stream、cold/dynamic、最终 fresh 验收另审。

## Results and decision boundary

- 16 个实际触发小 M 中宽用例：median-ratio GM **2.502431608374×**；raw-pair GM 2.502299573282×。
- public5：1.001736124842×；7 个大 M 中宽未改用例：1.001838486559×。
- 所有 72 cases 的 144 个 pair 观察均无 >10% 延迟回退；持续 all2 >10% 回退集合为空。
- 最坏单 pair 延迟变化：5.298267%（et_dh08_n127_small_scalar.bin，pair 1）。
- N40 未改路径 AB≈1.0115×、BA≈1.6128×；这个异常不能归因于优化，保守 public5 将其排除。
- 满足进入独占 freeze 与全新留出验收的 screening 门槛；不构成正式源码提升、提交包更换、隐藏得分或获奖概率证据。
- 此处筛选 panel 主值使用每 case 两个比值中位数后 equal-case GM；最终预声明使用每 case 六个比值中位数后 equal-case GM，所有 raw pairs 和 raw-pair GM 保留。

## Every case / AB and BA

每行列出 AB 比值、BA 比值、两者中位数；比值定义为 control_ms/candidate_ms。未删除任何 pair。

- `block_1024x1024x256_d25.bin` (unchanged/public): AB=0.973618138537, BA=1.006867165038, median=0.990242651788; PRE/POST PASS ×4.
- `extreme_2048x2048x512_d1pct.bin` (unchanged/public): AB=1.003859065401, BA=1.001953023608, median=1.002906044504; PRE/POST PASS ×4.
- `longtail_1024x1024x256_d5.bin` (unchanged/public): AB=1.029027429347, BA=1.002053755563, median=1.015540592455; PRE/POST PASS ×4.
- `misaligned_250x130x40_d30.bin` (unchanged/public): AB=1.011482143147, BA=1.612756883508, median=1.312119513328; PRE/POST PASS ×4.
- `uniform_1024x1024x256_d50.bin` (unchanged/public): AB=0.998896776239, BA=1.000408354191, median=0.999652565215; PRE/POST PASS ×4.
- `uniform_2048x2048x512_d10.bin` (unchanged/public): AB=1.001261554455, BA=0.999744601726, median=1.000503078091; PRE/POST PASS ×4.
- `et_dt01_n128_dense_sorted.bin` (unchanged/public): AB=0.994639380851, BA=0.995621708959, median=0.995130544905; PRE/POST PASS ×4.
- `et_dt02_n192_dense_unsorted.bin` (unchanged/public): AB=1.003510022403, BA=1.001914439085, median=1.002712230744; PRE/POST PASS ×4.
- `et_dt03_n256_dense_sorted.bin` (unchanged/public): AB=0.999046948600, BA=0.998080410647, median=0.998563679624; PRE/POST PASS ×4.
- `et_dt04_n256_dense_unsorted.bin` (unchanged/public): AB=1.002041824777, BA=1.002850785467, median=1.002446305122; PRE/POST PASS ×4.
- `et_dt05_n256_clustered617.bin` (unchanged/public): AB=1.000952048319, BA=0.983675075620, median=0.992313561969; PRE/POST PASS ×4.
- `et_dt06_n257_isolated4099.bin` (unchanged/public): AB=1.000878597611, BA=0.999893601324, median=1.000386099467; PRE/POST PASS ×4.
- `et_dt07_n777_isolated16387.bin` (unchanged/public): AB=0.994615985875, BA=0.995640969797, median=0.995128477836; PRE/POST PASS ×4.
- `et_dt08_n511_empty_short.bin` (unchanged/public): AB=0.959593722394, BA=1.006517613770, median=0.983055668082; PRE/POST PASS ×4.
- `et_dt09_n259_all_empty.bin` (unchanged/public): AB=0.986842971832, BA=0.988763964283, median=0.987803468058; PRE/POST PASS ×4.
- `et_dt10_n512_Bgt4MiB.bin` (unchanged/public): AB=0.996144622114, BA=0.999147320508, median=0.997645971311; PRE/POST PASS ×4.
- `et_dh01_n1027_isolated24773.bin` (unchanged/public): AB=0.996529422729, BA=1.000551389862, median=0.998540406295; PRE/POST PASS ×4.
- `et_dh02_n259_isolated8191.bin` (unchanged/public): AB=0.999925878135, BA=0.999969990656, median=0.999947934396; PRE/POST PASS ×4.
- `et_dh03_n192_dense_sorted.bin` (unchanged/public): AB=1.001437086425, BA=1.002495947300, median=1.001966516863; PRE/POST PASS ×4.
- `et_dh04_n256_dense_unsorted.bin` (unchanged/public): AB=1.001001298529, BA=0.998831958242, median=0.999916628385; PRE/POST PASS ×4.
- `et_dh05_n192_dense_unsorted.bin` (unchanged/public): AB=1.004062737329, BA=1.006801178511, median=1.005431957920; PRE/POST PASS ×4.
- `et_dh06_n256_dense_sorted.bin` (unchanged/public): AB=0.999608938544, BA=0.977294603879, median=0.988451771211; PRE/POST PASS ×4.
- `et_dh07_n256_clustered701.bin` (unchanged/public): AB=1.000386146038, BA=1.009234006505, median=1.004810076271; PRE/POST PASS ×4.
- `et_dh08_n127_small_scalar.bin` (unchanged/public): AB=1.043502655476, BA=0.949683244482, median=0.996592949979; PRE/POST PASS ×4.
- `et_dh09_n320_midwidth.bin` (target): AB=2.215787343256, BA=2.209029178288, median=2.212408260772; PRE/POST PASS ×4.
- `et_dh10_n768_wide.bin` (unchanged/public): AB=1.001285419752, BA=0.996357392139, median=0.998821405946; PRE/POST PASS ×4.
- `et_dh11_n263_isolated1023.bin` (unchanged/public): AB=1.000432646080, BA=0.998920482044, median=0.999676564062; PRE/POST PASS ×4.
- `et_dh12_n781_isolated1024.bin` (unchanged/public): AB=0.999904053663, BA=0.990050477072, median=0.994977265367; PRE/POST PASS ×4.
- `eh_dh01_n1027_isolated24773.bin` (unchanged/public): AB=0.993628597518, BA=0.999601907297, median=0.996615252407; PRE/POST PASS ×4.
- `eh_dh02_n259_isolated8191.bin` (unchanged/public): AB=1.000130686028, BA=0.999703366454, median=0.999917026241; PRE/POST PASS ×4.
- `eh_dh03_n192_dense_sorted.bin` (unchanged/public): AB=0.996189206451, BA=0.998340973993, median=0.997265090222; PRE/POST PASS ×4.
- `eh_dh04_n256_dense_unsorted.bin` (unchanged/public): AB=1.007744582587, BA=0.996708583673, median=1.002226583130; PRE/POST PASS ×4.
- `eh_dh05_n192_dense_unsorted.bin` (unchanged/public): AB=1.006809408469, BA=0.984573994862, median=0.995691701666; PRE/POST PASS ×4.
- `eh_dh06_n256_dense_sorted.bin` (unchanged/public): AB=1.014161587772, BA=1.007344873892, median=1.010753230832; PRE/POST PASS ×4.
- `eh_dh07_n256_clustered701.bin` (unchanged/public): AB=0.996116138145, BA=1.003769769092, median=0.999942953618; PRE/POST PASS ×4.
- `eh_dh08_n127_small_scalar.bin` (unchanged/public): AB=0.991011820196, BA=0.995355212048, median=0.993183516122; PRE/POST PASS ×4.
- `eh_dh09_n320_midwidth.bin` (target): AB=2.179786248059, BA=2.224785571689, median=2.202285909874; PRE/POST PASS ×4.
- `eh_dh10_n768_wide.bin` (unchanged/public): AB=1.004105498489, BA=0.988535750596, median=0.996320624543; PRE/POST PASS ×4.
- `eh_dh11_n263_isolated1023.bin` (unchanged/public): AB=1.000309610087, BA=0.998441528638, median=0.999375569363; PRE/POST PASS ×4.
- `eh_dh12_n781_isolated1024.bin` (unchanged/public): AB=1.002713215344, BA=1.008469069661, median=1.005591142502; PRE/POST PASS ×4.
- `eh_dh13_n288_unsorted.bin` (target): AB=2.696867229819, BA=2.686775766976, median=2.691821498397; PRE/POST PASS ×4.
- `eh_dh14_n352_sorted.bin` (target): AB=2.003432444257, BA=2.034025005713, median=2.018728724985; PRE/POST PASS ×4.
- `eh_dh15_n384_unsorted.bin` (target): AB=1.482306154590, BA=1.467448916542, median=1.474877535566; PRE/POST PASS ×4.
- `eh_dh16_n448_sorted.bin` (target): AB=3.654880318298, BA=3.671554247633, median=3.663217282966; PRE/POST PASS ×4.
- `eh_dh17_n480_largeM.bin` (unchanged/public): AB=0.998300037155, BA=1.001230043142, median=0.999765040148; PRE/POST PASS ×4.
- `eh_dh18_n512_newwide.bin` (unchanged/public): AB=0.989333389246, BA=0.980585791025, median=0.984959590135; PRE/POST PASS ×4.
- `eh_dh19_n640_sorted.bin` (unchanged/public): AB=0.999233188858, BA=1.003995581029, median=1.001614384944; PRE/POST PASS ×4.
- `eh_dh20_n516_tail.bin` (unchanged/public): AB=0.997503149806, BA=1.003967836336, median=1.000735493071; PRE/POST PASS ×4.
- `mh01_n260_uniform.bin` (target): AB=2.088046455614, BA=2.152896508300, median=2.120471481957; PRE/POST PASS ×4.
- `mh02_n264_uniform.bin` (target): AB=2.584243189562, BA=2.567979578996, median=2.576111384279; PRE/POST PASS ×4.
- `mh03_n280_repeated.bin` (target): AB=3.061736959867, BA=3.083035960827, median=3.072386460347; PRE/POST PASS ×4.
- `mh04_n288_block.bin` (target): AB=1.349333966054, BA=1.297720956237, median=1.323527461145; PRE/POST PASS ×4.
- `mh05_n300_mixed.bin` (target): AB=2.078384385123, BA=2.193089800153, median=2.135737092638; PRE/POST PASS ×4.
- `mh06_n316_longtail.bin` (unchanged/public): AB=1.003107870455, BA=0.999624640755, median=1.001366255605; PRE/POST PASS ×4.
- `mh07_n320_uniform.bin` (unchanged/public): AB=1.004930788908, BA=1.000793161357, median=1.002861975132; PRE/POST PASS ×4.
- `mh08_n336_uniform.bin` (target): AB=2.346050345530, BA=2.303940068557, median=2.324995207044; PRE/POST PASS ×4.
- `mh09_n352_repeated.bin` (target): AB=2.425197221154, BA=2.450157230643, median=2.437677225898; PRE/POST PASS ×4.
- `mh10_n372_block.bin` (unchanged/public): AB=1.000274581583, BA=1.001119857753, median=1.000697219668; PRE/POST PASS ×4.
- `mh11_n384_longtail.bin` (unchanged/public): AB=1.006229146324, BA=1.010284393476, median=1.008256769900; PRE/POST PASS ×4.
- `mh12_n416_uniform.bin` (target): AB=5.131240189686, BA=5.158359345542, median=5.144799767614; PRE/POST PASS ×4.
- `mh13_n448_uniform.bin` (target): AB=2.981938588595, BA=2.958214496508, median=2.970076542551; PRE/POST PASS ×4.
- `mh14_n472_uniform.bin` (unchanged/public): AB=1.000208393450, BA=1.000926246512, median=1.000567319981; PRE/POST PASS ×4.
- `mh15_n480_uniform.bin` (unchanged/public): AB=0.999789869054, BA=0.998975236417, median=0.999382552736; PRE/POST PASS ×4.
- `mh16_n508_mixed.bin` (target): AB=4.018517672938, BA=4.028882405021, median=4.023700038979; PRE/POST PASS ×4.
- `mh17_n40_uniform.bin` (unchanged/public): AB=3.044091318386, BA=1.030959751414, median=2.037525534900; PRE/POST PASS ×4.
- `mh18_n127_mixed.bin` (unchanged/public): AB=1.716357193622, BA=0.990780586687, median=1.353568890155; PRE/POST PASS ×4.
- `mh19_n128_uniform.bin` (unchanged/public): AB=0.978005980708, BA=0.996028075849, median=0.987017028279; PRE/POST PASS ×4.
- `mh20_n192_longtail.bin` (unchanged/public): AB=1.012188866352, BA=1.001230401633, median=1.006709633992; PRE/POST PASS ×4.
- `mh21_n256_uniform.bin` (unchanged/public): AB=1.002508429712, BA=0.997569822349, median=1.000039126031; PRE/POST PASS ×4.
- `mh22_n512_uniform.bin` (unchanged/public): AB=1.003748762849, BA=0.996787441306, median=1.000268102077; PRE/POST PASS ×4.
- `mh23_n516_block.bin` (unchanged/public): AB=1.003038037119, BA=1.001870364774, median=1.002454200947; PRE/POST PASS ×4.
- `mh24_n777_isolated.bin` (unchanged/public): AB=0.997067330180, BA=0.996889731070, median=0.996978530625; PRE/POST PASS ×4.

## Freeze readiness input stability

- `input_paths()` 完整读取 98 个必要文件，无缺失、symlink 或变化。
- 本审读不会创建 freeze；root 应以实际独占 freeze 文件为准。
- tools、validation 与 analyze*.py 在本次读取前后 SHA256 完全相同。

- `reviews/analyze_auxiliary_r3.py`: `c6be51a2b64757500c744a0df4d115f8a6bf2a938cb0418ac8a277a971ec67ba`
- `reviews/analyze_final.py`: `c610ae0f44768212318d1fc81bc0d3e9bc7a130b69bfe0a8d9fc9212552938d5`
- `reviews/analyze_screen.py`: `d946c3e90a13fa636497a17a10c86a0feb85db7667242e7299c7caec675787ac`
- `tools/auxiliary-policy.json`: `86c4c00b211ab7fdf467257477b2b509a5bb5e29f99e1a98c113bc2c893d438b`
- `tools/auxiliary_new.py`: `ec8985337f7c82082db7a72eff9d382ce8ac35d89d9ef4f9df584a1e275655a7`
- `tools/environment_new.py`: `dbd7ed4807109009b2f219bd84ef010f0f9b4b8c8e11592d8d7ec0b8344e5ae0`
- `tools/freeze_midwidth.py`: `7f18bcf0e16f097bc75e7bcebcba159f5c52f37b50a54a4595a54f43ac75c502`
- `tools/qualify_final_new.py`: `afefd68b0bf344ffb4af3afc43d79de86ad28784217605175687af07274a6b82`
- `tools/qualify_new.py`: `f89d9abd0ed085c3249567769da62fdd26982e0f85d2f1066aac602d5580eac6`
- `tools/research_new.py`: `95015f3cdbaefb623ee0c38caf142a595c6185939d5a1e6af594080201496157`
- `tools/run_final_pipeline.py`: `9af3969ee83c4ef04835e3cb8efba3697d09392888ff7001867737cba30dcb7b`
- `tools/run_screen_pipeline.py`: `4afde4e842db9a3c0765199b194ee50d3e368919a66aed1b2703a0b7c2076046`
- `tools/runtime_gate_new.py`: `78c6f17a735e76076ca26b074ff784b52f957d0ac447d822b9f5edddfdcdc6ae`
- `tools/stage_exposed_new.py`: `8d86bc0242a5692170366d53ad40b2b4c85880bafa710accad4df8f585e77025`
- `tools/stage_frozen_new.py`: `bf581733fcb606efd20ca4a4a7b4cb827c324db23a2fd21e02e0b46f5a6f10b2`
- `tools/stage_holdout_new.py`: `b6311703e706b01921243d0c5fa89cae8278c58194f0623f88ccfe90194df1bd`
- `validation/fresh_midwidth_data.py`: `bdd50c48783d3e39edfebb138f01dd0d8edb568c003f488a92cdbbcb7d9587c3`
- `validation/matched_bench.hip`: `79c660e3fbc5594430830c06fc943277077318c76d68bf93a6dc5437c0bd1716`
- `validation/precision_bench.hip`: `dad269c64c7b1d49dfd4436dddbb90d818f4feff2edcd9f8b751670285ab2153`
- `validation/probe_cold_call.hip`: `7230b5e91ec9ad42f4c35e9cecec872920dd56ded3373cc31fe340c29fbba6a1`
- `validation/probe_dynamic_first.hip`: `1b68c4c6485bd41fed9210438c17f297718d2e97ae17a7e58a2d8f3b97039089`
- `validation/stage3_validate.hip`: `e9156bfffe730b79849f0a364e1d506e973415b3ec3484be5b19b8d3286c926a`
