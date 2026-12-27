"""Regression tests for story.py empty --beats path, edge slash separators, BOM lines, and ASCII -n."""
from __future__ import annotations

import importlib.util
import io
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

REPO = Path(__file__).resolve().parents[2]
STORY_PATH = REPO / "brain" / "skills" / "own-model" / "embryo" / "story.py"


def load_story():
    spec = importlib.util.spec_from_file_location("embryo_story_bounds_beats", STORY_PATH)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class EmbryoStoryBoundsAndBeatsTest(unittest.TestCase):
    def setUp(self) -> None:
        self.story = load_story()

    def test_pick_strips_leading_and_trailing_slash_separators_and_ignores_non_string_candidates(self) -> None:
        beat = "I check the server rack at 24/7 uptime."
        cands = [
            None,
            123,
            "/ i check the server rack at 24/7 uptime /",
        ]
        picked = self.story.pick(beat, cands)  # type: ignore[arg-type]
        self.assertEqual(picked, "i check the server rack at 24/7 uptime")
        self.assertIsNone(self.story.pick(None, ["a valid candidate line here"]))  # type: ignore[arg-type]

    def test_words_normalizes_modifier_letter_apostrophe(self) -> None:
        self.assertEqual(self.story.words("don\u02bct blink"), {"don't", "blink"})

    def test_main_rejects_empty_beats_path_non_ascii_n_and_bom_only_beats_before_loading(self) -> None:
        with mock.patch.object(self.story, "load") as m_load:
            for argv in (
                ["--beats", "", "I open the door."],
                ["--beats", ""],
                ["-n", "\u0666", "I open the door."],
                ["-n", "+6", "I open the door."],
                ["-n", "9" * 5000, "I open the door."],
                ["\ufeff", " \u200b "],
            ):
                with self.subTest(argv=argv):
                    err = io.StringIO()
                    with redirect_stderr(err), redirect_stdout(io.StringIO()), self.assertRaises(SystemExit) as ctx:
                        self.story.main(argv)
                    self.assertEqual(ctx.exception.code, 2)
            m_load.assert_not_called()

    def test_beats_file_strips_interior_line_boms_and_skips_bom_only_lines(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            beats_file = Path(tmp) / "beats.txt"
            beats_file.write_text("\ufeffFirst beat.\n\ufeff\u200b\n\ufeffSecond beat.\n", encoding="utf-8")
            seen: list[str] = []
            with mock.patch.object(self.story, "load", return_value=(object(), object())), \
                    mock.patch.object(
                        self.story,
                        "candidates",
                        side_effect=lambda m, t, u, n: seen.append(u) or ["a usable story line for testing"],
                    ):
                out = io.StringIO()
                with redirect_stdout(out):
                    rc = self.story.main(["--beats", str(beats_file)])
            self.assertEqual(rc, 0)
            self.assertEqual(
                seen,
                [
                    "rewrite this in your voice: First beat.",
                    "rewrite this in your voice: Second beat.",
                ],
            )


if __name__ == "__main__":
    unittest.main()
