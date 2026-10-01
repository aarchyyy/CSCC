"""CPU checks of static-cache semantics; cannot validate real HIP capture."""
import importlib.util
from pathlib import Path
from types import SimpleNamespace
import unittest

import torch
from transformers import Qwen2Config
from test_submission import runner

path = Path(__file__).resolve().parents[1] / 'submission/probe_static_graph.py'
spec = importlib.util.spec_from_file_location('static_probe', path)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


class IncrementModule(torch.nn.Module):
    def __init__(self):
        super().__init__()
        self.weight = torch.nn.Parameter(torch.zeros(1), requires_grad=False)
        self.config = Qwen2Config(hidden_size=8, num_hidden_layers=1,
                                 num_attention_heads=1, num_key_value_heads=1)

    def forward(self, input_ids, **kwargs):
        logits = torch.full((*input_ids.shape, 32), -100.0)
        logits.scatter_(-1, ((input_ids + 1) % 32).unsqueeze(-1), 100.0)
        return SimpleNamespace(logits=logits, past_key_values=kwargs['past_key_values'])


class StaticProbeTests(unittest.TestCase):
    def test_static_qwen_matches_dynamic_across_requests_and_reset(self):
        for semantics in ('legacy_baseline', 'standard'):
            r = runner(semantics)
            probe = module.StaticProbe(r, capacity=32)
            pointers = [x.data_ptr() for x in probe.cache.key_cache + probe.cache.value_cache]
            for prompt in ['1 2 3 4 5', '8', '2 3', '1 2 3 4 5']:
                expected = r.generate(prompt, 8)['tokens']
                self.assertEqual(probe.generate(prompt, 8)['tokens'], expected)
            self.assertEqual(pointers, [x.data_ptr() for x in probe.cache.key_cache + probe.cache.value_cache])

    def test_first_eos_and_position_advancement(self):
        for semantics, expected in [('legacy_baseline', [0, 1, 2]), ('standard', [31])]:
            r = runner(semantics, model=IncrementModule())
            probe = module.StaticProbe(r, capacity=8)
            self.assertEqual(probe.generate('30', 3)['tokens'], expected)
            self.assertEqual(int(probe.position), 4 if semantics == 'legacy_baseline' else 1)

    def test_graph_loop_control_with_cpu_replay_stub(self):
        r = runner('legacy_baseline', model=IncrementModule())
        probe = module.StaticProbe(r, capacity=8)
        # Only validates loop/state handling. This is explicitly NOT a GPU graph.
        probe.graph = SimpleNamespace(replay=probe._step)
        self.assertEqual(probe.generate('28', 4, use_graph=True)['tokens'], [30, 31])
        self.assertEqual(probe.generate('2', 4, use_graph=True)['tokens'], [4, 5, 6, 7])

    def test_capacity_and_unprepared_graph_fail_before_work(self):
        r = runner('legacy_baseline')
        probe = module.StaticProbe(r, capacity=8)
        with self.assertRaises(ValueError):
            probe.generate('1 2 3', 6)
        with self.assertRaises(RuntimeError):
            probe.generate('1', 3, use_graph=True)
        with self.assertRaises(RuntimeError):
            probe.capture()

    def test_difference_detects_early_stop_and_first_mismatch(self):
        self.assertEqual(module.difference([1, 2], [1])['first_difference'], 1)
        self.assertEqual(module.difference([1, 2], [1, 3])['first_difference'], 1)
        self.assertIsNone(module.difference([1], [1]))


if __name__ == '__main__':
    torch.set_num_threads(1)
    unittest.main(verbosity=2)
