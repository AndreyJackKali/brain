"""Safety tests for hands/lib/teeny_hands/desk.py."""

from __future__ import annotations

import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
LIB = HERE.parent / "lib"
if str(LIB) not in sys.path:
    sys.path.insert(0, str(LIB))

from teeny_hands import desk, hand  # noqa: E402

T0 = 1_789_369_200.0


class DeskSafetyTest(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name).resolve()
        (self.root / "secrets").mkdir()
        (self.root / "secrets" / "teeny.env").write_text("SAFETY_JUDGE=0\n", encoding="utf-8")
        self._env = dict(os.environ)
        os.environ["TEENY_ROOT"] = str(self.root)
        os.environ["TEENY_NOW"] = str(T0)
        hand._ENV_CACHE = None

    def tearDown(self) -> None:
        os.environ.clear()
        os.environ.update(self._env)
        hand._ENV_CACHE = None
        self.tmp.cleanup()

    def test_run_rejects_traversal_names_and_handles_deep_or_invalid_utf8_reports_and_surrogates(self) -> None:
        for bad_name in ("", "../evil", "a/b", "desk\x00"):
            with self.subTest(name=bad_name), self.assertRaises(hand.HandError):
                desk.run(bad_name, lambda r: {}, lambda t: {"task": None}, "{}")

        folder = desk.folder()
        (folder / "task-done.json").write_bytes(b"\xff\xfeinvalid-utf8")
        got_bad_utf8 = desk.run(
            "task",
            lambda r: {"status": "ok"},
            lambda turned_away: {"task": {"id": 1, "note": "surrogate\ud800"}, "turned_away": turned_away},
            "{task_id}",
        )
        self.assertIsNotNone(got_bad_utf8["rejected"])
        self.assertTrue((folder / "task-done.rejected.json").is_file())

        (folder / "task-done.json").write_text("[" * 2000 + "]" * 2000, encoding="utf-8")
        got_deep = desk.run("task", lambda r: {"status": "ok"}, lambda turned_away: {"task": None}, "{task_id}")
        self.assertIsNotNone(got_deep["rejected"])

    def test_last_run_guards_non_finite_since_boolean_started_ms_and_mixed_seq_types(self) -> None:
        class FakeStore:
            class Unavailable(Exception):
                pass

            @staticmethod
            def jobs():
                return ["not-a-dict", {"id": "j1", "name": "target"}]

            @staticmethod
            def runs():
                return [
                    "not-a-dict",
                    {"job_id": "j1", "started_ms": True, "finished_ms": 100, "seq": 99, "output": "bool-run"},
                    {"job_id": "j1", "started_ms": int(T0 * 1000) + 10, "finished_ms": 100, "seq": "2", "output": "older"},
                    {"job_id": "j1", "started_ms": int(T0 * 1000) + 20, "finished_ms": 200, "seq": 10, "output": "newest"},
                ]

        with mock.patch("teeny_hands.desk._cron_store", return_value=FakeStore):
            self.assertIsNone(desk.last_run("target", float("nan")))
            self.assertIsNone(desk.last_run("target", float("inf")))
            self.assertIsNone(desk.last_run("target", True))  # type: ignore[arg-type]
            self.assertEqual(desk.last_run("target", T0), "newest")
            # With since=0.0, boolean started_ms=True (==1) must NOT be treated as a real timestamp!
            FakeStore.runs = staticmethod(lambda: [  # type: ignore[assignment]
                {"job_id": "j1", "started_ms": True, "finished_ms": 100, "seq": 1, "output": "bool-spoof"}
            ])
            self.assertIsNone(desk.last_run("target", 0.0))


if __name__ == "__main__":
    unittest.main()
