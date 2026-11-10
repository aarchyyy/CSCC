"""真实小型Qwen2前向/生成测试；CPU检查不替代DCU上1.5B/32K验证。"""
from contextlib import nullcontext
from pathlib import Path
from types import SimpleNamespace
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
try:
    import torch
    from transformers import Qwen2Config, Qwen2ForCausalLM, GenerationConfig
    from transformers.cache_utils import DynamicCache
    from baseline.chunked_qwen import ChunkedPrefillQwen2ForCausalLM
except ImportError:
    torch = None


@unittest.skipIf(torch is None, "需要torch和transformers；此项不能用纯模拟测试替代")
class ChunkedModelTests(unittest.TestCase):
    def setUp(self):
        torch.set_num_threads(1)
        torch.manual_seed(2026)
        config = Qwen2Config(vocab_size=97, hidden_size=32, intermediate_size=64,
                            num_hidden_layers=2, num_attention_heads=4, num_key_value_heads=2,
                            max_position_embeddings=512, eos_token_id=96, bos_token_id=1,
                            pad_token_id=96, attention_dropout=0.0)
        config._attn_implementation = "eager"
        self.native = Qwen2ForCausalLM(config).eval()
        self.chunked = ChunkedPrefillQwen2ForCausalLM(config).eval()
        self.chunked.load_state_dict(self.native.state_dict())
        self.chunked.set_prefill_chunk_size(8)
        self.ids = torch.tensor([[3, 9, 4, 6, 2, 3, 8, 5, 7, 2, 1, 4, 6, 8, 9, 5, 2, 4, 1]])

    def forward(self, model, ids, cache=None, mask=None):
        return model(input_ids=ids, attention_mask=mask, past_key_values=cache,
                     use_cache=True, return_dict=True, num_logits_to_keep=1)

    def test_chunked_last_logits_and_every_layer_cache_match_native(self):
        with torch.inference_mode():
            expected = self.forward(self.native, self.ids, DynamicCache())
            actual = self.forward(self.chunked, self.ids)
        torch.testing.assert_close(actual.logits, expected.logits, atol=1e-6, rtol=1e-5)
        self.assertEqual(actual.past_key_values.get_seq_length(), self.ids.shape[1])
        for layer in range(2):
            for key in ("key_cache", "value_cache"):
                torch.testing.assert_close(getattr(actual.past_key_values, key)[layer],
                                           getattr(expected.past_key_values, key)[layer], atol=1e-6, rtol=1e-5)

    def test_global_positions_and_mask_cover_all_history(self):
        calls = []
        def observe(module, args, kwargs):
            calls.append((kwargs["input_ids"].shape[1], kwargs["position_ids"].tolist(),
                          kwargs["cache_position"].tolist(), kwargs["attention_mask"].shape[-1]))
        handle = self.chunked.model.register_forward_pre_hook(observe, with_kwargs=True)
        with torch.inference_mode():
            actual = self.forward(self.chunked, self.ids, mask=torch.ones_like(self.ids))
        handle.remove()
        self.assertEqual([x[0] for x in calls], [8, 8, 3])
        self.assertEqual([x[3] for x in calls], [8, 16, 19])
        self.assertEqual([position for x in calls for position in x[2]], list(range(19)))
        self.assertEqual([position for x in calls for position in x[1][0]], list(range(19)))
        self.assertEqual(actual.past_key_values.get_seq_length(), 19)

    def test_decode_after_chunked_prefill_matches_native(self):
        with torch.inference_mode():
            expected = self.forward(self.native, self.ids, DynamicCache())
            actual = self.forward(self.chunked, self.ids)
            for _ in range(5):
                next_id = expected.logits[:, -1:].argmax(-1)
                self.assertEqual(actual.logits[:, -1:].argmax(-1).tolist(), next_id.tolist())
                expected = self.forward(self.native, next_id, expected.past_key_values)
                actual = self.forward(self.chunked, next_id, actual.past_key_values)
                torch.testing.assert_close(actual.logits, expected.logits, atol=1e-6, rtol=1e-5)

    def test_hf_generate_uses_chunked_prefill_and_matches_native(self):
        lengths = []
        handle = self.chunked.model.register_forward_pre_hook(
            lambda module, args, kwargs: lengths.append(kwargs["input_ids"].shape[1]), with_kwargs=True)
        kwargs = dict(input_ids=self.ids, attention_mask=torch.ones_like(self.ids), do_sample=False,
                      max_new_tokens=7, eos_token_id=96, pad_token_id=96, num_logits_to_keep=1)
        with torch.inference_mode():
            expected = self.native.generate(**kwargs)
            actual = self.chunked.generate(**kwargs)
        handle.remove()
        self.assertEqual(actual.tolist(), expected.tolist())
        self.assertEqual(lengths[:3], [8, 8, 3])
        self.assertTrue(all(size <= 8 for size in lengths))

    def test_repeated_requests_do_not_reuse_previous_cache(self):
        with torch.inference_mode():
            first = self.forward(self.chunked, self.ids)
            second = self.forward(self.chunked, self.ids)
        self.assertIsNot(first.past_key_values, second.past_key_values)
        self.assertEqual(second.past_key_values.get_seq_length(), 19)
        torch.testing.assert_close(first.logits, second.logits, atol=0, rtol=0)

    def test_chunks_with_existing_history_and_non_multiple_length(self):
        with torch.inference_mode():
            cached_a = self.forward(self.native, self.ids[:, :4], DynamicCache()).past_key_values
            cached_b = self.forward(self.chunked, self.ids[:, :4]).past_key_values
            expected = self.forward(self.native, self.ids[:, 4:], cached_a)
            actual = self.forward(self.chunked, self.ids[:, 4:], cached_b)
        torch.testing.assert_close(actual.logits, expected.logits, atol=1e-6, rtol=1e-5)
        self.assertEqual(actual.past_key_values.get_seq_length(), 19)

    def test_short_input_uses_single_forward(self):
        sizes = []
        handle = self.chunked.model.register_forward_pre_hook(
            lambda module, args, kwargs: sizes.append(kwargs["input_ids"].shape[1]), with_kwargs=True)
        with torch.inference_mode():
            self.forward(self.chunked, self.ids[:, :7])
        handle.remove()
        self.assertEqual(sizes, [7])

    def test_training_and_incomplete_mask_are_rejected(self):
        with torch.inference_mode(), self.assertRaises(ValueError):
            self.forward(self.chunked, self.ids, mask=torch.ones(1, 8))
        self.chunked.train()
        with self.assertRaises(ValueError):
            self.forward(self.chunked, self.ids)

    def test_fp16_real_forward_and_greedy_tokens(self):
        self.native.half()
        self.chunked.half()
        with torch.inference_mode():
            native = self.forward(self.native, self.ids, DynamicCache())
            chunked = self.forward(self.chunked, self.ids)
        torch.testing.assert_close(chunked.logits, native.logits, atol=5e-4, rtol=5e-3)
        self.assertEqual(chunked.logits.argmax(-1).tolist(), native.logits.argmax(-1).tolist())

    def test_manual_runner_and_hf_generate_share_chunking(self):
        from baseline.baseline import BaselineRunner
        # 跑真实Qwen2，唯一替换的是CPU环境中不存在的DCU同步和tokenizer输入。
        ids = self.ids
        class CpuIds:
            def to(self, device): return ids
        class FixedTokenizer:
            bos_token_id = 1
            def __call__(self, prompt, **kwargs): return {"input_ids": CpuIds()}
            def decode(self, tokens, **kwargs): return str(tokens)
        runner = BaselineRunner.__new__(BaselineRunner)
        runner.model, runner.tokenizer = self.chunked, FixedTokenizer()
        runner.torch = SimpleNamespace(inference_mode=torch.inference_mode,
                                       cuda=SimpleNamespace(synchronize=lambda: None))
        # 比赛EOS较大；此toy模型不可能生成它，因此两个路径都应生成满7个token。
        manual = runner.generate("prompt", max_new_tokens=7)["tokens"]
        standard = runner.standard_tokens("prompt", max_new_tokens=7)
        self.assertEqual(manual, standard)


if __name__ == "__main__":
    unittest.main()
