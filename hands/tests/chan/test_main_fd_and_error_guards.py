"""Regression tests for teeny_hands.chan.__main__ healthy-stdout preservation, confirmed flush failures, and pre-closed fd 1."""
from __future__ import annotations

import os
from pathlib import Path
import subprocess
import sys
import unittest

LIB_DIR = Path(__file__).resolve().parents[2] / "lib"
if str(LIB_DIR) not in sys.path:
    sys.path.insert(0, str(LIB_DIR))

import teeny_hands.chan.__main__ as chan_main  # noqa: E402


class ChanMainFdAndErrorGuardsTest(unittest.TestCase):
    def test_cli_value_and_os_errors_do_not_redirect_healthy_stdout_to_devnull(self) -> None:
        self.assertTrue(callable(chan_main.run))
        proc = subprocess.run(
            [
                sys.executable,
                "-c",
                "import sys\n"
                "from unittest import mock\n"
                f"sys.path.insert(0, {str(LIB_DIR)!r})\n"
                "import teeny_hands.chan.__main__ as cm\n"
                "with mock.patch.object(cm, 'main', side_effect=ValueError('bad flag')):\n"
                "    assert cm.run(['boards']) == 1\n"
                "with mock.patch.object(cm, 'main', side_effect=OSError('cache error')):\n"
                "    assert cm.run(['boards']) == 1\n"
                "with mock.patch.object(cm, 'main', side_effect=SystemExit(2)):\n"
                "    assert cm.run(['boards']) == 2\n"
                "sys.stdout.write('CHAN_STDOUT_OK\\n'); sys.stdout.flush()\n",
            ],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr.decode("utf-8", "replace"))
        self.assertEqual(proc.stdout, b"CHAN_STDOUT_OK\n")

    def test_confirmed_stdout_flush_failure_on_valid_fd_redirects_without_shutdown_diagnostic(self) -> None:
        proc = subprocess.run(
            [
                sys.executable,
                "-c",
                "import errno, os, sys\n"
                "from unittest import mock\n"
                f"sys.path.insert(0, {str(LIB_DIR)!r})\n"
                "import teeny_hands.chan.__main__ as cm\n"
                "def fake_main(_argv):\n"
                "    sys.stdout.write('pending')\n"
                "    return 0\n"
                "orig_flush = sys.stdout.flush\n"
                "called = {'n': 0}\n"
                "def fail_once():\n"
                "    called['n'] += 1\n"
                "    if called['n'] == 1:\n"
                "        raise OSError(errno.EFBIG, 'File too large')\n"
                "    return orig_flush()\n"
                "with mock.patch.object(cm, 'main', side_effect=fake_main), "
                "mock.patch.object(sys.stdout, 'flush', side_effect=fail_once):\n"
                "    rc = cm.run(['boards'])\n"
                "assert rc == 1, f'expected 1, got {rc}'\n"
                "os.fstat(1)\n"
                "sys.exit(0)\n",
            ],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr.decode("utf-8", "replace"))
        self.assertEqual(proc.stderr, b"")
        self.assertEqual(proc.stdout, b"")

    def test_preclosed_fd_1_stays_bound_to_devnull_and_exits_cleanly_with_empty_stderr(self) -> None:
        proc = subprocess.run(
            [
                sys.executable,
                "-c",
                "import os, sys\n"
                f"sys.path.insert(0, {str(LIB_DIR)!r})\n"
                "import teeny_hands.chan.__main__ as cm\n"
                "os.close(1)\n"
                "rc = cm.run(['boards'])\n"
                "assert rc == 1, f'expected rc=1, got {rc}'\n"
                "os.fstat(1)\n"
                "sys.exit(0)\n",
            ],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr.decode("utf-8", "replace"))
        self.assertEqual(proc.stderr, b"")

    def test_broken_pipe_on_module_invocation_exits_1_without_shutdown_diagnostic(self) -> None:
        env = dict(os.environ, PYTHONPATH=str(LIB_DIR))
        read_fd, write_fd = os.pipe()
        os.close(read_fd)
        try:
            proc = subprocess.run(
                [sys.executable, "-m", "teeny_hands.chan", "boards"],
                stdout=write_fd,
                stderr=subprocess.PIPE,
                env=env,
                check=False,
            )
        finally:
            os.close(write_fd)
        self.assertEqual(proc.returncode, 1)
        self.assertNotIn(b"Exception ignored", proc.stderr)


if __name__ == "__main__":
    unittest.main()
