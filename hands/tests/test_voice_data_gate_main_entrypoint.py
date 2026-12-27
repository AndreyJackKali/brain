"""Regression tests for home/tools/voice-data-gate/__main__.py directory execution, argv restoration, and SIGINT."""
from __future__ import annotations

import contextlib
import importlib.util
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

REPO = Path(__file__).resolve().parents[2]
TOOL_DIR = REPO / "home" / "tools" / "voice-data-gate"
TOOL_MAIN = TOOL_DIR / "__main__.py"


def _load_main():
    assert TOOL_MAIN.is_file(), f"missing {TOOL_MAIN}"
    spec = importlib.util.spec_from_file_location("voice_data_gate_main_818b", TOOL_MAIN)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class VoiceDataGateMainEntrypointTest(unittest.TestCase):
    def test_directory_execution_evaluates_dataset_and_writes_log(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            (home / "work").mkdir()
            rows = [
                {
                    "id": f"r{i}",
                    "messages": [
                        {"role": "user", "content": "prompt"},
                        {"role": "assistant", "content": f"unique voice line {i}"},
                    ],
                }
                for i in range(20)
            ]
            labels = {f"r{i}": ("own" if i < 16 else "other") for i in range(20)}
            (home / "data.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")
            (home / "labels.json").write_text(json.dumps(labels), encoding="utf-8")

            proc = subprocess.run(
                [sys.executable, "-I", str(TOOL_DIR), "--data", "data.jsonl", "--manifest", "labels.json"],
                cwd=home,
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(proc.returncode, 0, proc.stderr)
            payload = json.loads(proc.stdout.strip())
            self.assertIs(payload["pass"], True)

    def test_run_restores_sys_argv_normalizes_help_exit_and_handles_sigint(self) -> None:
        mod = _load_main()
        for bad in ("--help", b"--help", range(2), [123]):
            self.assertEqual(mod.run(bad), 1)  # type: ignore[arg-type]

        sentinel_argv = ["sentinel-prog", "--keep"]
        prev = sys.argv
        try:
            sys.argv = list(sentinel_argv)
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                rc = mod.run(["--help"])
            self.assertEqual(rc, 0)
            self.assertEqual(sys.argv, sentinel_argv)
            self.assertIn("--data", buf.getvalue())
        finally:
            sys.argv = prev

        with mock.patch.object(mod, "_load_run_module", side_effect=KeyboardInterrupt):
            self.assertEqual(mod.run(["--help"]), 130)


if __name__ == "__main__":
    unittest.main()
