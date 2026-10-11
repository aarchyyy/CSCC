# Whole-wave scalar CSR plus guarded FP64 split composite

2026-10-11. Candidate `candidates/wave64_fp64_guarded.hip` is frozen as SHA256 `421258f87bd9b46d05bfad6c51b72f843cd5586d5c1485ee3549755f9b698144`.

Its base is `wave64_scalarcsr.hip`, SHA256 `a475a361e3721c8f3065fafc2075e31b7b242fe3448ecc6e28ba5e25e3ed2e5f`.
Its added helpers/kernel are copied byte for byte from `fp64_heavy_split.hip`, SHA256 `4005e8480b47d2e76f909759d181260cd81c12ec95a15f27c3aa1e74da6e1e43`.
The exact borrowed source region SHA256 is `3c25779dee5c6c4c5fd4f6338efa6bc9711b20fe99859b78e3c8fb5c6e722569`.
The adjacent `.manifest.json` binds these hashes and `.diff` records the changes against the Group64 candidate.

## Precise replacement boundary

The composite inserts `fp64_split_original_coop_row`, `fp64_split_select_owner` and `csr_fp64_heavy_wide8` inside the existing anonymous namespace. Only one preexisting launch line changes: `launch_coop_wide8` dispatches `csr_fp64_heavy_wide8<8>` instead of `csr_coop_wide8<8>`. Removing this insertion and reverting that single kernel symbol reproduces the complete Group64 source byte for byte; that equality was asserted during construction.

All Group64 host dispatch and aligned kernels remain unchanged. N>=128, N divisible by four, and both B/C aligned to 16 bytes still use block(64,4) whole-wave scalar CSR: vector4 p4 for N<=256 and dual4 p1 for N>256. Smaller aligned inputs retain the original small vector4 path. Small nonaligned/non-multiple-of-four inputs retain the original Regs2 p4 scalar path. Only wide inputs that fall through the aligned tests use the new FP64-capable kernel, with the existing block(32,8), tile256, grid and caller stream.

No formal 553 source, existing candidate, official source/header/CMake, root tool or dataset was modified. No Git or remote command was executed by this reviewer.

## Static tail, synchronization and ownership audit

For the wide scalar path, each CTA's eight row slots have valid `rp[row]`/`rp[row+1]` reads or zero begin/end for M tails. The CTA interval fast rejection uses `rp[min(row0+8,M)]-rp[row0]` uniformly, so all threads leave before the first barrier when splitting is impossible. Otherwise one lane per slot writes its length, including zero for invalid slots, and all 256 threads reach the first barrier. The maximum/second-maximum decision is CTA-uniform.

The selected owner has degree>=1024 and degree>=4*second degree. M-tail zero slots cannot be selected as a positive-degree owner. When splitting is rejected, each row group executes the original cooperative float32 helper and returns with no remaining barrier. When accepted, the other seven rows complete that same helper without returning from the kernel; all eight row slots then contribute disjoint contiguous segments of the owner's row. Width-32 shuffles stay within one full logical row group, even if two groups in a wave follow different normal-row work.

Every thread, including M and N tails, publishes partial sums and absolute magnitudes, then reaches the second barrier. Only after that barrier do nonowner slots return. The owner alone reduces and stores the exceptional row, so there is one writer per output. The owner has no subsequent CTA barrier, including its conditional sequential-double recomputation.

For N tails, each strided output j is guarded before B loads or C stores; unused accumulators publish zero safely. Metadata exchange participants do not return solely because they own no output. All dense addresses remain `size_t`; split interval arithmetic is computed in `size_t` before conversion to int. Legal CSR guarantees the resulting endpoints and `long_begin+maximum` are bounded by the row's int32 endpoint. No float4 cast is introduced in the nonaligned path. The shared arrays use naturally aligned int/double scalar access rather than reinterpreted float vectors.

All launch arguments, including `hipStream_t stream`, are retained. There is no extra kernel, scratch allocation, atomics, host CSR read or persistent pattern cache.

## Numerical boundary

The FP64 region is unchanged from the separately audited candidate, including its conservative error gate. Finite fp32 operands are converted to double before multiplication. Their products are representable exactly and remain within double's normal finite range; the partial additions and final eight-segment reduction still round in double and reorder additions.

The candidate does not assume this reordering is universally harmless. It estimates a conservative difference bound from absolute products and degree and includes both final fp32 rounding terms. Only outputs with bound<=0.0005 use the split result; the remaining outputs recompute the original CSR p order in double before conversion to float. This fallback is intended to match the official CPU reference's operation sequence, subject to actual compiler/denormal behavior and numerical gates. It does not make the aligned Group64 fp32 paths FP64 paths or provide a proof for arbitrary nonfinite inputs.

The composite therefore needs all established cancellation, overflow, repeated/unsorted-column and dynamic-buffer gates as a new complete source. A successful individual component gate is not automatically composite acceptance.

## Resource and performance risks

The wide scalar kernel declares 32 bytes of row lengths, 16384 bytes of double partials and 2048 bytes of double magnitudes, a source-level total of 18464 bytes before compiler layout. Every launch of this kernel pays its static LDS allocation, including CTAs that reject splitting. Per-lane FP64 accumulators and the recomputation path also increase registers and instructions. The guard's early return can avoid barriers but cannot restore the original kernel's static resource footprint.

The two Group64 aligned kernels remain separate kernels and do not declare that LDS. Nevertheless, their generated machine code must be checked in the actual composite timed ELF: source identity is not a substitute for exact binary resource/scheduling evidence. Extract SGPR/VGPR counts, fixed LDS, private/spill bytes, SMEM CSR instructions and FP64 arithmetic/guard code from that ELF.

The separate small cooperative candidate's global-mean degree guard is not mixed into this composite. The Group64 public/tuning screen justifies qualification but is not a fresh holdout result. The FP64 kernel can help isolated long rows, while clustered heavy rows, short rows, empty rows and recomputation-heavy values may pay extra costs. Full matched public, structure-diverse holdout and unchanged-path cases must be retained, including adverse values.

## Local syntax review

The composite passed the available C++17 parser with temporary HIP declarations and an identity macro for the target-only readfirstlane builtin; the source SHA and command are in `composite-syntax-local.json`. This is syntax/type checking only. It does not validate shuffle behavior, readfirstlane semantics, barriers, FP64 code generation or GPU execution. The source is now frozen for the parent's real HIP build and qualification.
