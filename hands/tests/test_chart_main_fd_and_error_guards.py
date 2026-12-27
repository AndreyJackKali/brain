"""Regression tests for teeny_hands.chart.__main__ healthy stdout preservation and pre-closed fd 1 cleanup."""
from __future__ import annotations

import os
from pathlib import Path
import subprocess
import sys
import unittest

TESTS_DIR = Path(__file__).resolve().parent
LIB_DIR = TESTS_DIR.parent / "lib"


class ChartMainFdAndErrorGuardsTest(unittest.TestCase):
    def test_cli_value_and_os_errors_do_not_redirect_healthy_stdout_to_devnull(self) -> None:
        proc = subprocess.run(
            [
                sys.executable,
                "-c",
                f"import sys\nsys.path.insert(0, {str(LIB_DIR)!r})\n"
                "from unittest import mock\n"
                "import teeny_hands.chart.__main__ as m\n"
                "for err in (ValueError('bad flag'), OSError('missing file')):\n"
                "    with mock.patch.object(m, 'main', side_effect=err):\n"
                "        rc = m.run(['read'])\n"
                "    assert rc == 1, rc\n"
                "sys.stdout.write('STDOUT_STILL_HEALTHY\\n'); sys.stdout.flush()\n",
            ],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr.decode("utf-8", "replace"))
        self.assertEqual(proc.stdout, b"STDOUT_STILL_HEALTHY\n")

    def test_preclosed_stdout_fd_stays_silenced_on_devnull_without_reclosing_fd_1(self) -> None:
        proc = subprocess.run(
            [
                sys.executable,
                "-c",
                f"import os, sys; sys.path.insert(0, {str(LIB_DIR)!r}); "
                "import teeny_hands.chart.__main__ as m; "
                "os.close(1); rc = m.run(['read']); "
                "os.fstat(1); sys.exit(rc)",
            ],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            check=False,
        )
        self.assertEqual(proc.returncode, 1, proc.stderr.decode("utf-8", "replace"))
        self.assertNotIn(b"Exception ignored", proc.stderr)

    def test_broken_pipe_on_module_invocation_exits_1_without_shutdown_diagnostic(self) -> None:
        env = dict(os.environ, PYTHONPATH=str(LIB_DIR))
        read_fd, write_fd = os.pipe()
        os.close(read_fd)
        try:
            proc = subprocess.run(
                [sys.executable, "-m", "teeny_hands.chart", "--help"],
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
