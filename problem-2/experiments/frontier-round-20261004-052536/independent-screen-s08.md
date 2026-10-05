# Independent s08 raw screen audit

PASS: independently parsed all88 raw PRECISION observations from4 versions, and checked88 command/log/exit triplets (22 per version). No reporter module or existing screen-analysis output was read. No GPU, remote command, candidate execution, or holdout access occurred.

Ratios are same-label s08 current_control candidate_ms / trial candidate_ms; the naive baseline_ms is never the denominator. Public6 and tuning16 equal-case geometric means stay separate. One50-iteration HIP-event average per case/version is a screen, not final interleaved acceptance or statistical significance.

The JSON preserves all original raw PRECISION lines, all parsed values, exact source lines and all adverse cases. Public18/run_all timings are excluded from these ratios.

## Recomputed panels

### current_control

- public6: equal-case geomean 1.000000000000x; worst block_1024x1024x256_d25 1.000000000000x, control 0.121044181287ms → trial 0.121044181287ms; 0/6 adverse cases.
- tuning16: equal-case geomean 1.000000000000x; worst ft01_n256_dense 1.000000000000x, control 0.577745258808ms → trial 0.577745258808ms; 0/16 adverse cases.

### numeric_long_stage_p8

- public6: equal-case geomean 1.002491503108x; worst block_1024x1024x256_d25 0.997390106452x, control 0.121044181287ms → trial 0.12136092037ms; 3/6 adverse cases.
  - Adverse block_1024x1024x256_d25: 0.997390106452x; latency +0.261672%; control 0.121044181287ms → trial 0.12136092037ms; trial raw line 1.
  - Adverse extreme_2048x2048x512_d1pct: 0.999707502894x; latency +0.029258%; control 0.119328387082ms → trial 0.119363300502ms; trial raw line 2.
  - Adverse uniform_2048x2048x512_d10: 0.999778641336x; latency +0.022141%; control 0.895923137665ms → trial 0.896121501923ms; trial raw line 6.
- tuning16: equal-case geomean 1.105073571504x; worst ft08_n63_dense 0.996495119212x, control 0.0418463982642ms → trial 0.0419935807586ms; 8/16 adverse cases.
  - Adverse ft01_n256_dense: 0.998534075835x; latency +0.146808%; control 0.577745258808ms → trial 0.578593432903ms; trial raw line 1.
  - Adverse ft05_n768_dense: 0.998917700385x; latency +0.108347%; control 0.256908923388ms → trial 0.257187277079ms; trial raw line 5.
  - Adverse ft08_n63_dense: 0.996495119212x; latency +0.351721%; control 0.0418463982642ms → trial 0.0419935807586ms; trial raw line 8.
  - Adverse ft10_n513_multitier: 0.999156981796x; latency +0.084373%; control 4.46302175522ms → trial 4.46678733826ms; trial raw line 10.
  - Adverse ft12_n256_shared_r8: 0.998975000787x; latency +0.102605%; control 0.0280671808869ms → trial 0.0280959792435ms; trial raw line 12.
  - Adverse ft13_n512_shared_r8: 0.997960828929x; latency +0.204334%; control 0.123718261719ms → trial 0.123971059918ms; trial raw line 13.
  - Adverse ft15_n384_shared_duplicates: 0.999020341725x; latency +0.098062%; control 0.0717919394374ms → trial 0.0718623399734ms; trial raw line 15.
  - Adverse ft16_n260_empty_short: 0.998897860847x; latency +0.110336%; control 0.00870080012828ms → trial 0.00871040020138ms; trial raw line 16.

### vector4_dynamicLDS8k

- public6: equal-case geomean 1.001605885089x; worst misaligned_250x130x40_d30 0.989648597609x, control 0.0116256000474ms → trial 0.011747200042ms; 3/6 adverse cases.
  - Adverse block_1024x1024x256_d25: 0.998652401447x; latency +0.134942%; control 0.121044181287ms → trial 0.121207520366ms; trial raw line 1.
  - Adverse extreme_2048x2048x512_d1pct: 0.999196013295x; latency +0.080463%; control 0.119328387082ms → trial 0.119424402714ms; trial raw line 2.
  - Adverse misaligned_250x130x40_d30: 0.989648597609x; latency +1.045967%; control 0.0116256000474ms → trial 0.011747200042ms; trial raw line 4.
- tuning16: equal-case geomean 0.999620348902x; worst ft16_n260_empty_short 0.971071416952x, control 0.00870080012828ms → trial 0.00896000023931ms; 7/16 adverse cases.
  - Adverse ft01_n256_dense: 0.993276066080x; latency +0.676945%; control 0.577745258808ms → trial 0.58165627718ms; trial raw line 1.
  - Adverse ft06_n128_dense: 0.997375246645x; latency +0.263166%; control 0.0644224211574ms → trial 0.0645919591188ms; trial raw line 6.
  - Adverse ft08_n63_dense: 0.998168951745x; latency +0.183441%; control 0.0418463982642ms → trial 0.0419231615961ms; trial raw line 8.
  - Adverse ft12_n256_shared_r8: 0.997838500973x; latency +0.216618%; control 0.0280671808869ms → trial 0.0281279794872ms; trial raw line 12.
  - Adverse ft13_n512_shared_r8: 0.997857799419x; latency +0.214680%; control 0.123718261719ms → trial 0.123983860016ms; trial raw line 13.
  - Adverse ft14_n512_prefix4_negative: 0.999664674041x; latency +0.033544%; control 0.124051056802ms → trial 0.124092668295ms; trial raw line 14.
  - Adverse ft16_n260_empty_short: 0.971071416952x; latency +2.979038%; control 0.00870080012828ms → trial 0.00896000023931ms; trial raw line 16.

### wavepair_exact_min64

- public6: equal-case geomean 0.920732431512x; worst block_1024x1024x256_d25 0.545031647263x, control 0.121044181287ms → trial 0.222086519003ms; 3/6 adverse cases.
  - Adverse block_1024x1024x256_d25: 0.545031647263x; latency +83.475584%; control 0.121044181287ms → trial 0.222086519003ms; trial raw line 1.
  - Adverse uniform_1024x1024x256_d50: 0.975521180693x; latency +2.509307%; control 0.580208420753ms → trial 0.5947676301ms; trial raw line 5.
  - Adverse uniform_2048x2048x512_d10: 0.998876727730x; latency +0.112454%; control 0.895923137665ms → trial 0.896930634975ms; trial raw line 6.
- tuning16: equal-case geomean 0.964443718751x; worst ft12_n256_shared_r8 0.484585636102x, control 0.0280671808869ms → trial 0.057919960469ms; 9/16 adverse cases.
  - Adverse ft01_n256_dense: 0.973458696114x; latency +2.726495%; control 0.577745258808ms → trial 0.59349745512ms; trial raw line 1.
  - Adverse ft03_n256_short: 0.822310246309x; latency +21.608603%; control 0.00863359961659ms → trial 0.0104991998523ms; trial raw line 3.
  - Adverse ft04_n512_short: 0.994458891961x; latency +0.557198%; control 0.0212416406721ms → trial 0.0213599987328ms; trial raw line 4.
  - Adverse ft05_n768_dense: 0.999801905353x; latency +0.019813%; control 0.256908923388ms → trial 0.256959825754ms; trial raw line 5.
  - Adverse ft08_n63_dense: 0.998016149781x; latency +0.198779%; control 0.0418463982642ms → trial 0.0419295802712ms; trial raw line 8.
  - Adverse ft12_n256_shared_r8: 0.484585636102x; latency +106.361874%; control 0.0280671808869ms → trial 0.057919960469ms; trial raw line 12.
  - Adverse ft13_n512_shared_r8: 0.998708399567x; latency +0.129327%; control 0.123718261719ms → trial 0.123878262937ms; trial raw line 13.
  - Adverse ft14_n512_prefix4_negative: 0.999175148024x; latency +0.082553%; control 0.124051056802ms → trial 0.124153465033ms; trial raw line 14.
  - Adverse ft15_n384_shared_duplicates: 0.998753495236x; latency +0.124806%; control 0.0717919394374ms → trial 0.0718815401196ms; trial raw line 15.

## Provenance and additional correctness gates

All four current candidate-source SHA values match same-label completion and run receipts. Each version has the same binary SHA across public6/tuning16. Recorded HIP_DEFINES/HIP_FLAGS equal s08 control. Every22-phase set is exact, every .exit is0, every log SHA matches its command receipt, and all configure/build source/build directory bindings were checked. Original raw evidence and current sources were rehashed unchanged after analysis.

The new sixth target is frontier_partial_validate, from validation/frontier_partial_validate.hip. Its configure/build/run triplet is verified for every version. Each partial log has exactly40 distinct expected static PASS records (36 partial-CTA shapes,4 ordered loss/overflow cases),12 same-address dynamic suites with8 individually reported frames each, and exactly one expected total marker. Each deep log independently has72 static PASS records,12 suites and96 dynamic frames. All reported error/tolerance values are finite and inside tolerance.

Launch-count boundary: shared stage3 run_case checks3 launches before printing1 static PASS record. Therefore partial40 records→120 launches plus96 dynamic=216; deep72 records→216 launches plus96 dynamic=312. These are not216 or312 separate static PASS lines.

Partial unique marker: FRONTIER_PARTIAL_VALIDATION_PASS static_cases=40 static_launches=120 dynamic_suites=12 dynamic_frames=96 total_checked_launches=216 original_stage3_separate=1 original_frontier324_separate=1 original_frontier312_separate=1

Deep unique marker: FRONTIER_DEEP_VALIDATION_PASS static_cases=72 static_launches=216 dynamic_suites=12 dynamic_frames=96 total_checked_launches=312 original_stage3_separate=1 original_frontier324_separate=1

Actual-ELF boundary: receipt SHA consistency alone is insufficient. Only actual copies listed below were locally read, checked for ELF magic and rehashed to the measured binary SHA; local actual-build flags were separately checked when available. Full ISA/source OFAT review is outside this recomputation.

- current_control: source 55363c42e20443d10f9149dcfa4ae9ca79e28146dcd4e721db1bb4cfdd1b64a0; measured binary 954932b1d57e59ba31606891d446ac8a1d496b76ceb88c89f6bb779aafffba07; local actual match: codegen-actual/precision_bench-current_control/precision_bench.actual.
  - Saved-copy provenance labels s03; exact S08 measured-binary SHA match True. This does not claim the copy was newly extracted during S08.
- numeric_long_stage_p8: source dad2f2ced0c0be8cb19e7cd569dd7237e245602e547137a01cfe05c75115fe90; measured binary 08f4a58e7bc3592cab3fdae7e4e0dd361f5529336a06b8875b12d9978558e600; local actual match: codegen-actual/precision_bench-numeric_long_stage_p8/precision_bench.actual.
  - Saved-copy provenance labels s03; exact S08 measured-binary SHA match True. This does not claim the copy was newly extracted during S08.
- vector4_dynamicLDS8k: source 8bfe466171b55108860954633932aa845ed5d878d6001a13cdd06cde62af7f7c; measured binary 5e4c18b66073d8c05415a3a4ea77e1413a366411c6d20793cf062e4760aa23ae; local actual match: codegen-actual/precision_bench-vector4_dynamicLDS8k/precision_bench.actual.
  - Saved-copy provenance labels s07; exact S08 measured-binary SHA match True. This does not claim the copy was newly extracted during S08.
- wavepair_exact_min64: source 78667e5319d77cda681fbae1a0c97abf7770d8ec1e734ef6ba1678a240ee945d; measured binary ba4ceaa5107b304cd196ef91e909ce35f73e851ab7f9d98f17053da21a3deef1; local actual match: codegen-actual/precision_bench-wavepair_exact_min64/precision_bench.actual.
  - Saved-copy provenance labels s08; exact S08 measured-binary SHA match True. This does not claim the copy was newly extracted during S08.

No dynamic LDS/cache/occupancy causality is assigned to gains or regressions; this audit cannot exclude LDS-related explanations or promote a final winner.

JSON SHA256: f33a77b4296b81e642b313f9f918ca7bd9f2e0c86071ceaa9b2a9c1d3a5219b4
Independent local audit script: /private/tmp/p2-independent-frontier-screen-s08.py; SHA256 8a6822c012ffd15305830cafa3fb018e9c21e2a9421c49aa096beb9013214b10
