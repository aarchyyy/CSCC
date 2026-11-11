"""Map single-token FP16 linear shapes to device kernels; diagnostic only."""
import json
import os
from pathlib import Path

import torch
import torch.nn.functional as F
from torch.profiler import profile, ProfilerActivity

root = Path(os.environ['OPT_WORKDIR'])
shapes = [('qkv', 1536, 2048, True), ('attention_output', 1536, 1536, False),
          ('gate_up', 1536, 8960 * 2, False), ('down', 8960, 1536, False),
          ('lm_head', 1536, 151936, False)]
results = []
for name, ins, outs, bias in shapes:
    x = torch.zeros((1, 1, ins), dtype=torch.float16, device='cuda')
    w = torch.zeros((outs, ins), dtype=torch.float16, device='cuda')
    b = torch.zeros(outs, dtype=torch.float16, device='cuda') if bias else None
    stream = torch.cuda.Stream()
    stream.wait_stream(torch.cuda.current_stream())
    with torch.cuda.stream(stream):
        for _ in range(3):
            y = F.linear(x, w, b)
    torch.cuda.current_stream().wait_stream(stream)
    torch.cuda.synchronize()
    graph = torch.cuda.CUDAGraph()
    with torch.cuda.graph(graph, stream=stream):
        y = F.linear(x, w, b)
    torch.cuda.synchronize()
    with profile(activities=[ProfilerActivity.CPU, ProfilerActivity.CUDA]) as prof:
        for _ in range(5):
            graph.replay()
        torch.cuda.synchronize()
    events = [{'name': e.key, 'count': e.count, 'device_us': e.self_device_time_total}
              for e in prof.key_averages() if e.self_device_time_total > 0]
    events.sort(key=lambda e: e['device_us'], reverse=True)
    results.append({'name': name, 'input_features': ins, 'output_features': outs,
                    'bias': bias, 'events': events})
    print(name, json.dumps(events[:5]), flush=True)
    del graph, x, w, b, y
    torch.cuda.empty_cache()
(root / 'linear_shape_profile.json').write_text(json.dumps({
    'note': 'Synthetic single-token FP16 shape mapping, five graph replays; profiler times are not end-to-end scores.',
    'results': results}, indent=2) + '\n')
