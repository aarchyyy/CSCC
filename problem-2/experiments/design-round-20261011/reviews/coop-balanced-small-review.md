# Small aligned cooperative CSR with a fresh row-balance guard

2026-10-11. Source frozen as `candidates/coop_balanced_small.hip`, SHA256 `d18cf85ac30de9f155266908ed99b7145fb9e955d2789a8f7b51e1260801a42d`.
The builder asserts control SHA `55363c42e20443d10f9149dcfa4ae9ca79e28146dcd4e721db1bb4cfdd1b64a0` and the screened cooperative source SHA before constructing the new candidate. It creates source only, refuses to overwrite a differing candidate, and does not generate data.

## Why this guard is a useful next experiment

The first two-round public screen showed small aligned cooperative CSR gains on block N256 (1.07767x) and uniform N256 (1.23008x), but a loss on longtail N256 (0.91653x). Its wide uniform N512 loss (0.88090x) came from the separate dual4 cooperative rewrite. These are screening observations, not acceptance evidence or a claim that the exact cause is proven. The unchanged N40 path also had timing variation, so its apparent speedup is not credited to this mechanism.

This candidate restores the wide dual4 kernel byte for byte from 553 and applies cooperation only to current small aligned rows whose fresh degree satisfies both:

- `degree>=128`;
- `uint64_t(degree)*uint64_t(M) <= 4*uint64_t(rp[M])`.

With ordinary zero-based CSR, the second condition means degree is at most four times the current matrix's mean degree. It expresses an input-structure heuristic rather than an exact public shape, a fixed longest-row degree, or a case identity. It tends to retain long balanced rows and exclude rare rows far above the global mean. No performance guarantee follows from the ratio, and clustered or multimodal rows can still be imperfectly classified.

The guard uses the current invocation's device row lengths and total CSR endpoint. It does not cache nnz, inspect CSR on the host, divide, add a classification pass, allocate storage, add a second kernel or use LDS. The threshold was selected before fresh holdout acceptance; if this guard is changed after inspecting a holdout, a new unexposed holdout is required.

## What changes and what is restored

Only the small aligned vector4 kernel changes. Selected rows run precisely the screened small cooperative p4 body; the 32 lanes jointly fetch successive metadata chunks and use width-32 broadcasts, with four dense vector loads before ordered FMA updates. Other rows execute the original 553 p4/remaining-term accumulation body. Both preserve each output's original p sequence.

The builder asserts byte identity for the wide aligned dual4 kernel, the wide scalar cooperative kernel, the small scalar fallback kernel and all host launch/dispatch functions. Grid geometry, stream and ABI remain unchanged. The original unguarded `coop_float4` and `ordered_prefetch8` sources are not modified.

## Correctness and arithmetic boundaries

All M-tail rows receive `begin=end=0`; their degree does not select cooperation, and they do not store an output. Output-tail lanes in a selected valid row still execute the cooperative helper to supply metadata and shuffles; their B/C accesses stay guarded. A selected/nonselected difference across the two half waves does not create a CTA barrier mismatch: there is no barrier, and the broadcast width is 32 within one row's group.

M is positive when the kernel is launched, and legal CSR degrees/offsets are nonnegative int32. Thus `degree*M` is below 2^62 and `4*rp[M]` is below 2^33; their explicitly unsigned 64-bit arithmetic cannot overflow. `rp[M]` is a required endpoint of the existing M+1 pointer array, so the extra access is in bounds. All B/C addressing remains `size_t` and under the original alignment/N divisibility guarantees. If a nonstandard CSR starts at a nonzero offset, the endpoint overestimates active nnz for this heuristic; both selected paths remain mathematically correct, but its interpretation as mean degree assumes zero-based CSR.

## Costs and evidence still needed

Source-level short circuiting requests the extra `rp[M]` read only when degree>=128. The compiler may hoist that uniform address load. Actual ISA must show its issue/wait placement and whether the endpoint is loaded through SMEM or VMEM; a source expression cannot establish one access per physical wave, actual cache traffic or its latency cost. Per-lane row/end reads and the degree comparison are additional work for output-tail and short-row branches compared with the original early return.

The new 64-bit multiply/compare and possible extra scalar waits cost instructions. Register/resource allocation is the maximum of both branches, so excluding longtail rows dynamically does not prove their original occupancy is restored. The helper is inlined and includes shuffle instructions; inspect the exact timed ELF for register counts, private/spill size, dense load width, exchange instructions and guard overhead. In particular, cooperation may still regress low-N or tail-heavy balanced matrices even with long rows.

The candidate passed a local C++17 parser check with temporary HIP declarations, recorded in `coop-balanced-small-syntax-local.json`. This is not a real HIP build, execution, shuffle validation or speed result. Before promotion it needs the unchanged official tests, expanded dynamic/stream/offset/numerical gates, fresh paired public runs and unexposed structure-diverse holdouts. Include row degree 127/128/129 and degrees straddling four times the actual mean, mixed selected/nonselected rows sharing a wave, M/N tails, unsorted/repeated columns and fresh calls that change the CSR endpoint on reused buffers. No new data were generated by this reviewer.
