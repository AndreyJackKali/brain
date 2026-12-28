"""Regression tests for home/tools/post-queue package facade, SystemExit normalization, and closed-fd1 queue safety."""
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


class PostQueuePackageInitTest(unittest.TestCase):
    def _import_pkg(self):
        saved_path = list(sys.path)
        for key in [k for k in sys.modules if k == "home" or k.startswith("home.")]:
            sys.modules.pop(key, None)
        sys.path.insert(0, str(REPO))
        try:
            return importlib.import_module("home.tools.post-queue")
        finally:
            sys.path[:] = saved_path

    def test_package_run_adds_and_normalizes_corrupt_queue_sysexit_to_int_code(self) -> None:
        pkg = self._import_pkg()
        with tempfile.TemporaryDirectory() as tmp:
            qpath = Path(tmp) / "queue.jsonl"
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                rc = pkg.run(
                    ["add", "drafts/post-1.md", "--kind", "release", "--now", "2026-12-27T12:00:00Z"],
                    env={"POST_QUEUE_FILE": str(qpath)},
                )
            self.assertEqual(rc, 0)
            added = json.loads(out.getvalue())
            self.assertFalse(added["already_queued"])
            self.assertEqual(added["entry"]["kind"], "release")

            corrupt = Path(tmp) / "corrupt.jsonl"
            corrupt.write_text("{not-valid-json\n", encoding="utf-8")
            with contextlib.redirect_stderr(io.StringIO()), contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(pkg.run(["next", "--queue", str(corrupt)]), 2)

            for bad in ("next", b"next", range(0), memoryview(b""), [99], ["add", "bad\x00ref"]):
                self.assertEqual(pkg.run(bad), 1)  # type: ignore[arg-type]

            with contextlib.redirect_stdout(_EfbigStdout()):
                self.assertEqual(pkg.run(["next", "--queue", str(qpath)]), 1)

        with mock.patch.object(pkg, "load_run_module", side_effect=KeyboardInterrupt):
            self.assertEqual(pkg.run(["next"]), 130)

    def test_preclosed_os_fd1_does_not_mutate_queue_file(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            qpath = Path(tmp) / "queue.jsonl"
            code = (
                "import importlib, os, sys; "
                f"sys.path.insert(0, {str(REPO)!r}); "
                "p = importlib.import_module('home.tools.post-queue'); "
                "os.close(1); "
                f"rc = p.run(['add', 'drafts/never.md', '--queue', {str(qpath)!r}]); "
                "sys.exit(0 if rc == 1 else 9)"
            )
            proc = subprocess.run([sys.executable, "-c", code], stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=False)
            self.assertEqual(proc.returncode, 0, proc.stderr.decode("utf-8", "replace"))
            self.assertFalse(qpath.exists())


if __name__ == "__main__":
    unittest.main()
