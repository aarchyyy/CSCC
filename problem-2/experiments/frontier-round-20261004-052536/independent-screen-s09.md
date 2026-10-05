# Independent s09 raw screen audit

PASS: independently parsed 66 main public6/tuning16 raw PRECISION observations and 12 separate known barrier diagnostics from 3 versions. Checked all 72 command/log/exit triplets (22 screen + 2 diagnostic per version). No reporter or existing screen/barrier analysis output was read; no GPU, remote, candidate execution, holdout access or old evidence change occurred.

Ratios pair s09 current_control candidate_ms / trial candidate_ms. The naive baseline_ms is never the denominator. Public6 and tuning16 equal-case geometric means remain separate. Each is one 50-iteration HIP-event average per case/version, not interleaved final acceptance or statistical significance. Diagnostics are already exposed auxiliary data, never holdout or main selection metrics.

JSON retains every raw PRECISION line, parsed numeric value, source line, full case ratio and adverse case. Public18/run_all timing is excluded.

## Recomputed main panels

### current_control

- public6: geomean 1.000000000000x; worst block_1024x1024x256_d25 1.000000000000x; 0/6 adverse cases.
- tuning16: geomean 1.000000000000x; worst ft01_n256_dense 1.000000000000x; 0/16 adverse cases.

### numeric_long_stage_p8

- public6: geomean 0.992577439330x; worst misaligned_250x130x40_d30 0.964438542751x; 3/6 adverse cases.
  - Adverse longtail_1024x1024x256_d5: 0.988527387722x; latency +1.160576%; control 0.167344287038 ms → trial 0.169286444783 ms; trial raw line 3.
  - Adverse misaligned_250x130x40_d30: 0.964438542751x; latency +3.687270%; control 0.0115424003452 ms → trial 0.0119679998606 ms; trial raw line 4.
  - Adverse uniform_1024x1024x256_d50: 0.999315198545x; latency +0.068527%; control 0.578154087067 ms → trial 0.57855027914 ms; trial raw line 5.
- tuning16: geomean 1.102781948076x; worst ft07_n256_multitier 0.993101395260x; 10/16 adverse cases.
  - Adverse ft01_n256_dense: 0.996936724118x; latency +0.307269%; control 0.580161571503 ms → trial 0.581944227219 ms; trial raw line 1.
  - Adverse ft02_n512_dense: 0.997642514049x; latency +0.236306%; control 0.392768263817 ms → trial 0.393696397543 ms; trial raw line 2.
  - Adverse ft03_n256_short: 0.994003061793x; latency +0.603312%; control 0.00848640035838 ms → trial 0.00853759981692 ms; trial raw line 3.
  - Adverse ft04_n512_short: 0.995640243205x; latency +0.437885%; control 0.0211967807263 ms → trial 0.0212895981967 ms; trial raw line 4.
  - Adverse ft07_n256_multitier: 0.993101395260x; latency +0.694653%; control 0.413695782423 ms → trial 0.416569530964 ms; trial raw line 7.
  - Adverse ft10_n513_multitier: 0.999493304572x; latency +0.050695%; control 4.46312665939 ms → trial 4.46538925171 ms; trial raw line 10.
  - Adverse ft12_n256_shared_r8: 0.999772403575x; latency +0.022765%; control 0.0281055811793 ms → trial 0.0281119793653 ms; trial raw line 12.
  - Adverse ft13_n512_shared_r8: 0.999510338102x; latency +0.048990%; control 0.12411505729 ms → trial 0.124175861478 ms; trial raw line 13.
  - Adverse ft15_n384_shared_duplicates: 0.998755489749x; latency +0.124606%; control 0.0719071403146 ms → trial 0.0719967409968 ms; trial raw line 15.
  - Adverse ft16_n260_empty_short: 0.996894386430x; latency +0.311529%; control 0.00821760017425 ms → trial 0.00824320036918 ms; trial raw line 16.

### numeric_long_stage_p8_fresh

- public6: geomean 1.002181617693x; worst block_1024x1024x256_d25 0.998448624111x; 2/6 adverse cases.
  - Adverse block_1024x1024x256_d25: 0.998448624111x; latency +0.155379%; control 0.121345117688 ms → trial 0.121533662081 ms; trial raw line 1.
  - Adverse uniform_1024x1024x256_d50: 0.999563687326x; latency +0.043650%; control 0.578154087067 ms → trial 0.578406453133 ms; trial raw line 5.
- tuning16: geomean 1.102719198125x; worst ft03_n256_short 0.985505006529x; 8/16 adverse cases.
  - Adverse ft01_n256_dense: 0.996848203005x; latency +0.316176%; control 0.580161571503 ms → trial 0.581995904446 ms; trial raw line 1.
  - Adverse ft03_n256_short: 0.985505006529x; latency +1.470819%; control 0.00848640035838 ms → trial 0.00861121993512 ms; trial raw line 3.
  - Adverse ft06_n128_dense: 0.996363594623x; latency +0.364968%; control 0.0640255436301 ms → trial 0.0642592161894 ms; trial raw line 6.
  - Adverse ft08_n63_dense: 0.999848026567x; latency +0.015200%; control 0.0419839993119 ms → trial 0.0419903807342 ms; trial raw line 8.
  - Adverse ft10_n513_multitier: 0.990047122106x; latency +1.005293%; control 4.46312665939 ms → trial 4.50799417496 ms; trial raw line 10.
  - Adverse ft12_n256_shared_r8: 0.997955552988x; latency +0.204864%; control 0.0281055811793 ms → trial 0.0281631592661 ms; trial raw line 12.
  - Adverse ft15_n384_shared_duplicates: 0.999866459494x; latency +0.013356%; control 0.0719071403146 ms → trial 0.071916744113 ms; trial raw line 15.
  - Adverse ft16_n260_empty_short: 0.995734748674x; latency +0.428352%; control 0.00821760017425 ms → trial 0.00825280044228 ms; trial raw line 16.

## Known barrier diagnostics, separate auxiliary observations

Actual 4 binaries were independently decoded: 40-byte little-endian headers, exact byte length, CSR offsets/indices/ranges, finite weights/B and component SHA all pass. M145/K43, empty nnz0, mixed nnz591 with degree cycle [0,1,2,3,5,7,11]. Each pattern has identical CSR/weights at N259/N513 and exact common rowwise B prefix. All CPU reference elements are independently finite, and stored double reference spots match exactly. Seeds are 1104046301 for mixed and 1104046302 for empty; XOR stream declarations match the actual spec. Data SHA hashes were freshly verified locally, without reading prior diagnostic audit reports.

stage3_validate.hip:63–71 computes double CPU reference in original p order, then rounds to float. Lines84–109 check finite reference/output, both 64-float guards and whole-matrix tolerance 0.001 + 0.0001 × max|reference|. Lines531–543 perform three checked launches (nondefault stream, repeat without reset, different nonzero sentinel) before one PASS. Each diagnostic log has exactly4 distinct expected PASS records, one exact checker selftest, one DEVICE record and one VALIDATION_PASS static_cases=4 dynamic_frames=0 default_suite=0 marker. Therefore gate coverage is12 launches/version; it is not12 distinct PASS rows. All printed tolerances match independent full CPU maxima after expected print rounding.

### current_control

- bd_empty_n259: 1.000000000000x; latency +0.000000%; control 0.00338876014575 ms → trial 0.00338876014575 ms.
- bd_empty_n513: 1.000000000000x; latency +0.000000%; control 0.00351995998062 ms → trial 0.00351995998062 ms.
- bd_mixed_n259: 1.000000000000x; latency +0.000000%; control 0.029487779364 ms → trial 0.029487779364 ms.
- bd_mixed_n513: 1.000000000000x; latency +0.000000%; control 0.0284573789686 ms → trial 0.0284573789686 ms.

### numeric_long_stage_p8

- bd_empty_n259: 0.897442286394x; latency +11.427778%; control 0.00338876014575 ms → trial 0.00377602013759 ms.
- bd_empty_n513: 0.900144219674x; latency +11.093309%; control 0.00351995998062 ms → trial 0.00391044002026 ms.
- bd_mixed_n259: 0.985540974161x; latency +1.467116%; control 0.029487779364 ms → trial 0.029920399189 ms.
- bd_mixed_n513: 0.950611674824x; latency +5.195426%; control 0.0284573789686 ms → trial 0.0299358610064 ms.

### numeric_long_stage_p8_fresh

- bd_empty_n259: 0.781537023122x; latency +27.952991%; control 0.00338876014575 ms → trial 0.00433601997793 ms.
- bd_empty_n513: 0.415875286321x; latency +140.456703%; control 0.00351995998062 ms → trial 0.00846397969872 ms.
- bd_mixed_n259: 0.958394252805x; latency +4.341193%; control 0.029487779364 ms → trial 0.0307679008693 ms.
- bd_mixed_n513: 0.925193523547x; latency +8.085495%; control 0.0284573789686 ms → trial 0.0307582989335 ms.

## Provenance and exact correctness gates

All3 current candidate source SHA values match completion and run receipts. Each version has one identical measured binary SHA across public6/tuning16/barrier4. Recorded HIP_DEFINES/HIP_FLAGS equal s09 control; every exact24-phase set, exit0, log SHA and configure/build source/build directory binding passes. Inputs were rehashed unchanged after analysis.

Each partial log has exactly40 static PASS records (36 partial CTA shapes and4 ordered loss/overflow cases), 12 same-address suites ×8 individually reported frames=96, and one exact spec plus one exact final marker. Frozen static run_case summarizes3 checked launches per PASS, so40→120 +96=216. Each deep log has72 expected statics→216 +96=312 and12 suites. Every reported error/tolerance is finite and passes; no216/312 distinct-static-row claim is made.

Partial unique marker: FRONTIER_PARTIAL_VALIDATION_PASS static_cases=40 static_launches=120 dynamic_suites=12 dynamic_frames=96 total_checked_launches=216 original_stage3_separate=1 original_frontier324_separate=1 original_frontier312_separate=1

Deep unique marker: FRONTIER_DEEP_VALIDATION_PASS static_cases=72 static_launches=216 dynamic_suites=12 dynamic_frames=96 total_checked_launches=312 original_stage3_separate=1 original_frontier324_separate=1

Actual ELF boundary: each listed copy was locally read, ELF-magic checked and rehashed to the s09 measured binary SHA. Fresh provenance contains3 verified s09 precision receipts (public/tuning/diagnostic); control and original p8 saved provenance has s03 receipts, with exact byte-SHA match to all s09 receipts. Historical timing values were not used. Source/flags equality alone is never treated as actual measured-byte verification; full ISA/source OFAT review is separate.

- current_control: source 55363c42e20443d10f9149dcfa4ae9ca79e28146dcd4e721db1bb4cfdd1b64a0; measured and actual ELF SHA 954932b1d57e59ba31606891d446ac8a1d496b76ceb88c89f6bb779aafffba07; copy codegen-actual/precision_bench-current_control/precision_bench.actual; saved provenance labels s03.
- numeric_long_stage_p8: source dad2f2ced0c0be8cb19e7cd569dd7237e245602e547137a01cfe05c75115fe90; measured and actual ELF SHA 08f4a58e7bc3592cab3fdae7e4e0dd361f5529336a06b8875b12d9978558e600; copy codegen-actual/precision_bench-numeric_long_stage_p8/precision_bench.actual; saved provenance labels s03.
- numeric_long_stage_p8_fresh: source 59cba00f5db3942dd3307978d7f6238ce493f071106c138bedcb6582af308aa5; measured and actual ELF SHA 7e8c569e4955297a2fffb3fceb6cdcb2222871bb2ddd8c54811d980d5a9e469b; copy codegen-actual/precision_bench-numeric_long_stage_p8_fresh/precision_bench.actual; saved provenance labels s09.

No LDS/barrier/cache/occupancy causal explanation or final winner is assigned. Diagnostic regressions remain visible independently of main panels.

JSON SHA256: 726cb287bd55b0a71ee8c35324e4d86fc67198408b5c9c33a612f125ab814184
Audit script: /private/tmp/p2-independent-frontier-screen-s09.py; SHA256 9db353bc6d407666266aee2124e74e1118a164ec8c369c24effdf2a9debe9cab
