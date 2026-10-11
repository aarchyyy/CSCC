# ns-only matched qualification wrapper

Frozen wrapper: `validation/matched_bench.hip`, SHA256 `1dd99c6906ba47ba3c5b2ed09bdfbb83fb132b520956be229f129ad1789f0e9f`.
The original evaluator included through a main rename is unchanged: SHA256 `55836285e19014db9b88190a81b72cb7b712f8646610637ec6b67e330d94c965`.
The existing precision wrapper remains SHA256 `dad269c64c7b1d49dfd4436dddbb90d818f4feff2edcd9f8b751670285ab2153`.
Neither root research tools nor any solution source, official evaluator/header/CMake or input data was changed by this work.

## What this mode measures

Each supplied dataset is loaded with the unchanged `load_dataset` and first passes the unchanged `run_correct`. The wrapper then computes an independent copy of the unchanged `cpu_ref` for post-timing validation, allocates independent device inputs/output, and calls precisely `time_ms(launch_ns, ...)` from the frozen evaluator. That function performs five full `ns_spmm` warmups, device synchronization, two default-stream HIP events around `iters` full calls, event synchronization, and elapsed-time division by `iters`. The time includes whatever launches, guards, preprocessing or other work the particular `ns_spmm` invocation does within that event sequence.

The new main never calls `run_bench` or `launch_baseline`. The included renamed original main contains those functions but is not invoked. Avoiding the naive baseline removes its execution history and large repeated cost from this timing mode. It does not invent or estimate the naive latency.

This is a separate timing scope `matched_ns_only_event_v1`: output allocation also carries a fixed 16-byte offset. Candidate and control must use the same wrapper, data order, iteration count, device and balanced independent process schedule. Do not splice its values into old precision/public qualification panels or interpret absolute differences from that older history as a kernel effect.

## What is checked after timing

The independent C allocation has four guard floats (16 bytes) on each side, represented by distinct finite bit patterns. Its output body is filled with a quiet NaN bit pattern before any warmup. `d_C` starts 16 bytes after the HIP allocation base and is still float4 aligned. B remains an independent HIP allocation as in the original evaluator; neither pointer assumes a previous output value.

After the event-timed calls, the wrapper checks HIP launch error state and copies the entire guarded C allocation. Every output element and every CPU-reference element must be finite. Every guard must retain its exact bits. Among finite values, the global infinity error and norm are computed in double and compared with precisely the original `1e-3 + 1e-4 * ||C_ref||_inf` tolerance. A NaN cannot be hidden by the original evaluator's comparisons. Reference overflow is rejected too; this wrapper qualifies datasets with finite reference results.

Dirty C and guards test the warmed invocation sequence's coverage and adjacent output bounds. They do not prove that every individual identical-input invocation writes all outputs: the unchanged original timing function cannot insert a different dirty fill before each timed call without changing its mode. Separate dynamic/reused-buffer, cold-call, stream and offset gates remain necessary. Four-float guards also are not a memory sanitizer or proof against arbitrary distant out-of-bounds accesses.

## Output and build binding

The wrapper emits `MATCHED_MODE`, one strict `MATCHED_POSTCHECK` per dataset, and `PRECISION` rows only after that dataset passes all checks. The rows retain `file`, `iters`, `candidate_ms` and `gflops`; `baseline_ms` and `speedup` are JSON null, and `mode` names the independent scope. File names are JSON escaped. Existing `analyze_screens.py` uses only `candidate_ms` for paired ratios and accepts the null fields; its `TIMING_VERSION` and `SCREEN_PASS` markers must still come from the orchestration layer. The wrapper's own successful end marker is `MATCHED_ALL_DATASETS_PASSED`.

The parent should build a separate `matched_bench` target by substituting that target/source name in an experimental CMake copy, using the same official Release C++17 HIP flags as both comparison sides. Its receipt must retain original source, official executable and precision executable SHAs and add the matched executable SHA, wrapper SHA and flags. Baseline control and candidate source snapshots remain separate and exact. Reinspect the actual matched ELF if this target is the final timing object; a prior precision ELF's ISA is not automatically the matched binary's ISA.

Local C++17 parsing with temporary HIP declarations succeeded without diagnostics; the record is `matched-bench-syntax-local.json`. That only verifies syntax/type consistency. Actual target HIP compilation, GPU execution, end markers, matched binary resources and paired measurements are still the parent's qualification work. No dataset generator was run.
