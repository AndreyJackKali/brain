"""Regression tests for hands/dripsplan import safety, SIGINT exit 130, and broken-pipe shutdown."""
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
SHIM_PATH = REPO / "hands" / "dripsplan"


def _load_shim():
    loader = importlib.machinery.SourceFileLoader("hands_dripsplan_shim", str(SHIM_PATH))
    spec = importlib.util.spec_from_loader(loader.name, loader)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class DripsplanShimGuardsTest(unittest.TestCase):
    def test_shim_imports_without_exiting_deduplicates_sys_path_and_returns_130_on_sigint(self) -> None:
        mod = _load_shim()
        self.assertTrue(callable(getattr(mod, "run", None)))
        lib_dir = str((REPO / "hands" / "lib").resolve())
        count_before = sys.path.count(lib_dir)
        _load_shim()
        self.assertEqual(sys.path.count(lib_dir), count_before)

        with mock.patch.object(mod, "main", side_effect=KeyboardInterrupt):
            self.assertEqual(mod.run(["--help"]), 130)

        closed_out = io.StringIO()
        closed_out.close()
        with mock.patch.object(sys, "stdout", closed_out):
            self.assertEqual(mod.run(["--help"]), 1)

    def test_shim_subprocess_broken_pipe_exits_1_without_shutdown_diagnostic(self) -> None:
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
