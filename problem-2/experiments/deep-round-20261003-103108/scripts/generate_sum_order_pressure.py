#!/usr/bin/env python3
"""Additional correctness cases, separate from the frozen performance datasets."""
from pathlib import Path
import hashlib
import json
import struct

root = Path(__file__).resolve().parents[1]
out = root / 'numerics'
if out.exists():
    raise SystemExit('Refusing to overwrite numerical-pressure evidence')
out.mkdir()
manifest = {}
for n in [127, 128, 256, 257, 260, 512, 777]:
    for kind in ['loss', 'overflow']:
        m, k, length = 9, 1, 16384
        lengths = [3] * 8 + [length]
        rp = [0]
        for count in lengths:
            rp.append(rp[-1] + count)
        ci = [0] * rp[-1]
        values = [1.0] * rp[8] + [0.0] * length
        start = rp[8]
        if kind == 'loss':
            entries = {4095: 33554432.0, 4096: -33554432.0, 4097: 1.0}
            exact_reference_long_row = 1.0
        else:
            entries = {4095: -1.8e38, 4096: 1.8e38, 4097: 1.8e38, 4098: -1.8e38}
            exact_reference_long_row = 0.0
        for index, value in entries.items():
            values[start + index] = value
        b = [1.0] * n
        payload = struct.pack('<IIqqqq', 0x5053534e, 1, m, k, n, rp[-1])
        payload += struct.pack('<' + 'i' * len(rp), *rp)
        payload += struct.pack('<' + 'i' * len(ci), *ci)
        payload += struct.pack('<' + 'f' * len(values), *values)
        payload += struct.pack('<' + 'f' * len(b), *b)
        name = f'order_{kind}_n{n}.bin'
        (out / name).write_bytes(payload)
        # Compute with stored fp32 values, so the overflow case's representation
        # is symmetric. Both float serial and double reference end at 0/1.
        f32 = lambda x: struct.unpack('<f', struct.pack('<f', x))[0]
        stored = [f32(x) for x in values[start:]]
        serial = 0.0
        for value in stored:
            serial = f32(serial + value)
        assert serial == exact_reference_long_row
        assert sum(stored) == exact_reference_long_row
        manifest[name] = {'sha256': hashlib.sha256(payload).hexdigest(),
                          'M': m, 'K': k, 'N': n, 'row': 8, 'length': length,
                          'kind': kind, 'boundary': 4096, 'entries': entries,
                          'reference_long_row': exact_reference_long_row,
                          'float_original_order_reference': serial}
(out / 'manifest.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + '\n')
print('GENERATED_CORRECTNESS_ONLY', len(manifest))
