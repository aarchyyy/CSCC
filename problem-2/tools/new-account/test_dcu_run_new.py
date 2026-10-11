#!/usr/bin/env python3
"""Exercise dcu-run-new with disposable SSH/Kubernetes mocks; no network calls."""
import base64
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


RUNNER = Path(__file__).with_name("dcu-run-new")
EXPECTED_KUBE = "/work/home/scnuz0kitg/.kube/20078-k8s1/account-1501687613687808-95ca83b5/config"
EXPECTED_NAMESPACE = "account-1501687613687808-95ca83b5"

MOCK_PROGRAM = r'''
import json, os, subprocess, sys
from pathlib import Path

tool = Path(sys.argv[0]).name
args = sys.argv[1:]
scenario = os.environ.get("MOCK_SCENARIO", "success")
with open(os.environ["MOCK_EVENTS"], "a") as f:
    f.write(json.dumps({"tool": tool, "args": args}, ensure_ascii=False) + "\n")

if tool == "ssh":
    expected = ["-T", "-o", "BatchMode=yes", "-o", "ConnectTimeout=15",
                "scnet-new", "bash", "-s", "--"]
    if args[:9] != expected or len(args) != 10 or not args[9].startswith("b64:"):
        print("mock ssh: unexpected route/options", file=sys.stderr)
        sys.exit(90)
    if scenario == "ssh_failure":
        print("mock ssh: connection failed", file=sys.stderr)
        sys.exit(255)
    env = os.environ.copy()
    env["HOME"] = "/work/home/scnuz0kitg" if scenario != "wrong_home" else "/unexpected/home"
    sys.exit(subprocess.call(["/bin/bash", "-s", "--", args[9]], env=env))

if tool == "id":
    assert args == ["-un"], args
    print("some-other-user" if scenario == "wrong_user" else "scnuz0kitg")
    sys.exit(0)

if tool == "kubectl":
    expected = ["--kubeconfig", "/work/home/scnuz0kitg/.kube/20078-k8s1/account-1501687613687808-95ca83b5/config",
                "--namespace", "account-1501687613687808-95ca83b5"]
    if args[:4] != expected:
        print("mock kubectl: unexpected account route", file=sys.stderr)
        sys.exit(91)
    action = args[4:]
    if action[:2] == ["get", "pods"]:
        assert action[2:4] == ["--field-selector=status.phase=Running", "-o"], action
        assert len(action) == 5 and action[4].startswith("jsonpath="), action
        if scenario == "get_failure":
            print("mock kubectl: API failure", file=sys.stderr)
            sys.exit(42)
        rows = ["unrelated-pod\tRunning\txiandaobei,\txiandaobei:true,",
                "cgrp-pb390dgk-pending\tPending\txiandaobei,\txiandaobei:true,"]
        if scenario != "no_pod":
            containers = "other," if scenario == "missing_container" else "xiandaobei,"
            ready = "xiandaobei:false," if scenario == "not_ready" else "xiandaobei:true,"
            rows.append("cgrp-pb390dgk-first\tRunning\t" + containers + "\t" + ready)
        if scenario == "multiple_pods":
            rows.append("cgrp-pb390dgk-second\tRunning\txiandaobei,\txiandaobei:true,")
        print("\n".join(rows))
        sys.exit(0)
    if action[:1] == ["exec"]:
        assert action[:7] == ["exec", "cgrp-pb390dgk-first", "-c", "xiandaobei", "--", "bash", "-lc"], action
        assert len(action) == 8, action
        if scenario == "exec_failure":
            print("mock kubectl: exec transport failure", file=sys.stderr)
            sys.exit(23)
        # Execute exactly the command argument received by mocked kubectl.
        sys.exit(subprocess.call(["/bin/bash", "-lc", action[7]]))
    raise AssertionError(action)

raise AssertionError(tool)
'''


class RunnerTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="dcu-run-new-mock-")
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.bin = self.root / "bin"
        self.bin.mkdir()
        self.events = self.root / "events.jsonl"
        for name in ("ssh", "kubectl", "id"):
            mock = self.bin / name
            mock.write_text(f"#!{sys.executable}\n" + MOCK_PROGRAM)
            mock.chmod(0o700)

    def run_runner(self, command="true", scenario="success", arguments=None):
        env = os.environ.copy()
        env.update({
            "PATH": str(self.bin) + os.pathsep + env["PATH"],
            "MOCK_EVENTS": str(self.events),
            "MOCK_SCENARIO": scenario,
            # Hostile inherited settings must not replace the fixed route.
            "KUBECONFIG": "/unexpected/config",
            "SSH_HOST": "unexpected-host",
            "NAMESPACE": "unexpected-namespace",
        })
        result = subprocess.run(["/bin/bash", str(RUNNER), *(arguments if arguments is not None else [command])],
                                env=env, capture_output=True, timeout=15)
        events = [json.loads(line) for line in self.events.read_text().splitlines()] if self.events.exists() else []
        return result, events

    def assert_no_exec(self, events):
        self.assertFalse(any(e["tool"] == "kubectl" and e["args"][4] == "exec" for e in events))

    def test_quotes_chinese_spaces_multiline_and_streams(self):
        command = "printf '%s\\n' '中文 空格' \"\\\"quoted\\\"\" '$literal' '`backticks`'\nprintf '%s\\n' '错误 中文' >&2\n\n"
        result, events = self.run_runner(command)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.decode(), '中文 空格\n"quoted"\n$literal\n`backticks`\n')
        self.assertEqual(result.stderr.decode(), "错误 中文\n")
        ssh_event = next(e for e in events if e["tool"] == "ssh")
        self.assertEqual(base64.b64decode(ssh_event["args"][-1][4:]).decode(), command)
        execution = next(e for e in events if e["tool"] == "kubectl" and e["args"][4] == "exec")
        self.assertEqual(execution["args"][-1], command)

    def test_empty_command(self):
        result, events = self.run_runner("")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout, b"")
        execution = next(e for e in events if e["tool"] == "kubectl" and e["args"][4] == "exec")
        self.assertEqual(execution["args"][-1], "")

    def test_exit_37_preserves_both_streams(self):
        result, _ = self.run_runner("printf 'stdout'; printf 'stderr' >&2; exit 37")
        self.assertEqual(result.returncode, 37)
        self.assertEqual(result.stdout, b"stdout")
        self.assertEqual(result.stderr, b"stderr")

    def test_false_returns_one(self):
        result, _ = self.run_runner("false")
        self.assertEqual(result.returncode, 1)

    def test_no_matching_running_pod(self):
        result, events = self.run_runner(scenario="no_pod")
        self.assertEqual(result.returncode, 69)
        self.assertIn(b"No Running Pod", result.stderr)
        self.assertEqual(result.stdout, b"")
        self.assert_no_exec(events)

    def test_multiple_matching_running_pods(self):
        result, events = self.run_runner(scenario="multiple_pods")
        self.assertEqual(result.returncode, 69)
        self.assertIn(b"Multiple Running Pods", result.stderr)
        self.assertEqual(result.stdout, b"")
        self.assert_no_exec(events)

    def test_wrong_user_rejected_before_kubernetes(self):
        result, events = self.run_runner(scenario="wrong_user")
        self.assertEqual(result.returncode, 77)
        self.assertIn(b"Refusing remote user", result.stderr)
        self.assertFalse(any(e["tool"] == "kubectl" for e in events))

    def test_wrong_home_rejected_before_kubernetes(self):
        result, events = self.run_runner(scenario="wrong_home")
        self.assertEqual(result.returncode, 77)
        self.assertIn(b"Refusing remote HOME", result.stderr)
        self.assertFalse(any(e["tool"] == "kubectl" for e in events))

    def test_missing_container(self):
        result, events = self.run_runner(scenario="missing_container")
        self.assertEqual(result.returncode, 69)
        self.assertIn(b"does not contain", result.stderr)
        self.assert_no_exec(events)

    def test_container_not_ready(self):
        result, events = self.run_runner(scenario="not_ready")
        self.assertEqual(result.returncode, 69)
        self.assertIn(b"is not ready", result.stderr)
        self.assert_no_exec(events)

    def test_kubernetes_query_failure_keeps_exit_code(self):
        result, events = self.run_runner(scenario="get_failure")
        self.assertEqual(result.returncode, 42)
        self.assertIn(b"mock kubectl: API failure", result.stderr)
        self.assertIn(b"Kubernetes Pod query failed", result.stderr)
        self.assertEqual(result.stdout, b"")
        self.assert_no_exec(events)

    def test_kubernetes_exec_failure_keeps_exit_code(self):
        result, _ = self.run_runner(scenario="exec_failure")
        self.assertEqual(result.returncode, 23)
        self.assertEqual(result.stderr, b"mock kubectl: exec transport failure\n")

    def test_ssh_failure_keeps_exit_code(self):
        result, events = self.run_runner(scenario="ssh_failure")
        self.assertEqual(result.returncode, 255)
        self.assertEqual(result.stderr, b"mock ssh: connection failed\n")
        self.assertFalse(any(e["tool"] == "kubectl" for e in events))

    def test_no_command_rejected_locally(self):
        result, events = self.run_runner(arguments=[])
        self.assertEqual(result.returncode, 64)
        self.assertEqual(result.stdout, b"")
        self.assertIn(b"Usage:", result.stderr)
        self.assertEqual(events, [])

    def test_two_command_arguments_rejected_locally(self):
        result, events = self.run_runner(arguments=["true", "false"])
        self.assertEqual(result.returncode, 64)
        self.assertEqual(events, [])


if __name__ == "__main__":
    unittest.main(verbosity=2)
