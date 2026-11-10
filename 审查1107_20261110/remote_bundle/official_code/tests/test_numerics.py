"""回归真实FP16溢出与共同错误被参考生成流程接受的缺陷。"""
from contextlib import nullcontext, redirect_stdout
import copy
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import torch
from transformers import Qwen2Config, Qwen2ForCausalLM
from baseline.chunked_qwen import ChunkedPrefillQwen2ForCausalLM
from baseline.numerics import attention_numerical_probe, math_attention_only, require_finite_logits
from contest import EOS_ID, prefill_contract, reference_output_diagnostics
from tools.dump_reference import dump


class NumericalTests(unittest.TestCase):
    def setUp(self):
        torch.set_num_threads(1)

    def test_reproduce_original_overflow_then_validate_math_against_fp32(self):
        q = torch.full((1, 1, 1, 128), 29.0, dtype=torch.float16)
        old_scores = (q @ q.transpose(-2, -1)) / (128 ** 0.5)
        self.assertTrue(torch.isinf(old_scores).all().item())
        bad = old_scores.softmax(-1)
        self.assertTrue(torch.isnan(bad).all().item())
        self.assertEqual(bad.argmax(-1).item(), 0)
        self.assertLessEqual(attention_numerical_probe("cpu"), 2e-3)

    def test_nan_and_both_infinities_are_rejected(self):
        for value in (float("nan"), float("inf"), -float("inf")):
            with self.subTest(value=value), self.assertRaises(FloatingPointError):
                require_finite_logits(torch.tensor([1.0, value]), stage="test")

    def test_finite_logits_including_zero_are_allowed(self):
        require_finite_logits(torch.tensor([0.0, 2.0, -3.0]), stage="test")
        with self.assertRaises(FloatingPointError):
            require_finite_logits(torch.empty(0), stage="test")

    def test_math_only_context_disables_other_backends_and_restores_on_error(self):
        backend = torch.backends.cuda
        getters = [backend.flash_sdp_enabled, backend.mem_efficient_sdp_enabled,
                   backend.cudnn_sdp_enabled, backend.math_sdp_enabled]
        previous = [getter() for getter in getters]
        with self.assertRaisesRegex(RuntimeError, "sentinel"):
            with math_attention_only():
                self.assertEqual([getter() for getter in getters], [False, False, False, True])
                raise RuntimeError("sentinel")
        self.assertEqual([getter() for getter in getters], previous)

    def test_constant_budget_is_rejected_but_normal_no_eos_output_is_allowed(self):
        for token in (0, 9):
            with self.assertRaises(ValueError):
                reference_output_diagnostics([token] * 256)
        self.assertFalse(reference_output_diagnostics(list(range(256)))["ended_with_eos"])
        self.assertTrue(reference_output_diagnostics([8, EOS_ID])["ended_with_eos"])
        self.assertTrue(reference_output_diagnostics([7] * 64 + [EOS_ID])["warnings"])


class RealModelNumericalTests(unittest.TestCase):
    def setUp(self):
        torch.set_num_threads(1)
        torch.manual_seed(2026)
        config = Qwen2Config(vocab_size=97, hidden_size=32, intermediate_size=64,
                            num_hidden_layers=2, num_attention_heads=4, num_key_value_heads=2,
                            max_position_embeddings=256, eos_token_id=96, bos_token_id=1,
                            pad_token_id=96, attention_dropout=0.0)
        config._attn_implementation = "sdpa"
        self.model = ChunkedPrefillQwen2ForCausalLM(config).half().eval()
        self.model.set_attention_policy("sdpa_math")
        self.model.set_prefill_chunk_size(4)
        self.ids = torch.tensor([[3, 9, 4, 6, 2, 3, 8, 5, 7]])

    def call(self, ids=None, past=None, **kwargs):
        return self.model(input_ids=self.ids if ids is None else ids, past_key_values=past,
                          use_cache=True, return_dict=True, num_logits_to_keep=1, **kwargs)

    def test_real_fp16_model_large_qk_old_eager_nan_new_math_finite(self):
        # head_dim=8时未缩放内积约80000，超过65504；缩放后约28284可表示。
        # 对应实际故障的“先溢出再缩放”，仍使用真正的注意力、RoPE、缓存和MLP。
        with torch.no_grad():
            attention = self.model.model.layers[0].self_attn
            for projection in (attention.q_proj, attention.k_proj):
                projection.weight.zero_()
                projection.bias.fill_(100.0)
        eager_config = copy.deepcopy(self.model.config)
        eager_config._attn_implementation = "eager"
        old = Qwen2ForCausalLM(eager_config).half().eval()
        old.load_state_dict(self.model.state_dict())
        with torch.inference_mode():
            old_output = old(self.ids, use_cache=True, num_logits_to_keep=1)
            self.assertFalse(torch.isfinite(old_output.logits).all().item())
            actual = self.call()
            self.assertTrue(torch.isfinite(actual.logits).all().item())
            self.assertEqual(actual.past_key_values.get_seq_length(), self.ids.shape[1])

    def test_nan_in_first_chunk_stops_before_later_chunks(self):
        with torch.no_grad(): self.model.lm_head.weight[0].fill_(float("nan"))
        with torch.inference_mode(), self.assertRaisesRegex(FloatingPointError, "新增输入0:4"):
            self.call()

    def test_decode_nonfinite_logits_are_rejected(self):
        with torch.inference_mode():
            cache = self.call().past_key_values
            self.model.lm_head.weight[0].fill_(float("inf"))
            with self.assertRaises(FloatingPointError):
                self.call(ids=self.ids[:, :1], past=cache)

    def test_hf_generate_cannot_turn_nan_into_zero_token(self):
        with torch.no_grad(): self.model.lm_head.weight[0].fill_(float("nan"))
        with torch.inference_mode(), self.assertRaises(FloatingPointError):
            self.model.generate(self.ids, attention_mask=torch.ones_like(self.ids),
                                max_new_tokens=3, do_sample=False, num_logits_to_keep=1)

    def test_hf_generate_math_and_chunking_are_active_on_every_forward(self):
        calls = []
        def observe(module, args, kwargs):
            b = torch.backends.cuda
            calls.append((kwargs["input_ids"].shape[1], b.math_sdp_enabled(), b.flash_sdp_enabled(),
                          b.mem_efficient_sdp_enabled(), b.cudnn_sdp_enabled()))
        handle = self.model.model.register_forward_pre_hook(observe, with_kwargs=True)
        with torch.inference_mode():
            self.model.generate(self.ids, attention_mask=torch.ones_like(self.ids),
                                max_new_tokens=3, do_sample=False, num_logits_to_keep=1)
        handle.remove()
        self.assertEqual([row[0] for row in calls[:3]], [4, 4, 1])
        self.assertTrue(all(row[1:] == (True, False, False, False) for row in calls))

    def test_attention_output_cannot_silently_fallback_to_eager(self):
        with torch.inference_mode(), self.assertRaises(ValueError):
            self.call(output_attentions=True)

    def test_chunked_math_matches_unwrapped_hf_math(self):
        native = Qwen2ForCausalLM(copy.deepcopy(self.model.config)).half().eval()
        native.load_state_dict(self.model.state_dict())
        with torch.inference_mode(), math_attention_only():
            expected = native(self.ids, use_cache=True, num_logits_to_keep=1)
            actual = self.call()
            torch.testing.assert_close(actual.logits, expected.logits, atol=5e-4, rtol=5e-3)
            generated = native.generate(self.ids, attention_mask=torch.ones_like(self.ids),
                                        max_new_tokens=5, do_sample=False, num_logits_to_keep=1)
            chunked = self.model.generate(self.ids, attention_mask=torch.ones_like(self.ids),
                                          max_new_tokens=5, do_sample=False, num_logits_to_keep=1)
        self.assertEqual(chunked.tolist(), generated.tolist())

    def test_manual_runner_and_hf_generate_agree_with_math_policy(self):
        from types import SimpleNamespace
        from baseline.baseline import BaselineRunner
        ids = self.ids
        class CpuTensor:
            def __init__(self, value): self.value = value
            def to(self, device): return self.value
        class Tokenizer:
            bos_token_id = 1
            def __call__(self, prompt, **kwargs):
                return {"input_ids": CpuTensor(ids), "attention_mask": CpuTensor(torch.ones_like(ids))}
            def decode(self, tokens, **kwargs): return str(tokens)
        runner = BaselineRunner.__new__(BaselineRunner)
        runner.model, runner.tokenizer = self.model, Tokenizer()
        runner.torch = SimpleNamespace(inference_mode=torch.inference_mode,
                                       cuda=SimpleNamespace(synchronize=lambda: None))
        self.assertEqual(runner.generate("prompt", max_new_tokens=7)["tokens"],
                         runner.standard_tokens("prompt", max_new_tokens=7))


class ReferencePublicationTests(unittest.TestCase):
    def exercise_dump(self, tokens, *, raises=False):
        from types import SimpleNamespace
        class FakeTokenizer:
            def __call__(self, prompt, **kwargs): return {"input_ids": [3, 5]}
            def decode(self, token_ids, **kwargs): return "!" * 256 if tokens == [0] * 256 else "有效输出<|im_end|>"
        class FakeRunner:
            def __init__(self, model):
                self.tokenizer = FakeTokenizer()
                self.model = SimpleNamespace(config=SimpleNamespace(vocab_size=151936))
                self.prefill_execution = prefill_contract()
                self.torch = SimpleNamespace(cuda=SimpleNamespace(reset_peak_memory_stats=lambda: None,
                    synchronize=lambda: None, max_memory_allocated=lambda: 1024, max_memory_reserved=lambda: 2048))
            def generate(self, *args, **kwargs):
                if raises: raise FloatingPointError("logits含NaN")
                return {"tokens": tokens}
            def standard_tokens(self, *args, **kwargs): return tokens
        with tempfile.TemporaryDirectory() as directory:
            data, out = Path(directory) / "input.jsonl", Path(directory) / "reference.json"
            data.write_text('{"prompt":"hello"}\n', encoding="utf-8")
            with patch("tools.dump_reference.BaselineRunner", FakeRunner), \
                 patch("tools.dump_reference.resolve_model", return_value="local"), \
                 patch("tools.dump_reference.collect_environment", return_value={
                     "software": {"hip": "test"}, "device": {"name": "test", "gfx_arch": "test"}}), \
                 patch("tools.dump_reference.heartbeat", lambda label: nullcontext()), redirect_stdout(io.StringIO()) as log:
                if raises or tokens == [0] * 256:
                    with self.assertRaises((FloatingPointError, ValueError)):
                        dump("local", data, out, official=True)
                    self.assertFalse(out.exists(), "异常结果不能写成参考文件")
                else:
                    dump("local", data, out, official=True)
                    reference = json.loads(out.read_text(encoding="utf-8"))
                    self.assertTrue(reference["generator"]["finite_logits_check"])
                    self.assertIn("有效输出", reference["items"][0]["text"])
                    self.assertIn("参考文本预览", log.getvalue())

    def test_same_zero_output_in_all_three_paths_is_not_published(self):
        self.exercise_dump([0] * 256)

    def test_numerical_failure_leaves_no_reference_file(self):
        self.exercise_dump([EOS_ID], raises=True)

    def test_healthy_reference_includes_preview_and_numerical_metadata(self):
        self.exercise_dump([5, 9, EOS_ID])


if __name__ == "__main__":
    unittest.main()
