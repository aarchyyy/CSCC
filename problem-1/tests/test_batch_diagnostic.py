"""Check that diagnostic instrumentation observes rather than changes generation."""
import importlib.util
from pathlib import Path
import unittest

import torch
from test_submission import runner

path = Path(__file__).resolve().parents[1] / 'submission/diagnose_batch.py'
spec = importlib.util.spec_from_file_location('batch_diagnostic', path)
diagnostic = importlib.util.module_from_spec(spec)
spec.loader.exec_module(diagnostic)


class DiagnosticTests(unittest.TestCase):
    def test_hooks_preserve_outputs_and_map_sorted_split_duplicate_rows(self):
        r = runner('legacy_baseline', batch=2)
        prompts = ['3 4 5', '2', '7 8', '2', '1 2 3 4']
        plain = r.generate_batch(prompts, 6)
        original = r._generate_chunk
        rows, traces, chunks = diagnostic.traced_generate(r, prompts, 6)
        self.assertEqual([x['tokens'] for x in plain], [x['tokens'] for x in rows])
        self.assertEqual([c['rows'] for c in chunks], [[1, 3], [2, 0], [4]])
        self.assertEqual(r._generate_chunk, original)
        self.assertFalse(r.model._forward_hooks)
        for prompt, row, trace in zip(prompts, rows, traces):
            ids = [int(x) for x in prompt.split()]
            self.assertEqual(trace[0]['input_ids'], ids)
            self.assertEqual(trace[0]['position_ids'], list(range(len(ids))))
            self.assertEqual([x['chosen'] for x in trace[1:]], row['tokens'])
            for step, observation in enumerate(trace[1:], start=1):
                self.assertEqual(observation['input_ids'], [trace[step - 1]['chosen']])
                self.assertEqual(observation['valid_context'], len(ids) + step)

    def test_prediction_ties_and_omitted_prefill_are_not_confused(self):
        r = runner('legacy_baseline')
        a = {'chosen': 2, 'top_ids': [3, 2], 'top_scores': [1., 1.],
             'top2_gap': 0., 'input_ids': [1], 'position_ids': [0], 'valid_context': 1}
        b = dict(a, chosen=3)
        detail = diagnostic.describe_difference({'tokens': [4]}, {'tokens': [5]},
                                                [a], [b], r.tokenizer)
        self.assertEqual(detail['first_forward_prediction_difference_zero_based'], 0)
        self.assertTrue(detail['same_logical_inputs_through_difference'])
        self.assertEqual(detail['single']['chosen'], 2)
        self.assertEqual(diagnostic.first_difference([1], [1, 2]), 1)
        self.assertIsNone(diagnostic.first_difference([1], [1]))


if __name__ == '__main__':
    torch.set_num_threads(1)
    unittest.main(verbosity=2)
