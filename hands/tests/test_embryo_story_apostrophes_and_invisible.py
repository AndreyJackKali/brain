"""Regression tests for story.py fullwidth/prime apostrophe filtering, invisible beat lines, and pick input guards."""
from __future__ import annotations

import importlib.util
import tempfile
import unittest
from pathlib import Path
from unittest import mock

REPO = Path(__file__).resolve().parents[2]
STORY_PATH = REPO / "brain" / "skills" / "own-model" / "embryo" / "story.py"


def load_story():
    spec = importlib.util.spec_from_file_location("embryo_story_808", STORY_PATH)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class EmbryoStoryApostrophesAndInvisibleTest(unittest.TestCase):
    def setUp(self) -> None:
        self.story = load_story()

    def test_words_and_pick_normalize_prime_reversed_and_fullwidth_apostrophes(self) -> None:
        self.assertIn("don't", self.story.words("I don\uff07t blink and won\u2032t sleep"))
        beat = "I check the server rack lights tonight."
        unsafe = [
            "i\uff07m 15 and checking the server rack lights tonight.",
            "i\u2032m 16 and checking the server rack lights tonight.",
            "i\u201bm 14 and checking the server rack lights tonight.",
        ]
        safe = "the server rack lights hum while i check every cable tonight."
        self.assertEqual(self.story.pick(beat, [*unsafe, safe]), safe)
        self.assertIsNone(self.story.pick(beat, unsafe))

    def test_pick_rejects_empty_invisible_beat_or_bare_string_candidates_and_splits_unicode_lines(self) -> None:
        valid_cand = "the server rack lights hum while i check every cable tonight."
        self.assertIsNone(self.story.pick(" \u2060\u00ad ", [valid_cand]))
        self.assertIsNone(self.story.pick("check the rack lights", valid_cand))  # type: ignore[arg-type]
        picked = self.story.pick("server rack cables hum", ["server rack\u2028cables hum softly in the dark"])
        self.assertEqual(picked, "server rack cables hum softly in the dark")

    def test_main_skips_word_joiner_only_lines_in_beats_file(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            beats_file = Path(tmp) / "beats.txt"
            beats_file.write_text("\u2060\n\u00ad\u202e\nI check the cold rack cables.\n", encoding="utf-8")
            with (
                mock.patch.object(self.story, "load", return_value=("m", "t")),
                mock.patch.object(self.story, "candidates", return_value=["cold rack cables hum in the dark tonight."]) as cand_mock,
            ):
                rc = self.story.main(["--beats", str(beats_file), "-n", "2"])
        self.assertEqual(rc, 0)
        self.assertEqual(cand_mock.call_count, 1)


if __name__ == "__main__":
    unittest.main()
