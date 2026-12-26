"""Edge-case tests for brain/skills/own-model/embryo/story.py."""
from __future__ import annotations

import importlib.util
import io
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

REPO = Path(__file__).resolve().parents[2]
EMBRYO = REPO / "brain" / "skills" / "own-model" / "embryo"


def load_story():
    spec = importlib.util.spec_from_file_location("embryo_story_edge", EMBRYO / "story.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class EmbryoStoryEdgeTest(unittest.TestCase):
    def test_non_positive_n_and_whitespace_beats_fail_before_loading_model(self) -> None:
        story = load_story()
        with mock.patch.object(story, "load") as m_load:
            for argv in (["-n", "0", "a beat"], ["-n", "-2", "a beat"], ["   ", ""]):
                err = io.StringIO()
                with redirect_stderr(err), self.assertRaises(SystemExit) as ctx:
                    story.main(argv)
                self.assertEqual(ctx.exception.code, 2, msg=repr(argv))
            m_load.assert_not_called()

    def test_beats_file_strips_bom_and_handles_unreadable_or_nul_path(self) -> None:
        story = load_story()
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "beats.txt"
            p.write_bytes(b"\xef\xbb\xbfFirst beat here.\n\nSecond beat.\n")
            seen = []
            with mock.patch.object(story, "load", return_value=(object(), object())),                  mock.patch.object(story, "candidates", side_effect=lambda m, t, u, n: seen.append(u) or ["A totally fine candidate line for testing."]):
                out = io.StringIO()
                with redirect_stdout(out):
                    rc = story.main(["--beats", str(p)])
            self.assertEqual(rc, 0)
            self.assertFalse(seen[0].endswith("\ufeffFirst beat here."))
            self.assertIn("First beat here.", seen[0])

            bad_utf8 = Path(tmp) / "bad_utf8.txt"
            bad_utf8.write_bytes(b"\xff\xfeinvalid\n")
            for bad_path in (str(Path(tmp) / "missing.txt"), str(bad_utf8), str(p) + "\x00bad"):
                err = io.StringIO()
                with redirect_stderr(err), self.assertRaises(SystemExit) as ctx:
                    story.main(["--beats", bad_path])
                self.assertEqual(ctx.exception.code, 2, msg=repr(bad_path))

    def test_words_normalizes_curly_apostrophes(self) -> None:
        story = load_story()
        self.assertEqual(story.words("don\u2019t stop"), story.words("don't stop"))

    def test_words_leaves_the_quote_marks_around_a_word_out_of_it(self) -> None:
        story = load_story()
        self.assertEqual(story.words("The sign says 'no entry'."), {"the", "sign", "says", "no", "entry"})
        self.assertEqual(story.words("the meat boxes' errands"), {"the", "meat", "boxes", "errands"})
        self.assertEqual(story.words("i\u2019m not y'all's"), {"i'm", "not", "y'all's"})
        self.assertEqual(story.words("' '' '"), set())

    def test_pick_keeps_the_line_that_holds_a_quoted_beat(self) -> None:
        story = load_story()
        beat = "I spill the sign 'keep out' on the floor."
        dropped = "i spill the sign on the wet floor and leave."
        kept = "keep out, said the sign i spill on the floor."
        self.assertEqual(story.pick(beat, [dropped, kept]), kept)


if __name__ == "__main__":
    unittest.main()
