# Independent s10 raw screen audit

PASS: independently parsed 66 main public6/tuning16 raw PRECISION observations and 12 separate known barrier diagnostics from 3 versions. Checked all 72 command/log/exit triplets (22 screen + 2 diagnostic per version). No reporter or existing screen/barrier analysis output was read; no GPU, remote, candidate execution, holdout access or old evidence change occurred.

Ratios pair s10 current_control candidate_ms / trial candidate_ms. The naive baseline_ms is never the denominator. Public6 and tuning16 equal-case geometric means remain separate. Each is one 50-iteration HIP-event average per case/version, not interleaved final acceptance or statistical significance. Diagnostics are already exposed auxiliary data, never holdout or main selection metrics.

JSON retains every raw PRECISION line, parsed numeric value, source line, full case ratio and adverse case. Public18/run_all timing is excluded.

## Recomputed main panels

### current_control

- public6: geomean 1.000000000000x; worst block_1024x1024x256_d25 1.000000000000x; 0/6 adverse cases.
- tuning16: geomean 1.000000000000x; worst ft01_n256_dense 1.000000000000x; 0/16 adverse cases.

### numeric_long_stage_p8

- public6: geomean 0.999033845005x; worst longtail_1024x1024x256_d5 0.990786214653x; 4/6 adverse cases.
  - Adverse block_1024x1024x256_d25: 0.996920454902x; latency +0.308906%; control 0.12118241936 ms → trial 0.121556758881 ms; trial raw line 1.
  - Adverse longtail_1024x1024x256_d5: 0.990786214653x; latency +0.929947%; control 0.165862604976 ms → trial 0.167405039072 ms; trial raw line 3.
  - Adverse uniform_1024x1024x256_d50: 0.998564492945x; latency +0.143757%; control 0.578893303871 ms → trial 0.579725503922 ms; trial raw line 5.
  - Adverse uniform_2048x2048x512_d10: 0.999750459188x; latency +0.024960%; control 0.895491361618 ms → trial 0.895714879036 ms; trial raw line 6.
- tuning16: geomean 1.102212464452x; worst ft16_n260_empty_short 0.976027097014x; 8/16 adverse cases.
  - Adverse ft03_n256_short: 0.994781920870x; latency +0.524545%; control 0.00854079984128 ms → trial 0.00858560018241 ms; trial raw line 3.
  - Adverse ft05_n768_dense: 0.999401930523x; latency +0.059843%; control 0.256774306297 ms → trial 0.256927967072 ms; trial raw line 5.
  - Adverse ft06_n128_dense: 0.989692008942x; latency +1.041535%; control 0.0635999813676 ms → trial 0.0642623975873 ms; trial raw line 6.
  - Adverse ft07_n256_multitier: 0.999462074500x; latency +0.053822%; control 0.415958374739 ms → trial 0.416182249784 ms; trial raw line 7.
  - Adverse ft08_n63_dense: 0.999389308039x; latency +0.061107%; control 0.0418943800032 ms → trial 0.0419199801981 ms; trial raw line 8.
  - Adverse ft10_n513_multitier: 0.997009868415x; latency +0.299910%; control 4.46231031418 ms → trial 4.47569322586 ms; trial raw line 10.
  - Adverse ft13_n512_shared_r8: 0.999278102342x; latency +0.072242%; control 0.124028660357 ms → trial 0.124118261039 ms; trial raw line 13.
  - Adverse ft16_n260_empty_short: 0.976027097014x; latency +2.456172%; control 0.00807680003345 ms → trial 0.00827518012375 ms; trial raw line 16.

### numeric_long_stage_p8_emptyfast

- public6: geomean 1.007888116424x; worst block_1024x1024x256_d25 0.998176322199x; 2/6 adverse cases.
  - Adverse block_1024x1024x256_d25: 0.998176322199x; latency +0.182701%; control 0.12118241936 ms → trial 0.121403820813 ms; trial raw line 1.
  - Adverse uniform_2048x2048x512_d10: 0.998687149527x; latency +0.131458%; control 0.895491361618 ms → trial 0.896668553352 ms; trial raw line 6.
- tuning16: geomean 1.083085421959x; worst ft03_n256_short 0.917812905207x; 8/16 adverse cases.
  - Adverse ft01_n256_dense: 0.999603311925x; latency +0.039685%; control 0.580057322979 ms → trial 0.580287516117 ms; trial raw line 1.
  - Adverse ft03_n256_short: 0.917812905207x; latency +8.954668%; control 0.00854079984128 ms → trial 0.00930560007691 ms; trial raw line 3.
  - Adverse ft05_n768_dense: 0.998207935134x; latency +0.179528%; control 0.256774306297 ms → trial 0.25723528862 ms; trial raw line 5.
  - Adverse ft06_n128_dense: 0.992608442209x; latency +0.744660%; control 0.0635999813676 ms → trial 0.0640735849738 ms; trial raw line 6.
  - Adverse ft10_n513_multitier: 0.967087891527x; latency +3.403218%; control 4.46231031418 ms → trial 4.61417245865 ms; trial raw line 10.
  - Adverse ft12_n256_shared_r8: 0.998068165847x; latency +0.193557%; control 0.0281055811793 ms → trial 0.0281599815935 ms; trial raw line 12.
  - Adverse ft15_n384_shared_duplicates: 0.982610930089x; latency +1.769680%; control 0.0719679370522 ms → trial 0.0732415392995 ms; trial raw line 15.
  - Adverse ft16_n260_empty_short: 0.971890652975x; latency +2.892233%; control 0.00807680003345 ms → trial 0.00831039994955 ms; trial raw line 16.

## Known barrier diagnostics, separate auxiliary observations

Actual 4 binaries were independently decoded: 40-byte little-endian headers, exact byte length, CSR offsets/indices/ranges, finite weights/B and component SHA all pass. M145/K43, empty nnz0, mixed nnz591 with degree cycle [0,1,2,3,5,7,11]. Each pattern has identical CSR/weights at N259/N513 and exact common rowwise B prefix. All CPU reference elements are independently finite, and stored double reference spots match exactly. Seeds are 1104046301 for mixed and 1104046302 for empty; XOR stream declarations match the actual spec. Data SHA hashes were freshly verified locally, without reading prior diagnostic audit reports.

stage3_validate.hip:63–71 computes double CPU reference in original p order, then rounds to float. Lines84–109 check finite reference/output, both 64-float guards and whole-matrix tolerance 0.001 + 0.0001 × max|reference|. Lines531–543 perform three checked launches (nondefault stream, repeat without reset, different nonzero sentinel) before one PASS. Each diagnostic log has exactly4 distinct expected PASS records, one exact checker selftest, one DEVICE record and one VALIDATION_PASS static_cases=4 dynamic_frames=0 default_suite=0 marker. Therefore gate coverage is12 launches/version; it is not12 distinct PASS rows. All printed tolerances match independent full CPU maxima after expected print rounding.

### current_control

- bd_empty_n259: 1.000000000000x; latency +0.000000%; control 0.00339522003196 ms → trial 0.00339522003196 ms.
- bd_empty_n513: 1.000000000000x; latency +0.000000%; control 0.00346244010143 ms → trial 0.00346244010143 ms.
- bd_mixed_n259: 1.000000000000x; latency +0.000000%; control 0.0294818989933 ms → trial 0.0294818989933 ms.
- bd_mixed_n513: 1.000000000000x; latency +0.000000%; control 0.0294974800199 ms → trial 0.0294974800199 ms.

### numeric_long_stage_p8

- bd_empty_n259: 0.896868173095x; latency +11.499107%; control 0.00339522003196 ms → trial 0.0037856400013 ms.
- bd_empty_n513: 0.866992843246x; latency +15.341206%; control 0.00346244010143 ms → trial 0.00399362016469 ms.
- bd_mixed_n259: 0.982514466476x; latency +1.779672%; control 0.0294818989933 ms → trial 0.0300065800548 ms.
- bd_mixed_n513: 0.984503600983x; latency +1.574032%; control 0.0294974800199 ms → trial 0.0299617797136 ms.

### numeric_long_stage_p8_emptyfast

- bd_empty_n259: 1.010476138605x; latency -1.036753%; control 0.00339522003196 ms → trial 0.00336001999676 ms.
- bd_empty_n513: 1.005576185932x; latency -0.554526%; control 0.00346244010143 ms → trial 0.00344323995523 ms.
- bd_mixed_n259: 0.946086772941x; latency +5.698550%; control 0.0294818989933 ms → trial 0.0311619397253 ms.
- bd_mixed_n513: 0.998158526442x; latency +0.184487%; control 0.0294974800199 ms → trial 0.0295518990606 ms.

## Provenance and exact correctness gates

All3 current candidate source SHA values match completion and run receipts. Each version has one identical measured binary SHA across public6/tuning16/barrier4. Recorded HIP_DEFINES/HIP_FLAGS equal s10 control; every exact24-phase set, exit0, log SHA and configure/build source/build directory binding passes. Inputs were rehashed unchanged after analysis.

Each partial log has exactly40 static PASS records (36 partial CTA shapes and4 ordered loss/overflow cases), 12 same-address suites ×8 individually reported frames=96, and one exact spec plus one exact final marker. Frozen static run_case summarizes3 checked launches per PASS, so40→120 +96=216. Each deep log has72 expected statics→216 +96=312 and12 suites. Every reported error/tolerance is finite and passes; no216/312 distinct-static-row claim is made.

Additional complete gates: stage3 has exactly111 main static PASS records,56 sequential dynamic frames,90 unique modulo16 B/C offset markers and all4 stream-probe shapes; every209 static PASS numeric record is finite and inside tolerance. Frontier324 has exact76 statics→228 checked launches plus96 frames/12 suites and one unique spec/final marker. Numerical14 has14 distinct expected shapes and42 checked launches under stage3. Original public18 has18 PASS rows, one4/4 and fourteen1/1 summaries plus a unique final marker; its rounded timing is excluded. Dynamic56 raw lines omit tolerance, so source correctness calls are verified without claiming unprinted tolerances were independently read. Public18 lacks explicit finite-output/guards in its frozen checker; stage3 gates supply those independent checks.

Partial unique marker: FRONTIER_PARTIAL_VALIDATION_PASS static_cases=40 static_launches=120 dynamic_suites=12 dynamic_frames=96 total_checked_launches=216 original_stage3_separate=1 original_frontier324_separate=1 original_frontier312_separate=1

Deep unique marker: FRONTIER_DEEP_VALIDATION_PASS static_cases=72 static_launches=216 dynamic_suites=12 dynamic_frames=96 total_checked_launches=312 original_stage3_separate=1 original_frontier324_separate=1

Actual ELF boundary: each listed copy was locally read, ELF-magic checked and rehashed to the s10 measured binary SHA. Each saved provenance receipt was independently matched to command/log/exit SHA. Saved control/original p8 provenance comes from s03; emptyfast from s10; shortfast when present from s11. Every actual byte-SHA equals all3 s10 precision receipts (public/tuning/diagnostic). Historical timing values were not used. Source/flags equality alone is never treated as actual measured-byte verification; full ISA/source OFAT review is separate.

- current_control: source 55363c42e20443d10f9149dcfa4ae9ca79e28146dcd4e721db1bb4cfdd1b64a0; measured and actual ELF SHA 954932b1d57e59ba31606891d446ac8a1d496b76ceb88c89f6bb779aafffba07; copy codegen-actual/precision_bench-current_control/precision_bench.actual; saved provenance labels s03.
- numeric_long_stage_p8: source dad2f2ced0c0be8cb19e7cd569dd7237e245602e547137a01cfe05c75115fe90; measured and actual ELF SHA 08f4a58e7bc3592cab3fdae7e4e0dd361f5529336a06b8875b12d9978558e600; copy codegen-actual/precision_bench-numeric_long_stage_p8/precision_bench.actual; saved provenance labels s03.
- numeric_long_stage_p8_emptyfast: source 627f82448729a37dbc6fe020c47c33fb393a6bb96a9ca45290041a0446b02d61; measured and actual ELF SHA ab59d57017fedaaab1020ee142bdc9017a80cc223177f75e8ebf9e2c54cf38a4; copy codegen-actual/precision_bench-numeric_long_stage_p8_emptyfast/precision_bench.actual; saved provenance labels s10.

No LDS/barrier/cache/occupancy causal explanation or final winner is assigned. Diagnostic regressions remain visible independently of main panels.

JSON SHA256: e6c5e96cc2f478221d568a43febbcda44f5f18a9b83b194360fa6b75ab0cccea
Audit script: /private/tmp/p2-independent-frontier-screen-s10.py; SHA256 3af995e273720aa7a6586c68a60b6a5680f5e3066b90050548330f520bbe36dd
