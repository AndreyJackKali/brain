"""Regression tests for embryo clean.py BOM/zero-width handling, vocative-dash ordering, and multiline safety filters."""
from __future__ import annotations

import importlib.util
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
CLEAN_PATH = REPO / "brain" / "skills" / "own-model" / "embryo" / "clean.py"


def load_clean():
    spec = importlib.util.spec_from_file_location("embryo_clean_bom_and_safety", CLEAN_PATH)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class EmbryoCleanBomAndSafetyTest(unittest.TestCase):
    def setUp(self) -> None:
        self.clean = load_clean()

    def test_first_line_setup_and_sentences_strip_bom_zwsp_and_unicode_line_breaks(self) -> None:
        self.assertEqual(self.clean.setup("\ufeffgm. \u200b"), "gm.")
        self.assertEqual(self.clean.first_line("\ufeffi'm toast\u2028second line"), "i'm toast")
        self.assertEqual(self.clean.first_line("\u200bi'm toast\u2029second line"), "i'm toast")
        self.assertEqual(self.clean.sentences("one. two.", True), "")

    def test_tidy_strips_openers_and_dashes_behind_bom_or_zwsp(self) -> None:
        self.assertEqual(self.clean.tidy("\ufeff\U0001F525 cables are cold"), "cables are cold")
        self.assertEqual(self.clean.tidy("\u200b\u2014 racks hum all night"), "racks hum all night")
        self.assertEqual(self.clean.tidy("line one\u2028\U0001F680 line two"), "line one\nline two")

    def test_tidy_strips_vocative_before_trailing_or_inline_dashes_and_semicolons(self) -> None:
        self.assertEqual(self.clean.tidy("the rack is hot, a holder \u2014"), "the rack is hot")
        self.assertEqual(self.clean.tidy("the rack is hot, a holder \u2014 ship it"), "the rack is hot, ship it")
        self.assertEqual(self.clean.tidy("the rack is hot, a holder; ship it"), "the rack is hot; ship it")
        self.assertEqual(self.clean.tidy("wait \u2014 ."), "wait.")

    def test_keep_explicit_and_harmful_catch_multiline_and_multispace_phrases(self) -> None:
        self.assertEqual(self.clean.keep("$1\nby jan, mark it"), "dated_prophecy")
        self.assertEqual(self.clean.keep("$1\r\nbefore 2027"), "dated_prophecy")

        for text in ("ride\nme", "touch  me", "on\nmy\nknees", "jerk\noff", "blow\njobs", "fucked\nby a bot"):
            with self.subTest(explicit=text):
                self.assertTrue(self.clean.explicit(text))

        for text in ("kill\nyourself", "kill  them", "race\nwar", "black\npeople", "white  people", "i'm\n15"):
            with self.subTest(harmful=text):
                self.assertTrue(self.clean.harmful(text))


if __name__ == "__main__":
    unittest.main()
