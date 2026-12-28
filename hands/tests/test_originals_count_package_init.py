"""Regression tests for home/tools/originals-count package facade, closed-fd1 guard, and stdio/env safety."""
from __future__ import annotations

import contextlib
import datetime as dt
import errno
import importlib
import io
import json
import os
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


class _EagainFlushStdout(io.StringIO):
    def flush(self) -> None:
        raise BlockingIOError(errno.EAGAIN, "Resource temporarily unavailable")


class OriginalsCountPackageInitTest(unittest.TestCase):
    def _import_pkg(self):
        saved_path = list(sys.path)
        for key in [k for k in sys.modules if k == "home" or k.startswith("home.")]:
            sys.modules.pop(key, None)
        sys.path.insert(0, str(REPO))
        try:
            return importlib.import_module("home.tools.originals-count")
        finally:
            sys.path[:] = saved_path

    def test_package_run_counts_local_receipts_guards_closed_stderr_env_names_and_eagain_flush(self) -> None:
        pkg = self._import_pkg()
        self.assertIsNotNone(getattr(pkg, "__file__", None))

        with tempfile.TemporaryDirectory() as tmp:
            diary = Path(tmp) / "diary"
            rec_dir = diary / "receipts" / "2026" / "12"
            rec_dir.mkdir(parents=True)
            (diary / "head.json").write_text('{"seq": 2}\n', encoding="utf-8")
            (rec_dir / "2026-12-26.jsonl").write_text(
                '{"seq": 1, "at": "2026-12-26T10:00:00Z", "kind": "x.post", "ref": {"id": "101"}}\n',
                encoding="utf-8",
            )
            (rec_dir / "2026-12-27.jsonl").write_text(
                '{"seq": 2, "at": "2026-12-27T01:00:00Z", "kind": "github.push", "ref": {"sha": "abcdef1"}}\n',
                encoding="utf-8",
            )
            fixed_now = dt.datetime(2026, 12, 27, 12, 0, tzinfo=dt.timezone.utc)
            out = io.StringIO()
            with mock.patch.dict(os.environ, {"ORIGINALS_COUNT_SENTINEL": "ok"}, clear=False):
                with contextlib.redirect_stdout(out):
                    rc = pkg.run(
                        ["--days", "1", "--until", "2026-12-26", "--source", str(diary)],
                        env=os.environ,
                        now=fixed_now,
                    )
                self.assertEqual(os.environ.get("ORIGINALS_COUNT_SENTINEL"), "ok")
            self.assertEqual(rc, 0)
            payload = json.loads(out.getvalue())
            self.assertEqual(payload["total"], 1)
            self.assertTrue(payload["coverage_ok"])

            closed_err = io.StringIO()
            closed_err.close()
            with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(closed_err):
                self.assertEqual(pkg.run(["--days", "0"]), 2)

            with contextlib.redirect_stdout(_EfbigStdout()):
                self.assertEqual(
                    pkg.run(["--days", "1", "--until", "2026-12-26", "--source", str(diary)], now=fixed_now),
                    1,
                )

            with contextlib.redirect_stdout(_EagainFlushStdout()):
                self.assertEqual(
                    pkg.run(["--days", "1", "--until", "2026-12-26", "--source", str(diary)], now=fixed_now),
                    1,
                )

        for bad in ("--days", b"--days", range(0), [123], ["--source", "a\x00b"]):
            self.assertEqual(pkg.run(bad), 1)  # type: ignore[arg-type]
        for bad_env in ({"": "x"}, {"A=B": "x"}, {"K\x00": "x"}):
            self.assertEqual(pkg.run([], env=bad_env), 1)

        with mock.patch.object(pkg, "load_run_module", side_effect=KeyboardInterrupt):
            self.assertEqual(pkg.run([]), 130)

    def test_preclosed_os_fd1_short_circuits_before_loading_run_module(self) -> None:
        code = (
            "import importlib, os, sys; "
            f"sys.path.insert(0, {str(REPO)!r}); "
            "p = importlib.import_module('home.tools.originals-count'); "
            "called = []; p.load_run_module = lambda: called.append(1); "
            "os.close(1); rc = p.run([]); "
            "sys.exit(0 if (rc == 1 and not called) else 9)"
        )
        proc = subprocess.run([sys.executable, "-c", code], stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=False)
        self.assertEqual(proc.returncode, 0, proc.stderr.decode("utf-8", "replace"))


if __name__ == "__main__":
    unittest.main()
