#!/usr/bin/env python3
"""Export completed frozen final evidence as ordinary-file bytes, never GPU."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
import shutil
import tarfile

import audit_final_independent as audit

ROOT = Path(__file__).resolve().parents[1]


def mirror_file(destination, source, expected):
    destination.parent.mkdir(parents=True, exist_ok=True)
    audit.ensure(not destination.is_symlink(), 'refuse artifact symlink: ' + str(destination))
    for ancestor in destination.parents:
        if ancestor == ROOT:
            break
        audit.ensure(not ancestor.is_symlink(), 'refuse artifact parent symlink: ' + str(ancestor))
    if destination.exists():
        audit.ensure(destination.is_file() and audit.sha(destination) == expected,
                     'refuse different existing artifact: ' + str(destination))
    else:
        with Path(source).open('rb') as src, destination.open('xb') as dst:
            shutil.copyfileobj(src, dst, 1 << 20)
        audit.ensure(audit.sha(destination) == expected, 'source changed while copying: ' + str(source))


def export(directory, output, artifact_roots=()):
    audit.ensure(not output.exists() and not output.is_symlink(), 'refuse existing archive output')
    plan = audit.validate_plan(directory)
    frozen, _ = audit.verify_frozen_artifacts(directory, plan, artifact_roots)
    # Export only a completed queue; metadata/hash checks, no timing summary.
    expected = {t['id'] for t in plan['tasks']} | {f'r{r:02d}-state-before' for r in range(7)}
    for suffix in ('.log', '.exit', '.command.json'):
        audit.ensure({p.name[:-len(suffix)] for p in directory.glob('r*' + suffix)} == expected,
                     'missing/extra raw queue artifact: ' + suffix)
    for task in plan['tasks']:
        audit.evidence(directory, task)
    for r in range(7):
        audit.evidence(directory, dict(id=f'r{r:02d}-state-before', version='environment', panel='environment', kind='state',
                                      round=r, command=['rocm-smi'], cwd=plan['execution_root'], files=[], expected_cases=0))
    artifacts = directory / 'artifacts'
    artifacts.mkdir(exist_ok=True)
    audit.ensure(not artifacts.is_symlink(), 'artifact root must be an ordinary directory')
    for relative, record in frozen['checked_files'].items():
        mirror_file(artifacts / relative, record['path'], record['sha256'])
    build_roots = [Path(p) / 'final-build-logs' for p in artifact_roots] + [ROOT / 'final-build-logs']
    build = next((p for p in build_roots if p.is_dir()), None)
    audit.ensure(build is not None, 'final-build-logs directory missing')
    logs = sorted(p for p in build.rglob('*') if p.is_file() and not p.name.startswith('._'))
    audit.ensure(bool(logs), 'final build logs empty')
    for p in logs:
        if p.name.endswith('.command.json'):
            meta = audit.load(p); stem = p.name[:-len('.command.json')]
            audit.ensure(meta.get('exit_code') == 0 and (p.parent / (stem + '.exit')).read_text().strip() == '0' and
                         meta.get('log_sha256') == audit.sha(p.parent / (stem + '.log')), 'build triplet failed/incomplete: ' + str(p))
        mirror_file(artifacts / 'final-build-logs' / p.relative_to(build), p, audit.sha(p))
    # rglob yields logical paths; regular-byte addfile never stores symlinks or
    # devices, including for source files originally reached through symlinks.
    payload = sorted(p for p in directory.rglob('*') if p.is_file() and not p.name.startswith('._') and p.name != 'export-evidence-manifest.json')
    entries = {str(p.relative_to(directory)): dict(sha256=audit.sha(p), bytes=p.stat().st_size) for p in payload}
    manifest = dict(schema_version=1, created_utc=datetime.now(timezone.utc).isoformat(), exporter_sha256=audit.sha(__file__),
                    plan_sha256=audit.sha(directory / 'plan.json'), archive_root='final-paired/' + directory.name,
                    dereferenced_regular_files_only=True, GPU_executed=False, timing_recomputed=False,
                    frozen_file_count=len(frozen['checked_files']), raw_processes=len(expected), files=entries)
    manifest_path = directory / 'export-evidence-manifest.json'
    audit.ensure(not manifest_path.exists(), 'refuse overwrite previous export manifest')
    with manifest_path.open('x') as stream:
        json.dump(manifest, stream, ensure_ascii=False, indent=2); stream.write('\n')
    payload.append(manifest_path)
    mode = 'x:gz' if str(output).endswith('.gz') else 'x'
    with tarfile.open(output, mode) as archive:
        for p in payload:
            relative = p.relative_to(directory)
            expected_sha = entries[str(relative)]['sha256'] if p != manifest_path else audit.sha(p)
            info = tarfile.TarInfo('final-paired/' + directory.name + '/' + str(relative))
            info.size = p.stat().st_size; info.mode = 0o644; info.mtime = int(p.stat().st_mtime)
            with p.open('rb') as stream:
                archive.addfile(info, stream)
            audit.ensure(audit.sha(p) == expected_sha, 'file changed while archiving: ' + str(relative))
    return dict(archive=str(output), archive_sha256=audit.sha(output), bytes=output.stat().st_size,
                files=len(payload), frozen_files=len(frozen['checked_files']), raw_processes=len(expected),
                manifest_sha256=audit.sha(manifest_path))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--name', required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--artifact-root', action='append', type=Path, default=[])
    args = parser.parse_args()
    audit.ensure(re.fullmatch(r'[A-Za-z0-9_-]+', args.name) is not None, 'invalid output label')
    try:
        result = export(ROOT / 'final-paired' / args.name, args.output, args.artifact_root)
        print('FINAL_EVIDENCE_EXPORTED', json.dumps(result))
    except (OSError, ValueError, KeyError, TypeError) as error:
        raise SystemExit('FINAL_EVIDENCE_EXPORT_FAIL: ' + str(error))


if __name__ == '__main__':
    main()
