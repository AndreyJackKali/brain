"""Regression tests for home/tools/hello/run.py non-BMP escapes, byte/range argv rejection, env validation, and closed stdout."""
from __future__ import annotations

import contextlib
import importlib.util
import io
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
HELLO_PATH = REPO / "home" / "tools" / "hello" / "run.py"


def _load_hello_module():
    spec = importlib.util.spec_from_file_location("hello_tool_run_809", HELLO_PATH)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class HelloToolEscapesAndStreamsTest(unittest.TestCase):
    def test_sanitizes_non_bmp_invisible_codepoints_with_8_digit_u_escapes_and_fillers(self) -> None:
        mod = _load_hello_module()
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = mod.main(
                ["tag\U000e0041end", "fill\u3164end", "vs\ufe0fend"],
                env={"TEENY_TOOL_DIR": "/tools/\U000e007fbox"},
            )
        self.assertEqual(code, 0)
        lines = out.getvalue().splitlines()
        self.assertEqual(len(lines), 4)
        self.assertEqual(
            lines[2],
            "my arguments: ['tag\\\\U000e0041end', 'fill\\\\u3164end', 'vs\\\\ufe0fend']",
        )
        self.assertEqual(lines[3], "my own code is in: /tools/\\U000e007fbox")

    def test_rejects_empty_byte_buffers_ranges_and_non_mapping_env_with_exit_2(self) -> None:
        mod = _load_hello_module()
        for bad_argv in (bytearray(), memoryview(b""), range(0)):
            with self.subTest(argv=repr(bad_argv)):
                out = io.StringIO()
                with contextlib.redirect_stdout(out):
                    self.assertEqual(mod.main(bad_argv, env={}), 2)  # type: ignore[arg-type]
                self.assertEqual(out.getvalue(), "")

        for bad_env in ("TEENY_TOOL_DIR=/x", [("TEENY_TOOL_DIR", "/x")], 123):
            with self.subTest(env=repr(bad_env)):
                out = io.StringIO()
                with contextlib.redirect_stdout(out):
                    self.assertEqual(mod.main([], env=bad_env), 2)  # type: ignore[arg-type]
                self.assertEqual(out.getvalue(), "")

    def test_closed_stdout_returns_exit_1_without_value_error(self) -> None:
        mod = _load_hello_module()
        closed_out = io.StringIO()
        closed_out.close()
        with contextlib.redirect_stdout(closed_out):
            self.assertEqual(mod.main(["alpha"], env={}), 1)


if __name__ == "__main__":
    unittest.main()
