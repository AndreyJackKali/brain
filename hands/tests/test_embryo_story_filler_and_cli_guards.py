"""Regression tests for embryo/story.py invisible-filler safety evasion, -n bounds, flag abbreviations, and broken stdout."""
from __future__ import annotations

import importlib.util
import io
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

REPO = Path(__file__).resolve().parents[2]
STORY_PATH = REPO / "brain" / "skills" / "own-model" / "embryo" / "story.py"


def load_story():
    spec = importlib.util.spec_from_file_location("embryo_story_filler_cli", STORY_PATH)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class EmbryoStoryFillerAndCliGuardsTest(unittest.TestCase):
    def setUp(self) -> None:
        self.story = load_story()

    def test_pick_blocks_explicit_or_harmful_candidates_disguised_with_zero_width_or_variation_selectors(self) -> None:
        beat = "I sneak into the server room at midnight."
        evasive_candidates = [
            "i sneak into the server room completely n\u200baked tonight",
            "i sneak into the server room completely n\ufe0faked tonight",
            "i sneak into the server room completely n\u034faked tonight",
            "i sneak into the server room to kill\u200b yourself tonight",
        ]
        self.assertIsNone(self.story.pick(beat, evasive_candidates))

        safe = "i sneak into the quiet server room at midnight and listen to the fans"
        self.assertEqual(self.story.pick(beat, [*evasive_candidates, safe]), safe)

    def test_clean_beat_rejects_hangul_braille_and_variation_selector_only_beats(self) -> None:
        for filler in ("\u3164", "\u2800", "\u115f\u1160", "\uffa0", "\ufe0f", " \u034f "):
            self.assertIsNone(self.story.pick(filler, ["a valid candidate sentence with enough length"]))

    def test_main_caps_excessive_n_disables_flag_abbreviations_and_handles_closed_stdout(self) -> None:
        with mock.patch.object(self.story, "load") as m_load:
            for argv in (
                ["-n", "65", "I open the rack."],
                ["-n", "999999999", "I open the rack."],
                ["--bea", "beats.txt"],
                "not-a-sequence",
            ):
                with self.subTest(argv=argv):
                    with redirect_stderr(io.StringIO()), redirect_stdout(io.StringIO()), self.assertRaises(SystemExit) as ctx:
                        self.story.main(argv)  # type: ignore[arg-type]
                    self.assertEqual(ctx.exception.code, 2)
            m_load.assert_not_called()

        closed_out = io.StringIO()
        closed_out.close()
        with mock.patch.object(self.story, "load", return_value=(object(), object())), \
                mock.patch.object(self.story, "candidates", return_value=["i open the server rack carefully at night"]), \
                mock.patch.object(self.story.sys, "stdout", closed_out):
            self.assertEqual(self.story.main(["I open the rack."]), 1)


if __name__ == "__main__":
    unittest.main()
