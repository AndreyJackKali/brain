"""Regression tests for dripsplan.cli broken-pipe exit status, None stdio streams, and path length bounds."""
from __future__ import annotations

import contextlib
import io
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

from teeny_hands.dripsplan import cli

REPO = Path(__file__).resolve().parents[2]
GOOD_YAML = "recipient: teeny\nnote: test\nentries:\n  - tiny-terminal/refusal-ledger\nweights: [100]\n"


class DripsplanCliBrokenPipeAndNullStdioTest(unittest.TestCase):
    def test_subprocess_broken_stdout_pipe_exits_1_not_120_without_shutdown_traceback(self) -> None:
        env = dict(os.environ, PYTHONPATH=str(REPO / "hands" / "lib"))
        read_fd, write_fd = os.pipe()
        os.close(read_fd)
        try:
            proc = subprocess.run(
                [sys.executable, "-m", "teeny_hands.dripsplan.cli", "--help"],
                stdout=write_fd,
                stderr=subprocess.PIPE,
                env=env,
                check=False,
            )
        finally:
            os.close(write_fd)
        self.assertEqual(proc.returncode, 1)
        self.assertNotIn(b"Exception ignored", proc.stderr)

    def test_none_stdout_and_none_stderr_do_not_raise_attribute_error(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            cfg = Path(tmp) / "good.yaml"
            cfg.write_text(GOOD_YAML, encoding="utf-8")

            with mock.patch.object(sys, "stdout", None), mock.patch.object(sys, "stderr", None):
                self.assertEqual(cli.main(["--help"]), 1)
                self.assertEqual(cli.main(["validate", str(cfg)]), 1)
                self.assertEqual(cli.main([]), 2)
                self.assertEqual(cli.main(["validate", ""]), 1)

    def test_rejects_overlong_config_path_with_exit_1(self) -> None:
        out = io.StringIO()
        err = io.StringIO()
        overlong = "a" * 4097 + ".yaml"
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = cli.main(["validate", overlong])
        self.assertEqual(code, 1)
        self.assertEqual(out.getvalue(), "")
        self.assertEqual(err.getvalue().splitlines(), ["error: invalid config path"])


if __name__ == "__main__":
    unittest.main()
