# Aligned float4 metadata and ordered depth-8 candidate review

2026-10-11. Both candidates are source experiments, not accepted replacements.
Control is SHA256 `55363c42e20443d10f9149dcfa4ae9ca79e28146dcd4e721db1bb4cfdd1b64a0`.
The formal source was checked against that hash after preparation and remains untouched.
No remote commands, Git operations, data generator or official file edits were performed by this reviewer.

## What is genuinely new

The control cooperates on CSR metadata only in `csr_coop_wide8`, the non-aligned or non-multiple-of-four wide fallback. Its aligned small path uses `float4` plus four-term preloads, and its aligned wide path uses two `float4` vectors plus one-term loads; both reread metadata per output lane.

The old deep-round cooperative shuffle/LDS experiments targeted scalar register tiles. Its wide `dual4_rollp2` and `dual4_csrp2` candidates changed two-term staging, not a 32-lane cooperative float4 metadata chunk.
The frontier `numeric_long_stage_p8_shortfast` candidate works only on the wide scalar path, selects a CTA-local isolated long row, stages raw operands across row slots in LDS, and synchronizes the whole CTA. It does not deepen the aligned small path's per-row register pipeline.
These records therefore do not constitute direct trials of the two mechanisms below. They do establish credible risks from extra exchange instructions, register pressure and short-row overhead.

## Candidate 1: `coop_float4.hip`

SHA256 `39739b6515364b524ce020bdfb79c16cd6bba929b9edb7b9f3f43fa55b6cb042`.

Only `csr_vector4_tile` and `csr_dual4_p1` are replaced. Each logical row's 32 lanes load one consecutive `ci` and `val` per 32-term chunk and broadcast each term with width-32 `__shfl`. The small path retains four independent dense vector loads before four ordered updates; the wide path retains its two dense vector loads before the corresponding ordered updates. Neither fallback, host dispatch, output layout nor launch geometry changes.

All metadata supplier lanes participate even when `j>=N`. An invalid M-tail row has `begin=end=0` and no output store. Output loads and stores are guarded separately from the shuffles. This is necessary because a lane without an output can supply a CSR term used by another lane. Two logical rows in a physical wave64 are kept separate by the explicit shuffle width of 32.

The intended benefit is fewer logical metadata loads per row/output tile, with dense accesses unchanged. Added `ds_bpermute`/shuffle instructions and loop control can outweigh that benefit, especially for short rows or tiny N. Nothing here assumes cache/HBM traffic actually decreases. Unsorted and repeated column indices retain their original p sequence and require no inspection or sorting.

## Candidate 2: `ordered_prefetch8.hip`

SHA256 `5fb3fdd5305800192f6e1fc3d8adcdb432691d1d5633cdf7ea48013cb9ba3200`.

Only the aligned small-N vector4 kernel changes. Each row uses its fresh device-side degree `end-begin>=128` to enter the new path; shorter rows execute the original p4 body. N/alignment dispatch, scalar fallback, wide dual4 and wide cooperative kernels remain unchanged.

The long path uses an eight-slot `float4` register ring, never partial sums. It primes terms p through p+7. For each output it requests the dense operand for p+8 before consuming the old slot for p, then replaces that slot. Its current 32-term metadata chunk is distributed across the 32 lanes; the next chunk's metadata is read before consuming the current chunk. On a chunk boundary the prefetched metadata becomes current and the ring already holds the next eight dense terms. This is a per-row ordered pipeline with no LDS, CTA barrier, extra kernel, allocation, atomics, preprocessing or structure cache.

The eight ring slots are referenced in an explicitly unrolled inner loop. This is intended to let the compiler scalarize the array into registers; no claim is made that it necessarily succeeds. The FMA sequence remains p, p+1, ... for each output. Prefetching future reads requires valid, immutable input buffers for the duration of the invocation, as does the existing API.

This candidate changes cooperative metadata and the B pipeline together as one long-row mechanism. A speedup cannot be attributed solely to one component. If attribution is needed, use candidate 1 as the metadata comparison, or prepare a separate ablation only after this mechanism shows promise. Its dynamic degree guard does not isolate static resources: the kernel's maximum VGPR allocation may slow the short-row branch too.

## Source-boundary review

- The original control SHA is asserted before source construction. The builder does not read or write dataset files.
- Row and dense addresses continue to use `size_t`. Metadata index additions occur only when guarded within the supplied CSR end bound.
- For the final partial chunk the ring consumes only `k+q<count`; future B reads require `future_index<count+next_count`. Nonexistent metadata lanes hold zero and their values do not create dense loads.
- Each shuffle source lane is in [0,31]. A crossing future index is at most seven positions into the next metadata chunk; the last partial chunk never emits a future load.
- Output-tail lanes execute all needed metadata exchanges but never dereference B/C out of bounds. Every valid output is overwritten, including empty rows through the original short-row branch.
- Both candidates keep the public ABI and caller stream and preserve each output's p accumulation sequence. This is a source argument, not a replacement for numerical gates or compiler verification.

`ordered-syntax-local.json` records successful C++17 parser checks using a temporary minimal HIP declaration stub. This checks syntax/type consistency only: it is not a real HIP build, GPU execution, shuffle validation or performance evidence.

## What actual timed-binary ISA must show

Extract the gfx906 object from the exact ELF used for timing, retain its SHA and build flags, and inspect both vector kernels against the actual control ELF.

For cooperative float4, count the changed metadata loads, dense load widths, `ds_bpermute` instructions, VMEM waits, SGPR/VGPR allocation, private/spill bytes and code size. Confirm that the small path still performs four dense preloads before the corresponding dependency chain, and the wide path still uses full float4 loads. A vector source cast alone does not establish emitted vector instructions.

For ordered prefetch, inspect the steady-state loop, not just the priming block. Verify pending slots became registers and private/spill bytes are zero. Determine whether next-chunk metadata loads and future B loads appear ahead of the current accumulator updates and whether `s_waitcnt` waits force them to complete too soon. The compiler may schedule the future load immediately before its own wait, or defer the next metadata load, erasing the intended overlap. If that occurs, report the source pipeline as unproven rather than calling it effective deep prefetch.

Record the maximum register allocation for the entire vector4 kernel, since its short branch uses that allocation too. No ISA count alone proves dynamic occupancy, bandwidth saturation or hidden memory latency.

## Qualification priorities and stopping rule

Screen the full public set with identical-mode paired control measurements; aligned block N256, uniform N256 and longtail N256 are affected by both candidates, while aligned N512 tests isolate candidate 1's dual4 change. The N40 misaligned public case is an unchanged-path control. Any large movement there is an environmental/harness concern requiring paired investigation.

Before promotion, the independent validation corpus should cover original-degree boundaries 127/128/129, chunk/ring boundaries near multiples of 8 and 32, M tails, N=4/12/124/128/132/252/256, unaligned fallbacks, empty/short/long rows in the same wave, repeated and unsorted columns, changing data on reused buffers, nondefault streams, and cancellation/overflow stress. This reviewer did not generate those data and does not claim they have run.

Use unchanged official 18/18 plus the established expanded gates, then balanced independent paired rounds and fresh holdouts. Stop these candidates if their intended path has no material repeatable benefit, or if register/shuffle/guard overhead produces a broad regression without a credible specialized win. A same-shape public-only gain or source-level prefetch narrative is insufficient for default promotion.

## Reproduction of source construction

`python3 problem-2/experiments/design-round-20261011/tools/build_ordered_candidates.py`

The builder emits both candidate sources, unified diffs and `ordered-candidates-manifest.json` under `candidates/`. It is not a dataset generator and performs no remote work.
