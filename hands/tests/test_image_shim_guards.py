"""Regression tests for hands/image import safety, argv guards, SIGINT exit 130, and broken-pipe shutdown."""
from __future__ import annotations

import importlib.machinery
import importlib.util
import io
import os
from pathlib import Path
import subprocess
import sys
import unittest
from unittest import mock

REPO = Path(__file__).resolve().parents[2]
SHIM_PATH = REPO / "hands" / "image"


def _load_shim():
    loader = importlib.machinery.SourceFileLoader("hands_image_shim", str(SHIM_PATH))
    spec = importlib.util.spec_from_loader(loader.name, loader)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class ImageShimGuardsTest(unittest.TestCase):
    def test_shim_imports_without_exiting_deduplicates_sys_path_and_guards_argv_and_sigint(self) -> None:
        mod = _load_shim()
        self.assertTrue(callable(getattr(mod, "run", None)))
        lib_dir = str((REPO / "hands" / "lib").resolve())
        count_before = sys.path.count(lib_dir)
        _load_shim()
        self.assertEqual(sys.path.count(lib_dir), count_before)

        self.assertEqual(mod.run("not-an-argv-list"), 1)  # type: ignore[arg-type]
        self.assertEqual(mod.run([123]), 1)  # type: ignore[list-item]

        with mock.patch.object(mod, "main", side_effect=KeyboardInterrupt):
            self.assertEqual(mod.run(["--help"]), 130)

        closed_out = io.StringIO()
        closed_out.close()
        with mock.patch.object(sys, "stdout", closed_out):
            self.assertEqual(mod.run(["--help"]), 1)
        with mock.patch.object(sys, "stdout", None):
            self.assertEqual(mod.run(["--help"]), 1)

    def test_unrelated_error_does_not_replace_healthy_stdout_and_broken_pipe_exits_1_cleanly(self) -> None:
        mod = _load_shim()
        buf = io.StringIO()
        with mock.patch.object(sys, "stdout", buf), mock.patch.object(mod, "main", side_effect=ValueError("stderr closed")):
            with self.assertRaises(ValueError):
                mod.run(["--help"])
            sys.stdout.write("still-healthy")
        self.assertEqual(buf.getvalue(), "still-healthy")

        read_fd, write_fd = os.pipe()
        os.close(read_fd)
        try:
            proc = subprocess.run(
                [sys.executable, str(SHIM_PATH), "--help"],
                stdout=write_fd,
                stderr=subprocess.PIPE,
                check=False,
            )
        finally:
            os.close(write_fd)
        self.assertEqual(proc.returncode, 1)
        self.assertNotIn(b"Exception ignored", proc.stderr)


if __name__ == "__main__":
    unittest.main()
