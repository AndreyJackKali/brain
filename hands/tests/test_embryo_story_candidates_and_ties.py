"""Regression tests for embryo story.py multiline/slash candidate cleaning and tie-breaking."""
from __future__ import annotations

import importlib.util
import io
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

REPO = Path(__file__).resolve().parents[2]
STORY_PATH = REPO / "brain" / "skills" / "own-model" / "embryo" / "story.py"


def load_story():
    spec = importlib.util.spec_from_file_location("embryo_story_segments_ties", STORY_PATH)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class EmbryoStoryCandidatesAndTiesTest(unittest.TestCase):
    def setUp(self) -> None:
        self.story = load_story()

    def test_pick_cleans_slash_joined_and_multiline_candidates_into_one_line(self) -> None:
        beat = "I sneak into the data center at night."
        slash_cand = "#gm / \U0001F525 i sneak into the data center at night"
        self.assertEqual(
            self.story.pick(beat, [slash_cand]),
            "i sneak into the data center at night",
        )
        multiline_cand = "i sneak into the data center\n\U0001F525 at night while racks hum"
        picked = self.story.pick(beat, [multiline_cand])
        self.assertEqual(picked, "i sneak into the data center at night while racks hum")
        self.assertNotIn("\n", picked or "")

    def test_pick_breaks_equal_recall_ties_toward_fewer_drifted_words(self) -> None:
        beat = "I find the biggest rack."
        drifted = (
            "i find the biggest rack and suddenly launch rockets across seven oceans "
            "with pirates and submarines under mars"
        )
        faithful = "i find the biggest rack humming quietly"
        self.assertEqual(self.story.pick(beat, [drifted, faithful]), faithful)

    def test_main_collapses_internal_newlines_in_positional_beats(self) -> None:
        seen_prompts: list[str] = []
        with mock.patch.object(self.story, "load", return_value=(object(), object())), \
                mock.patch.object(
                    self.story,
                    "candidates",
                    side_effect=lambda m, t, u, n: seen_prompts.append(u) or ["i break into the data center at night"],
                ):
            buf = io.StringIO()
            with redirect_stdout(buf):
                rc = self.story.main(["I break into the data center\n  at night."])
        self.assertEqual(rc, 0)
        self.assertEqual(seen_prompts, ["rewrite this in your voice: I break into the data center at night."])


if __name__ == "__main__":
    unittest.main()
