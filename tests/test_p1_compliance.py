"""Offline compliance, AST contract, SHA256 manifest, and evidence verification for Problem 1."""
import ast
import hashlib
import json
import os
from pathlib import Path
import unittest

REPO_ROOT = Path(__file__).resolve().parent.parent
P1_ROOT = REPO_ROOT / "problems" / "p1-qwen-inference"
SUBMISSION_DIR = P1_ROOT / "submission"
EVIDENCE_DIR = P1_ROOT / "evidence"


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


class P1StructureAndContractTests(unittest.TestCase):
    def test_required_files_exist(self):
        required = [
            P1_ROOT / "README.md",
            P1_ROOT / "run.sh",
            P1_ROOT / "docs" / "technical-report.md",
            P1_ROOT / "docs" / "technical-report.pdf",
            P1_ROOT / "docs" / "figures" / "p1_arch_routing.png",
            P1_ROOT / "docs" / "figures" / "p1_evolution_bars.png",
            P1_ROOT / "docs" / "figures" / "p1_paired_profile.png",
            P1_ROOT / "docs" / "figures" / "p1_term_gates_summary.png",
            P1_ROOT / "docs" / "figures" / "p1_term_smoke_env.png",
            SUBMISSION_DIR / "submission.py",
            SUBMISSION_DIR / "candidate_support.py",
            SUBMISSION_DIR / "native_027.py",
            SUBMISSION_DIR / "rope_exact.py",
            SUBMISSION_DIR / "rope_exact.build.json",
            SUBMISSION_DIR / "rope_exact.so",
            SUBMISSION_DIR / "mlp_gemv.so",
            SUBMISSION_DIR / "smallwidth_qkv.py",
            SUBMISSION_DIR / "smallwidth_qkv.hip",
            SUBMISSION_DIR / "smallwidth_config.json",
            SUBMISSION_DIR / "logits_reduce.hip",
            SUBMISSION_DIR / "source-manifest.json",
            SUBMISSION_DIR / "kernels" / "build.sh",
            SUBMISSION_DIR / "kernels" / "build_mlp.sh",
            SUBMISSION_DIR / "kernels" / "rope_exact.hip",
            EVIDENCE_DIR / "manifest.json",
            EVIDENCE_DIR / "results_summary.csv",
            EVIDENCE_DIR / "ultimate_full3.json",
            EVIDENCE_DIR / "paired_ultimate.json",
            EVIDENCE_DIR / "smoke_verification.json",
        ]
        for path in required:
            self.assertTrue(path.exists(), f"Missing required P1 file: {path}")

    def test_no_forbidden_artifacts_in_p1(self):
        forbidden = [
            "**/eval", "**/eval/**",
            "**/data", "**/data/**",
            "**/models", "**/models/**",
            "**/*.bin", "**/*.safetensors", "**/*.zip", "**/*.pyc",
            "**/.git", "**/.git/**",
            "**/__pycache__", "**/.DS_Store", "**/._*",
        ]
        for pattern in forbidden:
            matches = list(P1_ROOT.glob(pattern))
            self.assertEqual(len(matches), 0, f"Forbidden artifact matched {pattern}: {matches}")

    def test_scripts_are_executable(self):
        for script in [
            P1_ROOT / "run.sh",
            SUBMISSION_DIR / "kernels" / "build.sh",
            SUBMISSION_DIR / "kernels" / "build_mlp.sh",
        ]:
            self.assertTrue(os.access(script, os.X_OK), f"Script is not executable: {script}")

    def test_run_sh_compliance_guards(self):
        content = (P1_ROOT / "run.sh").read_text(encoding="utf-8")
        for needle in [
            "CONTEST_CODE_DIR",
            "--formal",
            "--policy",
            "QUANTIZATION=none",
            "TOKEN_SEMANTICS=standard",
            "FAST_SDPA=0",
            "REPLAY_CHUNK=1",
        ]:
            self.assertIn(needle, content, f"run.sh missing compliance token: {needle}")

    def test_python_ast_contracts(self):
        sub_tree = ast.parse((SUBMISSION_DIR / "submission.py").read_text(encoding="utf-8"))
        sub_funcs = {n.name for n in ast.walk(sub_tree) if isinstance(n, ast.FunctionDef)}
        self.assertIn("create_runner", sub_funcs)

        native_src = (SUBMISSION_DIR / "native_027.py").read_text(encoding="utf-8")
        native_tree = ast.parse(native_src)
        methods = {n.name: n for n in ast.walk(native_tree) if isinstance(n, ast.FunctionDef)}
        classes = {n.name for n in ast.walk(native_tree) if isinstance(n, ast.ClassDef)}
        for sym in ["generate", "generate_batch", "require_finite_logits", "_generate_chunk", "_worker", "_run_batched_wave"]:
            self.assertIn(sym, methods)
        self.assertIn("PrefillGraphBank", classes)
        self.assertIn("ExactPrefixGraphPool", classes)

        gen_args = methods["generate"].args
        max_new_default = None
        for arg, default in zip(reversed(gen_args.args), reversed(gen_args.defaults)):
            if arg.arg == "max_new_tokens":
                max_new_default = ast.literal_eval(default)
        self.assertEqual(max_new_default, 256)

        cand_src = (SUBMISSION_DIR / "candidate_support.py").read_text(encoding="utf-8")
        cand_tree = ast.parse(cand_src)
        cand_funcs = {n.name for n in ast.walk(cand_tree) if isinstance(n, ast.FunctionDef)}
        cand_classes = {n.name for n in ast.walk(cand_tree) if isinstance(n, ast.ClassDef)}
        for sym in ["construct", "_active_ctx_for_thread", "patched_sdpa_forward", "patched_decoder_forward", "release_ctx"]:
            self.assertIn(sym, cand_funcs)
        self.assertIn("W8A16Linear", cand_classes)


class P1ManifestAndEvidenceTests(unittest.TestCase):
    def test_submission_source_manifest_17_entries(self):
        manifest = json.loads((SUBMISSION_DIR / "source-manifest.json").read_text(encoding="utf-8"))
        files = manifest["files"]
        self.assertEqual(len(files), 17)
        for rel_path, expected_hash in files.items():
            full_path = SUBMISSION_DIR / rel_path
            self.assertTrue(full_path.exists(), f"Missing submission file in manifest: {rel_path}")
            self.assertEqual(sha256_file(full_path), expected_hash, f"SHA256 mismatch: {rel_path}")

    def test_evidence_manifest_covers_all_p1_files(self):
        manifest = json.loads((EVIDENCE_DIR / "manifest.json").read_text(encoding="utf-8"))
        manifest_files = manifest["files"]
        actual_files = {
            p.relative_to(P1_ROOT).as_posix()
            for p in P1_ROOT.rglob("*")
            if p.is_file() and p.relative_to(P1_ROOT).as_posix() != "evidence/manifest.json"
        }
        self.assertEqual(set(manifest_files.keys()), actual_files)
        for rel_path, expected_hash in manifest_files.items():
            self.assertEqual(sha256_file(P1_ROOT / rel_path), expected_hash, f"Manifest hash mismatch: {rel_path}")

    def test_ultimate_full3_and_paired_metrics(self):
        full3 = json.loads((EVIDENCE_DIR / "ultimate_full3.json").read_text(encoding="utf-8"))
        self.assertEqual(full3["status"], "PASS")
        med = full3["performance_median"]
        self.assertAlmostEqual(med["ttft_ms"], 5.6389, places=3)
        self.assertAlmostEqual(med["tpot_ms"], 4.4487, places=3)
        self.assertAlmostEqual(med["prefill_tokens_per_sec"], 1862.06, places=1)
        self.assertAlmostEqual(med["decode_tokens_per_sec"], 1903.92, places=1)
        self.assertAlmostEqual(med["c_process_peak_allocated_mb"], 5916.64, places=1)
        self.assertEqual(len(full3["runs"]), 3)
        for run in full3["runs"]:
            corr = run["correctness"]
            self.assertEqual(corr["a_single"]["exact_match_rate"], 1.0)
            self.assertEqual(corr["a_batch"]["exact_match_rate"], 1.0)
            self.assertEqual(corr["c_longcontext"]["minimum_observed_position_match_rate"], 1.0)
            self.assertFalse(run["kv_cache_oom"])

        paired = json.loads((EVIDENCE_DIR / "paired_ultimate.json").read_text(encoding="utf-8"))
        self.assertAlmostEqual(paired["relative_changes"]["decode_speedup_ratio"], 7.6317, places=3)
        self.assertEqual(paired["alignment_summary"]["candidate_seq_eq_batch"], "10/10")
        self.assertEqual(paired["alignment_summary"]["candidate_4run_determinism"], "4/4")


if __name__ == "__main__":
    unittest.main()
