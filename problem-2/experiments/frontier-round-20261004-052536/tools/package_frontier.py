#!/usr/bin/env python3
"""Package reviewed sources and metadata; raw frozen evidence stays in the run."""
import hashlib
import json
from pathlib import Path
import zipfile

RUN = Path(__file__).resolve().parents[1]
PROJECT = RUN.parents[1]
DESTINATION = PROJECT / '交付包/ns-spmm-source-20261005-frontier.zip'
QUALIFIER = RUN / 'final-paired/q01-shortfast-20261005'
AUXILIARY = RUN / 'paired-barrier-diagnostics/q01-barrier6-20261005'


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    required = [RUN / n for n in ('RESULTS.md', 'results.json', 'decision.json',
                'acceptance-review.md', 'RUNBOOK.md', 'stage-ledger.md')]
    required += [QUALIFIER / n for n in ('plan.json', 'paired-results.json',
                 'independent-final-review.json', 'actual-q01-link.json')]
    required += [AUXILIARY / 'independent-paired-results.json']
    for path in required:
        if not path.is_file():
            raise SystemExit('missing reviewed evidence: ' + str(path))
    decision = json.loads((RUN / 'decision.json').read_text())
    formal = PROJECT / '第二题/测试代码/solution_template.hip'
    if sha(formal) != decision['formal_source_sha256']:
        raise SystemExit('formal source differs from reviewed decision')
    if DESTINATION.exists() or DESTINATION.with_suffix('.manifest.json').exists():
        raise SystemExit('refuse overwrite existing delivery')
    allowed = {'.md', '.txt', '.py', '.sh', '.hip', '.h', '.json', '.diff'}
    paths = [PROJECT / n for n in ('README.md', 'HANDOFF.md', 'DEEP_OPTIMIZATION_PROMPT.md',
             '第二题/赛题说明.md', '第二题/使用说明.txt', '第二题/数据集/generate_dataset.py',
             'experiments/FRONTIER_ACTIVE_RUN', 'experiments/evaluation-audit.md')]
    paths += [p for p in (PROJECT / '第二题/测试代码').iterdir()
              if p.is_file() and (p.suffix in allowed or p.name == 'CMakeLists.txt')]
    paths += [p for p in RUN.iterdir() if p.is_file() and p.suffix in allowed]
    for directory in ('control', 'candidates', 'tools', 'validation', 'scripts'):
        paths += [p for p in (RUN / directory).iterdir()
                  if p.is_file() and (p.suffix in allowed or p.name == 'CMakeLists.txt')]
    for directory in ('data', 'data/tuning', 'data/holdout', 'shared-holdout', 'barrier-diagnostics'):
        paths += [p for p in (RUN / directory).iterdir() if p.is_file() and p.suffix == '.json']
    paths += [p for d in (QUALIFIER, AUXILIARY) for p in d.iterdir()
              if p.is_file() and (p.suffix == '.json' or p.name == 'plan.sha256')]
    paths += list((RUN / 'logs').glob('*.command.json'))
    paths += list((RUN / 'codegen-actual').glob('*/timed-binary-provenance.json'))
    for proof in ('audit-final-cpu-proof-20261005-05', 'final-aux-cpu-proof-20261005-02'):
        paths.append(RUN / 'tools/selftests' / proof / 'evidence.json')
    entries = {}
    for path in sorted(set(paths)):
        if path.name.startswith('._'):
            continue
        if not path.is_file() or path.is_symlink() or not path.resolve().is_relative_to(PROJECT):
            raise SystemExit('unsafe or missing package input: ' + str(path))
        if path.suffix not in allowed and path.name not in ('CMakeLists.txt', 'FRONTIER_ACTIVE_RUN', 'plan.sha256'):
            raise SystemExit('unexpected package type: ' + str(path))
        entries[str(path.relative_to(PROJECT.parent))] = sha(path)
    DESTINATION.parent.mkdir(exist_ok=True)
    with zipfile.ZipFile(DESTINATION, 'x', zipfile.ZIP_DEFLATED) as archive:
        for relative in entries:
            archive.write(PROJECT.parent / relative, relative)
    with zipfile.ZipFile(DESTINATION) as archive:
        if archive.testzip() is not None:
            raise SystemExit('zip integrity failure')
        for relative, expected in entries.items():
            if hashlib.sha256(archive.read(relative)).hexdigest() != expected:
                raise SystemExit('archived SHA differs: ' + relative)
    manifest = dict(file=str(DESTINATION.relative_to(PROJECT)), sha256=sha(DESTINATION),
                    bytes=DESTINATION.stat().st_size, file_count=len(entries),
                    formal_source_sha256=decision['formal_source_sha256'],
                    decision=decision['decision'],
                    excluded=['datasets', 'executables', 'code objects', 'build directories',
                              'raw timing logs', 'credentials'], entries=entries)
    with DESTINATION.with_suffix('.manifest.json').open('x') as stream:
        json.dump(manifest, stream, ensure_ascii=False, indent=2); stream.write('\n')
    print(json.dumps({k: v for k, v in manifest.items() if k != 'entries'}, ensure_ascii=False))


if __name__ == '__main__':
    main()
