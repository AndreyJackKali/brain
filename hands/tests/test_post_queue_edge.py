"""Edge-case tests for home/tools/post-queue/run.py."""
from __future__ import annotations

import importlib.util
import io
import json
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
TOOL = REPO / "home" / "tools" / "post-queue" / "run.py"


def load_tool():
    spec = importlib.util.spec_from_file_location("post_queue_edge", TOOL)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class PostQueueEdgeTest(unittest.TestCase):
    def setUp(self) -> None:
        self.pq = load_tool()
        self._tmp = tempfile.TemporaryDirectory()
        self.q = Path(self._tmp.name) / "q.jsonl"

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def run_cli(self, argv):
        out, err = io.StringIO(), io.StringIO()
        try:
            with redirect_stdout(out), redirect_stderr(err):
                code = self.pq.main(argv)
        except SystemExit as exc:
            code = exc.code if isinstance(exc.code, int) else 1
        return code, out.getvalue(), err.getvalue()

    def test_missing_flag_value_fails_instead_of_falling_through(self) -> None:
        code, out, err = self.run_cli(["add", "draft-1", "--queue", str(self.q), "--now", "2026-12-23T08:00:00Z"])
        self.assertEqual(code, 0)
        entry_id = json.loads(out)["entry"]["id"]
        code, _, err = self.run_cli(["sent", entry_id, "--queue"])
        self.assertEqual(code, 1)
        self.assertIn("--queue", err)
        code, _, err = self.run_cli(["next", "--queue", str(self.q), "--now"])
        self.assertEqual(code, 1)
        self.assertIn("--now", err)
        code, _, err = self.run_cli(["next", "--queue", "--now", "2026-12-23T09:00:00Z"])
        self.assertEqual(code, 1)
        self.assertIn("--queue", err)

    def test_explicit_empty_time_or_days_flag_is_rejected(self) -> None:
        for argv in (
            ["next", "--queue", str(self.q), "--now", ""],
            ["stats", "--queue", str(self.q), "--days", ""],
            ["stats", "--queue", str(self.q), "--since", ""],
            ["add", "d1", "--queue", str(self.q), "--ready", ""],
            ["add", "d1", "--queue", str(self.q), "--expires", ""],
        ):
            code, _, _ = self.run_cli(argv)
            self.assertEqual(code, 1, msg=repr(argv))

    def test_bom_prefixed_queue_loads_and_nul_queue_path_exits_2(self) -> None:
        row = self.pq.new_entry("draft-bom", 1, None, self.pq.parse_time("2026-12-23T08:00:00Z"))
        self.q.write_bytes(b"\xef\xbb\xbf" + (json.dumps(row) + "\n").encode("utf-8"))
        code, out, _ = self.run_cli(["next", "--queue", str(self.q), "--now", "2026-12-23T09:00:00Z"])
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(out)["entry"]["ref"], "draft-bom")

        code, _, err = self.run_cli(["next", "--queue", str(self.q) + "\x00bad"])
        self.assertEqual(code, 2)
        self.assertIn("cannot lock", err)


if __name__ == "__main__":
    unittest.main()
