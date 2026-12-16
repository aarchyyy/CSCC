# Problem 2 — Zero-Sync Dynamic SpMM (`ns_spmm`) on Hygon DCU (`21c851e8`)

- **Frozen Source**: [`src/solution_template.hip`](src/solution_template.hip) (1,983 lines, SHA256 `21c851e840d6554274b770af511badf783c2b57c1cfbc03cc0d6e52817fca667`), [`src/ns_spmm.h`](src/ns_spmm.h), [`src/test_spmm.hip`](src/test_spmm.hip)
- **Technical Report & Ablation Study**: [`docs/technical-report.md`](docs/technical-report.md) · [`docs/technical-report.pdf`](docs/technical-report.pdf) · [`docs/counterexample-fp64-ablation.md`](docs/counterexample-fp64-ablation.md)
- **Evidence & Repro Scripts**: [`evidence/`](evidence/) ([`results_summary.csv`](evidence/results_summary.csv), [`final_summary_20261118.json`](evidence/final_summary_20261118.json), [`benchmark_6x200/`](evidence/benchmark_6x200/), 299 raw BW logs in [`evidence/results/`](evidence/results/))

---

## 1. Benchmark Summary (`BW / gfx936`, DTK 25.04)

Evaluated on idle Hygon DCU BW (`gfx936`, 80 CUs, Wavefront=64) via 6-round × 200-iteration alternating independent-process GPU Event timing ([`evidence/final_summary_20261118.json`](evidence/final_summary_20261118.json)) and official 50-iteration [`scripts/run_all.sh`](scripts/run_all.sh) ([`evidence/results/public.log`](evidence/results/public.log)):

| Case | Shape (`M × K × N`, Density) | BW Naive (`public.log`) | `724010a9` (11-12) | **`21c851e8` (Final)** | **vs `724010a9`** | **vs BW Naive** | Effective Throughput |
| :--- | :--- | ---: | ---: | ---: | ---: | ---: | ---: |
| `block_1024x1024x256_d25` | `1024×1024×256` (25.51%) | 863 us | 62.89 us | **42.01 us** | **1.4969x** | **20.51x** | 3,260.10 GFLOP/s |
| `extreme_2048x2048x512_d1pct` | `2048×2048×512` (1.00%) | 143 us | 21.18 us | **20.01 us** | **1.0588x** | **7.13x** | 2,146.70 GFLOP/s |
| `longtail_1024x1024x256_d5` | `1024×1024×256` (5.00%) | 1,612 us | 27.09 us | **23.15 us** | **1.1702x** | **69.45x** | 1,159.44 GFLOP/s |
| `misaligned_250x130x40_d30` | `250×130×40` (30.00%) | 27 us | 9.36 us | **6.08 us** | **1.5396x** | **4.38x** | 128.28 GFLOP/s |
| `uniform_1024x1024x256_d50` | `1024×1024×256` (50.00%) | 1,343 us | 109.20 us | **110.23 us** | 0.9906x | **12.17x** | 2,435.15 GFLOP/s |
| `uniform_2048x2048x512_d10` | `2048×2048×512` (10.00%) | 1,219 us | 163.86 us | **153.68 us** | **1.0662x** | **7.94x** | 2,794.75 GFLOP/s |
| **Static 6 Total / Geomean** | — | **5.207 ms** | **393.59 us** | **355.17 us** (`0.355 ms`) | **GM 1.2020x** | **GM 12.75x** (`14.66x` sum) | — |

- **Dynamic 8 Frames (`frame_00..07`)**: `54.06 -> 52.05 us` (**8/8** faster, GM **`1.0385x`**); 14 public cases combined GM **`1.1057x`**.
- **Self-Constructed Generalization**: `Holdout-12` GM **`1.7943x`** (`9/12 >= 1.00x`, up to `6.1467x` on `holdout_N512_P3`); `Shape-64` GM **`2.0170x`** (`64/64 PASS`, `62/64 >= 1.00x`, up to `4.7002x`).
- **Correctness & ISA Gates**: `18/18` official correctness PASS + `9/9` independent validation suites PASS; 30 compiled kernel instances on both `gfx936` and `gfx906` achieve **`max_vgpr_spill=0`**, **`max_private_segment_bytes=0`**, `max_sgpr_lane_spill=6`.

---

## 2. Core Microarchitecture & Engineering Tradeoff

- **Zero Host-Device Sync & Host Chunking** ([`ns_spmm`](src/solution_template.hip#L1794), [`ns_spmm_chunk`](src/solution_template.hip#L1695), [`ns_spmm_fused_mask`](src/solution_template.hip#L1963)): No cross-call structure caching; slices `M > MAX_M_CHUNK (1 << 24)` sequentially on the caller `hipStream_t` (validated on `M = 2^28, N = K = 1`), and uses `size_t` word indexing in fused-mask kernels to prevent signed `K > INT_MAX - 31` overflow.
- **3-Tier Compile-Time Addressing & Uniformity Preservation** ([`dense_f4_ptr<AddrMode>`](src/solution_template.hip#L527-L540), [`vector4_fast_p4`](src/solution_template.hip#L542-L607)): Dispatches `pow2` shift (`Mode=2`), 32-bit byte-stride (`Mode=1`), or 64-bit safe fallback (`Mode=0`). Top-level single-row control flow + merged heavy-row branch keep LLVM `SIAnnotateControlFlow` emitting **`2 × s_load_dwordx16`** scalar bursts and hold `csr_large_final<AddrMode, false>` at **47 VGPR / 80 SGPR** (`<= 48` VGPR occupancy step = 5 waves/SIMD = 20 waves/CU).
- **Single-Kernel Tri-Modal `csr_large_final`** ([`L1392–L1574`](src/solution_template.hip#L1392-L1574)) + Range-Specialized Kernels: Auto-selects between Dual-4 BSR K-split (`block_1024`: `42.01 us`, 1/4 `B`-load traffic), 8-Wave `FP64` heavy-row tree reduction (`longtail_1024`: `23.15 us`, `0.000000e+00` error), and uniform `s_load_dwordx16` + `store_nt` streaming, alongside dedicated kernels for `N <= 64`, `256 < M < 640`, `M <= 256`, `N >= 512`, and `FP64` unaligned scalar fallback (`csr_wave64_scalar_tile2`, [`L1587–L1664`](src/solution_template.hip#L1587-L1664)).
- **Post-Freeze Adversarial FP64 vs Occupancy Ablation** ([`docs/counterexample-fp64-ablation.md`](docs/counterexample-fp64-ablation.md)): Controlled 3-way hardware study (`ctrl_21c851e8` vs `cand_targeted` vs `cand_global`) proved that generalizing `FP64` accumulation with magnitude error guards raises adversarial pass rate from `2/7` to `7/7`, but inflates `csr_large_final` from `47 -> 113 VGPR` (`+42.78%` latency on `block_1024`, `+56.17%` total on `Shape-64`), explicitly documenting why the high-occupancy fast path retains `FP32` accumulation on light aligned rows while isolating extreme boundaries in [`evidence/adversarial_boundaries/`](evidence/adversarial_boundaries/).

---

## 3. Build, Verification & Offline Recompute

```bash
# 1. Offline verification (no DCU needed): recompute final_summary_20261118.json from 299 raw logs
bash problems/p2-dynamic-spmm/evidence/benchmark_6x200/run_6x200_repro.sh --recompute-only
python3 -m unittest tests.test_p2_integrity -v

# 2. On Hygon DCU: standalone build, 9 independent suites, and 18-case public benchmark
cd problems/p2-dynamic-spmm
make clean && make
HIPCC=hipcc bash scripts/verify.sh
DATA_DIR=/path/to/public_datasets HIPCC=hipcc bash scripts/run_all.sh
```

## 4. Source SHA256 Anchors

- `src/solution_template.hip`: `21c851e840d6554274b770af511badf783c2b57c1cfbc03cc0d6e52817fca667`
- `src/ns_spmm.h`: `4408483f08a7f928b860cf7d72c9126ba8e6646aa555944fb514d5774262e51d`
- `src/test_spmm.hip`: `55836285e19014db9b88190a81b72cb7b712f8646610637ec6b67e330d94c965`
