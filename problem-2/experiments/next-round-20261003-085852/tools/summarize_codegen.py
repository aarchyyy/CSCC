#!/usr/bin/env python3
"""Extract compiler-reported resource metadata without optional dependencies.
Raw assembly/ELF notes remain authoritative. This is not occupancy measurement.
"""
import json
from pathlib import Path
import re
import sys

out = Path(sys.argv[1])
source = out / 'solution-gfx906.s'
text = source.read_text()
descriptors = []
for match in re.finditer(r'(?m)^\s*\.amdhsa_kernel\s+(\S+)\s*$', text):
    end = text.find('.end_amdhsa_kernel', match.end())
    if end < 0:
        raise SystemExit('Unterminated AMDHSA kernel descriptor')
    chunk = text[match.end():end]
    descriptor = {'symbol': match.group(1)}
    for key, value in re.findall(r'(?m)^\s*\.amdhsa_(\w+)\s+([^\n]+)', chunk):
        value = value.split('//', 1)[0].strip()
        descriptor[key] = int(value) if value.isdigit() else value
    descriptors.append(descriptor)

metadata_sections = re.findall(r'\.amdgpu_metadata\s*\n(.*?)\.end_amdgpu_metadata', text, re.S)
(out / 'compiler-metadata.txt').write_text('\n\n'.join(metadata_sections))
kernels = []
for section in metadata_sections:
    lines = section.splitlines()
    in_kernels = False
    indent = None
    item = None
    for line in lines:
        if line.strip() == 'amdhsa.kernels:':
            in_kernels = True
            continue
        if not in_kernels:
            continue
        if line and not line[0].isspace() and not line.startswith('-'):
            if item:
                kernels.append(item)
                item = None
            break
        candidate = re.match(r'^(\s*)-\s+(\.\w+):\s*(.*)$', line)
        if candidate and (indent is None or len(candidate.group(1)) == indent):
            if indent is None:
                indent = len(candidate.group(1))
            if item:
                kernels.append(item)
            item = {}
            key, value = candidate.group(2), candidate.group(3)
        else:
            candidate = re.match(r'^(\s*)(\.\w+):\s*(.*)$', line)
            if not candidate or indent is None or len(candidate.group(1)) != indent + 2:
                continue
            key, value = candidate.group(2), candidate.group(3)
        if item is None:
            continue
        value = value.strip().strip("'\"")
        if value:
            item[key.lstrip('.')] = int(value) if re.fullmatch(r'\d+', value) else value
    else:
        if item:
            kernels.append(item)

summary = {
    'architecture': 'gfx906',
    'source': source.name,
    'interpretation': 'Compiler static resource metadata; no GPU timing or measured occupancy. Missing spill fields mean unavailable, not zero.',
    'kernels': kernels,
    'kernel_descriptors': descriptors,
    'raw_metadata_file': 'compiler-metadata.txt',
}
# Retain assembler comments about spills/resources, including older DTK output.
resource_lines = [line for line in text.splitlines() if re.search(r'(NumSgprs|NumVgprs|ScratchSize|Spill|spill|Occupancy|occupancy)', line)]
(out / 'compiler-resource-lines.txt').write_text('\n'.join(resource_lines) + '\n')
if not descriptors:
    raise SystemExit('No AMDHSA kernel descriptors parsed: inspect retained assembly')
summary_path = out / 'resource-summary.json'
if summary_path.exists():
    raise SystemExit('Refusing to overwrite resource summary')
summary_path.write_text(json.dumps(summary, indent=2) + '\n')
print(json.dumps(summary, indent=2))
