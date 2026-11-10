"""无需DCU的回归检查；不把这些检查冒充真实32K推理通过。"""
import copy
from contextlib import nullcontext
from pathlib import Path
from types import SimpleNamespace
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from baseline.baseline import BaselineRunner
from contest import (EOS_ID, REFERENCE_BACKEND, SCHEMA_VERSION, prefill_contract, align_reference, decoding_contract, fingerprint_differences,
                     input_identity, input_sha256, load_records, validate_results, validate_tokens,
                     write_json)
from eval.metrics import check_policy, compare_tokens, compute_sequential_metrics, judge
from eval.evaluate import final_status, run_once


class Tensor:
    def __init__(self, value, length=1):
        self.value, self.shape = value, (1, length)
    def to(self, device): return self
    def __getitem__(self, key): return self
    def argmax(self, axis): return self
    def item(self): return self.value


class Tokenizer:
    def __init__(self, count=10): self.count = count
    def __call__(self, text, **kwargs):
        return {"input_ids": Tensor(-1, self.count) if kwargs.get("return_tensors") else list(range(self.count))}
    def decode(self, tokens, **kwargs): return str(tokens)


class FakeModel:
    def __init__(self, logits): self.values, self.calls = iter(logits), []
    def __call__(self, **kwargs):
        self.calls.append(kwargs)
        return SimpleNamespace(logits=Tensor(next(self.values)), past_key_values=())


def runner(logits):
    value = BaselineRunner.__new__(BaselineRunner)
    value.torch = SimpleNamespace(inference_mode=nullcontext, cuda=SimpleNamespace(synchronize=lambda: None))
    value.model, value.tokenizer = FakeModel(logits), Tokenizer()
    return value


class GenerationTests(unittest.TestCase):
    def test_first_token_is_included(self):
        r = runner([17, 23, EOS_ID])
        self.assertEqual(r.generate("x", 5)["tokens"], [17, 23, EOS_ID])
        self.assertEqual(len(r.model.calls), 3)
    def test_first_token_eos_stops_without_decode(self):
        r = runner([EOS_ID])
        self.assertEqual(r.generate("x")["tokens"], [EOS_ID])
        self.assertEqual(len(r.model.calls), 1)
    def test_one_token_budget(self):
        r = runner([17])
        self.assertEqual(r.generate("x", 1)["tokens"], [17])
    def test_exact_generation_budget(self):
        r = runner(range(256))
        self.assertEqual(r.generate("x")["tokens"], list(range(256)))
    def test_no_silent_context_truncation(self):
        r = runner([17])
        r.tokenizer = Tokenizer(32768)
        with self.assertRaises(ValueError): r.generate("x")


class CorrectnessTests(unittest.TestCase):
    def test_exact_a_rejects_single_changed_token(self):
        self.assertFalse(judge([1, 2, EOS_ID], [1, 3, EOS_ID], "exact")["passed"])
    def test_c_threshold_is_inclusive_and_adjustable(self):
        self.assertTrue(judge([1, 2, 3, 4], [1, 2, 3, 5], "position_rate", 0.75)["passed"])
        self.assertFalse(judge([1, 2, 3, 4], [1, 2, 3, 5], "position_rate", 0.76)["passed"])
    def test_matching_prefix_alone_is_not_enough(self):
        self.assertFalse(judge(list(range(256)), list(range(64)) + [9] * 192, "position_rate", 0.9)["passed"])
    def test_early_eos_counts_as_output_token(self):
        self.assertEqual(compare_tokens([1, 2, EOS_ID], [1, EOS_ID])["position_match_rate"], 1/3)
    def test_position_rate_penalizes_missing_suffix(self):
        self.assertEqual(compare_tokens([1, 2, 3, 4], [1, 2])["position_match_rate"], 0.5)
    def test_pending_policy_cannot_formal_pass(self):
        with self.assertRaises(ValueError): check_policy({"a_rule": "exact", "c_rule": "position_rate", "min_position_match_rate": None}, formal=True)
    def test_rate_requires_threshold(self):
        check_policy({"a_rule": "exact", "c_rule": "position_rate"})
        with self.assertRaises(ValueError): check_policy({"a_rule": "exact", "c_rule": "position_rate", "min_position_match_rate": 1.1})
    def test_missing_threshold_not_mislabeled_as_c_pass(self):
        self.assertIsNone(judge([1], [2], "position_rate")["passed"])
    def test_tpot_excludes_prefill_token(self):
        metric = compute_sequential_metrics([{"tokens": [1, 2, 3], "prompt_len": 100, "ttft_s": 1, "total_s": 5}])
        self.assertEqual(metric["tpot_ms"], 2000)


class ValidationTests(unittest.TestCase):
    def test_invalid_output_cases(self):
        for tokens in ([], [1], [EOS_ID, 4], [True, EOS_ID], [-1, EOS_ID], [151936, EOS_ID], [1] * 257):
            with self.subTest(tokens=tokens[:3]), self.assertRaises(ValueError): validate_tokens(tokens, 151936)
    def test_eos_output_and_full_length_are_valid(self):
        validate_tokens([EOS_ID], 151936)
        validate_tokens([1] * 256, 151936)
    def test_result_count_and_timing_validation(self):
        with self.assertRaises(ValueError): validate_results([], [{"prompt_len": 10}], 151936)
        result = {"tokens": [EOS_ID], "text": "", "prompt_len": 10, "ttft_s": float("nan"), "total_s": 1}
        with self.assertRaises(ValueError): validate_results([result], [{"prompt_len": 10}], 151936)
    def test_c_rejects_short_seed(self):
        with self.assertRaises(ValueError): input_identity(Tokenizer(500), {"prompt": "abc"}, long_context=True)
    def test_context_reserves_output(self):
        input_identity(Tokenizer(32512), {"prompt": "abc"}, long_context=True)
        with self.assertRaises(ValueError): input_identity(Tokenizer(32513), {"prompt": "abc"}, long_context=True)
    def test_utf8_identity_preserves_whitespace(self):
        self.assertNotEqual(input_sha256("中文"), input_sha256("中文 "))
    def test_default_write_does_not_overwrite(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "ref.json"
            write_json(path, {"value": 1})
            with self.assertRaises(FileExistsError): write_json(path, {"value": 2})


class ReferenceTests(unittest.TestCase):
    def setUp(self):
        self.identities = [{"input_sha256": "a", "prompt_len": 10, "input_ids_sha256": "id-a"},
                           {"input_sha256": "b", "prompt_len": 20, "input_ids_sha256": "id-b"}]
        self.fp = {"model": {"files_sha256": {"weight": "hash"}}, "device": {"name": "Z200"}}
        self.ref = {"schema_version": SCHEMA_VERSION, "model": "Qwen/Qwen2.5-1.5B-Instruct",
                    "eos_token_id": EOS_ID, "max_new_tokens": 256, "reference_kind": "official",
                    "contract": decoding_contract(), "generator": {"attention_backend": REFERENCE_BACKEND, "prefill_execution": prefill_contract(), "independent_hf_check": True, "repeat_check": True, "finite_logits_check": True},
                    "fingerprint": self.fp,
                    "items": [{**identity, "tokens": [EOS_ID]} for identity in self.identities[::-1]]}
    def test_align_by_hash_even_when_reordered(self):
        result, _ = align_reference(self.ref, self.identities, self.fp, formal=True)
        self.assertEqual([r["input_sha256"] for r in result], ["a", "b"])
    def test_old_reference_format_is_rejected(self):
        with self.assertRaises(ValueError): align_reference({"tokens": [[1]]}, self.identities, self.fp)
    def test_previous_full_prefill_reference_is_rejected(self):
        self.ref["schema_version"] = 4
        with self.assertRaises(ValueError): align_reference(self.ref, self.identities, self.fp)
    def test_previous_nan_prone_reference_is_rejected(self):
        self.ref["schema_version"] = 5
        with self.assertRaises(ValueError): align_reference(self.ref, self.identities, self.fp)
    def test_reference_without_numerical_validation_is_rejected(self):
        self.ref["generator"].pop("finite_logits_check")
        with self.assertRaises(ValueError): align_reference(self.ref, self.identities, self.fp)
    def test_constant_reference_cannot_be_relabeled_to_new_schema(self):
        self.ref["items"][0]["tokens"] = [0] * 256
        with self.assertRaises(ValueError): align_reference(self.ref, self.identities, self.fp)
    def test_different_chunk_size_requires_new_reference(self):
        self.ref["generator"]["prefill_execution"]["prefill_chunk_size"] = 2048
        with self.assertRaises(ValueError): align_reference(self.ref, self.identities, self.fp)
    def test_missing_input_rejected(self):
        self.ref["items"].pop()
        with self.assertRaises(ValueError): align_reference(self.ref, self.identities, self.fp)
    def test_duplicate_reference_keys_rejected(self):
        self.ref["items"].append(self.ref["items"][0])
        with self.assertRaises(ValueError): align_reference(self.ref, self.identities, self.fp)
    def test_official_rejects_local_reference(self):
        self.ref["reference_kind"] = "local"
        with self.assertRaises(ValueError): align_reference(self.ref, self.identities, self.fp, formal=True)
    def test_official_requires_independent_generation(self):
        self.ref["generator"]["independent_hf_check"] = False
        with self.assertRaises(ValueError): align_reference(self.ref, self.identities, self.fp, formal=True)
    def test_environment_mismatch_blocks_formal(self):
        fp = copy.deepcopy(self.fp)
        fp["device"]["name"] = "Z100"
        with self.assertRaises(ValueError): align_reference(self.ref, self.identities, fp, formal=True)
        _, diffs = align_reference(self.ref, self.identities, fp)
        self.assertEqual(diffs[0]["field"], "device.name")
    def test_failed_a_cannot_return_zero(self):
        runs = [{"correctness": {"a_single": {"passed": False}, "a_batch": {"passed": True},
                                 "c_longcontext": {"passed": True}}, "kv_cache_oom": False}]
        self.assertEqual(final_status(runs, {"c_rule": "position_rate", "min_position_match_rate": 0.9})[1], 2)


class EvaluationFlowTests(unittest.TestCase):
    def execute(self, threshold):
        class BenchTokenizer:
            def __call__(self, prompt, **kwargs):
                return {"input_ids": list(range(8192 if prompt == "long" else 10))}
        class BenchRunner:
            def generate(self, prompt, max_new_tokens=256):
                tokens = [1] * 256
                if prompt == "long": tokens[-1] = 2
                return {"tokens": tokens, "text": "x", "prompt_len": 8192 if prompt == "long" else 10,
                        "ttft_s": 0.1, "total_s": 0.2}
            def generate_batch(self, prompts, max_new_tokens=256):
                return [self.generate(p, max_new_tokens) for p in prompts]
        class OOM(RuntimeError): pass
        cuda = SimpleNamespace(synchronize=lambda: None, reset_peak_memory_stats=lambda: None,
                               max_memory_allocated=lambda: 1024**2, OutOfMemoryError=OOM)
        datasets = ([{"prompt": "short"}], [{"prompt": "short"}], [{"prompt": "long"}])
        refs = ([{"input_sha256": "a", "tokens": [1] * 256}], [{"input_sha256": "c", "tokens": [1] * 256}])
        policy = {"a_rule": "exact", "c_rule": "position_rate", "min_position_match_rate": threshold}
        with patch.dict(sys.modules, {"torch": SimpleNamespace(cuda=cuda)}), patch("eval.evaluate.heartbeat", lambda label: nullcontext()):
            return run_once(BenchRunner(), BenchTokenizer(), datasets, refs, policy, quick=True), policy
    def test_c_tail_difference_passes_at_configured_threshold(self):
        result, policy = self.execute(0.99)
        self.assertTrue(result["correctness"]["a_single"]["passed"])
        self.assertTrue(result["correctness"]["a_batch"]["passed"])
        self.assertTrue(result["correctness"]["c_longcontext"]["passed"])
        self.assertEqual(result["correctness"]["c_longcontext"]["mean_position_match_rate"], 255/256)
        self.assertEqual(final_status([result], policy, formal=True), ("PASS", 0))
    def test_changing_threshold_changes_decision_without_regeneration(self):
        result, policy = self.execute(1.0)
        self.assertEqual(final_status([result], policy, formal=True), ("FAIL", 2))
    def test_unset_threshold_reports_metrics_but_not_pass(self):
        result, policy = self.execute(None)
        self.assertEqual(result["correctness"]["c_longcontext"]["mean_position_match_rate"], 255/256)
        self.assertIsNone(result["correctness"]["c_longcontext"]["passed"])
        self.assertEqual(final_status([result], policy), ("RULE_PENDING", 3))


if __name__ == "__main__":
    unittest.main()
