"""Regression tests for `python -m teeny_hands.dripsplan` and dripsplan.__main__.run stdio/argv guards."""
from __future__ import annotations

import importlib
import importlib.util
import io
import os
import subprocess
import sys
import unittest
from pathlib import Path
from unittest import mock

TESTS_DIR = Path(__file__).resolve().parent
LIB_DIR = TESTS_DIR.parent / "lib"
if str(LIB_DIR) not in sys.path:
    sys.path.insert(0, str(LIB_DIR))


class DripsplanMainModuleTest(unittest.TestCase):
    def test_python_dash_m_teeny_hands_dripsplan_executes_help_and_missing_args(self) -> None:
        spec = importlib.util.find_spec("teeny_hands.dripsplan.__main__")
        self.assertIsNotNone(spec, "teeny_hands.dripsplan.__main__ must exist")

        env = {**os.environ, "PYTHONPATH": str(LIB_DIR)}
        help_run = subprocess.run(
            [sys.executable, "-m", "teeny_hands.dripsplan", "--help"],
            capture_output=True,
            text=True,
            env=env,
            timeout=20,
            stdin=subprocess.DEVNULL,
        )
        self.assertEqual(help_run.returncode, 0, help_run.stderr)
        self.assertIn("validate <config>", help_run.stdout)

        no_args = subprocess.run(
            [sys.executable, "-m", "teeny_hands.dripsplan"],
            capture_output=True,
            text=True,
            env=env,
            timeout=20,
            stdin=subprocess.DEVNULL,
        )
        self.assertEqual(no_args.returncode, 2)

    def test_run_validates_argv_bounds_and_handles_closed_or_missing_streams_and_sigint(self) -> None:
        spec = importlib.util.find_spec("teeny_hands.dripsplan.__main__")
        self.assertIsNotNone(spec, "teeny_hands.dripsplan.__main__ must exist")
        mod = importlib.import_module("teeny_hands.dripsplan.__main__")

        for bad_argv in ("--help", b"--help", bytearray(b"validate"), range(2), ["validate"] * 17, [123]):
            with self.subTest(argv=repr(bad_argv)):
                err_buf = io.StringIO()
                with mock.patch.object(sys, "stderr", err_buf):
                    self.assertEqual(mod.run(bad_argv), 2)

        closed_out = io.StringIO()
        closed_out.close()
        closed_err = io.StringIO()
        closed_err.close()
        with mock.patch.object(sys, "stdout", closed_out), mock.patch.object(sys, "stderr", closed_err):
            self.assertEqual(mod.run(["--help"]), 1)
            self.assertEqual(mod.run([]), 2)

        with mock.patch.object(sys, "stdout", None), mock.patch.object(sys, "stderr", None):
            self.assertEqual(mod.run(["--help"]), 1)
            self.assertEqual(mod.run([]), 2)

        with mock.patch("teeny_hands.dripsplan.cli.main", side_effect=KeyboardInterrupt):
            self.assertEqual(mod.run(["--help"]), 130)


if __name__ == "__main__":
    unittest.main()
