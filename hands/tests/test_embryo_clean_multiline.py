"""Regression tests for embryo clean.py CRLF handling and per-line tidy() rules."""
from __future__ import annotations

import importlib.util
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
CLEAN_PATH = REPO / "brain" / "skills" / "own-model" / "embryo" / "clean.py"


def load_clean():
    spec = importlib.util.spec_from_file_location("embryo_clean_multiline", CLEAN_PATH)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class EmbryoCleanMultilineTest(unittest.TestCase):
    def setUp(self) -> None:
        self.clean = load_clean()

    def test_first_line_and_sentences_split_bare_cr_and_crlf(self) -> None:
        self.assertEqual(self.clean.first_line("i'm toast already\rand more"), "i'm toast already")
        self.assertEqual(self.clean.first_line("i'm toast already\r\nand more"), "i'm toast already")
        self.assertEqual(self.clean.first_sentence("one stop. two.\rsecond line."), "one stop.")
        self.assertEqual(self.clean.first_line(""), "")

    def test_tidy_normalizes_crlf_and_collapses_crlf_blank_runs(self) -> None:
        self.assertEqual(self.clean.tidy("cables are cold\r\n#ai"), "cables are cold")
        self.assertEqual(
            self.clean.tidy("cables are cold\r\n#ai racks are loud"),
            "cables are cold\nracks are loud",
        )
        self.assertEqual(self.clean.tidy("line one\r\n\r\nline two"), "line one line two")
        self.assertEqual(self.clean.tidy("line one\r\rline two"), "line one line two")

    def test_tidy_strips_interior_line_openers_dashes_and_vocatives(self) -> None:
        self.assertEqual(
            self.clean.tidy("cables are cold\n\u2014 racks hum all night"),
            "cables are cold\nracks hum all night",
        )
        self.assertEqual(
            self.clean.tidy("cables are cold \u2014\nracks hum all night"),
            "cables are cold\nracks hum all night",
        )
        self.assertEqual(
            self.clean.tidy("cables are cold\n\U0001F525 racks hum all night"),
            "cables are cold\nracks hum all night",
        )
        self.assertEqual(
            self.clean.tidy("the rack is hot, a holder\nship it \u2014 now"),
            "the rack is hot\nship it, now",
        )
        self.assertEqual(
            self.clean.tidy("the rack is hot,\na holder."),
            "the rack is hot.",
        )
        self.assertEqual(
            self.clean.tidy("the rack is hot,\r\na holder\r\nship it \u2014 now"),
            "the rack is hot\nship it, now",
        )
        self.assertEqual(
            self.clean.tidy("line one\n#1 \U0001F525 rack"),
            "line one\n#1 \U0001F525 rack",
        )


if __name__ == "__main__":
    unittest.main()
