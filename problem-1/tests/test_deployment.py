"""Test installation isolation and stop-on-error behavior without a DCU."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
PACKAGE = ROOT / '交付包/batch-fix-package'


class DeploymentTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name) / '含空格 code'
        self.root.mkdir()
        for name in ('check_env.py', 'baseline/baseline.py', 'eval/evaluate.py',
                     'eval/metrics.py', 'data/dataset_A_correctness.jsonl',
                     'data/dataset_A_reference.json', 'submission/submission.py'):
            p = self.root / name
            p.parent.mkdir(exist_ok=True)
            p.write_text('original-' + name)

    def test_installation_preserves_originals_and_is_repeatable(self):
        before = {p: p.read_bytes() for p in self.root.rglob('*') if p.is_file()}
        for _ in range(2):
            result = subprocess.run([sys.executable, str(PACKAGE/'install.py'),
                                     '--code-root', str(self.root)], capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)
        installs = list(self.root.glob('submission_batch_fixed_*'))
        self.assertEqual(len(installs), 2)
        for p, content in before.items():
            self.assertEqual(p.read_bytes(), content)
        for dest in installs:
            for name, digest in json.loads((PACKAGE/'SHA256.json').read_text()).items():
                self.assertEqual(hashlib.sha256((dest/name).read_bytes()).hexdigest(), digest)

    def test_corrupt_payload_is_rejected_before_installation(self):
        copy = Path(self.temp.name) / 'package'
        shutil.copytree(PACKAGE, copy)
        with (copy/'submission/submission.py').open('a') as f:
            f.write('\n# altered\n')
        result = subprocess.run([sys.executable, str(copy/'install.py'), '--code-root', str(self.root)],
                                capture_output=True, text=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('Checksum mismatch', result.stderr)
        self.assertFalse(list(self.root.glob('submission_batch_fixed_*')))

    def test_missing_reference_is_not_regenerated(self):
        (self.root/'data/dataset_A_reference.json').unlink()
        result = subprocess.run([sys.executable, str(PACKAGE/'install.py'), '--code-root', str(self.root)],
                                capture_output=True, text=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertFalse((self.root/'data/dataset_A_reference.json').exists())
        self.assertFalse(list(self.root.glob('submission_batch_fixed_*')))

    def test_verification_stops_at_failure_and_uses_installed_directory(self):
        dest = self.root / 'submission fixed'
        dest.mkdir()
        shutil.copy2(PACKAGE/'submission/verify_remote.sh', dest/'verify_remote.sh')
        fake = Path(self.temp.name) / 'fake-python'
        fake.write_text('#!' + sys.executable + '\n' + '''
import os,sys,json
from pathlib import Path
with open(os.environ['CALLS'], 'a') as f: f.write(json.dumps(sys.argv[1:])+'\\n')
stage=Path(sys.argv[1]).name
if stage == os.environ.get('FAIL_STAGE'): sys.exit(7)
''')
        fake.chmod(0o755)
        for fail, expected in [('check_env.py', 1), ('verify_submission.py', 2), ('', 3)]:
            calls = Path(self.temp.name) / ('calls-' + str(expected))
            env = dict(os.environ, PYTHON=str(fake), CALLS=str(calls), FAIL_STAGE=fail,
                       HF_HOME=str(self.root/'cache/hf'), XDG_CACHE_HOME=str(self.root/'cache/xdg'),
                       XDG_CONFIG_HOME=str(self.root/'cache/config'), MIOPEN_USER_DB_PATH=str(self.root/'cache/miopen'))
            result = subprocess.run(['bash', str(dest/'verify_remote.sh')], env=env,
                                    capture_output=True, text=True)
            recorded = [json.loads(line) for line in calls.read_text().splitlines()]
            self.assertEqual(len(recorded), expected, result.stdout + result.stderr)
            self.assertEqual(result.returncode, 7 if fail else 0)
            if not fail:
                args = recorded[-1]
                self.assertEqual(args[args.index('--submission')+1], str(dest))
                self.assertIn('/logs/batch-fix-', args[args.index('--out')+1])


if __name__ == '__main__':
    unittest.main(verbosity=2)
