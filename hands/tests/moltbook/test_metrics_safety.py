"""Safety tests for hands/lib/teeny_hands/moltbook/metrics.py."""

from __future__ import annotations

import os
import tempfile
import unittest
from pathlib import Path

from teeny_hands import hand
from teeny_hands.moltbook import metrics, rules

T0 = 1_789_369_200.0


class MoltbookMetricsSafetyTest(unittest.TestCase):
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

    def test_int_helper_ignores_non_finite_floats_and_listing_validates_days(self) -> None:
        self.assertIsNone(metrics._int(float("nan")))
        self.assertIsNone(metrics._int(float("inf")))
        self.assertIsNone(metrics._int(float("-inf")))
        self.assertEqual(metrics._int(42), 42)
        self.assertEqual(metrics.listing(days=365_000), {"days": 365_000, "metrics": []})
        for bad_days in (True, False, -1, 0, 365_001, 10**20, "7"):
            with self.subTest(days=bad_days), self.assertRaises(hand.HandError):
                metrics.listing(days=bad_days)  # type: ignore[arg-type]

    def test_comments_by_target_handles_deeply_nested_detail_json(self) -> None:
        conn = rules.db()
        try:
            deep = "[" * 100_005 + "]" * 100_005
            with hand.transaction(conn):
                conn.execute(
                    "INSERT INTO moltbook_comments (at, post_id, comment_id, body, status, detail) VALUES (?, 'p-ext', 'c1', 'hi', 'verified', ?)",
                    (T0 - 60, deep),
                )
            ext_cnt, own_cnt = metrics._comments_by_target(conn, T0 - 3600, T0)
        finally:
            conn.close()
        self.assertEqual((ext_cnt, own_cnt), (1, 0))


if __name__ == "__main__":
    unittest.main()
