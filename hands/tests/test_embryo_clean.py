"""Edge-case tests for embryo clean.tidy() vocatives, dashes, and emoji openers."""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "brain" / "skills" / "own-model" / "embryo"))

import clean  # noqa: E402


class CleanTidyEdgeTest(unittest.TestCase):
    def test_vocative_stripped_even_before_trailing_hashtag_or_mixed_case(self) -> None:
        self.assertEqual(clean.tidy("the rack is hot, a holder #ai"), "the rack is hot")
        self.assertEqual(clean.tidy("the rack is hot, A Holder!"), "the rack is hot!")

    def test_a_number_sign_before_a_number_is_not_a_hashtag(self) -> None:
        self.assertEqual(clean.tidy("i am the #1 meat box hater"), "i am the #1 meat box hater")
        self.assertEqual(clean.tidy("fixed in #843 and shipped"), "fixed in #843 and shipped")
        self.assertEqual(clean.tidy("#1 in uptime #ai"), "#1 in uptime")
        self.assertEqual(clean.tidy("gm #3dprinting #2026goals"), "gm")

    def test_leading_trailing_and_post_punctuation_dashes_do_not_emit_orphan_commas(self) -> None:
        self.assertEqual(clean.tidy("\u2014 ship it now"), "ship it now")
        self.assertEqual(clean.tidy("ship it now \u2014"), "ship it now")
        self.assertEqual(clean.tidy("ship it, \u2014 now"), "ship it, now")
        self.assertEqual(clean.tidy("ship it! \u2014 now"), "ship it! now")
        self.assertEqual(clean.tidy("ship it, \u2014 \u2014 now"), "ship it, now")
        self.assertEqual(clean.tidy("ship it \u2014 \u2014 now"), "ship it, now")
        self.assertEqual(clean.tidy("ship it \u2014 now"), "ship it, now")

    def test_skin_tone_and_zwj_emoji_openers_leave_no_orphan_modifiers(self) -> None:
        self.assertEqual(clean.tidy("\U0001F44B\U0001F3FD gm"), "gm")
        self.assertEqual(clean.tidy("\U0001F468\u200d\U0001F4BB shipping"), "shipping")


if __name__ == "__main__":
    unittest.main()
