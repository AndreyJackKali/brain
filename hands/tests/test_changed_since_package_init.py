"""Regression tests for home/tools/changed-since package facade, closed-fd1 state protection, and argv/stdout guards."""
from __future__ import annotations

import contextlib
import errno
import importlib
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

REPO = Path(__file__).resolve().parents[2]


class _EfbigStdout(io.StringIO):
    def write(self, s: str) -> int:
        raise OSError(errno.EFBIG, "File too large")


class ChangedSincePackageInitTest(unittest.TestCase):
    def _import_pkg(self):
        saved_path = list(sys.path)
        for key in [k for k in sys.modules if k == "home" or k.startswith("home.")]:
            sys.modules.pop(key, None)
        sys.path.insert(0, str(REPO))
        try:
            return importlib.import_module("home.tools.changed-since")
        finally:
            sys.path[:] = saved_path

    def test_package_run_executes_due_and_stats_validates_argv_and_handles_efbig_and_sigint(self) -> None:
        pkg = self._import_pkg()
        self.assertEqual(pkg.valid_name("inbox-check"), "inbox-check")
        with tempfile.TemporaryDirectory() as tmp:
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                rc = pkg.run(["inbox-check", "--due", "--state-dir", tmp, "--now", "2026-12-27T12:00:00Z"])
            self.assertEqual(rc, 0)
            self.assertTrue(json.loads(out.getvalue())["due"])

            for bad in ("stats", b"stats", range(0), memoryview(b""), [42], ["inbox-check", "--state-dir", "bad\x00dir"]):
                self.assertEqual(pkg.run(bad), 2)  # type: ignore[arg-type]

            with contextlib.redirect_stdout(_EfbigStdout()):
                self.assertEqual(pkg.run(["stats", "--hours", "24", "--state-dir", tmp]), 1)

        with mock.patch.object(pkg, "load_run_module", side_effect=KeyboardInterrupt):
            self.assertEqual(pkg.run(["stats"]), 130)

    def test_preclosed_os_fd1_short_circuits_without_touching_state_dir(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            code = (
                "import importlib, os, sys; "
                f"sys.path.insert(0, {str(REPO)!r}); "
                "p = importlib.import_module('home.tools.changed-since'); "
                "os.close(1); "
                f"rc = p.run(['inbox-check', '--due', '--state-dir', {tmp!r}]); "
                "sys.exit(0 if rc == 1 else 9)"
            )
            proc = subprocess.run([sys.executable, "-c", code], stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=False)
            self.assertEqual(proc.returncode, 0, proc.stderr.decode("utf-8", "replace"))
            self.assertEqual(list(Path(tmp).iterdir()), [])


if __name__ == "__main__":
    unittest.main()
