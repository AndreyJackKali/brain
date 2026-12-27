"""Regression tests for home/tools/followers-true package facade, env isolation, and closed-fd1 series protection."""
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


class FollowersTruePackageInitTest(unittest.TestCase):
    def _import_pkg(self):
        saved_path = list(sys.path)
        for key in [k for k in sys.modules if k == "home" or k.startswith("home.")]:
            sys.modules.pop(key, None)
        sys.path.insert(0, str(REPO))
        try:
            return importlib.import_module("home.tools.followers-true")
        finally:
            sys.path[:] = saved_path

    def test_package_run_computes_stats_validates_argv_and_handles_efbig_and_sigint(self) -> None:
        pkg = self._import_pkg()
        self.assertTrue(pkg.agree(100, 102))
        with tempfile.TemporaryDirectory() as tmp:
            series = Path(tmp) / "followers.jsonl"
            series.write_text(
                json.dumps({"at": "2026-12-27T01:00:00Z", "raw": 120, "accepted": 120, "verdict": "accepted"}) + "\n",
                encoding="utf-8",
            )
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                rc = pkg.run(["stats", "--days", "30"], env={"FOLLOWERS_TRUE_FILE": str(series)})
            self.assertEqual(rc, 0)
            report = json.loads(out.getvalue())
            self.assertEqual(report["readings"], 1)
            self.assertEqual(report["last"], 120)

            for bad in ("record", b"record", range(0), memoryview(b""), [1], ["stats", "7\x00"]):
                self.assertEqual(pkg.run(bad), 2)  # type: ignore[arg-type]

            with contextlib.redirect_stdout(_EfbigStdout()):
                self.assertEqual(pkg.run(["stats", "--days", "30"], env={"FOLLOWERS_TRUE_FILE": str(series)}), 1)

        with mock.patch.object(pkg, "load_run_module", side_effect=KeyboardInterrupt):
            self.assertEqual(pkg.run(["record"]), 130)

    def test_preclosed_os_fd1_short_circuits_before_invoking_pulse_or_creating_lock(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            series = Path(tmp) / "followers.jsonl"
            code = (
                "import importlib, os, sys; "
                f"sys.path.insert(0, {str(REPO)!r}); "
                "p = importlib.import_module('home.tools.followers-true'); "
                "os.close(1); "
                f"rc = p.run(['record'], env={{'FOLLOWERS_TRUE_FILE': {str(series)!r}}}); "
                "sys.exit(0 if rc == 1 else 9)"
            )
            proc = subprocess.run([sys.executable, "-c", code], stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=False)
            self.assertEqual(proc.returncode, 0, proc.stderr.decode("utf-8", "replace"))
            self.assertEqual(list(Path(tmp).iterdir()), [])


if __name__ == "__main__":
    unittest.main()
