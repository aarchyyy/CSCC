# Problem 1 — `Qwen2.5-1.5B-Instruct` Inference Optimization on Hygon DCU (`v4.2`)

- **Frozen Runtime Submission**: [`run.sh`](run.sh) + [`submission/`](submission/) (18 runtime files + `source-manifest.json`, byte-identical to GPU-verified commit `11430e4` / frozen release ZIP)
- **Technical Report**: [`docs/technical-report.md`](docs/technical-report.md) · [`docs/technical-report.pdf`](docs/technical-report.pdf)
- **Evidence Bundle**: [`evidence/`](evidence/) ([`results_summary.csv`](evidence/results_summary.csv), [`manifest.json`](evidence/manifest.json), 13 final JSON/log artifacts, 4 historical references)

---

## 1. Performance Summary (`BW / gfx936`, DTK 25.04)

Test platform: Hygon DCU BW (`gfx936:sramecc+:xnack-`, 80 CUs @ 1.50 GHz, 64 GiB HBM2e, PyTorch 2.4.1, Transformers 4.46.3).

| Metric | Official Baseline (3-round median) | `v3 (70b0e6e)` | `v4.1 (da1a345)` | **`v4.2` (`ultimate_full3.json`)** | **vs Official Baseline** | `run.sh` Rebuild Smoke |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: |
| **Decode Batch Throughput** | 31.92 tok/s | 1,151.67 tok/s | 1,883.18 tok/s | **1,903.92 tok/s** | **59.64x (+5864.42%)** | 1,902.68 tok/s |
| **Prefill Throughput** | 319.55 tok/s | 1,431.82 tok/s | 1,856.28 tok/s | **1,862.06 tok/s** | **5.83x (+482.70%)** | 1,863.16 tok/s |
| **TTFT (Time to First Token)** | 32.8583 ms | 7.3333 ms | 5.6565 ms | **5.6389 ms** | **5.83x (−82.84%)** | 5.6356 ms |
| **TPOT (Time per Output Token)** | 31.4165 ms | 4.5760 ms | 4.4863 ms | **4.4487 ms** | **7.06x (−85.84%)** | 4.4482 ms |
| **Set C Peak Allocated VRAM** | 5,565.29 MiB | 5,905.39 MiB | 5,916.64 MiB | **5,916.64 MiB** (0 OOM) | Includes 16-slot pool | 5,916.64 MiB |

Same-model 8-round `ABBA BAAB` paired ablation against `13deb1b` ([`evidence/paired_ultimate.json`](evidence/paired_ultimate.json)):
- **TTFT**: `10.8377 -> 5.7867 ms` (`−46.61%`), **Prefill**: `968.85 -> 1,814.52 tok/s` (`1.873x`)
- **TPOT**: `7.4464 -> 4.6117 ms` (`−38.07%`), **Decode**: `241.61 -> 1,843.89 tok/s` (`7.632x`, batch wall `10.5956 -> 1.3884 s`)
- Self single/batch parity `10/10`, 4-round determinism `4/4`, alignment vs unpatched HuggingFace `M=1` `8/10` exact (mean position rate `88.91%`, min `21.09%`).

---

## 2. Three-Path Routing & Core Implementation Map

| Component | Symbol & Exact Location | Engineering Function |
| :--- | :--- | :--- |
| **Entry & Contract** | [`submission/submission.py:create_runner`](submission/submission.py), [`submission/candidate_support.py:construct`](submission/candidate_support.py#L401-L414) | Locks FP16 (`QUANTIZATION=none`), `TOKEN_SEMANTICS=standard`, `FAST_SDPA=0`, `REPLAY_CHUNK=1`; sanitizes env vars in [`run.sh`](run.sh). |
| **Track 1 (`input_len=1..64`)** | [`PrefillGraphBank`](submission/native_027.py#L460), [`_run_batched_wave`](submission/native_027.py#L1010) | Full HIP Graph prefill (`M=2..32` 0-ULP LDS `v_mmac`, `M=33..64` fused attn + Tensile MLP) + position-independent 2-head 16-slot batched decode (`B=1..16`). |
| **Track 2 (`65..257`)** | [`ExactPrefixGraph.eager_prefill_into_slot`](submission/native_027.py#L327) | Eager prefill directly into isolated 2-head KV slot (`14 MiB/slot`, `6.00x` smaller than legacy 12-head `84 MiB` cache) + static decode graph. |
| **Track 3 (`>257`, 8K–32.5K)** | [`_generate_chunk`](submission/native_027.py#L1454), [`require_finite_logits`](submission/native_027.py#L22) | `PREFILL_CHUNK_SIZE=1024` `DynamicCache` chunking, `SDPBackend.MATH`, `num_logits_to_keep=1`, immediate per-step `NaN`/`Inf` checks inside timed region. |
| **Custom HIP Kernels** | [`submission/smallwidth_qkv.hip`](submission/smallwidth_qkv.hip), [`submission/kernels/rope_exact.hip`](submission/kernels/rope_exact.hip), [`submission/logits_reduce.hip`](submission/logits_reduce.hip) | Coalesced-LDS XOR-swizzle `v_mmac` MLP (`L833,934,1152,1238`), 2-head QKV+RoPE+KV (`L450`), `o_proj_split4` (`L1413`), 56× fused `postgsu_add_rmsnorm_exact_1536_kernel` (`L1546`), `lm_head_lds_k128_lb3_kernel` (`L1658`, `1155.2 GB/s` equiv. weight BW in eager profile), UVA pinned host reduction (`logits_reduce.hip:69,99`). |
| **v4.2 Isolation & Portability** | [`ExactPrefixGraphPool._worker`](submission/native_027.py#L971), [`_active_ctx_for_thread`](submission/candidate_support.py#L33), [`SmallQKV`](submission/smallwidth_qkv.py#L28) | Per-lane `slot` isolation (`[4, 4, 4]` cross-thread pass), thread-local `_THREAD_CTX` patch isolation (`untagged_kv_heads: 24 -> 24 -> 24`), safe fallback + auto-JIT for `FUSED_QKV=0` or non-`gfx936` (`gfx906`/`926`/`928` cross-compiled). |

---

## 3. Compliance & Boundary Disclosures

- **Policy scope**: All 3-round evaluation passes (`A_single=10/10`, `A_batch=10/10`, Set C `min_position_match_rate=1.0`, `0 OOM`) were measured under `practice_policy.json` (`0.98`); the official `evaluation_policy.json` threshold remains `null`.
- **Architecture scope**: Real GPU timing and profiling were collected on Hygon `BW (gfx936)`. Non-`gfx936` targets (`gfx906`/`gfx926`/`gfx928`) passed cross-compilation and software-simulated fallback/auto-JIT checks on BW, without physical Z200/K100/Z100 timing runs.
- **Reserved disabled paths**: `W8A16Linear` ([`candidate_support.py:627`](submission/candidate_support.py#L627)) and `DECODE_B1_DPP` remain disabled by default and guarded against activation under official FP16 constraints.

---

## 4. Verification & Reproduction

```bash
# Offline structural, AST, SHA256 manifest, and evidence check (from repo root, no GPU needed)
python3 -m unittest tests.test_p1_compliance -v

# On Hygon DCU with official contest harness & Qwen2.5-1.5B-Instruct weights
export CONTEST_CODE_DIR=/path/to/official_contest_workspace/code
export MODEL_PATH=/path/to/Qwen2.5-1.5B-Instruct
cd problems/p1-qwen-inference
bash run.sh --formal --policy "$CONTEST_CODE_DIR/config/practice_policy.json"
```
