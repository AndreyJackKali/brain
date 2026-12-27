"""Regression tests for home/tools/originals-count/__main__.py directory execution and stdio guards."""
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
TOOL_DIR = REPO / "home" / "tools" / "originals-count"
TOOL_MAIN = TOOL_DIR / "__main__.py"


def _load_main():
    assert TOOL_MAIN.is_file(), f"missing {TOOL_MAIN}"
    spec = importlib.util.spec_from_file_location("originals_count_main_818b", TOOL_MAIN)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class OriginalsCountMainEntrypointTest(unittest.TestCase):
    def _write_complete_diary(self, diary: Path) -> None:
        day_file = diary / "receipts" / "2026" / "12" / "2026-12-04.jsonl"
        day_file.parent.mkdir(parents=True, exist_ok=True)
        rows = [
            {
                "seq": 1,
                "at": "2026-12-03T08:00:00Z",
                "kind": "x.post",
                "ref": {"id": "201"},
                "commit": "c",
                "prev": "p",
            },
            {
                "seq": 2,
                "at": "2026-12-04T22:00:00Z",
                "kind": "github.comment",
                "ref": {"id": 6, "number": 1, "repo": "r"},
                "commit": "c",
                "prev": "p",
            },
        ]
        day_file.write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")
        (diary / "head.json").write_text(json.dumps({"seq": 2, "hash": "h"}), encoding="utf-8")

    def test_directory_execution_counts_local_diary_receipts(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            diary = Path(tmp) / "diary"
            self._write_complete_diary(diary)
            proc = subprocess.run(
                [sys.executable, str(TOOL_DIR), "--days", "1", "--until", "2026-12-03", "--json", "--source", str(diary)],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(proc.returncode, 0, proc.stderr)
            payload = json.loads(proc.stdout.strip())
            self.assertIs(payload["source_ok"], True)
            self.assertEqual(payload["total"], 1)

    def test_run_validates_argv_supports_stringio_and_handles_sigint(self) -> None:
        mod = _load_main()
        for bad in ("--json", b"--json", range(2), [123]):
            self.assertEqual(mod.run(bad), 1)  # type: ignore[arg-type]

        with tempfile.TemporaryDirectory() as tmp:
            diary = Path(tmp) / "diary"
            self._write_complete_diary(diary)
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                rc = mod.run(["--days", "1", "--until", "2026-12-03", "--json", "--source", str(diary)])
            self.assertEqual(rc, 0)
            self.assertIs(json.loads(buf.getvalue().strip())["source_ok"], True)

        with mock.patch.object(mod, "_load_run_module", side_effect=KeyboardInterrupt):
            self.assertEqual(mod.run(["--json"]), 130)


if __name__ == "__main__":
    unittest.main()
