#!/usr/bin/env python3
"""Check the sealed final-package in a separately identified current container.

init/build/public retain the tested source-check workflow.  The final ZIP binds
the PDF, completed QA, source-acceptance decision and every manifest file.  New
container reproduction never contributes observations to the earlier six pairs.
Only an explicit CLI invocation contacts the new-account driver.
"""
import argparse
import hashlib
import json
import math
from pathlib import Path, PurePosixPath
import shlex
import stat
import sys
import zipfile

sys.dont_write_bytecode = True
SOURCE_TOOL_SHA256 = 'e20df7914856f1c153e51ab002e76c75085ece857c80e9edc2c19233c74e6f3a'
if hashlib.sha256((Path(__file__).resolve().parent/'archive_check_new.py').read_bytes()).hexdigest() != SOURCE_TOOL_SHA256:
    raise ValueError('The independently reviewed source-check workflow changed')
import archive_check_new as source_check
from research_new import ROUND, REMOTE, REMOTE_SETUP, local_manifest, remote_call

SOURCES = source_check.SOURCES
FREEZE_SHA256 = source_check.FREEZE_SHA256
SOURCE_ZIP_SHA256 = 'f9c9f5b16e4b0d5b2b0f3f014b62d58ab83814ea39f415d75ec75c966a0624ce'
REPORT_PDF_SHA256 = '0376cf04b6f9ecd16914b93742b8e03a4120ce41d11b4eaa7592ffc2294e979d'
CURRENT_POD = 'cgrp-rd5juhy3-7655ddb6f5-lrzm2'
CURRENT_UID = '71b188d0-c3dc-47d9-9930-c57b02b86771'
CURRENT_NODE = '10.20.1.36'
RUNTIME_LOG = ROUND/'logs/20261016T094152Z-38a45042-current-container-runtime/run.log'
RUNTIME_SHA256 = '252ed851b2f6b5ca9012caba4961002d62ac874f97513b5e7072482703820fe0'
POD_IDENTITY = ROUND/'logs/20261016T094151Z-current-pod-recovery/identity.json'
QA_PATH = 'evidence/report-visual-review.json'
DECISION_PATH = 'evidence/final-delivery-decision.json'


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def regular(path):
    path = Path(path).absolute()
    require(path.is_file() and not path.is_symlink() and path.resolve() == path,
            'Missing/nonregular/symlinked input: ' + str(path))
    return path


def strict_json(raw):
    def pairs(items):
        result = {}
        for key, value in items:
            require(key not in result, 'Duplicate JSON field: ' + key)
            result[key] = value
        return result
    def bad(value):
        raise ValueError('Nonfinite JSON constant: ' + value)
    def floating(value):
        result = float(value)
        require(math.isfinite(result), 'Nonfinite JSON number')
        return result
    return json.loads(raw, object_pairs_hook=pairs, parse_constant=bad, parse_float=floating)


def same(got, expected, label):
    require(json.dumps(got, sort_keys=True, allow_nan=False) ==
            json.dumps(expected, sort_keys=True, allow_nan=False), label + ' differs')


def current_environment():
    """Bind this explicit new-Pod allocation/free receipt, never an old runtime."""
    identity_raw = regular(POD_IDENTITY).read_bytes()
    identity = strict_json(identity_raw)
    require(identity['name'] == CURRENT_POD and identity['uid'] == CURRENT_UID and
            identity['node'] == CURRENT_NODE, 'Current Pod identity changed; review a new protocol')
    containers = identity['containers']
    require(len(containers) == 1 and containers[0]['name'] == 'container-0' and
            containers[0]['ready'] is True and type(containers[0]['restarts']) is int and
            containers[0]['restarts'] == 0 and set(containers[0]['state']) == {'running'},
            'Current Pod is not the reviewed ready/zero-restart container')
    raw = regular(RUNTIME_LOG).read_bytes()
    require(digest(raw) == RUNTIME_SHA256 and
            regular(RUNTIME_LOG.parent/'exit-code.txt').read_bytes().strip() == b'0',
            'Current-container runtime evidence changed/incomplete')
    lines = raw.decode('utf-8').splitlines()
    preamble = ('** WARNING: connection is not using a post-quantum key exchange algorithm.',
                '** This session may be vulnerable to "store now, decrypt later" attacks.',
                '** The server may need to be upgraded. See https://openssh.com/pq.html')
    if tuple(lines[:3]) == preamble:
        lines = lines[3:]
    require(len(lines) == 9, 'Current runtime marker inventory differs')
    def record(index, tag):
        require(lines[index].startswith(tag + ' '), 'Missing current runtime ' + tag)
        return strict_json(lines[index][len(tag) + 1:])
    same(record(0, 'CURRENT_CONTAINER_IDENTITY'), dict(hostname=CURRENT_POD, expected_pod=identity),
         'Current runtime Pod binding')
    for index, api in enumerate(('hipInit', 'hipSetDevice', 'hipMalloc128', 'hipFree'), 1):
        expected = dict(api=api, status=0)
        if api == 'hipMalloc128':
            expected['allocated'] = True
        same(record(index, 'CURRENT_RUNTIME_API'), expected, 'Current runtime allocation/free API')
    device = record(5, 'CURRENT_DEVICE')
    same(device, dict(name='Z200SM_80', arch='gfx906:sramecc+:xnack-', compute_units=64, hip='6.1.25065'),
         'Current runtime actual device')
    same(lines[6:], ['CURRENT_HIP_ALLOCATION_FREE_PASS', 'CURRENT_RUNTIME_PROCESS_EXIT 0',
                     'CURRENT_CONTAINER_RUNTIME_PASS'], 'Current runtime completion')
    return dict(expected_pod=identity, identity_sha256=digest(identity_raw),
                runtime_log_sha256=digest(raw), runtime_exit_file_sha256=digest((RUNTIME_LOG.parent/'exit-code.txt').read_bytes()),
                runtime_device=device, identity_file=str(POD_IDENTITY), runtime_log=str(RUNTIME_LOG))


def archive_files(path, root):
    regular(path)
    require(path.resolve().parent == ROUND/'artifacts' and path.suffix == '.zip',
            'Require an ordinary ZIP in this round artifacts')
    prefix = root + '/'
    with zipfile.ZipFile(path) as z:
        infos = z.infolist()
        names = [info.filename for info in infos]
        require(names and len(names) == len(set(names)), 'Duplicate/empty ZIP inventory')
        for info in infos:
            rel = PurePosixPath(info.filename)
            kind = stat.S_IFMT(info.external_attr >> 16)
            require(str(rel) == info.filename and not rel.is_absolute() and '..' not in rel.parts and
                    '\\' not in info.filename and info.filename.startswith(prefix) and len(rel.parts) >= 2 and
                    not info.is_dir() and kind in (0, stat.S_IFREG) and not info.flag_bits & 1,
                    'Unsafe/nonregular/encrypted ZIP member')
        require(z.testzip() is None, 'ZIP CRC failure')
        files = {name[len(prefix):]: z.read(name) for name in names}
    manifest = strict_json(files['MANIFEST.json'])
    listed = {}
    for entry in manifest['files']:
        require(set(entry) == {'path', 'sha256', 'size'} and isinstance(entry['path'], str),
                'Manifest field inventory differs')
        name = entry['path']
        require(name not in listed and name not in ('MANIFEST.json', 'SHA256SUMS') and name in files,
                'Duplicate/missing manifest file')
        require(type(entry['size']) is int and entry['size'] == len(files[name]) and
                entry['sha256'] == digest(files[name]), 'Manifest file bytes differ: ' + name)
        listed[name] = entry['sha256']
    require(set(files) == set(listed) | {'MANIFEST.json', 'SHA256SUMS'}, 'Unlisted/missing archive file')
    sums = ''.join(value + '  ' + name + '\n' for name, value in
                   sorted(dict(listed, **{'MANIFEST.json': digest(files['MANIFEST.json'])}).items()))
    require(files['SHA256SUMS'].decode() == sums, 'SHA256SUMS differs')
    return files, listed


def inspect_archive(archive):
    """Local full-ZIP review; no compiler, device query or remote execution."""
    archive = Path(archive).absolute()
    files, listed = archive_files(archive, 'final-package')
    old_zip = regular(ROUND/'artifacts/problem-2-source-check-20261016.zip')
    require(digest(old_zip.read_bytes()) == SOURCE_ZIP_SHA256, 'Previously tested source-check ZIP changed')
    old_identity = source_check.inspect_archive(old_zip)
    old, _ = archive_files(old_zip, 'source-package')
    # The final document seal may change README/STATUS and add evidence/docs.
    # Every other tested source-package byte, including all validators/data and
    # portable scripts, must survive unchanged.
    identical = {name: raw for name, raw in old.items()
                 if name not in ('README.md', 'STATUS.json', 'MANIFEST.json', 'SHA256SUMS')}
    for name, raw in identical.items():
        require(name in files and files[name] == raw, 'Tested source/validator/data/script bytes changed: ' + name)
    for prefix in ('测试代码/', '数据集/', 'validation/', 'data/', 'references/', 'scripts/'):
        require({name for name in files if name.startswith(prefix)} ==
                {name for name in old if name.startswith(prefix)}, 'Frozen file inventory changed: ' + prefix)
    freeze = strict_json(files['acceptance-freeze.json'])
    require(digest(files['acceptance-freeze.json']) == FREEZE_SHA256, 'Final freeze differs')
    same(freeze['candidates'], SOURCES, 'Final source identities')
    status = strict_json(files['STATUS.json'])
    require(status['status'] == 'FROZEN_FINAL_DELIVERY' and status['submitted_final'] is False and
            status['final_acceptance'] is True and status['final_archive_receipt_external'] is True,
            'Final delivery status/externally recorded archive-test boundary differs')
    require(status['candidate_source_sha256'] == SOURCES['wave64_fp64_guarded'] and
            status['control_source_sha256'] == SOURCES['current_control'], 'Final status sources differ')
    decision_raw = files[DECISION_PATH]
    require(decision_raw == files['evidence/reviews/final-delivery-decision.json'] ==
            regular(ROUND/'reviews/final-delivery-decision.json').read_bytes(), 'Final decision aliases/original differ')
    decision = strict_json(decision_raw)
    require(decision['schema'] == 'problem2_final_delivery_decision_v1' and decision['allow_delivery'] is True and
            decision['qualified'] is True and decision['synthetic'] is False and decision['decision'] == 'PROMOTE_D429' and
            decision['candidate_source_sha256'] == SOURCES['wave64_fp64_guarded'] and
            decision['control_source_sha256'] == SOURCES['current_control'] and
            decision['freeze_sha256'] == FREEZE_SHA256, 'Final frozen-source decision is not accepted')
    require(status['decision_sha256'] == digest(decision_raw), 'Status decision SHA differs')
    pdf = files['report.pdf']
    require(pdf.startswith(b'%PDF-') and digest(pdf) == REPORT_PDF_SHA256, 'Sealed report PDF differs')
    qa = strict_json(files[QA_PATH])
    require(qa['schema'] == 'problem2_final_report_qa_v1' and
            qa['visual_review'] == 'PASS_manual_all_16_pages' and type(qa['page_count']) is int and
            qa['page_count'] == qa['rendered_pages'] == 16 and qa['page_count'] <= qa['max_pages'] <= 20 and
            qa['source_sha256'] == SOURCES['wave64_fp64_guarded'] and qa['freeze_sha256'] == FREEZE_SHA256 and
            qa['pdf_sha256'] == digest(pdf), 'Completed PDF/source/freeze QA is missing/different')
    require(len(qa['text_bounds']) == qa['page_count'] and
            [entry['page'] for entry in qa['text_bounds']] == list(range(1, qa['page_count'] + 1)) and
            all(entry['text_blocks_inside_page'] is True for entry in qa['text_bounds']), 'PDF page bounds QA incomplete')
    require(qa['inputs'].get(str(ROUND/'reviews/final-delivery-decision.json')) == digest(decision_raw),
            'QA current-round decision input SHA differs')
    environment = current_environment()
    runtime_member = 'evidence/logs/20261016T094152Z-38a45042-current-container-runtime/run.log'
    require(files[runtime_member] == regular(RUNTIME_LOG).read_bytes(), 'Final package current runtime evidence differs')
    require(decision['environment']['pod'] != environment['expected_pod']['name'],
            'This protocol requires explicit separation from the earlier accepted measurement Pod')
    critical = {name: digest(raw) for name, raw in identical.items()}
    for name in ('STATUS.json', 'report.pdf', 'report.md', QA_PATH, DECISION_PATH,
                 'evidence/reviews/final-delivery-decision.json', runtime_member):
        critical[name] = listed[name]
    return dict(archive_sha256=digest(regular(archive).read_bytes()), package_root='final-package',
                package_manifest_sha256=digest(files['MANIFEST.json']), reproduce_sha256=digest(files['scripts/reproduce.py']),
                freeze_sha256=FREEZE_SHA256, sources=SOURCES, critical_sha256=critical, file_count=len(files),
                source_check_archive_sha256=SOURCE_ZIP_SHA256,
                source_check_manifest_sha256=old_identity['package_manifest_sha256'],
                tested_package_identical_file_count=len(identical), report_pdf_sha256=digest(pdf),
                report_qa_sha256=digest(files[QA_PATH]), decision_sha256=digest(decision_raw),
                current_environment=environment,
                accepted_primary_environment=dict(instance_id=decision['environment']['instance_id'],
                    pod=decision['environment']['pod'], scope='Earlier frozen six-pair/auxiliary measurements; not rerun or merged here'))


ENVIRONMENT_SCRIPT = r'''
import socket
def final_archive_environment(label):
    expected=payload['current_environment'];hostname=socket.gethostname()
    if hostname!=expected['expected_pod']['name']:raise RuntimeError('Current Pod changed: hostname differs')
    observed_uid=os.environ.get('POD_UID')
    if observed_uid is not None and observed_uid!=expected['expected_pod']['uid']:raise RuntimeError('Current Pod UID environment differs')
    import torch
    if not torch.cuda.is_available() or torch.cuda.device_count()<1:raise RuntimeError('No actual HIP device for final archive')
    props=torch.cuda.get_device_properties(0)
    actual=dict(name=props.name,arch=props.gcnArchName,compute_units=props.multi_processor_count,hip=str(torch.version.hip),torch=str(torch.__version__),device_count=torch.cuda.device_count())
    wanted=expected['runtime_device']
    if actual['name']!=wanted['name'] or actual['arch']!=wanted['arch'] or actual['compute_units']!=wanted['compute_units'] or not actual['hip'].startswith(wanted['hip']):raise RuntimeError('Actual final archive torch device differs from current runtime gate')
    result=dict(label=label,mode=payload['mode'],hostname=hostname,expectedPod=expected['expected_pod'],observed_pod_uid_env=observed_uid,
        pod_uid_basis='Saved Kubernetes identity plus remote hostname equality; POD_UID independently compared only when exposed',torch_actual_properties=actual,
        runtime_gate_raw_sha256=expected['runtime_log_sha256'],identity_sha256=expected['identity_sha256'],archive_sha256=payload['archive_sha256'],
        accepted_primary_environment=payload['accepted_primary_environment'],scope='Current-container final ZIP rebuild/public reproduction; never merge observations into earlier primary or auxiliary scores')
    print('FINAL_ARCHIVE_ENVIRONMENT '+json.dumps(result),flush=True)
    return result
final_environment_before=final_archive_environment('before')
'''

# Retain the audited init/extract/build/public grammar and command/receipt
# checks.  Adapt the upload name and describe the added device metadata query;
# folder/root come from the bound payload.
require(source_check.ARCHIVE_SCRIPT.startswith(REMOTE_SETUP), 'Source-check remote setup differs')
SOURCE_BODY = source_check.ARCHIVE_SCRIPT[len(REMOTE_SETUP):]
require(SOURCE_BODY.count('p2-source-check-') == 2, 'Source-check upload grammar changed')
FINAL_BODY = SOURCE_BODY.replace('p2-source-check-', 'p2-final-')
SOURCE_BUILD_SCOPE = 'Fresh extracted portable source build only; no hipMalloc/kernel/test execution. Rebuilt official ELF hashes are independent of frozen matched ELF hashes.'
require(FINAL_BODY.count(SOURCE_BUILD_SCOPE) == 1, 'Source-check build scope grammar changed')
FINAL_BODY = FINAL_BODY.replace(SOURCE_BUILD_SCOPE,
    'Fresh extracted final-package source build plus actual torch device metadata queries; no evaluator/kernel test execution. Rebuilt official ELF hashes are independent of frozen matched ELF hashes.')
ARCHIVE_SCRIPT = REMOTE_SETUP + ENVIRONMENT_SCRIPT + FINAL_BODY + r'''
final_environment_after=final_archive_environment('after')
if final_environment_before['torch_actual_properties']!=final_environment_after['torch_actual_properties']:raise RuntimeError('Final archive device properties changed')
print('FINAL_ARCHIVE_RECEIPT '+json.dumps(dict(mode=payload['mode'],archive_sha256=payload['archive_sha256'],package_root=payload['package_root'],
    package_manifest_sha256=payload['package_manifest_sha256'],report_pdf_sha256=payload['report_pdf_sha256'],report_qa_sha256=payload['report_qa_sha256'],decision_sha256=payload['decision_sha256'],
    source_check_archive_sha256=payload['source_check_archive_sha256'],tested_package_identical_file_count=payload['tested_package_identical_file_count'],
    freeze_sha256=payload['freeze_sha256'],sources=payload['sources'],current_environment=payload['current_environment'],
    scope='Exact final ZIP new-container reproduction; earlier frozen source acceptance remains separate; not submitted to contest')),flush=True)
print('FINAL_ARCHIVE_CHECK_PASS '+payload['mode'],flush=True)
'''


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode', choices=['init', 'build', 'public'])
    parser.add_argument('--archive', type=Path, default=ROUND/'artifacts/problem-2-final-20261016.zip')
    args = parser.parse_args()
    identity = inspect_archive(args.archive)
    _, manifest_sha = local_manifest()
    payload = dict(remote=REMOTE, manifest_sha256=manifest_sha, mode=args.mode,
                   folder='final-' + identity['archive_sha256'][:16], **identity)
    command = 'python3 -c ' + shlex.quote('payload = ' + repr(payload) + '\n' + ARCHIVE_SCRIPT)
    return remote_call('final-archive-' + args.mode, command)[0]


if __name__ == '__main__':
    sys.exit(main())
