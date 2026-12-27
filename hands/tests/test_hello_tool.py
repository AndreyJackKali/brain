"""Regression tests for home/tools/hello/run.py import safety, surrogate/control sanitization, and deleted CWD."""
from __future__ import annotations

import contextlib
import importlib.util
import io
import unittest
from pathlib import Path
from unittest import mock

REPO = Path(__file__).resolve().parents[2]
HELLO_PATH = REPO / "home" / "tools" / "hello" / "run.py"


class _BrokenStdout(io.TextIOBase):
    def write(self, _s: str) -> int:
        raise BrokenPipeError("stdout pipe closed")

    def flush(self) -> None:
        raise BrokenPipeError("stdout pipe closed")


def _load_hello_module():
    spec = importlib.util.spec_from_file_location("hello_tool_run", HELLO_PATH)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class HelloToolTest(unittest.TestCase):
    def test_importing_module_has_no_stdout_side_effects_and_exposes_main(self) -> None:
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            mod = _load_hello_module()
        self.assertEqual(out.getvalue(), "")
        self.assertTrue(hasattr(mod, "main"))

        run_out = io.StringIO()
        with contextlib.redirect_stdout(run_out):
            code = mod.main(["alpha", "beta"], env={"TEENY_TOOL_DIR": "/box/hello"})
        self.assertEqual(code, 0)
        lines = run_out.getvalue().splitlines()
        self.assertEqual(len(lines), 4)
        self.assertTrue(lines[0].startswith("hello from the box at "))
        self.assertTrue(lines[1].startswith("my folder: "))
        self.assertEqual(lines[2], "my arguments: ['alpha', 'beta']")
        self.assertEqual(lines[3], "my own code is in: /box/hello")

    def test_main_sanitizes_lone_surrogates_and_line_breaks_on_strict_utf8_stdout(self) -> None:
        mod = _load_hello_module()
        raw = io.BytesIO()
        strict_out = io.TextIOWrapper(raw, encoding="utf-8", errors="strict")
        with (
            mock.patch.object(mod.os, "getcwd", return_value="/work/\udcffdir\nforged"),
            contextlib.redirect_stdout(strict_out),
        ):
            code = mod.main(
                ["bad\udc80arg", "line1\nforged", "sep\u2028two"],
                env={"TEENY_TOOL_DIR": "/tools/\udcffhello\r\nforged"},
            )
        strict_out.flush()
        self.assertEqual(code, 0)
        decoded = raw.getvalue().decode("utf-8")
        lines = decoded.splitlines()
        self.assertEqual(len(lines), 4)
        self.assertNotIn("forged", lines[2].split("\n")[1:] if "\n" in lines[2] else [])
        self.assertTrue(lines[0].startswith("hello from the box at "))
        self.assertTrue(lines[1].startswith("my folder: "))
        self.assertTrue(lines[2].startswith("my arguments: "))
        self.assertTrue(lines[3].startswith("my own code is in: "))

    def test_main_survives_deleted_working_directory_bad_argv_and_broken_pipe(self) -> None:
        mod = _load_hello_module()
        out = io.StringIO()
        with (
            mock.patch.object(mod.os, "getcwd", side_effect=FileNotFoundError("cwd deleted")),
            contextlib.redirect_stdout(out),
        ):
            code = mod.main([], env={})
        self.assertEqual(code, 0)
        lines = out.getvalue().splitlines()
        self.assertEqual(len(lines), 4)
        self.assertEqual(lines[1], "my folder: <unavailable>")
        self.assertEqual(lines[3], "my own code is in: None")

        err = io.StringIO()
        for bad_argv in ("not-a-list", 42, [123]):
            with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(err):
                self.assertEqual(mod.main(bad_argv), 2)  # type: ignore[arg-type]

        with contextlib.redirect_stdout(_BrokenStdout()):
            self.assertEqual(mod.main(["x"]), 1)


if __name__ == "__main__":
    unittest.main()
