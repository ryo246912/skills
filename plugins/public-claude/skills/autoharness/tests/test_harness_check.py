"""Exercise the reusable template with real child processes in an isolated project."""

import contextlib
import importlib.util
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import tracemalloc
import unittest
from pathlib import Path
from unittest.mock import patch

TEMPLATE = Path(__file__).resolve().parents[1] / "scripts/generate_harness_check.py"
SPEC = importlib.util.spec_from_file_location("harness_template", TEMPLATE)
harness = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(harness)


class HarnessCheckTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.root = Path(self.directory.name)
        self.root_patch = patch.object(harness, "PROJECT_ROOT", self.root)
        self.root_patch.start()
        self.addCleanup(self.root_patch.stop)

    def test_filenames_are_literal_arguments_not_shell_code(self):
        names = ["space name.py", "line\nname.py", "-option.py", "$(touch INJECTED)", "; touch INJECTED", "quote'file"]
        with patch.object(harness, "FILE_CHECKS", {"lint"}):
            result = harness.run_check("lint", [sys.executable, "-c", "import json,sys; print(json.dumps(sys.argv[1:]))"], names)
        self.assertTrue(result["passed"])
        self.assertEqual(json.loads(result["stdout"]), ["./" + name for name in names])
        self.assertFalse((self.root / "INJECTED").exists())

    def test_whole_project_check_does_not_receive_paths(self):
        with patch.object(harness, "FILE_CHECKS", set()):
            result = harness.run_check("typecheck", [sys.executable, "-c", "import sys; assert not sys.argv[1:]"], ["src/file.py"])
        self.assertTrue(result["passed"])

    def test_exit_failure_and_working_directory_are_preserved(self):
        result = harness.run_check("test", [sys.executable, "-c", "from pathlib import Path; import sys; print(Path.cwd()); sys.exit(7)"])
        self.assertFalse(result["passed"])
        self.assertEqual(result["returncode"], 7)
        self.assertEqual(Path(result["stdout"].strip()), self.root)

    def test_missing_command_and_invalid_configuration_fail(self):
        for command in [[str(self.root / "absent")], "echo unsafe", [], [42]]:
            with self.subTest(command=command):
                result = harness.run_check("lint", command)
                self.assertFalse(result["passed"])
                self.assertEqual(result["returncode"], -1)
                self.assertTrue(result["stderr"])

    def test_timeout_preserves_partial_output(self):
        with patch.object(harness, "TIMEOUT_SECONDS", 1.0):
            result = harness.run_check("test", [sys.executable, "-c", "import time; print('started', flush=True); time.sleep(5)"])
        self.assertFalse(result["passed"])
        self.assertIn("started", result["stdout"])
        self.assertIn("タイムアウト", result["stderr"])

    def test_long_logs_keep_root_cause_and_tail(self):
        result = harness.run_check("test", [sys.executable, "-c", "print('ROOT_CAUSE' + 'x' * 12000 + 'FINAL_DETAIL')"])
        self.assertTrue(result["passed"])
        self.assertTrue(result["stdout_truncated"])
        self.assertLessEqual(len(result["stdout"].encode()), harness.LOG_LIMIT)
        self.assertTrue(result["stdout"].startswith("ROOT_CAUSE"))
        self.assertTrue(result["stdout"].endswith("FINAL_DETAIL\n"))
        self.assertFalse(result["stderr_truncated"])

    def test_noisy_stdout_and_stderr_use_bounded_memory(self):
        command = [sys.executable, "-c", "import os; data = b'x' * 65536; [(os.write(1, data), os.write(2, data)) for _ in range(512)]"]
        tracemalloc.start()
        try:
            result = harness.run_check("test", command)
            _, peak = tracemalloc.get_traced_memory()
        finally:
            tracemalloc.stop()
        self.assertTrue(result["passed"])
        self.assertLess(peak, 4 * 1024 * 1024)
        for stream in ["stdout", "stderr"]:
            self.assertTrue(result[stream + "_truncated"])
            self.assertLessEqual(len(result[stream]), harness.LOG_LIMIT)

    def test_split_utf8_is_decoded_without_replacement(self):
        result = harness.run_check("test", [sys.executable, "-c", "import os,time; data='漢😀'.encode(); os.write(1, data[:1]); time.sleep(0.02); os.write(1, data[1:])"])
        self.assertTrue(result["passed"])
        self.assertEqual(result["stdout"], "漢😀")

    def test_log_limit_includes_marker_at_small_boundaries(self):
        for limit in [0, 1, 5, 27, 28, 29, 100]:
            with self.subTest(limit=limit), patch.object(harness, "LOG_LIMIT", limit):
                buffer = harness.LogBuffer()
                for _ in range(20):
                    buffer.feed("漢😀" * 50)
                output, truncated = buffer.result()
                self.assertTrue(truncated)
                self.assertLessEqual(len(output), limit)
                self.assertLessEqual(len(buffer.head), limit)
                self.assertLessEqual(len(buffer.tail), limit)

    @unittest.skipUnless(os.name == "posix", "Process-group cleanup is POSIX-specific")
    def test_timeout_stops_descendants_and_finishes_readers(self):
        ps = shutil.which("ps")
        if ps is None:
            self.skipTest("ps is unavailable")
        child = "import time; time.sleep(30)"
        parent = "import subprocess,sys,time; p=subprocess.Popen([sys.executable,'-c'," + repr(child) + "]); print(p.pid,flush=True); time.sleep(30)"
        before = {thread.ident for thread in threading.enumerate()}
        with patch.object(harness, "TIMEOUT_SECONDS", 1.0):
            result = harness.run_check("test", [sys.executable, "-c", parent])
        self.assertFalse(result["passed"])
        pid = int(result["stdout"].strip())
        status = subprocess.run([ps, "-o", "stat=", "-p", str(pid)], check=False, capture_output=True, text=True)
        self.assertTrue(not status.stdout.strip() or status.stdout.strip().startswith("Z"), status.stdout)
        self.assertEqual({thread.ident for thread in threading.enumerate()} - before, set())

    @unittest.skipUnless(os.name == "posix", "Process-group cleanup is POSIX-specific")
    def test_exited_parent_with_inherited_pipes_preserves_exit_status(self):
        child = "import time; time.sleep(30)"
        for code in [0, 7]:
            with self.subTest(code=code):
                parent = ("import subprocess,sys; subprocess.Popen([sys.executable,'-c',"
                          + repr(child) + "]); print('parent done',flush=True); sys.exit(" + str(code) + ")")
                before = {thread.ident for thread in threading.enumerate()}
                started = time.monotonic()
                with patch.object(harness, "TIMEOUT_SECONDS", 5):
                    result = harness.run_check("test", [sys.executable, "-c", parent])
                self.assertLess(time.monotonic() - started, 4)
                self.assertEqual(result["returncode"], code)
                self.assertEqual(result["passed"], code == 0)
                self.assertIn("parent done", result["stdout"])
                self.assertNotIn("タイムアウト", result["stderr"])
                self.assertEqual({thread.ident for thread in threading.enumerate()} - before, set())

    def invoke_main(self, checks, args):
        stdout, stderr = io.StringIO(), io.StringIO()
        with (patch.object(harness, "CHECKS", checks),
              patch.object(sys, "argv", [str(TEMPLATE), *args]),
              contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr)):
            status = harness.main()
        return status, stdout.getvalue(), stderr.getvalue()

    def test_unconfigured_cli_is_not_a_success(self):
        status, stdout, _ = self.invoke_main({"lint": None}, [])
        self.assertEqual(status, 1)
        self.assertFalse(json.loads(stdout)["passed"])

    def test_main_emits_one_json_with_failure_names(self):
        status, stdout, stderr = self.invoke_main({"good": [sys.executable, "-c", "pass"], "bad": [sys.executable, "-c", "raise SystemExit(2)"]}, [])
        data = json.loads(stdout)
        self.assertEqual(status, 1)
        self.assertEqual(data["failed_checks"], ["bad"])
        self.assertIn("実行中", stderr)

    def test_separator_allows_a_file_named_help(self):
        with patch.object(harness, "FILE_CHECKS", {"lint"}):
            status, stdout, _ = self.invoke_main({"lint": [sys.executable, "-c", "import sys; assert sys.argv[1:] == ['./--help']"]}, ["--", "--help"])
        self.assertEqual(status, 0)
        self.assertTrue(json.loads(stdout)["passed"])

    def test_help_does_not_execute_checks(self):
        status, stdout, stderr = self.invoke_main({"bad": [str(self.root / "absent")]}, ["--help"])
        self.assertEqual(status, 0)
        self.assertIn("使い方", stdout)
        self.assertEqual(stderr, "")


if __name__ == "__main__":
    unittest.main()
