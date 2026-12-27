"""Regression tests for brain/skills/home-tools/__main__.py CLI, symlink containment, and stdio guards."""
from __future__ import annotations

import contextlib
import errno
import importlib.util
import io
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

REPO = Path(__file__).resolve().parents[2]
SKILL_DIR = REPO / "brain" / "skills" / "home-tools"
MAIN_PATH = SKILL_DIR / "__main__.py"


class _BrokenStdout(io.StringIO):
    def write(self, s: str) -> int:
        raise BrokenPipeError(errno.EPIPE, "broken pipe")


class _BoolFilenoStdout:
    closed = False
    def __init__(self, flag: bool) -> None:
        self._flag = flag
    def fileno(self) -> bool:
        return self._flag
    def write(self, s: str) -> int:
        return len(s)
    def flush(self) -> None:
        return None


def _load_main():
    assert MAIN_PATH.is_file(), f"missing {MAIN_PATH}"
    spec = importlib.util.spec_from_file_location("home_tools_skill_main_test", MAIN_PATH)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod


class HomeToolsSkillMainCliTest(unittest.TestCase):
    def test_directory_cli_lists_and_runs_hello_tool(self) -> None:
        proc = subprocess.run([sys.executable, str(SKILL_DIR), "--list"], cwd=str(REPO), capture_output=True, text=True, check=False)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("hello", proc.stdout.splitlines())
        mod = _load_main()
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(mod.main(["--box-args", "hello", "world"]), 0)
        self.assertIn("hello from the box", out.getvalue())

    def test_symlink_escape_and_box_arg_refusals(self) -> None:
        mod = _load_main()
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            tools = root / "tools"
            outside = root / "outside"
            tools.mkdir()
            outside.mkdir()
            (outside / "run.py").write_text("print('escaped')\n", encoding="utf-8")
            (tools / "linked").symlink_to(outside)
            good = tools / "clean-tool"
            good.mkdir()
            (good / "run.py").write_text("import sys\nprint('ok:' + ','.join(sys.argv[1:]))\n", encoding="utf-8")

            self.assertEqual(mod.discover_tools(tools), ("clean-tool",))
            err = io.StringIO()
            with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(err):
                self.assertEqual(mod.main(["--root", str(tools), "linked"]), 2)
                self.assertEqual(mod.main(["--root", str(tools), "--box-args", "clean-tool", "../secret"]), 2)
                self.assertEqual(mod.main(["--root", str(tools), "--box-args", "clean-tool", "--flag"]), 2)

    def test_detached_stdout_bool_fd_broken_pipe_and_system_exit(self) -> None:
        mod = _load_main()
        for bad_argv in (range(0), memoryview(b""), ["hello\x00"], ["hello\u202e"]):
            with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(mod.main(bad_argv), 2)  # type: ignore[arg-type]

        detached = io.TextIOWrapper(io.BytesIO(), encoding="utf-8")
        detached.detach()
        with contextlib.redirect_stdout(detached), contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(mod.main(["--list"]), 1)

        for flag in (False, True):
            with contextlib.redirect_stdout(_BoolFilenoStdout(flag)), contextlib.redirect_stderr(io.StringIO()):  # type: ignore[arg-type]
                self.assertEqual(mod.main(["--list"]), 1)

        with contextlib.redirect_stdout(_BrokenStdout()), contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(mod.main(["--list"]), 1)

        with tempfile.TemporaryDirectory() as tmp:
            tools = Path(tmp)
            tdir = tools / "exiter"
            tdir.mkdir()
            (tdir / "run.py").write_text("raise SystemExit('custom stop')\n", encoding="utf-8")
            err = io.StringIO()
            caller_out = io.StringIO()
            with contextlib.redirect_stdout(caller_out), contextlib.redirect_stderr(err):
                self.assertEqual(mod.main(["--root", str(tools), "exiter"]), 1)
                self.assertIs(sys.stdout, caller_out)
            self.assertIn("custom stop", err.getvalue())


if __name__ == "__main__":
    unittest.main()
