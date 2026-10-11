"""Local fixture tests; no SSH or DCU commands are executed."""
import base64
import contextlib
import fcntl
import hashlib
import importlib.machinery
import importlib.util
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import p2_new_common as common

HERE = Path(__file__).resolve().parent


def load_command(name):
    loader = importlib.machinery.SourceFileLoader(name.replace('-','_'), str(HERE/name))
    spec = importlib.util.spec_from_loader(loader.name,loader)
    module = importlib.util.module_from_spec(spec)
    loader.exec_module(module)
    return module


def valid_log():
    lines = ['===== 1/4 环境 =====','===== 2/4 编译 =====','===== 3/4 全量正确性 =====']
    for name in common.BUILTIN_NAMES:
        lines += [f'[case] {name}  M=1024 K=1024 N=256 nnz=100',
                  '  正确性: PASS  (max_abs_err=1.0e-6)']
    lines.append('正确性汇总: 4/4 通过')
    for name in common.STATIC_NAMES+common.DYNAMIC_NAMES:
        lines += [f'[case] /dataset/{name}  M=1024 K=1024 N=256 nnz=100',
                  '  正确性: PASS  (max_abs_err=1.0e-6)','正确性汇总: 1/1 通过']
    lines.append('===== 4/4 静态数据性能（50 次） =====')
    for name in common.STATIC_NAMES:
        lines += [f'[case] /dataset/{name}  M=1024 K=1024 N=256 nnz=100',
                  '  性能: ns_spmm=1.200 ms  baseline=1.200 ms  加速比=1.00x  吞吐=1.00 GFLOP/s']
    return '\n'.join(lines+['ALL PUBLIC TESTS PASSED'])+'\n'


def fixture(root, run_script=None):
    files = {}
    for name in common.REFERENCE_CODE:
        files['reference/测试代码/'+name] = (
            run_script.encode() if name == 'run_all.sh' and run_script else b'public fixture\n')
    for name in common.STATIC_NAMES:
        files['reference/数据集/'+name] = b'dataset fixture\n'
    for name in common.DYNAMIC_NAMES:
        files['reference/数据集/dynamic/'+name] = b'frame fixture\n'
    files['baseline/solution_template.hip'] = (
        common.REPO/'problem-2/experiments/20261003-113747/original/solution_template.hip').read_bytes()
    for name,data in files.items():
        path = root/name
        path.parent.mkdir(parents=True,exist_ok=True)
        path.write_bytes(data)
    manifest = {'files':[{'path':name,'sha256':common.sha256(data)} for name,data in files.items()],
                'local_protected':[{'path':'fixture','sha256':common.sha256(b'fixture')}]}
    raw = (json.dumps(manifest,ensure_ascii=False,indent=2)+'\n').encode()
    (root/'reference-manifest.json').write_bytes(raw)
    return common.sha256(raw)


def sync_fixture_script(root,payload):
    script = common.sync_remote_script(payload)
    script = script.replace(
        "root = Path('/work/home/scnuz0kitg/p2-workspace-20261008')",
        'root = Path('+repr(str(root))+')')
    # Skip only the production identity condition in the local filesystem fixture.
    # The unmodified identity rejection is separately tested below.
    script = script.replace(
        "if pwd.getpwuid(os.getuid()).pw_name != 'scnuz0kitg' or os.environ.get('HOME') != '/work/home/scnuz0kitg':",
        'if False:')
    return subprocess.run([sys.executable,'-c',script],capture_output=True,text=True)


class ParserTests(unittest.TestCase):
    def test_full_public_log(self):
        result = common.parse_public_log(valid_log(),0)
        self.assertTrue(result['success'])
        self.assertEqual(result['correctness_passed'],18)
        self.assertEqual(len(result['benchmarks']),6)

    def test_nonzero_never_passes(self):
        self.assertFalse(common.parse_public_log(valid_log(),37)['success'])

    def test_missing_marker_and_named_case(self):
        self.assertFalse(common.parse_public_log(valid_log().replace('ALL PUBLIC TESTS PASSED',''),0)['success'])
        self.assertFalse(common.parse_public_log(valid_log().replace('frame_07.bin','frame_06.bin'),0)['success'])

    def test_wrong_pass_and_duplicate_benchmark(self):
        self.assertFalse(common.parse_public_log(valid_log().replace('正确性: PASS','正确性: FAIL',1),0)['success'])
        self.assertFalse(common.parse_public_log(valid_log().replace(common.STATIC_NAMES[-1],common.STATIC_NAMES[0]),0)['success'])

    def test_invalid_performance_rejected(self):
        for value in ('nan','inf','0.000','-1.000'):
            self.assertFalse(common.parse_public_log(valid_log().replace('ns_spmm=1.200','ns_spmm='+value,1),0)['success'])

    def test_stages(self):
        self.assertEqual(common.parse_public_log('===== 2/4 编译 =====\nerror',2)['failure_stage'],'compile')
        self.assertEqual(common.parse_public_log('P2_PREFLIGHT_FAILED: bad hash',1)['failure_stage'],'preflight')


class SyncTests(unittest.TestCase):
    def test_local_source_and_anchor(self):
        data, sha = common.local_source()
        self.assertEqual(sha,common.sha256(data))
        _, anchor = common.local_manifest()
        self.assertEqual(anchor,'74343d6ac3667bc76b2c5d1dc6196b5a9f534a76e82a575cb7342709c3129fed')

    def test_dryrun_only_inspects(self):
        command = load_command('sync-second-new')
        calls = []
        def remote(payload):
            calls.append(payload)
            return {'manifest':{},'source_sha256':'a'*64,'reference_manifest_sha256':'b'*64}
        with mock.patch.object(command,'local_source',return_value=(b'source','a'*64)), \
             mock.patch.object(command,'local_manifest',return_value=({},'b'*64)), \
             mock.patch.object(command,'ssh_sync',side_effect=remote), \
             mock.patch.object(sys,'argv',['sync-second-new','--dry-run']), \
             contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(command.main(),0)
        self.assertEqual([call['action'] for call in calls],['inspect'])
        self.assertNotIn('content_base64',calls[0])

    def test_anchor_mismatch_prevents_upload(self):
        command = load_command('sync-second-new')
        with mock.patch.object(command,'local_source',return_value=(b'source','a'*64)), \
             mock.patch.object(command,'local_manifest',return_value=({},'b'*64)), \
             mock.patch.object(command,'ssh_sync',return_value={
                 'source_sha256':'a'*64,'reference_manifest_sha256':'c'*64}) as remote, \
             mock.patch.object(sys,'argv',['sync-second-new']), \
             contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(command.main(),1)
        self.assertEqual(remote.call_count,1)

    def test_snapshot_create_repeat_conflict(self):
        with tempfile.TemporaryDirectory(prefix='p2-sync-',dir='/private/tmp') as temp:
            root = Path(temp).resolve()
            anchor = fixture(root)
            source = b'allowed source fixture\n'
            sha = common.sha256(source)
            inspected = sync_fixture_script(root,{'action':'inspect','source_sha256':sha})
            self.assertEqual(inspected.returncode,0,inspected.stderr)
            self.assertFalse((root/'source-snapshots').exists())
            payload = {'action':'upload','source_sha256':sha,'manifest_sha256':anchor,
                       'content_base64':base64.b64encode(source).decode()}
            first = sync_fixture_script(root,payload)
            self.assertEqual(first.returncode,0,first.stderr)
            self.assertTrue(json.loads(first.stdout)['created'])
            repeat = sync_fixture_script(root,payload)
            self.assertEqual(repeat.returncode,0,repeat.stderr)
            self.assertFalse(json.loads(repeat.stdout)['created'])
            target = root/'source-snapshots'/sha/'solution_template.hip'
            target.write_bytes(b'conflict')
            conflict = sync_fixture_script(root,payload)
            self.assertNotEqual(conflict.returncode,0)
            self.assertEqual(target.read_bytes(),b'conflict')

    def test_unmodified_identity_rejects_local_account(self):
        script = common.sync_remote_script({'action':'inspect','source_sha256':'a'*64})
        result = subprocess.run([sys.executable,'-c',script],capture_output=True,text=True)
        self.assertNotEqual(result.returncode,0)
        self.assertIn('Refusing remote identity',result.stderr)


class ContainerFixtureTests(unittest.TestCase):
    def execute(self,root,anchor,source,run_id,tee_path=None):
        sha = common.sha256(source)
        snapshot = root/'source-snapshots'/sha/'solution_template.hip'
        snapshot.parent.mkdir(parents=True,exist_ok=True)
        snapshot.write_bytes(source)
        script = common.container_run_script({
            'run_id':run_id,'baseline':False,'iters':50,
            'source_sha256':sha,'manifest_sha256':anchor})
        script = script.replace("root = Path('/root/private_data/p2-workspace-20261008')",
                                'root = Path('+repr(str(root))+')')
        if tee_path is not None:
            script = script.replace("status = subprocess.run(",
                                    "env['PATH'] = "+repr(str(tee_path))+"+os.pathsep+env['PATH']\nstatus = subprocess.run(")
        return subprocess.run([sys.executable,'-c',script],capture_output=True,text=True)

    def test_official_failure_preserved_and_no_reuse(self):
        with tempfile.TemporaryDirectory(prefix='p2-run-',dir='/private/tmp') as temp:
            root = Path(temp).resolve()
            anchor = fixture(root,"#!/bin/bash\necho '===== 2/4 编译 ====='\necho broken >&2\nexit 37\n")
            run_id = '20261008T120000Z-0123456789ab'
            result = self.execute(root,anchor,b'fixture source',run_id)
            self.assertEqual(result.returncode,37,result.stderr)
            self.assertEqual((root/'runs'/run_id/'exit-code.txt').read_text(),'37\n')
            self.assertIn('broken',(root/'runs'/run_id/'run.log').read_text())
            repeated = self.execute(root,anchor,b'fixture source',run_id)
            self.assertNotEqual(repeated.returncode,0)
            self.assertIn('P2_PREFLIGHT_FAILED',repeated.stderr)

    def test_reference_postcheck_rejects_changes(self):
        with tempfile.TemporaryDirectory(prefix='p2-run-',dir='/private/tmp') as temp:
            root = Path(temp).resolve()
            target = root/'reference/测试代码/ns_spmm.h'
            command = "#!/bin/bash\nprintf 'changed' > "+__import__('shlex').quote(str(target))+"\nexit 0\n"
            anchor = fixture(root,command)
            result = self.execute(root,anchor,b'fixture source','20261008T120000Z-0123456789ac')
            self.assertNotEqual(result.returncode,0)
            self.assertIn('P2_REFERENCE_POSTCHECK_FAILED',result.stderr)

    def test_tee_failure_preserved(self):
        with tempfile.TemporaryDirectory(prefix='p2-run-',dir='/private/tmp') as temp:
            root = Path(temp).resolve()
            command = "#!/bin/bash\necho output\nexit 0\n"
            anchor = fixture(root,command)
            fake_bin = root/'fake-bin'
            fake_bin.mkdir()
            fake_tee = fake_bin/'tee'
            fake_tee.write_text('#!/bin/bash\ncat\nexit 9\n')
            fake_tee.chmod(0o700)
            result = self.execute(root,anchor,b'fixture source','20261008T120000Z-0123456789ad',fake_bin)
            self.assertEqual(result.returncode,9,result.stderr)

    def test_workspace_lock_blocks_second_run(self):
        with tempfile.TemporaryDirectory(prefix='p2-lock-',dir='/private/tmp') as temp:
            root = Path(temp).resolve()
            anchor = fixture(root,'#!/bin/bash\nexit 0\n')
            with (root/'.p2-test.lock').open('wb') as lock:
                fcntl.flock(lock.fileno(),fcntl.LOCK_EX|fcntl.LOCK_NB)
                result = self.execute(root,anchor,b'fixture source','20261008T120000Z-0123456789ae')
            self.assertNotEqual(result.returncode,0)
            self.assertIn('persistent workspace lock',result.stderr)
            self.assertFalse((root/'runs').exists())


if __name__ == '__main__':
    unittest.main()
