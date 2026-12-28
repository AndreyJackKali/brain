"""Regression tests for home/tools/voice-data-gate package facade, closed-fd1 pre-log short-circuit, and env/stdio guards."""
from __future__ import annotations

import contextlib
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


class VoiceDataGatePackageInitTest(unittest.TestCase):
    def _import_pkg(self):
        saved_path = list(sys.path)
        for key in [k for k in sys.modules if k == "home" or k.startswith("home.")]:
            sys.modules.pop(key, None)
        sys.path.insert(0, str(REPO))
        try:
            return importlib.import_module("home.tools.voice-data-gate")
        finally:
            sys.path[:] = saved_path

    def test_package_run_validates_dataset_isolates_argv_and_env_and_handles_eagain_flush(self) -> None:
        pkg = self._import_pkg()
        self.assertIsNotNone(getattr(pkg, "__file__", None))

        with tempfile.TemporaryDirectory() as tmp:
            data = Path(tmp) / "train.jsonl"
            manifest = Path(tmp) / "labels.json"
            log_file = Path(tmp) / "gate.jsonl"
            data.write_text(
                '{"id": "r1", "messages": [{"role": "assistant", "content": "one"}]}\n'
                '{"id": "r2", "messages": [{"role": "assistant", "content": "two"}]}\n'
                '{"id": "r3", "messages": [{"role": "assistant", "content": "three"}]}\n'
                '{"id": "r4", "messages": [{"role": "assistant", "content": "four"}]}\n',
                encoding="utf-8",
            )
            manifest.write_text(
                json.dumps({"r1": "own", "r2": "own", "r3": "own", "r4": "synthetic"}),
                encoding="utf-8",
            )
            cli_args = ["--data", str(data), "--manifest", str(manifest), "--log", str(log_file)]

            out = io.StringIO()
            with mock.patch.dict(os.environ, {"VOICE_GATE_SENTINEL": "keep"}, clear=False):
                with contextlib.redirect_stdout(out):
                    rc = pkg.run(cli_args, env=os.environ)
                self.assertEqual(os.environ.get("VOICE_GATE_SENTINEL"), "keep")
            self.assertEqual(rc, 0)
            report = json.loads(out.getvalue())
            self.assertTrue(report["pass"])
            self.assertEqual(report["counts"]["own"], 3)

            closed_err = io.StringIO()
            closed_err.close()
            with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(closed_err):
                self.assertEqual(pkg.run(["--holdout-data", str(data), *cli_args]), 2)

            with contextlib.redirect_stdout(_EfbigStdout()):
                self.assertEqual(pkg.run(cli_args), 1)

            with contextlib.redirect_stdout(_EagainFlushStdout()):
                self.assertEqual(pkg.run(cli_args), 1)

        for bad in ("--data", b"--data", range(0), [123], ["--data", "a\x00b"]):
            self.assertEqual(pkg.run(bad), 1)  # type: ignore[arg-type]
        for bad_env in ({"": "x"}, {"A=B": "x"}, {"K": "x\x00"}):
            self.assertEqual(pkg.run([], env=bad_env), 1)

        with mock.patch.object(pkg, "load_run_module", side_effect=KeyboardInterrupt):
            self.assertEqual(pkg.run([]), 130)

    def test_preclosed_os_fd1_short_circuits_before_writing_audit_log(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            data = Path(tmp) / "train.jsonl"
            manifest = Path(tmp) / "labels.json"
            log_file = Path(tmp) / "gate.jsonl"
            data.write_text('{"id": "r1", "messages": ["hi"]}\n', encoding="utf-8")
            manifest.write_text('{"r1": "own"}\n', encoding="utf-8")
            code = (
                "import importlib, os, sys; "
                f"sys.path.insert(0, {str(REPO)!r}); "
                "p = importlib.import_module('home.tools.voice-data-gate'); "
                "os.close(1); "
                f"rc = p.run(['--data', {str(data)!r}, '--manifest', {str(manifest)!r}, '--log', {str(log_file)!r}]); "
                f"sys.exit(0 if (rc == 1 and not os.path.exists({str(log_file)!r})) else 9)"
            )
            proc = subprocess.run([sys.executable, "-c", code], stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=False)
            self.assertEqual(proc.returncode, 0, proc.stderr.decode("utf-8", "replace"))


if __name__ == "__main__":
    unittest.main()
