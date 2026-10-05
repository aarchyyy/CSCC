# Independent s11 raw screen audit

PASS: independently parsed 88 main public6/tuning16 raw PRECISION observations and 16 separate known barrier diagnostics from 4 versions. Checked all 96 command/log/exit triplets (22 screen + 2 diagnostic per version). No reporter or existing screen/barrier analysis output was read; no GPU, remote, candidate execution, holdout access or old evidence change occurred.

Ratios pair s11 current_control candidate_ms / trial candidate_ms. The naive baseline_ms is never the denominator. Public6 and tuning16 equal-case geometric means remain separate. Each is one 50-iteration HIP-event average per case/version, not interleaved final acceptance or statistical significance. Diagnostics are already exposed auxiliary data, never holdout or main selection metrics.

JSON retains every raw PRECISION line, parsed numeric value, source line, full case ratio and adverse case. Public18/run_all timing is excluded.

## Recomputed main panels

### current_control

- public6: geomean 1.000000000000x; worst block_1024x1024x256_d25 1.000000000000x; 0/6 adverse cases.
- tuning16: geomean 1.000000000000x; worst ft01_n256_dense 1.000000000000x; 0/16 adverse cases.

### numeric_long_stage_p8

- public6: geomean 1.000931445210x; worst uniform_1024x1024x256_d50 0.995858671902x; 3/6 adverse cases.
  - Adverse extreme_2048x2048x512_d1pct: 0.996861159380x; latency +0.314872%; control 0.118976019323 ms → trial 0.119350641966 ms; trial raw line 2.
  - Adverse uniform_1024x1024x256_d50: 0.995858671902x; latency +0.415855%; control 0.579341292381 ms → trial 0.581750512123 ms; trial raw line 5.
  - Adverse uniform_2048x2048x512_d10: 0.999088991847x; latency +0.091184%; control 0.895273566246 ms → trial 0.896089911461 ms; trial raw line 6.
- tuning16: geomean 1.098662653451x; worst ft16_n260_empty_short 0.938278267477x; 8/16 adverse cases.
  - Adverse ft03_n256_short: 0.975510916742x; latency +2.510385%; control 0.00866879988462 ms → trial 0.00888642016798 ms; trial raw line 3.
  - Adverse ft04_n512_short: 0.998932431904x; latency +0.106871%; control 0.0209791995585 ms → trial 0.0210016202182 ms; trial raw line 4.
  - Adverse ft05_n768_dense: 0.998808609714x; latency +0.119281%; control 0.257644712925 ms → trial 0.257952034473 ms; trial raw line 5.
  - Adverse ft06_n128_dense: 0.999798942871x; latency +0.020110%; control 0.0636511817575 ms → trial 0.0636639818549 ms; trial raw line 6.
  - Adverse ft10_n513_multitier: 0.999165055711x; latency +0.083564%; control 4.46113634109 ms → trial 4.464864254 ms; trial raw line 10.
  - Adverse ft14_n512_prefix4_negative: 0.998996341049x; latency +0.100467%; control 0.12421746552 ms → trial 0.124342262745 ms; trial raw line 14.
  - Adverse ft15_n384_shared_duplicates: 0.999510206265x; latency +0.049003%; control 0.0718399360776 ms → trial 0.0718751400709 ms; trial raw line 15.
  - Adverse ft16_n260_empty_short: 0.938278267477x; latency +6.578191%; control 0.00822080019861 ms → trial 0.00876158010215 ms; trial raw line 16.

### numeric_long_stage_p8_emptyfast

- public6: geomean 1.000315218764x; worst longtail_1024x1024x256_d5 0.989759619766x; 4/6 adverse cases.
  - Adverse extreme_2048x2048x512_d1pct: 0.996592957885x; latency +0.341869%; control 0.118976019323 ms → trial 0.119382761419 ms; trial raw line 2.
  - Adverse longtail_1024x1024x256_d5: 0.989759619766x; latency +1.034633%; control 0.166422188282 ms → trial 0.16814404726 ms; trial raw line 3.
  - Adverse uniform_1024x1024x256_d50: 0.998362209765x; latency +0.164048%; control 0.579341292381 ms → trial 0.580291688442 ms; trial raw line 5.
  - Adverse uniform_2048x2048x512_d10: 0.994928448895x; latency +0.509740%; control 0.895273566246 ms → trial 0.899837136269 ms; trial raw line 6.
- tuning16: geomean 1.091723148910x; worst ft10_n513_multitier 0.966980860029x; 5/16 adverse cases.
  - Adverse ft04_n512_short: 0.988540323637x; latency +1.159252%; control 0.0209791995585 ms → trial 0.0212224014103 ms; trial raw line 4.
  - Adverse ft07_n256_multitier: 0.994343633722x; latency +0.568854%; control 0.414604634047 ms → trial 0.416963130236 ms; trial raw line 7.
  - Adverse ft10_n513_multitier: 0.966980860029x; latency +3.414663%; control 4.46113634109 ms → trial 4.61346912384 ms; trial raw line 10.
  - Adverse ft13_n512_shared_r8: 0.999228190114x; latency +0.077241%; control 0.124278262258 ms → trial 0.124374255538 ms; trial raw line 13.
  - Adverse ft16_n260_empty_short: 0.997285066953x; latency +0.272232%; control 0.00822080019861 ms → trial 0.00824317988008 ms; trial raw line 16.

### numeric_long_stage_p8_shortfast

- public6: geomean 1.000273324723x; worst longtail_1024x1024x256_d5 0.985521093959x; 4/6 adverse cases.
  - Adverse extreme_2048x2048x512_d1pct: 0.996326579077x; latency +0.368696%; control 0.118976019323 ms → trial 0.119414679706 ms; trial raw line 2.
  - Adverse longtail_1024x1024x256_d5: 0.985521093959x; latency +1.469162%; control 0.166422188282 ms → trial 0.168867200613 ms; trial raw line 3.
  - Adverse uniform_1024x1024x256_d50: 0.998241219268x; latency +0.176188%; control 0.579341292381 ms → trial 0.580362021923 ms; trial raw line 5.
  - Adverse uniform_2048x2048x512_d10: 0.999602759639x; latency +0.039740%; control 0.895273566246 ms → trial 0.895629346371 ms; trial raw line 6.
- tuning16: geomean 1.094583113902x; worst ft10_n513_multitier 0.969245203051x; 5/16 adverse cases.
  - Adverse ft02_n512_dense: 0.998486721066x; latency +0.151557%; control 0.392435848713 ms → trial 0.393030613661 ms; trial raw line 2.
  - Adverse ft04_n512_short: 0.988093440711x; latency +1.205003%; control 0.0209791995585 ms → trial 0.0212319996208 ms; trial raw line 4.
  - Adverse ft07_n256_multitier: 0.996346729922x; latency +0.366667%; control 0.414604634047 ms → trial 0.416124850512 ms; trial raw line 7.
  - Adverse ft10_n513_multitier: 0.969245203051x; latency +3.173067%; control 4.46113634109 ms → trial 4.60269117355 ms; trial raw line 10.
  - Adverse ft15_n384_shared_duplicates: 0.999198853794x; latency +0.080179%; control 0.0718399360776 ms → trial 0.0718975365162 ms; trial raw line 15.

## Known barrier diagnostics, separate auxiliary observations

Actual 4 binaries were independently decoded: 40-byte little-endian headers, exact byte length, CSR offsets/indices/ranges, finite weights/B and component SHA all pass. M145/K43, empty nnz0, mixed nnz591 with degree cycle [0,1,2,3,5,7,11]. Each pattern has identical CSR/weights at N259/N513 and exact common rowwise B prefix. All CPU reference elements are independently finite, and stored double reference spots match exactly. Seeds are 1104046301 for mixed and 1104046302 for empty; XOR stream declarations match the actual spec. Data SHA hashes were freshly verified locally, without reading prior diagnostic audit reports.

stage3_validate.hip:63–71 computes double CPU reference in original p order, then rounds to float. Lines84–109 check finite reference/output, both 64-float guards and whole-matrix tolerance 0.001 + 0.0001 × max|reference|. Lines531–543 perform three checked launches (nondefault stream, repeat without reset, different nonzero sentinel) before one PASS. Each diagnostic log has exactly4 distinct expected PASS records, one exact checker selftest, one DEVICE record and one VALIDATION_PASS static_cases=4 dynamic_frames=0 default_suite=0 marker. Therefore gate coverage is12 launches/version; it is not12 distinct PASS rows. All printed tolerances match independent full CPU maxima after expected print rounding.

### current_control

- bd_empty_n259: 1.000000000000x; latency +0.000000%; control 0.0033952400554 ms → trial 0.0033952400554 ms.
- bd_empty_n513: 1.000000000000x; latency +0.000000%; control 0.0034848600626 ms → trial 0.0034848600626 ms.
- bd_mixed_n259: 1.000000000000x; latency +0.000000%; control 0.0295493379235 ms → trial 0.0295493379235 ms.
- bd_mixed_n513: 1.000000000000x; latency +0.000000%; control 0.0284325201064 ms → trial 0.0284325201064 ms.

### numeric_long_stage_p8

- bd_empty_n259: 0.893103457570x; latency +11.969111%; control 0.0033952400554 ms → trial 0.00380162009969 ms.
- bd_empty_n513: 0.897040807454x; latency +11.477649%; control 0.0034848600626 ms → trial 0.00388484005816 ms.
- bd_mixed_n259: 0.983710914303x; latency +1.655881%; control 0.0295493379235 ms → trial 0.0300386399031 ms.
- bd_mixed_n513: 0.974250258854x; latency +2.643031%; control 0.0284325201064 ms → trial 0.0291840005666 ms.

### numeric_long_stage_p8_emptyfast

- bd_empty_n259: 1.004758643078x; latency -0.473611%; control 0.0033952400554 ms → trial 0.00337915983982 ms.
- bd_empty_n513: 1.003709686690x; latency -0.369598%; control 0.0034848600626 ms → trial 0.00347198010422 ms.
- bd_mixed_n259: 0.946611795947x; latency +5.639926%; control 0.0295493379235 ms → trial 0.0312158986926 ms.
- bd_mixed_n513: 0.913455871932x; latency +9.474363%; control 0.0284325201064 ms → trial 0.0311263203621 ms.

### numeric_long_stage_p8_shortfast

- bd_empty_n259: 0.951575412205x; latency +5.088886%; control 0.0033952400554 ms → trial 0.00356801995076 ms.
- bd_empty_n513: 0.951097710786x; latency +5.141668%; control 0.0034848600626 ms → trial 0.0036640400067 ms.
- bd_mixed_n259: 0.963088229025x; latency +3.832647%; control 0.0295493379235 ms → trial 0.0306818597019 ms.
- bd_mixed_n513: 0.928140323234x; latency +7.742329%; control 0.0284325201064 ms → trial 0.0306338593364 ms.

## Provenance and exact correctness gates

All4 current candidate source SHA values match completion and run receipts. Each version has one identical measured binary SHA across public6/tuning16/barrier4. Recorded HIP_DEFINES/HIP_FLAGS equal s11 control; every exact24-phase set, exit0, log SHA and configure/build source/build directory binding passes. Inputs were rehashed unchanged after analysis.

Each partial log has exactly40 static PASS records (36 partial CTA shapes and4 ordered loss/overflow cases), 12 same-address suites ×8 individually reported frames=96, and one exact spec plus one exact final marker. Frozen static run_case summarizes3 checked launches per PASS, so40→120 +96=216. Each deep log has72 expected statics→216 +96=312 and12 suites. Every reported error/tolerance is finite and passes; no216/312 distinct-static-row claim is made.

Additional complete gates: stage3 has exactly111 main static PASS records,56 sequential dynamic frames,90 unique modulo16 B/C offset markers and all4 stream-probe shapes; every209 static PASS numeric record is finite and inside tolerance. Frontier324 has exact76 statics→228 checked launches plus96 frames/12 suites and one unique spec/final marker. Numerical14 has14 distinct expected shapes and42 checked launches under stage3. Original public18 has18 PASS rows, one4/4 and fourteen1/1 summaries plus a unique final marker; its rounded timing is excluded. Dynamic56 raw lines omit tolerance, so source correctness calls are verified without claiming unprinted tolerances were independently read. Public18 lacks explicit finite-output/guards in its frozen checker; stage3 gates supply those independent checks.

Partial unique marker: FRONTIER_PARTIAL_VALIDATION_PASS static_cases=40 static_launches=120 dynamic_suites=12 dynamic_frames=96 total_checked_launches=216 original_stage3_separate=1 original_frontier324_separate=1 original_frontier312_separate=1

Deep unique marker: FRONTIER_DEEP_VALIDATION_PASS static_cases=72 static_launches=216 dynamic_suites=12 dynamic_frames=96 total_checked_launches=312 original_stage3_separate=1 original_frontier324_separate=1

Actual ELF boundary: each listed copy was locally read, ELF-magic checked and rehashed to the s11 measured binary SHA. Each saved provenance receipt was independently matched to command/log/exit SHA. Saved control/original p8 provenance comes from s03; emptyfast from s10; shortfast when present from s11. Every actual byte-SHA equals all3 s11 precision receipts (public/tuning/diagnostic). Historical timing values were not used. Source/flags equality alone is never treated as actual measured-byte verification; full ISA/source OFAT review is separate.

- current_control: source 55363c42e20443d10f9149dcfa4ae9ca79e28146dcd4e721db1bb4cfdd1b64a0; measured and actual ELF SHA 954932b1d57e59ba31606891d446ac8a1d496b76ceb88c89f6bb779aafffba07; copy codegen-actual/precision_bench-current_control/precision_bench.actual; saved provenance labels s03.
- numeric_long_stage_p8: source dad2f2ced0c0be8cb19e7cd569dd7237e245602e547137a01cfe05c75115fe90; measured and actual ELF SHA 08f4a58e7bc3592cab3fdae7e4e0dd361f5529336a06b8875b12d9978558e600; copy codegen-actual/precision_bench-numeric_long_stage_p8/precision_bench.actual; saved provenance labels s03.
- numeric_long_stage_p8_emptyfast: source 627f82448729a37dbc6fe020c47c33fb393a6bb96a9ca45290041a0446b02d61; measured and actual ELF SHA ab59d57017fedaaab1020ee142bdc9017a80cc223177f75e8ebf9e2c54cf38a4; copy codegen-actual/precision_bench-numeric_long_stage_p8_emptyfast/precision_bench.actual; saved provenance labels s10.
- numeric_long_stage_p8_shortfast: source 9029ad106390e253887aac1dd1c2ea5b009f6d3a33983e78df267a8eca643d60; measured and actual ELF SHA 99f04c40f6f728691129a2ffaf322117e80f6dd9f1e8d167e4eb3819c1b0c63c; copy codegen-actual/precision_bench-numeric_long_stage_p8_shortfast/precision_bench.actual; saved provenance labels s11.

No LDS/barrier/cache/occupancy causal explanation or final winner is assigned. Diagnostic regressions remain visible independently of main panels.

JSON SHA256: de7c17ee9e4c5716096d50c2549abb69579e94001faa98a3c27ecb83246076d3
Audit script: /private/tmp/p2-independent-frontier-screen-s11.py; SHA256 c1298b8bcbbc6609bea192213e6ae492d61d98eb4fac55722b74422e6a00fe24
