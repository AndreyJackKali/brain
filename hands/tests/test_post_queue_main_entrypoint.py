"""Regression tests for home/tools/post-queue/__main__.py directory execution and pre-closed fd 1 lock safety."""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

REPO = Path(__file__).resolve().parents[2]
TOOL_DIR = REPO / "home" / "tools" / "post-queue"
TOOL_MAIN = TOOL_DIR / "__main__.py"


def _load_main():
    spec = importlib.util.spec_from_file_location("post_queue_main_818", TOOL_MAIN)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class PostQueueMainEntrypointTest(unittest.TestCase):
    def test_directory_execution_adds_and_reads_isolated_queue(self) -> None:
        self.assertTrue(TOOL_MAIN.is_file(), "home/tools/post-queue/__main__.py must exist")
        with tempfile.TemporaryDirectory() as tmp:
            qpath = str(Path(tmp) / "queue.jsonl")
            add_proc = subprocess.run(
                [sys.executable, str(TOOL_DIR), "add", "drafts/p1.md", "--queue", qpath, "--now", "2026-12-27T12:00:00Z"],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(add_proc.returncode, 0, msg=add_proc.stderr)
            payload = json.loads(add_proc.stdout.strip())
            self.assertFalse(payload["already_queued"])
            self.assertEqual(payload["entry"]["ref"], "drafts/p1.md")

            next_proc = subprocess.run(
                [sys.executable, str(TOOL_DIR), "next", "--queue", qpath, "--now", "2026-12-27T12:01:00Z"],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(next_proc.returncode, 0, msg=next_proc.stderr)
            self.assertEqual(json.loads(next_proc.stdout.strip())["entry"]["ref"], "drafts/p1.md")

    def test_argv_guards_sigint_and_preclosed_fd1_does_not_corrupt_lock_file(self) -> None:
        mod = _load_main()
        self.assertEqual(mod.run("bad-argv"), 1)  # type: ignore[arg-type]
        self.assertEqual(mod.run([123]), 1)  # type: ignore[list-item]

        with mock.patch.object(mod, "_load_run_module", side_effect=KeyboardInterrupt):
            self.assertEqual(mod.run(["next"]), 130)

        with tempfile.TemporaryDirectory() as tmp:
            qpath = Path(tmp) / "closed_fd_queue.jsonl"
            probe = (
                "import importlib.util, os, sys\n"
                f"spec = importlib.util.spec_from_file_location('pqm', {str(TOOL_MAIN)!r})\n"
                "mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)\n"
                "os.close(1)\n"
                f"rc = mod.run(['add', 'drafts/safe.md', '--queue', {str(qpath)!r}, '--now', '2026-12-27T12:00:00Z'])\n"
                "assert rc in (0, 1), f'unexpected rc={rc}'\n"
                "os.fstat(1)\n"
                "sys.exit(0)\n"
            )
            proc = subprocess.run([sys.executable, "-c", probe], capture_output=True, text=True, check=False)
            self.assertEqual(proc.returncode, 0, msg=proc.stderr)
            lock_file = Path(str(qpath) + ".lock")
            if lock_file.exists():
                self.assertEqual(lock_file.read_bytes(), b"")


if __name__ == "__main__":
    unittest.main()
