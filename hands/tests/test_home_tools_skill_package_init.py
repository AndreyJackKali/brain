"""Regression tests for brain/skills/home-tools/__init__.py facade, import/env isolation, and fd1 guards."""
from __future__ import annotations

import contextlib
import errno
import importlib.util
import io
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

REPO = Path(__file__).resolve().parents[2]
PKG_INIT = REPO / "brain" / "skills" / "home-tools" / "__init__.py"


class _BrokenBinaryBuffer:
    def write(self, _data: bytes) -> int:
        raise BrokenPipeError(errno.EPIPE, "Broken pipe")

    def flush(self) -> None:
        return None


class _BinaryBufferStdout:
    closed = False

    def __init__(self) -> None:
        self.buffer = _BrokenBinaryBuffer()

    def write(self, data: str) -> int:
        return len(data)

    def flush(self) -> None:
        return None


def _load_pkg():
    assert PKG_INIT.is_file(), f"missing {PKG_INIT}"
    spec = importlib.util.spec_from_file_location("home_tools_skill_pkg_test", PKG_INIT)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class HomeToolsSkillPackageInitTest(unittest.TestCase):
    def test_package_exposes_list_resolve_and_runs_shipped_hello_tool(self) -> None:
        pkg = _load_pkg()
        tools = pkg.list_tools()
        self.assertIn("hello", tools)
        self.assertIn("check-offer", tools)
        self.assertEqual(pkg.resolve_tool("hello").name, "run.py")

        out_buf = io.StringIO()
        with contextlib.redirect_stdout(out_buf):
            self.assertEqual(pkg.run_tool("hello", ["beta"]), 0)
        self.assertIn("hello from the box", out_buf.getvalue())

    def test_symlink_containment_guarded_scripts_helper_isolation_and_subprocess_guards(self) -> None:
        pkg = _load_pkg()
        for bad_argv in ("x", b"x", range(0), memoryview(b""), [1], ["a\x00"]):
            self.assertEqual(pkg.run_tool("hello", bad_argv), 1)  # type: ignore[arg-type]

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "tools"
            outside = Path(tmp) / "outside"
            for name in ("guarded-exit", "helper-one", "helper-two", "nonexec", "bad-utf8", "sigint-sh", "bin-out"):
                (root / name).mkdir(parents=True)
            outside.mkdir(parents=True)

            (root / "guarded-exit" / "run.py").write_text(
                "import os\nif __name__ == '__main__':\n    os.environ['HOME_TOOLS_SKILL_LEAK'] = '1'\n    print('ran')\n    raise SystemExit(5)\n",
                encoding="utf-8",
            )
            (root / "helper-one" / "local_mod.py").write_text("VAL = 'one'\n", encoding="utf-8")
            (root / "helper-one" / "run.py").write_text(
                "import local_mod\ndef main(argv):\n    print(local_mod.VAL)\n    return 0\n",
                encoding="utf-8",
            )
            (root / "helper-two" / "local_mod.py").write_text("VAL = 'two'\n", encoding="utf-8")
            (root / "helper-two" / "run.py").write_text(
                "import local_mod\ndef main(argv):\n    print(local_mod.VAL)\n    return 0\n",
                encoding="utf-8",
            )
            (root / "bin-out" / "run.py").write_text(
                "import io, sys\ndef main():\n    sys.stdout.buffer.write(b'raw')\n    sys.stdout = io.StringIO()\n    return 0\n",
                encoding="utf-8",
            )
            nonexec = root / "nonexec" / "run"
            nonexec.write_text("#!/usr/bin/env bash\necho ok\n", encoding="utf-8")
            nonexec.chmod(0o644)
            (root / "bad-utf8" / "run.sh").write_text("printf '\\377'\n", encoding="utf-8")
            (root / "sigint-sh" / "run.sh").write_text("kill -INT $$\n", encoding="utf-8")

            (outside / "run.py").write_text("def main(): return 0\n", encoding="utf-8")
            (root / "escape").symlink_to(outside, target_is_directory=True)

            with self.assertRaises(LookupError):
                pkg.resolve_tool("escape", root=root)
            with contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(pkg.run_tool("escape", root=root), 2)

            os.environ.pop("HOME_TOOLS_SKILL_LEAK", None)
            g_buf = io.StringIO()
            with contextlib.redirect_stdout(g_buf):
                self.assertEqual(pkg.run_tool("guarded-exit", root=root), 5)
            self.assertEqual(g_buf.getvalue().strip(), "ran")
            self.assertNotIn("HOME_TOOLS_SKILL_LEAK", os.environ)

            b1, b2 = io.StringIO(), io.StringIO()
            with contextlib.redirect_stdout(b1):
                self.assertEqual(pkg.run_tool("helper-one", root=root), 0)
            with contextlib.redirect_stdout(b2):
                self.assertEqual(pkg.run_tool("helper-two", root=root), 0)
            self.assertEqual(b1.getvalue().strip(), "one")
            self.assertEqual(b2.getvalue().strip(), "two")
            self.assertNotIn("local_mod", sys.modules)

            with contextlib.redirect_stdout(_BinaryBufferStdout()) as target_out:  # type: ignore[arg-type]
                self.assertEqual(pkg.run_tool("bin-out", root=root), 1)
                self.assertIs(sys.stdout, target_out)

            with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(pkg.run_tool("nonexec", root=root), 1)
                self.assertEqual(pkg.run_tool("bad-utf8", root=root), 1)
                self.assertEqual(pkg.run_tool("sigint-sh", root=root), 130)

    def test_preclosed_os_fd1_short_circuits_before_running_tool(self) -> None:
        code = (
            "import importlib.util, os, sys; "
            f"p = {str(PKG_INIT)!r}; "
            "s = importlib.util.spec_from_file_location('hts_fd1', p); "
            "m = importlib.util.module_from_spec(s); s.loader.exec_module(m); "
            "called = []; m._execute_entry = lambda *a, **k: (called.append(1), 0)[1]; "
            "os.close(1); rc = m.run_tool('hello'); "
            "sys.exit(0 if (rc == 1 and not called) else 9)"
        )
        proc = subprocess.run([sys.executable, "-c", code], stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=False)
        self.assertEqual(proc.returncode, 0, proc.stderr.decode("utf-8", "replace"))


if __name__ == "__main__":
    unittest.main()
