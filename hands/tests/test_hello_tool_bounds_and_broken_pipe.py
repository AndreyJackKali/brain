"""Regression tests for home/tools/hello/run.py broken-pipe exit code, None stdout, and argv bounds."""
from __future__ import annotations

from collections.abc import Mapping
import importlib.util
import os
from pathlib import Path
import subprocess
import sys
import unittest
from unittest import mock

REPO = Path(__file__).resolve().parents[2]
HELLO_PATH = REPO / "home" / "tools" / "hello" / "run.py"


def _load_hello():
    spec = importlib.util.spec_from_file_location("hello_tool_run_811b", HELLO_PATH)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class _RaisingEnv(Mapping[str, str]):
    def __getitem__(self, key: str) -> str:
        raise RuntimeError("env lookup failed")

    def __iter__(self):
        return iter(())

    def __len__(self) -> int:
        return 0


class HelloToolBoundsAndBrokenPipeTest(unittest.TestCase):
    def test_subprocess_broken_stdout_pipe_exits_1_not_120_without_shutdown_error(self) -> None:
        read_fd, write_fd = os.pipe()
        os.close(read_fd)
        try:
            proc = subprocess.run(
                [sys.executable, str(HELLO_PATH), "alpha"],
                stdout=write_fd,
                stderr=subprocess.PIPE,
                check=False,
            )
        finally:
            os.close(write_fd)
        self.assertEqual(proc.returncode, 1)
        self.assertNotIn(b"Exception ignored", proc.stderr)

    def test_none_stdout_returns_1_without_attribute_error(self) -> None:
        mod = _load_hello()
        with mock.patch.object(sys, "stdout", None):
            self.assertEqual(mod.main(["alpha"], env={}), 1)

    def test_rejects_oversized_argv_overlong_arg_and_raising_env_mapping_with_exit_2(self) -> None:
        mod = _load_hello()
        self.assertEqual(mod.main(["x"] * 65, env={}), 2)
        self.assertEqual(mod.main(["a" * 4097], env={}), 2)
        self.assertEqual(mod.main(["ok"], env=_RaisingEnv()), 2)


if __name__ == "__main__":
    unittest.main()
