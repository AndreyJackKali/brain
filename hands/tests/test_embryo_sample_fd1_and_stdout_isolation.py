"""Regression tests for embryo/sample.py candidate error stdout isolation, closed fd 1 repair, and -n cap."""
from __future__ import annotations

import argparse
import contextlib
import importlib.util
import io
from pathlib import Path
import subprocess
import sys
import unittest
from unittest import mock

REPO = Path(__file__).resolve().parents[2]
EMBRYO_DIR = REPO / "brain" / "skills" / "own-model" / "embryo"
SAMPLE_PATH = EMBRYO_DIR / "sample.py"


def _load_sample():
    if str(EMBRYO_DIR) not in sys.path:
        sys.path.insert(0, str(EMBRYO_DIR))
    spec = importlib.util.spec_from_file_location("embryo_sample_817", SAMPLE_PATH)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class EmbryoSampleFd1AndStdoutIsolationTest(unittest.TestCase):
    def test_candidate_generation_error_propagates_without_silencing_healthy_stdout(self) -> None:
        sample = _load_sample()
        calls: list[object] = []
        out = io.StringIO()
        with (
            mock.patch.object(sample, "load", return_value=(object(), object())),
            mock.patch.object(sample, "candidates", side_effect=ValueError("context window exceeded")),
            mock.patch.object(sample, "_silence_broken_stdout", side_effect=calls.append),
            contextlib.redirect_stdout(out),
        ):
            with self.assertRaisesRegex(ValueError, "context window exceeded"):
                sample.main(["rewrite", "hello world"])
        self.assertEqual(calls, [])

    def test_preclosed_fd1_repairs_descriptor_and_exits_cleanly_without_ebadf(self) -> None:
        probe = (
            "import importlib.util, os, sys\n"
            f"sys.path.insert(0, {str(EMBRYO_DIR)!r})\n"
            f"spec = importlib.util.spec_from_file_location('s', {str(SAMPLE_PATH)!r})\n"
            "mod = importlib.util.module_from_spec(spec)\n"
            "spec.loader.exec_module(mod)\n"
            "mod.load = lambda: (object(), object())\n"
            "mod.candidates = lambda *a, **k: ['quiet rack tonight']\n"
            "os.close(1)\n"
            "rc = mod.main(['doom'])\n"
            "assert rc == 1, f'expected rc=1, got {rc}'\n"
            "os.fstat(1)\n"
            "sys.exit(0)\n"
        )
        proc = subprocess.run([sys.executable, "-c", probe], capture_output=True, text=True, check=False)
        self.assertEqual(proc.returncode, 0, msg=f"stderr={proc.stderr!r}")
        self.assertEqual(proc.stderr, "")

    def test_positive_int_caps_excessive_candidate_count_and_ascii_stdout_escapes_unicode(self) -> None:
        sample = _load_sample()
        self.assertEqual(sample._positive_int("128"), 128)
        with self.assertRaises(argparse.ArgumentTypeError):
            sample._positive_int("129")

        raw = io.BytesIO()
        ascii_out = io.TextIOWrapper(raw, encoding="ascii", errors="strict")
        with (
            mock.patch.object(sample, "load", return_value=(object(), object())),
            mock.patch.object(sample, "candidates", return_value=["café — naïve"]),
            contextlib.redirect_stdout(ascii_out),
        ):
            rc = sample.main(["doom"])
        self.assertEqual(rc, 0)
        self.assertIn("\\xe9", raw.getvalue().decode("ascii"))


if __name__ == "__main__":
    unittest.main()
