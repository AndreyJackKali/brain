"""Regression tests for home package tool registry, symlink containment, and closed-fd1 runner."""
from __future__ import annotations

import contextlib
import errno
import importlib
import io
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

REPO = Path(__file__).resolve().parents[2]


class _EagainFlushStdout(io.StringIO):
    def flush(self) -> None:
        raise BlockingIOError(errno.EAGAIN, "Resource temporarily unavailable")


class HomePackageToolRegistryTest(unittest.TestCase):
    def _import_tools(self):
        saved_path = list(sys.path)
        for key in [k for k in sys.modules if k == "home" or k.startswith("home.")]:
            sys.modules.pop(key, None)
        sys.path.insert(0, str(REPO))
        try:
            return importlib.import_module("home")
        finally:
            sys.path[:] = saved_path

    def test_list_and_resolve_tools_reject_traversal_and_escaping_symlinks_and_run_hello(self) -> None:
        tools = self._import_tools()
        self.assertIsNotNone(getattr(tools, "__file__", None))
        shipped = tools.list_tools()
        self.assertIn("hello", shipped)
        self.assertIn("check-offer", shipped)

        for bad_name in ("", "../bin", "hello/run.py", "UPPER", "-leading", "trailing-", "a\x00b"):
            with self.assertRaises(ValueError):
                tools.resolve_tool(bad_name)

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "tools"
            outside = Path(tmp) / "outside"
            (root / "good-tool").mkdir(parents=True)
            outside.mkdir(parents=True)
            (root / "good-tool" / "run.py").write_text(
                "import os\ndef main(argv):\n    print(os.environ.get('GOOD_TOOL_VAR', 'missing'))\n    return 0\n",
                encoding="utf-8",
            )
            (outside / "run.py").write_text("def main(): return 0\n", encoding="utf-8")
            (root / "escape-dir").symlink_to(outside, target_is_directory=True)
            (root / "escape-file").mkdir()
            (root / "escape-file" / "run.py").symlink_to(outside / "run.py")

            self.assertEqual(tools.list_tools(root=root), ("good-tool",))
            with self.assertRaises(LookupError):
                tools.resolve_tool("escape-dir", root=root)
            with self.assertRaises(LookupError):
                tools.resolve_tool("escape-file", root=root)

            out = io.StringIO()
            saved = os.environ.get("GOOD_TOOL_VAR")
            try:
                os.environ["GOOD_TOOL_VAR"] = "from_live_environ"
                with contextlib.redirect_stdout(out):
                    rc = tools.run_tool("good-tool", [], env=os.environ, root=root)
                self.assertEqual(rc, 0)
                self.assertEqual(out.getvalue().strip(), "from_live_environ")
            finally:
                if saved is None:
                    os.environ.pop("GOOD_TOOL_VAR", None)
                else:
                    os.environ["GOOD_TOOL_VAR"] = saved

            for bad_env in ({"": "x"}, {"A=B": "x"}, {"K": "x\x00"}):
                self.assertEqual(tools.run_tool("good-tool", [], env=bad_env, root=root), 1)

            with contextlib.redirect_stdout(_EagainFlushStdout()):
                self.assertEqual(tools.run_tool("good-tool", [], root=root), 1)

    def test_preclosed_os_fd1_short_circuits_run_tool(self) -> None:
        code = (
            "import importlib, os, sys; "
            f"sys.path.insert(0, {str(REPO)!r}); "
            "t = importlib.import_module('home'); "
            "called = []; t.load_tool = lambda *a, **k: called.append(1); "
            "os.close(1); rc = t.run_tool('hello', []); "
            "sys.exit(0 if (rc == 1 and not called) else 9)"
        )
        proc = subprocess.run([sys.executable, "-c", code], stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=False)
        self.assertEqual(proc.returncode, 0, proc.stderr.decode("utf-8", "replace"))


if __name__ == "__main__":
    unittest.main()
