# Independent s07 raw screen audit

PASS: independently parsed all132 raw PRECISION observations from6 versions, and checked132 command/log/exit triplets (22 per version). No reporter module or existing screen-analysis output was read. No GPU, remote command, candidate execution, or holdout access occurred.

Ratios are same-label s07 current_control candidate_ms / trial candidate_ms; the naive baseline_ms is never the denominator. Public6 and tuning16 equal-case geometric means stay separate. One50-iteration HIP-event average per case/version is a screen, not final interleaved acceptance or statistical significance.

The JSON preserves all original raw PRECISION lines, all parsed values, exact source lines and all adverse cases. Public18/run_all timings are excluded from these ratios.

## Recomputed panels

### current_control

- public6: equal-case geomean 1.000000000000x; worst block_1024x1024x256_d25 1.000000000000x, control 0.121750861406ms → trial 0.121750861406ms; 0/6 adverse cases.
- tuning16: equal-case geomean 1.000000000000x; worst ft01_n256_dense 1.000000000000x, control 0.580733656883ms → trial 0.580733656883ms; 0/16 adverse cases.

### composite_half16_stage8

- public6: equal-case geomean 0.947647065849x; worst block_1024x1024x256_d25 0.785082988709x, control 0.121750861406ms → trial 0.155080243945ms; 5/6 adverse cases.
  - Adverse block_1024x1024x256_d25: 0.785082988709x; latency +27.375069%; control 0.121750861406ms → trial 0.155080243945ms; trial raw line 1.
  - Adverse extreme_2048x2048x512_d1pct: 0.999570692638x; latency +0.042949%; control 0.119350358844ms → trial 0.119401618838ms; trial raw line 2.
  - Adverse longtail_1024x1024x256_d5: 0.950960497718x; latency +5.156839%; control 0.162707149982ms → trial 0.171097695827ms; trial raw line 3.
  - Adverse misaligned_250x130x40_d30: 0.955549762865x; latency +4.651797%; control 0.0114880204201ms → trial 0.0120224198326ms; trial raw line 4.
  - Adverse uniform_2048x2048x512_d10: 0.999203610300x; latency +0.079702%; control 0.895388364792ms → trial 0.896102011204ms; trial raw line 6.
- tuning16: equal-case geomean 1.061613147488x; worst ft12_n256_shared_r8 0.667528710817x, control 0.0280767790973ms → trial 0.0420607812703ms; 9/16 adverse cases.
  - Adverse ft03_n256_short: 0.897403767831x; latency +11.432561%; control 0.00862082000822ms → trial 0.00960640050471ms; trial raw line 3.
  - Adverse ft04_n512_short: 0.987806010903x; latency +1.234452%; control 0.0209952220321ms → trial 0.0212543979287ms; trial raw line 4.
  - Adverse ft06_n128_dense: 0.955655475834x; latency +4.640221%; control 0.0641344040632ms → trial 0.0671103820205ms; trial raw line 6.
  - Adverse ft08_n63_dense: 0.999924154123x; latency +0.007585%; control 0.0419423803687ms → trial 0.0419455617666ms; trial raw line 8.
  - Adverse ft10_n513_multitier: 0.997212710635x; latency +0.279508%; control 4.46030426025ms → trial 4.47277116776ms; trial raw line 10.
  - Adverse ft12_n256_shared_r8: 0.667528710817x; latency +49.806291%; control 0.0280767790973ms → trial 0.0420607812703ms; trial raw line 12.
  - Adverse ft13_n512_shared_r8: 0.997039688779x; latency +0.296910%; control 0.123945452273ms → trial 0.1243134588ms; trial raw line 13.
  - Adverse ft15_n384_shared_duplicates: 0.997331279191x; latency +0.267586%; control 0.0717503428459ms → trial 0.0719423368573ms; trial raw line 15.
  - Adverse ft16_n260_empty_short: 0.892272819435x; latency +12.073346%; control 0.00805758032948ms → trial 0.00903039984405ms; trial raw line 16.

### composite_p8shared_stage8

- public6: equal-case geomean 1.007467027052x; worst longtail_1024x1024x256_d5 0.962480416033x, control 0.162707149982ms → trial 0.169049829245ms; 2/6 adverse cases.
  - Adverse longtail_1024x1024x256_d5: 0.962480416033x; latency +3.898218%; control 0.162707149982ms → trial 0.169049829245ms; trial raw line 3.
  - Adverse misaligned_250x130x40_d30: 0.965314949375x; latency +3.593133%; control 0.0114880204201ms → trial 0.0119008002803ms; trial raw line 4.
- tuning16: equal-case geomean 1.074016926604x; worst ft12_n256_shared_r8 0.850688283165x, control 0.0280767790973ms → trial 0.0330047793686ms; 10/16 adverse cases.
  - Adverse ft02_n512_dense: 0.997489229493x; latency +0.251709%; control 0.390399962664ms → trial 0.39138263464ms; trial raw line 2.
  - Adverse ft03_n256_short: 0.886769712242x; latency +12.768849%; control 0.00862082000822ms → trial 0.00972159951925ms; trial raw line 3.
  - Adverse ft04_n512_short: 0.966702078401x; latency +3.444486%; control 0.0209952220321ms → trial 0.0217183995992ms; trial raw line 4.
  - Adverse ft05_n768_dense: 0.997364212739x; latency +0.264275%; control 0.256799817085ms → trial 0.257478475571ms; trial raw line 5.
  - Adverse ft06_n128_dense: 0.972960148639x; latency +2.779132%; control 0.0641344040632ms → trial 0.0659167841077ms; trial raw line 6.
  - Adverse ft10_n513_multitier: 0.996702675292x; latency +0.330823%; control 4.46030426025ms → trial 4.47505998611ms; trial raw line 10.
  - Adverse ft12_n256_shared_r8: 0.850688283165x; latency +17.551872%; control 0.0280767790973ms → trial 0.0330047793686ms; trial raw line 12.
  - Adverse ft13_n512_shared_r8: 0.998581993245x; latency +0.142002%; control 0.123945452273ms → trial 0.124121457338ms; trial raw line 13.
  - Adverse ft15_n384_shared_duplicates: 0.996179104292x; latency +0.383555%; control 0.0717503428459ms → trial 0.0720255449414ms; trial raw line 15.
  - Adverse ft16_n260_empty_short: 0.866482929555x; latency +15.409083%; control 0.00805758032948ms → trial 0.00929917953908ms; trial raw line 16.

### sharedB_half16_min64_full

- public6: equal-case geomean 0.956559416568x; worst block_1024x1024x256_d25 0.790239577969x, control 0.121750861406ms → trial 0.154068291187ms; 5/6 adverse cases.
  - Adverse block_1024x1024x256_d25: 0.790239577969x; latency +26.543902%; control 0.121750861406ms → trial 0.154068291187ms; trial raw line 1.
  - Adverse extreme_2048x2048x512_d1pct: 0.999194416069x; latency +0.080623%; control 0.119350358844ms → trial 0.119446583092ms; trial raw line 2.
  - Adverse longtail_1024x1024x256_d5: 0.958490487198x; latency +4.330717%; control 0.162707149982ms → trial 0.169753536582ms; trial raw line 3.
  - Adverse misaligned_250x130x40_d30: 0.998610949876x; latency +0.139098%; control 0.0114880204201ms → trial 0.0115040000528ms; trial raw line 4.
  - Adverse uniform_2048x2048x512_d10: 0.998793439293x; latency +0.120802%; control 0.895388364792ms → trial 0.896470010281ms; trial raw line 6.
- tuning16: equal-case geomean 0.965709259058x; worst ft12_n256_shared_r8 0.663240027621x, control 0.0280767790973ms → trial 0.0423327572644ms; 9/16 adverse cases.
  - Adverse ft02_n512_dense: 0.995046661722x; latency +0.497800%; control 0.390399962664ms → trial 0.392343372107ms; trial raw line 2.
  - Adverse ft03_n256_short: 0.892055049414x; latency +12.100705%; control 0.00862082000822ms → trial 0.00966400001198ms; trial raw line 3.
  - Adverse ft04_n512_short: 0.972720695296x; latency +2.804433%; control 0.0209952220321ms → trial 0.0215840190649ms; trial raw line 4.
  - Adverse ft06_n128_dense: 0.948464129150x; latency +5.433613%; control 0.0641344040632ms → trial 0.0676192194223ms; trial raw line 6.
  - Adverse ft09_n257_multitier: 0.999904461956x; latency +0.009555%; control 4.48155355453ms → trial 4.4819817543ms; trial raw line 9.
  - Adverse ft10_n513_multitier: 0.998819006436x; latency +0.118239%; control 4.46030426025ms → trial 4.46557807922ms; trial raw line 10.
  - Adverse ft12_n256_shared_r8: 0.663240027621x; latency +50.774977%; control 0.0280767790973ms → trial 0.0423327572644ms; trial raw line 12.
  - Adverse ft15_n384_shared_duplicates: 0.996887859422x; latency +0.312186%; control 0.0717503428459ms → trial 0.071974337101ms; trial raw line 15.
  - Adverse ft16_n260_empty_short: 0.982056875741x; latency +1.827096%; control 0.00805758032948ms → trial 0.00820480007678ms; trial raw line 16.

### sharedB_p8_min64_full

- public6: equal-case geomean 1.005842780344x; worst misaligned_250x130x40_d30 0.956314949647x, control 0.0114880204201ms → trial 0.0120128002018ms; 3/6 adverse cases.
  - Adverse longtail_1024x1024x256_d5: 0.967519134899x; latency +3.357129%; control 0.162707149982ms → trial 0.168169438839ms; trial raw line 3.
  - Adverse misaligned_250x130x40_d30: 0.956314949647x; latency +4.568061%; control 0.0114880204201ms → trial 0.0120128002018ms; trial raw line 4.
  - Adverse uniform_2048x2048x512_d10: 0.998821729878x; latency +0.117966%; control 0.895388364792ms → trial 0.896444618702ms; trial raw line 6.
- tuning16: equal-case geomean 0.981072228784x; worst ft12_n256_shared_r8 0.881720899319x, control 0.0280767790973ms → trial 0.0318431593478ms; 11/16 adverse cases.
  - Adverse ft02_n512_dense: 0.998296753415x; latency +0.170615%; control 0.390399962664ms → trial 0.391066044569ms; trial raw line 2.
  - Adverse ft03_n256_short: 0.897702892064x; latency +11.395430%; control 0.00862082000822ms → trial 0.00960319954902ms; trial raw line 3.
  - Adverse ft04_n512_short: 0.991087729592x; latency +0.899241%; control 0.0209952220321ms → trial 0.0211840197444ms; trial raw line 4.
  - Adverse ft05_n768_dense: 0.999526033253x; latency +0.047419%; control 0.256799817085ms → trial 0.256921589375ms; trial raw line 5.
  - Adverse ft06_n128_dense: 0.952566304148x; latency +4.979569%; control 0.0641344040632ms → trial 0.0673280209303ms; trial raw line 6.
  - Adverse ft09_n257_multitier: 0.999960101602x; latency +0.003990%; control 4.48155355453ms → trial 4.48173236847ms; trial raw line 9.
  - Adverse ft10_n513_multitier: 0.999497256065x; latency +0.050300%; control 4.46030426025ms → trial 4.46254777908ms; trial raw line 10.
  - Adverse ft12_n256_shared_r8: 0.881720899319x; latency +13.414574%; control 0.0280767790973ms → trial 0.0318431593478ms; trial raw line 12.
  - Adverse ft13_n512_shared_r8: 0.999793438525x; latency +0.020660%; control 0.123945452273ms → trial 0.123971059918ms; trial raw line 13.
  - Adverse ft14_n512_prefix4_negative: 0.998969727011x; latency +0.103134%; control 0.124111860991ms → trial 0.124239861965ms; trial raw line 14.
  - Adverse ft16_n260_empty_short: 0.922004295772x; latency +8.459365%; control 0.00805758032948ms → trial 0.00873920042068ms; trial raw line 16.

### vector4_dynamicLDS8k

- public6: equal-case geomean 0.990616639972x; worst misaligned_250x130x40_d30 0.951749834021x, control 0.0114880204201ms → trial 0.0120704201981ms; 5/6 adverse cases.
  - Adverse extreme_2048x2048x512_d1pct: 0.999811009414x; latency +0.018903%; control 0.119350358844ms → trial 0.119372919202ms; trial raw line 2.
  - Adverse longtail_1024x1024x256_d5: 0.994192413715x; latency +0.584151%; control 0.162707149982ms → trial 0.163657605648ms; trial raw line 3.
  - Adverse misaligned_250x130x40_d30: 0.951749834021x; latency +5.069627%; control 0.0114880204201ms → trial 0.0120704201981ms; trial raw line 4.
  - Adverse uniform_1024x1024x256_d50: 0.999000319548x; latency +0.100068%; control 0.578962981701ms → trial 0.579542338848ms; trial raw line 5.
  - Adverse uniform_2048x2048x512_d10: 0.999481899793x; latency +0.051837%; control 0.895388364792ms → trial 0.895852506161ms; trial raw line 6.
- tuning16: equal-case geomean 0.997592168907x; worst ft16_n260_empty_short 0.964750938629x, control 0.00805758032948ms → trial 0.00835197977722ms; 9/16 adverse cases.
  - Adverse ft02_n512_dense: 0.998354880467x; latency +0.164783%; control 0.390399962664ms → trial 0.391043275595ms; trial raw line 2.
  - Adverse ft04_n512_short: 0.996810517354x; latency +0.319969%; control 0.0209952220321ms → trial 0.021062400192ms; trial raw line 4.
  - Adverse ft05_n768_dense: 0.993327915248x; latency +0.671690%; control 0.256799817085ms → trial 0.2585247159ms; trial raw line 5.
  - Adverse ft10_n513_multitier: 0.999156148431x; latency +0.084456%; control 4.46030426025ms → trial 4.4640712738ms; trial raw line 10.
  - Adverse ft12_n256_shared_r8: 0.998747855228x; latency +0.125371%; control 0.0280767790973ms → trial 0.0281119793653ms; trial raw line 12.
  - Adverse ft13_n512_shared_r8: 0.999509608329x; latency +0.049063%; control 0.123945452273ms → trial 0.124006263912ms; trial raw line 13.
  - Adverse ft14_n512_prefix4_negative: 0.999330080988x; latency +0.067037%; control 0.124111860991ms → trial 0.124195061624ms; trial raw line 14.
  - Adverse ft15_n384_shared_duplicates: 0.998797315512x; latency +0.120413%; control 0.0717503428459ms → trial 0.0718367397785ms; trial raw line 15.
  - Adverse ft16_n260_empty_short: 0.964750938629x; latency +3.653695%; control 0.00805758032948ms → trial 0.00835197977722ms; trial raw line 16.

## Provenance and additional correctness gates

All six current candidate-source SHA values match same-label completion and run receipts. Each version has the same binary SHA across public6/tuning16. Recorded HIP_DEFINES/HIP_FLAGS equal s07 control. Every22-phase set is exact, every .exit is0, every log SHA matches its command receipt, and all configure/build source/build directory bindings were checked. Original raw evidence and current sources were rehashed unchanged after analysis.

The new sixth target is frontier_partial_validate, from validation/frontier_partial_validate.hip. Its configure/build/run triplet is verified for every version. Each partial log has exactly40 distinct expected static PASS records (36 partial-CTA shapes,4 ordered loss/overflow cases),12 same-address dynamic suites with8 individually reported frames each, and exactly one expected total marker. Each deep log independently has72 static PASS records,12 suites and96 dynamic frames. All reported error/tolerance values are finite and inside tolerance.

Launch-count boundary: shared stage3 run_case checks3 launches before printing1 static PASS record. Therefore partial40 records→120 launches plus96 dynamic=216; deep72 records→216 launches plus96 dynamic=312. These are not216 or312 separate static PASS lines.

Partial unique marker: FRONTIER_PARTIAL_VALIDATION_PASS static_cases=40 static_launches=120 dynamic_suites=12 dynamic_frames=96 total_checked_launches=216 original_stage3_separate=1 original_frontier324_separate=1 original_frontier312_separate=1

Deep unique marker: FRONTIER_DEEP_VALIDATION_PASS static_cases=72 static_launches=216 dynamic_suites=12 dynamic_frames=96 total_checked_launches=312 original_stage3_separate=1 original_frontier324_separate=1

Actual-ELF boundary: receipt SHA consistency alone is insufficient. Only actual copies listed below were locally read, checked for ELF magic and rehashed to the measured binary SHA; local actual-build flags were separately checked when available. Full ISA/source OFAT review is outside this recomputation.

- current_control: source 55363c42e20443d10f9149dcfa4ae9ca79e28146dcd4e721db1bb4cfdd1b64a0; measured binary 954932b1d57e59ba31606891d446ac8a1d496b76ceb88c89f6bb779aafffba07; local actual match: codegen-actual/precision_bench-current_control/precision_bench.actual.
- composite_half16_stage8: source 5d9758b3c3b20aaabe96bebc2f41bbf5615def928f5d779445037e5bc06ddee3; measured binary 8867ace1351f303dd04b4df7485adb4455d12d4a6435ccd11bedca9b91b911ec; local actual match: codegen-actual/precision_bench-composite_half16_stage8/precision_bench.actual.
- composite_p8shared_stage8: source df94bdb61bdf13420350c2b536f1dcf4e293a4e954593ca7aa4185b1a881feae; measured binary 397c41489fa844466136376f5de18e6d0e23908a32cfbfadb658eff29b4617a0; local actual match: codegen-actual/precision_bench-composite_p8shared_stage8/precision_bench.actual.
- sharedB_half16_min64_full: source 968b38f9a6e5f5fca76ee3c703af143e639e2820fff0f2568bc88a5858cdca9b; measured binary 91d74255b64fd5431d936ff132955696825a440c289a273a146ce882b6c97830; local actual match: codegen-actual/precision_bench-sharedB_half16_min64_full/precision_bench.actual.
- sharedB_p8_min64_full: source 4fcfdb64e20a189ba7db4f84e55a7d5c28292b6ccdd06b06050fbceb228d9def; measured binary c16442a228b7e9f3e0c3cef102fb2b4fca196f2f025e8b9581cb2108e25079b4; local actual match: codegen-actual/precision_bench-sharedB_p8_min64_full/precision_bench.actual.
- vector4_dynamicLDS8k: source 8bfe466171b55108860954633932aa845ed5d878d6001a13cdd06cde62af7f7c; measured binary 5e4c18b66073d8c05415a3a4ea77e1413a366411c6d20793cf062e4760aa23ae; local actual match: codegen-actual/precision_bench-vector4_dynamicLDS8k/precision_bench.actual.

No dynamic LDS/cache/occupancy causality is assigned to gains or regressions; this audit cannot exclude LDS-related explanations or promote a final winner.

JSON SHA256: 71dc49065ae94c1a46de6748c77d58cc82774f0cd993e4a847c25f2fc3545824
Independent local audit script: /private/tmp/p2-independent-frontier-screen-s07.py; SHA256 daf7977c7720345ae40544cabcf9fabc859b8ba25906311385d06e73581ba5e2
