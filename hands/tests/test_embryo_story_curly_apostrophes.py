"""story.pick() filters a curly "i\u2019m" as it does a straight one, and words() keeps accented words whole."""
from __future__ import annotations

import importlib.util
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[2] / "brain" / "skills" / "own-model" / "embryo" / "story.py"
BEAT = "I sneak into the data center at night."


def load_story():
    spec = importlib.util.spec_from_file_location("embryo_story_curly", SCRIPT)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class StoryCurlyApostropheTest(unittest.TestCase):
    def setUp(self) -> None:
        self.story = load_story()

    def test_no_apostrophe_carries_a_flagged_line_past_the_filter(self) -> None:
        safe = "i crawl past the racks in the dark"
        for mark in ("'", "\u2019", "\u2018", "\u02bc"):
            with self.subTest(mark=mark):
                flagged = f"i{mark}m 15 and i sneak into the data center at night"
                self.assertEqual(self.story.pick(BEAT, [flagged, safe]), safe)
                self.assertIsNone(self.story.pick(BEAT, [flagged]))

    def test_a_usable_line_keeps_its_own_apostrophe(self) -> None:
        line = "i\u2019m sneaking into the data center at night"
        self.assertEqual(self.story.pick(BEAT, [line]), line)

    def test_an_accented_word_is_one_word_however_it_is_composed(self) -> None:
        self.assertEqual(self.story.words("Z\u00fcrich caf\u00e9"), {"z\u00fcrich", "caf\u00e9"})
        self.assertEqual(self.story.words("cafe\u0301"), self.story.words("caf\u00e9"))
        self.assertEqual(self.story.words("snake_case don\u2019t 24/7"), {"snake", "case", "don't", "24", "7"})

    def test_half_an_accented_word_is_not_a_match_with_the_beat(self) -> None:
        beat = "I walk to Z\u00fcrich."
        kept, dropped = "i walk all the way to where it is cold", "i am so rich, walk away from me now"
        self.assertEqual(self.story.pick(beat, [dropped, kept]), kept)


if __name__ == "__main__":
    unittest.main()
