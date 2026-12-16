"""Offline integrity, deterministic 6x200 log recomputation, ablation schema, and security checks for Problem 2 and repo."""
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import unittest

REPO_ROOT = Path(__file__).resolve().parent.parent
P2_ROOT = REPO_ROOT / "problems" / "p2-dynamic-spmm"
ANALYZE_SCRIPT = P2_ROOT / "evidence" / "benchmark_6x200" / "analyze_final.py"
REPRO_SCRIPT = P2_ROOT / "evidence" / "benchmark_6x200" / "run_6x200_repro.sh"


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


class P2IntegrityAndRecomputeTests(unittest.TestCase):
    def test_core_source_sha256_anchors(self):
        expected = {
            P2_ROOT / "src" / "solution_template.hip": "21c851e840d6554274b770af511badf783c2b57c1cfbc03cc0d6e52817fca667",
            P2_ROOT / "src" / "ns_spmm.h": "4408483f08a7f928b860cf7d72c9126ba8e6646aa555944fb514d5774262e51d",
            P2_ROOT / "src" / "test_spmm.hip": "55836285e19014db9b88190a81b72cb7b712f8646610637ec6b67e330d94c965",
        }
        for path, digest in expected.items():
            self.assertTrue(path.exists(), f"Missing P2 source file: {path}")
            self.assertEqual(sha256_file(path), digest, f"SHA256 mismatch on {path}")

    def test_validation_suites_and_docs_exist(self):
        suites = [
            "stage3_validate",
            "dynamic",
            "extended",
            "fused_mask_probe",
            "holdout",
            "heavy_tail_probe",
            "boundary_probe",
            "shape_probe",
            "adv_probe",
        ]
        for suite in suites:
            self.assertTrue((P2_ROOT / "validation" / f"{suite}.hip").exists(), f"Missing suite {suite}.hip")

        required_docs = [
            P2_ROOT / "README.md",
            P2_ROOT / "Makefile",
            P2_ROOT / "docs" / "technical-report.md",
            P2_ROOT / "docs" / "technical-report.pdf",
            P2_ROOT / "docs" / "counterexample-fp64-ablation.md",
            P2_ROOT / "docs" / "figures" / "p2_arch_dispatch.png",
            P2_ROOT / "docs" / "figures" / "p2_generalization.png",
            P2_ROOT / "docs" / "figures" / "p2_static6_perf.png",
            P2_ROOT / "docs" / "figures" / "p2_term_indep_asm.png",
            P2_ROOT / "docs" / "figures" / "p2_term_public_log.png",
        ]
        for path in required_docs:
            self.assertTrue(path.exists(), f"Missing P2 doc/asset: {path}")

    def test_scripts_executable_and_no_legacy_paths(self):
        legacy_dirs = ["1_" + "源代码", "2_" + "编译脚本", "5_" + "验证工具"]
        for script in [
            P2_ROOT / "scripts" / "run_all.sh",
            P2_ROOT / "scripts" / "verify.sh",
            REPRO_SCRIPT,
        ]:
            self.assertTrue(script.exists(), f"Missing P2 script: {script}")
            self.assertTrue(os.access(script, os.X_OK), f"Script not executable: {script}")
            text = script.read_text(encoding="utf-8")
            for legacy in legacy_dirs:
                self.assertNotIn(legacy, text, f"Legacy path {legacy} still present in {script}")

    def test_analyze_final_deterministic_recompute(self):
        proc = subprocess.run(
            [sys.executable, str(ANALYZE_SCRIPT), "--check"],
            cwd=str(REPO_ROOT),
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, f"analyze_final.py --check failed:\n{proc.stdout}\n{proc.stderr}")
        self.assertIn("ANALYZE_FINAL_RECOMPUTE_MATCH_OK", proc.stdout)

    def test_counterexample_ablation_jsons(self):
        ablation_dir = P2_ROOT / "evidence" / "counterexample_ablation"
        suites_json = json.loads((ablation_dir / "phase1_9suites.json").read_text(encoding="utf-8"))
        for ver in ["cand_targeted", "cand_global"]:
            self.assertIn(ver, suites_json)
            self.assertEqual(len(suites_json[ver]), 9)
            for suite_name, res in suites_json[ver].items():
                self.assertEqual(res["rc"], 0, f"{ver}/{suite_name} rc != 0")

        adv_json = json.loads((ablation_dir / "phase1_adv_isa.json").read_text(encoding="utf-8"))
        expected_passes = {"ctrl_21c851e8": 2, "cand_targeted": 5, "cand_global": 7}
        for ver, expected_pass_count in expected_passes.items():
            adv7 = adv_json[ver]["adv_7"]
            self.assertEqual(len(adv7), 7)
            actual = sum(1 for item in adv7.values() if item["passed"])
            self.assertEqual(actual, expected_pass_count, f"{ver} expected {expected_pass_count}/7, got {actual}/7")

        pub_json = json.loads((ablation_dir / "bench_public_4x200.json").read_text(encoding="utf-8"))
        self.assertAlmostEqual(pub_json["aggregates"]["cand_global"]["static6_total_delta_pct"], 8.069, places=2)
        gen_json = json.loads((ablation_dir / "bench_gen_3r.json").read_text(encoding="utf-8"))
        self.assertAlmostEqual(gen_json["shape_probe_64"]["aggregates"]["cand_global"]["total_delta_pct"], 56.171, places=2)


class RepositorySecurityRegressionTests(unittest.TestCase):
    def test_no_leaked_secrets_local_paths_or_pii(self):
        # Construct sensitive tokens without embedding literal raw values in source.
        sensitive_patterns = [
            "".join(["6e29", "8f07"]),
            ".".join(["220", "249", "115", "212"]),
            ".".join(["42", "228", "13", "143"]),
            "".join(["254238b9", "b1f042ba", "b6ec7b20", "9cff77b8"]),
            "".join(["account-", "15016876", "13687808"]),
            "".join(["scnu", "z0kitg"]),
            "".join(["zzhpc.", "scnet.cn", ":65051"]),
            "".join(["/Users/", "ren", "fate"]),
            "".join(["Instance", "Key"]),
            " ".join(["BEGIN", "RSA", "PRIVATE KEY"]),
            " ".join(["BEGIN", "OPENSSH", "PRIVATE KEY"]),
            "\u5f20\u88d4\u5947",
            "\u5434\u51ef\u946b",
        ]
        combined = re.compile("|".join(re.escape(p) for p in sensitive_patterns))
        text_exts = {".md", ".py", ".sh", ".hip", ".h", ".json", ".csv", ".log", ".yml", ".yaml", ".txt", ""}
        hits = []
        for path in REPO_ROOT.rglob("*"):
            if not path.is_file() or ".git" in path.parts:
                continue
            if path.suffix.lower() not in text_exts and path.name != "Makefile":
                continue
            content = path.read_text(encoding="utf-8", errors="ignore")
            found = combined.findall(content)
            if found:
                hits.append((path.relative_to(REPO_ROOT).as_posix(), sorted(set(found))))
        self.assertEqual(hits, [], f"Sensitive strings detected in repository: {hits}")


if __name__ == "__main__":
    unittest.main()
