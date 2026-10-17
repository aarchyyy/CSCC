# Independent no-LDS aligned-heavy two-segment wave candidate

Source: `candidates/aligned_heavy_fp64_s2_wave.hip`, SHA256
`86f236126db203c15f27d507e3c730154db0198c5923878fc7e09db5ed3a4afa`.
This is a separate candidate from unchanged s4 SHA `5ff08ee...`; no measured
claim is made here. Builder verifies the frozen d429 control before producing
one complete HIP source. No official, frozen, or s4 file is modified.

## Mechanism and retained boundaries

The original aligned N128..256 host grid remains exactly four rows per CTA,
one physical wave64 per row, one kernel on the caller's stream. Only that host
launch's kernel name changes. The runtime heavy predicate is unchanged from
s4: degree>=512 and degree*M>=4*nnz, using current device row pointers.
All 13 retained old functions are byte-identical to d429. Nonheavy rows call
a byte-identical copy of the original float32 p4 arithmetic body.

For a selected row, lane/32 selects one of two contiguous CSR segments. Each
32-lane subgroup covers all columns: lanes process a float4 at 4*(lane%32),
and an optional second float4 128 columns later. Thus N128..256 needs at most
eight double output accumulators per lane. Four B loads per float4 group are
issued before those terms accumulate. Unsorted and repeated column indices
remain valid; the CSR partition uses p positions rather than column values.

Both segment results are added through a width-64 xor32 shuffle. Each double
is copied bit-for-bit to uint64, shuffled as two uint32 halves, and copied back;
there is no float conversion. Every live wave lane executes every shuffle,
including lanes with invalid second float4. Only the low half-wave writes.
No shared memory, no CTA barrier, no extra CTAs, no extra launch, no atomics,
scratch allocation, host data read, or pointer cache is introduced.

## Numeric proof with shared magnitude

Let n be degree (512<=n<=INT_MAX), u=2^-53, and gamma(k)=k*u/(1-k*u).
Every finite float32 product is exact, normal, finite double. Sufficient
exponent headroom exists for all intermediate products and sums, including a
positive magnitude covering eight outputs: their worst-case exponent stays
below approximately 290, versus double's maximum exponent 1023.

Each output's split accumulation has depth at most ceil(n/2)+1<=n. The
original-p double reference also has depth<=n. For one output with exact
absolute sum A_q, `|D-T|<=2*gamma(n)*A_q`.

One common measured magnitude covers this lane's eight output columns. Four
absolute products are combined with a balanced two-level tree then added to
the running magnitude. At most two such additions happen per CSR term. Its
actual longest path is at most n+4; the more conservative D=4*n+4 suffices.
For n<=INT_MAX, D*u<=2^-20 and gamma(D)<1e-6. If A_all is the exact positive
sum, `A_q<=A_all<=measured_A/(1-gamma(D))`. Hence a sufficient difference bound
is `2*gamma(n)*measured_A/(1-gamma(D))`.

The implemented `4*DBL_EPS*n*measured_A` equals 8*n*u*measured_A. Its ratio to
that sufficient bound is `4*(1-n*u)*(1-gamma(D))`, greater than 3.99 over the
full supported integer range. Thus sharing one magnitude across eight outputs
does not require blindly scaling the coefficient by eight; it increases the
magnitude and the rejection frequency, not the true output error's depth.

The final guard includes both float32 output roundings:
`difference + 2^-24*(2*abs(T)+difference) + 2^-149 <= 0.0005`.
The threshold is half the public absolute tolerance, retaining a wide margin
for evaluating the positive bound expression in floating point. Rejected
components recompute original-p double and cast once, with no further shuffles
inside the per-output divergent decisions. Nonheavy arithmetic stays fp32.

The unique negative-control marker is
`P2_ALIGNED_HEAVY_WAVE_NUMERIC_GATE`. Replace only its immediately following
`if (bound <= 0.0005)` with `if (true)`, retaining the old wide-path guard.
Existing new stress patterns at the n/2 boundary are directly suitable for
two segments: a 2^100 cancellation pair and unit residual should distinguish
ungated split from original-p double.

## Tails, ownership, and risk

The wholewave row index uses the control's unsigned index/readfirstlane. Its
maximum M-tail index is M+3<=INT_MAX+3, representable in uint32 and size_t.
An invalid row returns as a whole wave before any shuffle. No lane in a heavy
wave returns early; optional-column branches and differing odd segment
lengths reconverge before the width-64 exchange. N is at least128 and divisible
by4, so every first float4 exists; optional second float4 validity is checked
independently. Only low-half lanes store, and each output is written once.

The unresolved cost is register pressure: eight double accumulators, one
double magnitude, p4 prefetches for two float4 groups, and numerical fallback
may lower occupancy or create spills. The compiler can assign those maximum
resources to ordinary rows too. Half-wave CSR metadata addresses differ, so
heavy metadata may not retain the control's scalar-load advantage. Two-way
split only halves the long dependency chain, unlike s4's four-way split.
Actual ISA resource/metadata inspection and measured public, numeric, dynamic,
stream, mixed, tail, threshold, and independent clustered gates remain needed.
