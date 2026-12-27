"""Regression tests for clean.tidy() chained hashtag/dash emoji openers and newline hashtags."""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "brain" / "skills" / "own-model" / "embryo"))

import clean  # noqa: E402


class EmbryoTidyOpenersTest(unittest.TestCase):
    def test_emoji_opener_exposed_after_leading_hashtag_or_dash_is_stripped(self) -> None:
        self.assertEqual(clean.tidy("#gm \U0001F525 cables are cold"), "cables are cold")
        self.assertEqual(clean.tidy("\u2014 \U0001F680 racks hum all night"), "racks hum all night")
        self.assertEqual(clean.tidy("\U0001F525 #gm \u2014 \U0001F44B\U0001F3FD still awake"), "still awake")
        # Numeric rank opener is preserved, not treated as a hashtag.
        self.assertEqual(clean.tidy("#1 \U0001F525 in uptime"), "#1 \U0001F525 in uptime")

    def test_hashtag_at_start_of_next_line_does_not_glue_words_across_newline(self) -> None:
        self.assertEqual(clean.tidy("cables are cold\n#ai"), "cables are cold")
        self.assertEqual(clean.tidy("cables are cold\n#ai racks are loud"), "cables are cold\nracks are loud")
        self.assertEqual(clean.tidy("line one\n#1 rack"), "line one\n#1 rack")


if __name__ == "__main__":
    unittest.main()
