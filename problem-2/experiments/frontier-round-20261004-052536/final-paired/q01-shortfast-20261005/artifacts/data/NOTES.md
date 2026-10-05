# Frontier data frozen before candidate measurements

Sixteen tuning and twelve new holdout cases. Only generation, format/finite/CSR
validation and deterministic reference spot checks have been performed locally;
no GPU execution or latency access. Holdout is acceptance-only: freeze candidate,
all guards and the complete timing plan before executing any holdout candidate.
The deep-round 16 tuning plus 12 exposed holdouts are now regression data only.
The prior 28 cases are also regression data, never a new independent holdout.

Shared-R8 cases have identical entire ordered column-index sequences across each
group of up to eight rows, but independently generated weights for every row.
Duplicate cases share a deliberately unsorted repeated column sequence; do not
sort, deduplicate, reuse a neighbor's weights, or change fp32 p addition order.
Negative pairs preserve rp, values and B exactly, and preserve every row's first
four columns; each nonleader row changes only its fifth ci to a different valid
column. Full-row equality is necessary before cross-row dense-value reuse.
Incomplete R8 groups (M not divisible by eight) occur in tuning and holdout.

## Shared-B same-address dynamic plan for the validation author

Use ft13_n512_shared_r8 / ft14_n512_prefix4_negative, both M776/K1031/N512,
degree173, and exactly equal nnz/allocation capacity. Allocate rp/ci/values/B/C
once and keep every device address unchanged. On the caller's nondefault stream:

1. Upload the exact-match frame, distinct per-row weights and its B; poison C;
   call the candidate and check every element against that frame's original-p
   reference plus finite values and both output guards.
2. At the same addresses replace ci only with the fifth-column mismatch frame;
   keep rp/weights/B unchanged, poison C with another finite sentinel, call and
   verify. A guard based on cached structure or only four-column prefixes fails.
3. Restore exact ci, update every row's weights independently, update B values,
   poison C, call and verify; common column structure does not permit weight or
   output caching. Keep updates and compute ordered on the passed stream.
4. Change only the last CSR term of a nonleader row (different valid ci), keeping
   the entire earlier prefix identical; verify fallback correctness. Also probe
   equal-length rows where the ordered multiset differs only by a swap of two
   terms: sharing must never silently change p accumulation order.
5. Restore exact structure with new values, and repeat match/mismatch cycles.
   Separately use ft15_n384_shared_duplicates for duplicate/unsorted semantics.

The plan is data/reference guidance, not a GPU execution result. Measure the first
direct ns_spmm+streamwait after each update separately from event-instrumented
and same-frame repeated timings; H2D/poison outside the operator window, internal
guard/classification/reuse costs inside. Check each timed output. Re-run with
independent streams and B/C +4/+8/+12 byte offsets. Newly sealed fh09/fh10 are
not available as tuning or dynamic diagnostics before final selection freeze.

## Rebuild

Run `python3 scripts/generate_frontier_data.py --outdir NEW_EMPTY_DIRECTORY`.
The generator refuses to overwrite any populated directory. Binary format is
the frozen little-endian NS-SPMM v1 format. Standard library only; integer RNG
and bounded sampling are specified in scripts/data_common.py. Manifest records
actual CSR statistics, SHA and reference spots; no official scoring assumptions.
