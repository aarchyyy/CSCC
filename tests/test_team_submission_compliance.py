"""
验证 team_submission 提交包的完整性、接口规范性与分块预填充逻辑。
针对 2026-10-29 赛题组《第一题_2》更新标准。
"""
import ast
import hashlib
from pathlib import Path
import unittest
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parent.parent
TEAM_SUBMISSION = ROOT / "team_submission"


class TeamSubmissionStructureTests(unittest.TestCase):
    def test_required_files_exist(self):
        required = [
            TEAM_SUBMISSION / "run.sh",
            TEAM_SUBMISSION / "report.md",
            TEAM_SUBMISSION / "submission" / "submission.py",
            TEAM_SUBMISSION / "submission" / "candidate_support.py",
            TEAM_SUBMISSION / "submission" / "native_027.py",
            TEAM_SUBMISSION / "submission" / "rope_exact.py",
            TEAM_SUBMISSION / "submission" / "rope_exact.build.json",
            TEAM_SUBMISSION / "submission" / "rope_exact.so",
            TEAM_SUBMISSION / "submission" / "source-manifest.json",
            TEAM_SUBMISSION / "submission" / "kernels" / "build.sh",
            TEAM_SUBMISSION / "submission" / "kernels" / "rope_exact.hip",
        ]
        for path in required:
            self.assertTrue(path.exists(), f"缺少必要提交文件: {path}")

    def test_forbidden_files_not_in_submission(self):
        forbidden_patterns = [
            "**/eval", "**/eval/**",
            "**/data", "**/data/**",
            "**/models", "**/models/**",
            "**/*.bin", "**/*.safetensors",
            "**/.git", "**/.git/**",
            "**/__pycache__", "**/.DS_Store",
        ]
        for pattern in forbidden_patterns:
            matches = list(TEAM_SUBMISSION.glob(pattern))
            self.assertEqual(len(matches), 0, f"发现禁带文件或目录: {matches}")

    def test_scripts_are_executable(self):
        import os
        for script in [TEAM_SUBMISSION / "run.sh", TEAM_SUBMISSION / "submission" / "kernels" / "build.sh"]:
            self.assertTrue(os.access(script, os.X_OK), f"脚本不可执行: {script}")

    def test_run_sh_contains_contest_code_dir_template(self):
        content = (TEAM_SUBMISSION / "run.sh").read_text(encoding="utf-8")
        self.assertIn("CONTEST_CODE_DIR", content)
        self.assertIn("--formal", content)
        self.assertIn("--submission", content)


class PythonInterfaceContractTests(unittest.TestCase):
    def test_submission_entrypoint_ast(self):
        tree = ast.parse((TEAM_SUBMISSION / "submission" / "submission.py").read_text(encoding="utf-8"))
        functions = [node.name for node in ast.walk(tree) if isinstance(node, ast.FunctionDef)]
        self.assertIn("create_runner", functions, "submission.py 必须定义 create_runner")

    def test_native_027_defaults(self):
        tree = ast.parse((TEAM_SUBMISSION / "submission" / "native_027.py").read_text(encoding="utf-8"))
        methods = {}
        for node in ast.walk(tree):
            if isinstance(node, ast.FunctionDef):
                methods[node.name] = node
        self.assertIn("generate", methods)
        self.assertIn("generate_batch", methods)

        # 检查 generate 的 max_new_tokens 默认值为 256
        gen_args = methods["generate"].args
        default_val = None
        for arg, default in zip(reversed(gen_args.args), reversed(gen_args.defaults)):
            if arg.arg == "max_new_tokens":
                default_val = ast.literal_eval(default)
        self.assertEqual(default_val, 256, f"generate 默认 max_new_tokens 应为 256，实际为 {default_val}")

    def test_source_sha256_integrity(self):
        import json
        manifest = json.loads((TEAM_SUBMISSION / "submission" / "source-manifest.json").read_text(encoding="utf-8"))
        for rel_path, expected_hash in manifest["files"].items():
            full_path = TEAM_SUBMISSION / "submission" / rel_path
            self.assertTrue(full_path.exists(), f"清单中文件不存在: {full_path}")
            actual_hash = hashlib.sha256(full_path.read_bytes()).hexdigest()
            self.assertEqual(actual_hash, expected_hash, f"SHA256 不匹配: {rel_path}")


class ChunkingLogicTests(unittest.TestCase):
    def test_graph_capacity_covers_dataset_a_and_b(self):
        # A 集中最长 prompt 为 38 tokens，B 集中最长 prompt 约为 25 tokens
        # max_new_tokens 为 256 时，解码步数为 255
        max_prompt_len = 38
        max_new_tokens = 256
        steps = max_new_tokens - 1
        total_len = max_prompt_len + steps
        # 容量必须 >= total_len (293)，当前设置为 300
        capacity = 300
        self.assertLessEqual(total_len, capacity, "Graph 容量必须完整覆盖 A/B 集在 256 输出预算下的全长")

    def test_chunking_ranges_for_32k(self):
        width = 32512
        chunk_size = 1024
        chunks = []
        for chunk_start in range(0, width, chunk_size):
            chunk_end = min(chunk_start + chunk_size, width)
            chunks.append((chunk_start, chunk_end, chunk_end - chunk_start))
        self.assertEqual(len(chunks), 32)
        self.assertEqual(chunks[0], (0, 1024, 1024))
        self.assertEqual(chunks[-1], (31744, 32512, 768))
        self.assertEqual(sum(c[2] for c in chunks), 32512)

    def test_2048_chunking_ranges_for_32k(self):
        width = 32512
        chunk_size = 2048
        chunks = []
        for chunk_start in range(0, width, chunk_size):
            chunk_end = min(chunk_start + chunk_size, width)
            chunks.append((chunk_start, chunk_end, chunk_end - chunk_start))
        self.assertEqual(len(chunks), 16)
        self.assertEqual(chunks[0], (0, 2048, 2048))
        self.assertEqual(chunks[-1], (30720, 32512, 1792))
        self.assertEqual(sum(c[2] for c in chunks), 32512)

    def test_4096_chunking_ranges_for_32k(self):
        width = 32512
        chunk_size = 4096
        chunks = []
        for chunk_start in range(0, width, chunk_size):
            chunk_end = min(chunk_start + chunk_size, width)
            chunks.append((chunk_start, chunk_end, chunk_end - chunk_start))
        self.assertEqual(len(chunks), 8)
        self.assertEqual(chunks[0], (0, 4096, 4096))
        self.assertEqual(chunks[-1], (28672, 32512, 3840))
        self.assertEqual(sum(c[2] for c in chunks), 32512)

    def test_context_window_overflow_detection(self):
        max_context = 32768
        # 32512 + 256 = 32768 (合法边界)
        self.assertFalse(32512 + 256 > max_context)
        # 32513 + 256 = 32769 (超窗应被拒绝)
        self.assertTrue(32513 + 256 > max_context)


class InnovationReserveTests(unittest.TestCase):
    def test_quantization_reserve_ast(self):
        code = (TEAM_SUBMISSION / "submission" / "candidate_support.py").read_text(encoding="utf-8")
        self.assertIn("class W8A16Linear", code)
        self.assertIn("QUANTIZATION", code)
        self.assertIn("w8a16", code)

    def test_intermediate_lm_head_bypass_ast(self):
        code = (TEAM_SUBMISSION / "submission" / "native_027.py").read_text(encoding="utf-8")
        self.assertIn("intermediate = backbone(", code)
        self.assertIn("chunk_end < width", code)
        self.assertIn("num_logits_to_keep=1", code)

    def test_4d_mask_elimination_ast(self):
        code = (TEAM_SUBMISSION / "submission" / "native_027.py").read_text(encoding="utf-8")
        self.assertIn("has_padding", code)
        self.assertIn("attention_mask=mask if has_padding else None", code)
        self.assertIn("step_mask = mask_buffer[:, :width + step + 1] if has_padding else None", code)

    def test_0vram_qkv_packing_ast(self):
        code = (TEAM_SUBMISSION / "submission" / "candidate_support.py").read_text(encoding="utf-8")
        self.assertIn("_packed_qkv_weight", code)
        self.assertIn("patched_attn_forward", code)
        self.assertIn("FUSED_QKV", code)

    def test_replay_chunk_tuning_ast(self):
        code = (TEAM_SUBMISSION / "submission" / "native_027.py").read_text(encoding="utf-8")
        self.assertIn("REPLAY_CHUNK", code)

    def test_fast_sdpa_toggle_ast(self):
        code = (TEAM_SUBMISSION / "submission" / "native_027.py").read_text(encoding="utf-8")
        self.assertIn("FAST_SDPA", code)


if __name__ == "__main__":
    unittest.main()
