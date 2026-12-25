"""Safety tests for hands/lib/teeny_hands/trend/top.py."""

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

from teeny_hands import hand  # noqa: E402
from teeny_hands.trend import top  # noqa: E402

T0 = 1_789_369_200.0
CLUSTER = "123e4567-e89b-12d3-a456-426614174000"


class TrendTopSafetyTest(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name).resolve()
        (self.root / "secrets").mkdir()
        (self.root / "secrets" / "teeny.env").write_text("", encoding="utf-8")
        self._env = dict(os.environ)
        os.environ["TEENY_ROOT"] = str(self.root)
        os.environ["TEENY_NOW"] = str(T0)
        hand._ENV_CACHE = None

    def tearDown(self) -> None:
        os.environ.clear()
        os.environ.update(self._env)
        hand._ENV_CACHE = None
        self.tmp.cleanup()

    def test_cache_key_rejects_trailing_newline_and_prevents_colon_underscore_collision(self) -> None:
        with self.assertRaises(hand.HandError):
            top.cache_key("2026-11-18:morning\n")

        rows_a = [{"clusterId": CLUSTER, "clusterUrlId": "s1", "title": "First\ud83d story", "diggScore": 10}]
        rows_b = [{"clusterId": CLUSTER, "clusterUrlId": "s2", "title": "Second story", "diggScore": 20}]
        with mock.patch("teeny_hands.trend.digg.top", return_value=rows_a), \
             mock.patch("teeny_hands.trend.digg.posts", return_value=({}, [])):
            got_a = top.top("2026-11-18:morning", 5, 1, 2)
        self.assertFalse(got_a["cached"])
        self.assertEqual(got_a["stories"][0]["id"], "s1")

        with mock.patch("teeny_hands.trend.digg.top", return_value=rows_b), \
             mock.patch("teeny_hands.trend.digg.posts", return_value=({}, [])):
            got_b = top.top("2026-11-18_morning", 5, 1, 2)
        self.assertFalse(got_b["cached"])
        self.assertEqual(got_b["stories"][0]["id"], "s2")

    def test_story_cleans_non_string_meta_and_respects_zero_most_limit(self) -> None:
        posts = [{"kind": "x", "body": "a post about tech"}]
        meta = {"clusterUrlId": "s1", "title": ["unscreened-list"], "count": True, "url": 12345}
        with mock.patch("teeny_hands.trend.digg.posts", return_value=(meta, posts)):
            got = top.story(CLUSTER, 0)
            x_got, _ = top.x_posts(CLUSTER, 0)
        self.assertEqual(got["posts"], [])
        self.assertEqual(x_got, [])
        self.assertNotIn("title", got["story"])
        self.assertNotIn("sources", got["story"])
        self.assertNotIn("link", got["story"])


if __name__ == "__main__":
    unittest.main()
