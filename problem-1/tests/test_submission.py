"""CPU regression tests with a tiny random Qwen2, no model downloads."""
import importlib.util
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import torch
from transformers import Qwen2Config, Qwen2ForCausalLM
from torch.nn.attention import sdpa_kernel, SDPBackend

SOURCE = Path(__file__).resolve().parents[1] / 'submission' / 'submission.py'
spec = importlib.util.spec_from_file_location('fixed_submission', SOURCE)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
gate_spec = importlib.util.spec_from_file_location('correctness_gate', SOURCE.with_name('verify_submission.py'))
gate = importlib.util.module_from_spec(gate_spec)
gate_spec.loader.exec_module(gate)


class Tokenizer:
    pad_token_id = 0
    eos_token_id = 31
    def __call__(self, prompts, **kwargs):
        if isinstance(prompts, str):
            return {'input_ids': [int(t) for t in prompts.split()]}
        return {'input_ids': [[int(t) for t in p.split()] for p in prompts]}
    def decode(self, tokens, **kwargs):
        return ' '.join(map(str, tokens))


def runner(mode='standard', model=None, batch=3, budget=1000):
    r = module.BatchedGreedyRunner.__new__(module.BatchedGreedyRunner)
    r.device = torch.device('cpu')
    r.tokenizer = Tokenizer()
    r.semantics = mode
    r.max_batch_size = batch
    r.max_batch_tokens = budget
    r.batch_replay = False
    r.replay_rtol = 0.002
    r.replay_log = False
    if model is None:
        torch.manual_seed(417)
        config = Qwen2Config(vocab_size=32, hidden_size=32, intermediate_size=64,
                            num_hidden_layers=2, num_attention_heads=4,
                            num_key_value_heads=2, max_position_embeddings=256,
                            eos_token_id=31, pad_token_id=0)
        config._attn_implementation = 'sdpa'
        model = Qwen2ForCausalLM(config).eval()
    r.model = model
    return r


@torch.no_grad()
def full_context_oracle(r, prompt, count):
    # Independent oracle: no padding, no cache, recompute the entire prefix.
    prefix = [int(t) for t in prompt.split()]
    output = []
    for step in range(count + (r.semantics == 'legacy_baseline')):
        with sdpa_kernel(SDPBackend.MATH):
            out = r.model(input_ids=torch.tensor([prefix]), use_cache=False)
        token = int(out.logits[0, -1].argmax())
        prefix.append(token)
        if step == 0 and r.semantics == 'legacy_baseline':
            continue
        output.append(token)
        if token == r.tokenizer.eos_token_id:
            break
    return output


class IncrementModel:
    """Deterministic model to exercise first EOS and staggered stopping."""
    def __call__(self, input_ids, **kwargs):
        nxt = (input_ids + 1) % 32
        logits = torch.full((*input_ids.shape, 32), -100.0)
        logits.scatter_(-1, nxt.unsqueeze(-1), 100.0)
        return SimpleNamespace(logits=logits, past_key_values=None)


class AmbiguousIncrementModel(IncrementModel):
    """Inject a batch-only rounding tie at a chosen logical position."""
    def __init__(self, position, gap=0.0):
        self.position = position
        self.gap = gap

    def __call__(self, input_ids, **kwargs):
        output = super().__call__(input_ids, **kwargs)
        if input_ids.shape[0] > 1:
            for i, pos in enumerate(kwargs['position_ids'][:, -1].tolist()):
                if pos == self.position:
                    token = int((input_ids[i, -1] + 1) % 32)
                    other = (token - 1) % 32
                    output.logits[i, -1, token] = 10.0
                    output.logits[i, -1, other] = 10.0 + self.gap
        return output


class SubmissionTests(unittest.TestCase):
    def test_replay_timings_include_discarded_batch_and_previous_replays(self):
        clock = [0.0]
        base_model = AmbiguousIncrementModel(0)

        def timed_model(*args, **kwargs):
            clock[0] += 1.0
            return base_model(*args, **kwargs)

        r = runner('legacy_baseline', model=timed_model)
        r.batch_replay = True
        with patch.object(module.time, 'perf_counter', side_effect=lambda: clock[0]):
            rows = r.generate_batch(['4', '6'], 2)
        # One discarded batched prefill, then three forwards per singleton.
        self.assertEqual([row['ttft_s'] for row in rows], [2.0, 5.0])
        self.assertEqual([row['total_s'] for row in rows], [4.0, 7.0])
        self.assertEqual(r.last_batch_stats['prefill_replays'], 2)

    def test_replay_catches_prefill_tie_including_omitted_first_token(self):
        for mode in ('standard', 'legacy_baseline'):
            r = runner(mode, model=AmbiguousIncrementModel(0))
            prompts = ['4', '8 9 10', '12']
            expected = [r.generate(p, 6)['tokens'] for p in prompts]
            unguarded = [x['tokens'] for x in r.generate_batch(prompts, 6)]
            self.assertNotEqual(unguarded, expected)
            r.batch_replay = True
            actual = r.generate_batch(prompts, 6)
            self.assertEqual([x['tokens'] for x in actual], expected)
            self.assertEqual(r.last_batch_stats['replayed'], 2)
            for row in actual:
                self.assertGreaterEqual(row['total_s'], row['ttft_s'])

    def test_replay_rebuilds_from_prompt_after_late_near_tie(self):
        for mode in ('standard', 'legacy_baseline'):
            r = runner(mode, model=AmbiguousIncrementModel(4, gap=0.01))
            prompts = ['4', '8 9 10']
            expected = [r.generate(p, 7)['tokens'] for p in prompts]
            self.assertNotEqual([x['tokens'] for x in r.generate_batch(prompts, 7)], expected)
            r.batch_replay = True
            actual = r.generate_batch(prompts, 7)
            self.assertEqual([x['tokens'] for x in actual], expected)
            self.assertEqual(r.last_batch_stats['decode_replays'], 2)
            self.assertEqual(r.last_batch_stats['replayed'], 2)

    def test_replay_preserves_eos_and_ignores_finished_rows(self):
        for mode in ('standard', 'legacy_baseline'):
            r = runner(mode, model=AmbiguousIncrementModel(0))
            r.batch_replay = True
            prompts = ['30', '8 9']
            expected = [r.generate(p, 4)['tokens'] for p in prompts]
            actual = r.generate_batch(prompts, 4)
            self.assertEqual([x['tokens'] for x in actual], expected)
            self.assertEqual(r.last_batch_stats['replayed'], 1)

    def test_replay_does_not_recompute_confident_predictions(self):
        r = runner('legacy_baseline', model=IncrementModel())
        r.batch_replay = True
        r.generate_batch(['1', '3 4', '28'], 6)
        self.assertEqual(r.last_batch_stats['replayed'], 0)

    def test_real_qwen_cached_batch_against_uncached_oracle(self):
        prompts = ['3 4 5 6', '2', '7 8', '2', '1 2 3 4 5 6', '8 9 10', '11']
        for mode in ('standard', 'legacy_baseline'):
            r = runner(mode)
            actual = r.generate_batch(prompts, 8)
            for prompt, result in zip(prompts, actual):
                self.assertEqual(result['tokens'], full_context_oracle(r, prompt, 8))
                self.assertEqual(result['tokens'], r.generate(prompt, 8)['tokens'])
                self.assertIs(type(result['prompt_len']), int)
                self.assertEqual(result['prompt_len'], len(prompt.split()))
                self.assertGreaterEqual(result['total_s'], result['ttft_s'])

    def test_standard_matches_transformers_generate(self):
        r = runner()
        for prompt in ('2', '3 4 5 6'):
            ids = torch.tensor([[int(x) for x in prompt.split()]])
            with torch.no_grad(), sdpa_kernel(SDPBackend.MATH):
                expected = r.model.generate(input_ids=ids, attention_mask=torch.ones_like(ids),
                                            do_sample=False, max_new_tokens=8)
            self.assertEqual(r.generate(prompt, 8)['tokens'], expected[0, ids.shape[1]:].tolist())

    def test_first_token_eos_and_staggered_eos(self):
        r = runner(model=IncrementModel())
        out = r.generate_batch(['30', '28', '5'], 4)
        self.assertEqual([x['tokens'] for x in out], [[31], [29, 30, 31], [6, 7, 8, 9]])
        self.assertEqual(r.generate('30', 1)['tokens'], [31])

    def test_legacy_adapter_is_explicit_and_matches_old_first_eos_behavior(self):
        r = runner('legacy_baseline', IncrementModel())
        self.assertEqual(r.generate('30', 3)['tokens'], [0, 1, 2])
        self.assertEqual(r.generate('28', 4)['tokens'], [30, 31])

    def test_zero_empty_and_invalid_inputs(self):
        r = runner(model=IncrementModel())
        self.assertEqual(r.generate_batch([], 4), [])
        self.assertEqual(r.generate('4', 0)['tokens'], [])
        for count in (-1, 1.5, True):
            with self.assertRaises(ValueError):
                r.generate('4', count)
        with self.assertRaises(ValueError):
            r.generate('')

    def test_large_request_is_bounded_and_order_is_restored(self):
        r = runner(model=IncrementModel(), batch=4, budget=25)
        calls = []
        original = r._generate_chunk
        def tracked(encoded, count):
            calls.append((len(encoded), max(map(len, encoded)) + count))
            return original(encoded, count)
        r._generate_chunk = tracked
        prompts = ['2 3 4', '5', '6 7'] * 167
        actual = r.generate_batch(prompts, 4)
        self.assertEqual(len(actual), 501)
        self.assertTrue(any(n > 1 for n, _ in calls))
        for n, width in calls:
            self.assertLessEqual(n, 4)
            self.assertLessEqual(n * width, 25)
        for prompt, result in zip(prompts, actual):
            self.assertEqual(result['tokens'], full_context_oracle(r, prompt, 4))

    def test_token_budget_splits_before_batch_limit(self):
        r = runner(model=IncrementModel(), batch=20, budget=10)
        calls = []
        original = r._generate_chunk
        def tracked(encoded, count):
            calls.append(len(encoded))
            return original(encoded, count)
        r._generate_chunk = tracked
        r.generate_batch(['1 2 3'] * 5, 4)
        self.assertEqual(calls, [1] * 5)

    def test_gate_rejects_original_shape_bug(self):
        r = runner(model=IncrementModel())
        row = r.generate('4 5', 3)
        self.assertEqual(gate.checked([row], ['4 5'], r.tokenizer, 3), [[6, 7, 8]])
        row['prompt_len'] = torch.Size([1, 2])
        with self.assertRaises(TypeError):
            gate.checked([row], ['4 5'], r.tokenizer, 3)

    def test_gate_rejects_empty_outputs_and_nan_timings(self):
        r = runner(model=IncrementModel())
        for field, value in [('tokens', []), ('ttft_s', float('nan'))]:
            row = r.generate('4', 3)
            row[field] = value
            with self.assertRaises(ValueError):
                gate.checked([row], ['4'], r.tokenizer, 3)

    def test_gate_reports_first_batch_difference(self):
        failures = []
        gate.compare('batch', [[1, 2, 3]], [[1, 3, 3]], failures)
        self.assertEqual(failures[0]['first_difference'], 1)


if __name__ == '__main__':
    torch.set_num_threads(1)
    unittest.main(verbosity=2)
