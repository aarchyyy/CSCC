# Dense byte-offset OFAT candidates

These candidates are local experimental copies. The promoted formal solution and the round control remain SHA256 `55363c42e20443d10f9149dcfa4ae9ca79e28146dcd4e721db1bb4cfdd1b64a0`. No remote command, HIP build, GPU test, or benchmark-data generator was run by this subagent.

## Scope and reproduction

Run `python3 candidates/generate_address32.py` from this round to reproduce the three candidates. The source generator checks the control SHA and refuses to replace differing existing candidates. `address32-manifest.json` records their hashes. The script generates source only; it does not generate evaluation inputs.

- `address32_small.hip`: enable Offset32 only for the original aligned small vector4+p4 path.
- `address32_wide.hip`: enable Offset32 only for the original aligned wide dual4+p1 path.
- `address32_both.hip`: enable both after the individual ablations are understood.

The two aligned kernels are templates with `Offset32=true/false`. False uses the original dense `size_t` element offset arithmetic. Both scalar kernels, their launch wrappers, the final scalar dispatch, and the fused stub are byte-identical to control. All floating accumulator update statements in the two aligned kernels are byte-identical in their original order. Grid, block, p-loop structure, prefetch width, vector widths, CSR reads, and stream arguments are unchanged.

The shape/alignment tests remain the original tests. Only the enabled aligned branch evaluates `dense_byte_offset_fits`; scalar inputs and the disabled aligned branch have no extra bound predicate. There is no per-row classification, additional launch, allocation, synchronization, or metadata preparation.

## Address arithmetic and proof

The host bound is `K >= 0 && uint64_t(K)*uint64_t(N) <= UINT32_MAX/4 && uint64_t(M)*uint64_t(N) <= UINT32_MAX/4`. M/N are already positive at this point. Both products fit uint64 because the parameters are int32. Matrices beyond the bound use the existing size_t kernel instantiation.

Offset32 computes `uint32_t(row)*uint32_t(N)` and shifts that unsigned result left by two for a dense-row byte offset. It adds `uint32_t(j)<<2` in uint32 and then adds the result to `char*` or `const char*`. This makes the scale operation explicitly 32-bit; expressing `float* + uint32_t(element_offset)` could allow the compiler to widen before scaling. The final machine pointer must still be 64-bit, so a 64-bit base-pointer addition remains necessary. Actual emitted multiply/shift width must be confirmed from GPU ISA.

For valid CSR, `0 <= ci[p] < K`. Every loaded column satisfies `0 <= j < N`. Therefore `ci[p]*N+j < K*N <= UINT32_MAX/4`, and shifting this element address by two cannot overflow uint32. The row offset and column offset are also individually within the same bound, so their byte addition cannot overflow. For stores, the same argument uses `row < M` and `row*N+j < M*N`. An inactive row returns before accessing CSR or dense memory. `valid1` still protects the second wide vector.

The existing aligned dispatch ensures both base addresses are aligned to 16 bytes, `N%4==0`, and every vector start j is divisible by four. Thus each float4 retains its alignment and all four components are within the dense row. The byte offset reproduces the exact original address. K=0 is safe for valid CSR because every CSR row is empty; no B load occurs. Negative K takes the original size_t instantiation. Invalid CSR indices remain outside the original contract and are not newly supported.

CSR rp/ci/val address expressions are untouched; the nnz extent is not covered by the dense-matrix bound and must not be truncated. Only B/C dense offsets are changed.

## Local validation and required remote gates

The source generator checked unchanged scalar code, wrappers/final dispatch, the number/location of enabled host guards, and exact aligned floating-update sequence. `address32-local-check.json` records additional arithmetic boundary checks and the current formal/control hashes. These are source/arithmetic checks, not a GPU correctness or speed result.

The parent should compile each OFAT in a separate build and compare generated true/false ISA against control. Expected evidence is replacement of the dense-index 64-bit multiplication/scaling work by 32-bit unsigned multiply/shift/add, without changing float4 loads, p-order floating operations, wave/block geometry, or adding spills. The false instantiations should be compared as well because template inlining/source regrouping may alter scheduling even when arithmetic is equivalent.

Run the current official 18 correctness cases, then available unchanged pressure/holdout inputs, especially empty/one-entry/short rows, small aligned N with a column tail, wide aligned N with the second vector inactive, and the existing cancellation/overflow pressure cases. The candidate makes no numeric transformation, but compiled code still needs validation. Verify large-bound fallback dispatch by arithmetic/host checks; allocating multi-gigabyte GPU arrays is unnecessary solely to exercise the host predicate.

Measure small and wide OFAT separately against freshly built control on the same GPU and input batch. Focus on uniform N256 and N512 and report repeated medians/variance as well as aggregate/holdout changes. A source-level reduction of integer width does not establish a speedup: the kernels may instead be limited by dense memory latency, and the host branch or codegen schedule could offset any saving. Only consider the combined variant after both isolated changes clear the current correctness and no-regression gates. Formal promotion belongs to the parent after those results.
