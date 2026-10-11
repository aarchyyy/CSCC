# Dense K-tile source review

Reviewed 2026-10-11: `candidates/dense_k_kernel.inc` and its inclusion in `dense_k_reuse.hip`.
This is an independent source audit only; no GPU correctness or performance conclusion follows.

## Correctness arguments that hold for legal CSR inputs

The host restricts this kernel to positive M/N, 128<=K<=4096, 128<=N<=256, N divisible by four, and aligned B/C. The grid uses ceiling division by 16 rows and 128 columns; therefore each CTA's `row0<M`, its `live` value is in [1,16], and the `size_t(M)-row0` subtraction does not underflow. All remaining M-tail lanes still participate in cooperative loads and barriers.

The reuse predicate uses the same fresh `rp[row0]`, `rp[row0+live]`, live and K for every thread in the CTA. Inputs are immutable during the invocation, so this branch is CTA-uniform. Returning output-tail lanes in the non-reuse branch cannot strand any CTA barrier; no thread in that branch encounters one. In the reuse branch, all threads reach both barriers in each K tile, regardless of valid output or row degree. The first barrier completes staging before consumption; the second prevents the next tile overwriting LDS while any row still reads it.

Each staged scalar has one owner because linear thread indices 0..511 cover the 2048 staging positions at stride 512. Missing final-K positions and final-N columns are explicitly zeroed. Every float4 read made by an output lane fits the N tile and global matrix because N and j are multiples of four. `c>=kb` and the preceding `c-kb<count` test bound the LDS K offset; K<=4096 makes this subtraction safe for valid nonnegative ci.

Each output keeps one cursor p and increments it exactly once per consumed term. Encountering a future column stops the row without skipping p. When the K cursor catches up, that same p is consumed. If a later column falls behind the current K tile, its B value is loaded globally and consumed at that original position. Hence unsorted columns and repeats retain p order. At the final K tile every valid column is less than `kb+count=K`, so the remaining cursor cannot get stuck on a future valid column. No dense reordering or partial sum reduction occurs.

Degree arithmetic uses signed 64 bits before multiplication. The CSR interval is bounded by legal int offsets, and `live*K` is bounded by 65536, so the 40% density comparison does not overflow. Dynamic patterns are reexamined each invocation; the kernel holds no persistent structure cache.

## A source-level alignment risk

The reviewed staging declaration was `__shared__ float dense[KT * NT]` and consumers cast its address to `const float4*`. Float4 accesses require a 16-byte aligned base in addition to the already-aligned element offsets. The source declaration should express that alignment explicitly, using an aligned declaration accepted by the target HIP compiler or a `float4` shared array. Relying solely on incidental linker placement is weaker than the existing B/C alignment gate.

This reviewer requested that change from the owner and did not edit the candidate. Verify the finalized source declaration and emitted LDS loads before qualification.

## Performance risks are real even when reuse is not selected

The fallback retains original p4 accumulation and logical B reads, but its launch geometry changes from 8 to 16 rows per CTA and from 256 to 512 threads. The dense kernel also carries 8192 bytes of static LDS even in the fallback branch. It therefore cannot be described as a performance-identical fallback. Public block/longtail inputs below the 40% CTA density guard still need full-cost comparison against 553.

The reuse branch loads all K tiles of B for the whole N tile. It does not skip unused K intervals, so metadata disorder can make a large fraction of those staged values unused and add global fallback traffic. A high CSR degree caused by duplicate columns also meets the guard but need not offer the assumed cross-row reuse. Every K tile has two CTA barriers; the longest consuming row delays all other rows. The new design does not guarantee that uniform B movement dominates those costs.

For a successful screen, inspect actual timed-binary resources (VGPR/SGPR, LDS, private/spill, thread group size) and compare all affected cases, not only uniform N256 d50. Use strict unsorted/repeated/mixed-row correctness gates and degree/density boundary cases before interpreting a speedup as a reusable mechanism.
