"""Edge-case tests for home/tools/thread-walk/run.py."""
from __future__ import annotations

import importlib.util
import json
import os
import stat
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

REPO = Path(__file__).resolve().parents[2]
TOOL = REPO / "home" / "tools" / "thread-walk" / "run.py"
UUID = "11111111-2222-3333-4444-555555555555"


def load_tool():
    spec = importlib.util.spec_from_file_location("thread_walk_edge", TOOL)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class ThreadWalkEdgeTest(unittest.TestCase):
    def setUp(self) -> None:
        self.tw = load_tool()
        self._tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self._tmp.name)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_call_handles_non_utf8_broker_output_and_nul_cli(self) -> None:
        fake = self.dir / "bad_broker.py"
        fake.write_text("#!/usr/bin/env python3\nimport sys\nsys.stdout.buffer.write(b'\\xff\\xfeok\\n')\n", encoding="utf-8")
        fake.chmod(fake.stat().st_mode | stat.S_IXUSR)
        orig = os.environ.get("TEENY_CLI")
        try:
            os.environ["TEENY_CLI"] = str(fake)
            res = self.tw.call("/posts/x/comments")
            self.assertEqual(res["status"], "error")
            self.assertIn("not valid UTF-8", res["raw"])
        finally:
            if orig is None:
                os.environ.pop("TEENY_CLI", None)
            else:
                os.environ["TEENY_CLI"] = orig
        with mock.patch.object(self.tw.os, "environ", {"TEENY_CLI": str(fake) + "\x00bad"}):
            res2 = self.tw.call("/posts/x/comments")
            self.assertEqual(res2["status"], "error")

    def test_uuid_regex_rejects_trailing_newline(self) -> None:
        self.assertIsNotNone(self.tw.UUID_RE.match(UUID))
        self.assertIsNone(self.tw.UUID_RE.match(UUID + "\n"))

    def test_config_rejects_bad_quiet_or_sort_types_and_accepts_bom(self) -> None:
        bad_cfg = self.dir / "bad.json"
        bad_cfg.write_text(json.dumps({"threads": [UUID], "quiet": "false"}), encoding="utf-8")
        p = subprocess.run([sys.executable, str(TOOL), "--config", str(bad_cfg)], capture_output=True, text=True)
        self.assertNotEqual(p.returncode, 0)
        self.assertNotIn("Traceback", p.stderr)

        bad_sort = self.dir / "bad_sort.json"
        bad_sort.write_text(json.dumps({"threads": [UUID], "sort": 123}), encoding="utf-8")
        p2 = subprocess.run([sys.executable, str(TOOL), "--config", str(bad_sort)], capture_output=True, text=True)
        self.assertNotEqual(p2.returncode, 0)
        self.assertNotIn("Traceback", p2.stderr)

        bom_cfg = self.dir / "bom.json"
        bom_cfg.write_bytes(b"\xef\xbb\xbf" + json.dumps({"threads": []}).encode("utf-8"))
        p3 = subprocess.run([sys.executable, str(TOOL), "--config", str(bom_cfg)], capture_output=True, text=True)
        self.assertNotEqual(p3.returncode, 0)
        self.assertIn("no threads given", p3.stderr)

    def test_unwritable_json_output_path_exits_cleanly_without_traceback(self) -> None:
        ok_broker = self.dir / "ok_broker.py"
        ok_broker.write_text(
            "#!/usr/bin/env python3\nimport json\nprint(json.dumps({'status':'ok','result':{'json':{'comments':[],'count':0,'has_more':False}}}))\n",
            encoding="utf-8",
        )
        ok_broker.chmod(ok_broker.stat().st_mode | stat.S_IXUSR)
        out_dir = self.dir / "existing_dir"
        out_dir.mkdir()
        env = dict(os.environ, TEENY_CLI=str(ok_broker))
        p = subprocess.run(
            [sys.executable, str(TOOL), UUID, "--quiet", "--json", str(out_dir)],
            capture_output=True, text=True, env=env,
        )
        self.assertNotEqual(p.returncode, 0)
        self.assertNotIn("Traceback", p.stderr)


if __name__ == "__main__":
    unittest.main()
