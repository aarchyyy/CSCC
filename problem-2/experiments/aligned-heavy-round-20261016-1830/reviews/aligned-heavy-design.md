# Aligned clustered-heavy candidate: source audit only

Candidate: `candidates/aligned_heavy_fp64_s4.hip`, SHA256
`5ff08ee31e5640a296a51caddbfc6513c43f53c10c24baf8783cc0e6e1daa858`.
Control is frozen d429. This document contains reasoning, not GPU measurements.

## Actual code boundary

Only the aligned `128 <= N <= 256`, `N % 4 == 0`, B/C 16-byte-aligned host
branch changes its kernel and grid. Thirteen pre-existing device/host functions
are byte-identical to control, including all N>256 and nonaligned behavior.
The original wholewave float32 p4 arithmetic body is copied byte-for-byte into
`aligned_heavy_original_p4`; source-audit JSON records the comparison.

The new grid has one logical CTA per row, 64 lanes × 4 waves. Runtime heavy
selection is `degree >= 512 && int64_t(degree)*M >= 4*int64_t(nnz)`.
This measures the whole current CSR (`rp[M]-rp[0]`), so the selection changes
correctly after same-address input updates. No host read, pointer cache, shape
list, preprocessing, atomics, allocation, or second kernel is introduced.

Each selected heavy row owns four consecutive p segments, one per wave. Its
four independent B float4 loads preserve p4 load overlap within each segment.
Every product and accumulator is double. Segment sums and separate per-output
absolute sums are reduced through 16 KiB LDS. Wave zero writes the single row.
The average-degree condition prevents ordinary dense-uniform rows from being
split just because degree exceeds 512; clustered heavy rows still qualify.

Four consecutive ordinary rows are handled only by their leading logical CTA,
one wave per row; other ordinary-row CTAs exit uniformly. In a mixed group, the
leading CTA computes ordinary rows first, then, if its own row is heavy, all
four waves cooperate on that heavy row. Other heavy rows own separate CTAs.

## Numeric guard

For one output, let n be its row degree, A the exact sum of absolute products,
S the real sum, D the original-p double result, T the split double result,
u=2^-53, and gamma(n)=n*u/(1-n*u). Each finite float32 product is exact in
double (at most 48 significant bits; exponent range safely inside double).
Products and all n<=INT_MAX intermediate sums fit double without overflow.

For n>=512, the longest split summation path is ceil(n/4)+4 <= n. Thus both
`|D-S|` and `|T-S|` are bounded by gamma(n)*A. The measured positive magnitude
has the same depth bound, so `A <= measured_A/(1-gamma(n))`.
Consequently `|D-T| <= 2*gamma(n)*measured_A/(1-gamma(n))`.

The code uses `difference_bound = 4*DBL_EPS*n*measured_A` = 8*n*u*measured_A.
Since n*u < 2.4e-7, this is more than 3.99 times the above sufficient bound.
The conversion bound adds float unit roundoff times
`2*abs(T)+difference_bound`, plus `2^-149` for the two subnormal roundings.
Its acceptance threshold is 0.0005, half the public checker's 0.001 absolute
tolerance, also covering tiny floating evaluation error in the bound itself.
No assumption about whole-matrix reference max norm is needed.

The same inequality applies to S=2,4,8 contiguous segments at the present
n>=512 threshold: the longest split or positive-magnitude path is at most
ceil(n/S)+S <= n. Therefore both double-order errors remain bounded by
gamma(n)*A, independently of these three choices of S. This is a proof about
the numeric gate only; the implemented candidate uses S=4 exclusively. Changing
S would still require new indexing, ownership, barrier, resource, and runtime
validation, and is not authorized by this proof alone.

When the guard rejects a component, wave zero recomputes that component in
original CSR p order in double and casts once, exactly matching the intended
checker reference order. Other components keep their accepted split results.
Nonheavy rows retain original float32 arithmetic; they are not silently changed
to a different summation order or precision.

The negative control must replace only the `if` following the unique
`P2_ALIGNED_HEAVY_NUMERIC_GATE` marker; the source also contains the retained
old wide-path guard and that must remain untouched.

## Race, tail, and stream reasoning

- Grid x is exactly M; `rp[candidate_row+1]` is in range. Four-row-group tail
  accesses use size_t addition and are individually guarded by `short_row < size_t(M)`, including M near INT_MAX.
- Nonleading ordinary CTAs return uniformly before any barrier. Heavy CTAs
  have no lane-level return before publishing partials and the single barrier.
- Masked N lanes publish zeros and participate in that barrier. Only wave zero
  returns/writes afterward; no later barrier exists.
- Each ordinary row is written once by its group's leader. Each heavy row is
  excluded from ordinary work and written once by its own CTA.
- N is divisible by four and all dense rows start aligned, so `j < N` implies
  every float4 access is complete. Input columns may be unsorted or duplicated.
- Host launch uses the provided stream unchanged, as does every retained path.

## Costs and falsification gates

This is deliberately a first measured candidate, not a proposed promotion.
Every surviving CTA reserves 16 KiB LDS and the compiler may assign FP64-path
register resources to the ordinary path too. The logical CTA count is 4× the
old wholewave grid even when most CTAs exit early. Degree/average checks add
metadata operations. These costs can outweigh longtail improvement on short,
uniform, block, or small-M cases. Actual ISA must report registers, scratch,
LDS, scalar metadata instructions, and vector load layout.

The principal target is multiple adjacent heavy rows (approximately 617 terms
versus mean approximately 51), which the previous isolated >=1024 rule missed.
Real public longtail plus independent clustered inputs must improve stably;
an isolated-only synthetic win does not justify this mechanism. All ordinary
public shapes and newly explicit threshold/average/mixed/tail numeric cases
must be measured. A compile, numeric, race, stream, or broad performance failure
rejects this candidate without changing d429 or the sealed final ZIP.
