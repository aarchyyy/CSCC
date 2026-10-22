# 2026-10-18: next mechanism audit

The formal source remains d429c2634b07251ef19c70bd63a21531747ac7d10024f625937c112065b77acc. This audit did not connect remotely, execute GPU work, or change the formal source/package. The only new source is an isolated candidate.

## Candidate worth one bounded screen

`candidates/wave64_dual4_metadata_roll1.hip`, SHA256 `a2f226d77021663a298d236d27b62daa9d34a225da2ec2258dbf76093b46343d`, changes only `csr_wave64_scalar_dual4`. It retains readfirstlane, block(64,4), tile512, all dispatch conditions, current two float4 operands, and original per-output summation order. It primes one CSR weight/address, carries the next item through the loop, consumes the current dense vectors immediately, and drains the final item. Degree zero/one and INT_MAX index limits are guarded. No shared memory, partial sum, allocation, atomics, extra launch, host input reads, or input identity guard is added.

The new hypothesis is overlap between scalar CSR metadata for p+1 and the current p dense/FMA path. It is not a claim that source order forces that scheduling: a compiler may wait on next SMEM before issuing current VMEM and erase the overlap. Inspect the exact timed ELF before treating this as effective prefetch. Require that metadata still uses scalar loads/SGPR operands, no spill/private bytes appears, and waits/load placement in the steady-state loop actually differ usefully. If ISA is equivalent or wait serialization remains, stop this candidate instead of adding arbitrary prefetch depth.

The old `deep-round-20261003-103108/candidates/dual4_csrp2.hip` is Group32×Rows8 with two physical-wave rows and no readfirstlane. It batch-unrolls two metadata items, consumes both output groups for p0, then p1. `dual4_rollp2.hip` additionally retains dense operands for two items of the same output group. Their public50-iteration screens against the contemporaneous `dual4_p1` showed N512 uniform 0.9128× / 0.8468×, respectively (0.896777/0.982393 and 0.896777/1.059033 ms), so those designs should not be copied. They do not test the current scalarized metadata carry. These are historical screening ratios, not a statistically paired comparison against current d429.

The candidate's actual function body passed a serial CPU simulation of 480 cases at each of `-ffp-contract=off` and `fast`, 393216 logical thread calls each: all outputs bitwise equal to d429 and guards intact. Fake-HIP C++17 parsing passed. `reviews/local-metadata-check.json` records these checks; none is real HIP compilation, GPU correctness, emitted-ISA, occupancy or speed evidence.

First affected public cases are uniform_2048x2048x512_d10 and extreme_2048x2048x512_d1pct. The remaining public paths must stay equivalent and serve as controls. Expanded gates must include degree0/1/2/3, original-order cancellation, repeated/unsorted columns, N512/516/764/768/1028, M tail, changed buffers and streams. Only actual paired same-mode measurements, with correctness pre/post and a fresh holdout before promotion, can establish an improvement.

## Already tested: do not repeat

- `design-round-20261011/reviews/screens-strict.json` binds actual two-round ×200 public screens. CSR nontemporal loads GM0.9941×; N-tile phases GM0.8741× (N512 extreme0.7050×, uniform0.6281×). No basis for retrying these unchanged.
- `ordered_prefetch8` used cooperative 32-term metadata plus depth8 float4 register ring in the old aligned small kernel. Public block0.5499×, longtail0.5343×, uniformN2561.1590×, GM0.8360×. Reusing the ring or assuming p8 is generically beneficial is not justified.
- `dense_k_reuse` was the R16/KT16/NT128 LDS design with runtime density guard and preserved cursors. UniformN2560.5326×, longtail0.1668×, GM0.6632×. This is an actual tested design, not a missing experiment.
- Cooperative float4 metadata public GM1.0529× was accompanied by N512 uniform0.8809× and longtail0.9165×; its exposed tuning sorted/unsorted N256 also regressed. Current scalar CSR path already attacks metadata without those per-term shuffles.
- `20261004-mem-mechanism` global strided-row mapping and frontier R2/R4/R8, shared-B, wavepair have real negative evidence. The old strided vector4 probe reached block approximately0.54×. Changing row order is not a free load-balance fix.
- R3 aligned FP64 split4 achieved local longtail2.14× but roughly doubled block delay; split2 achieved only1.016× longtail with block0.802×. Reject these mechanisms unchanged. R3/R4/R5 middle-width dispatch changed geometry, had target wins but failed predeclared protection/auxiliary gates; further M-window tuning is not a new mechanism.

No second mechanism currently has comparably strong novelty plus cheap isolation. Prefer one scalar-metadata candidate and a clean stop if it fails over another large parameter sweep. Hardware-theoretical headroom remains unmeasured; repeated failed mechanisms establish limits of the tried designs, not the DCU peak.
