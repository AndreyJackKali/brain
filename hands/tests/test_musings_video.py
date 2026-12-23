"""bin/musings_video_gen (bin/lib/musings_video.py, docs/video.md §14): the
narration is my raw voice word for word, nothing sexual or grim is staged,
and no film is bought until a script is named, nor twice. The hands and the
director are faked."""

from __future__ import annotations

import contextlib
import copy
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
sys.path.insert(0, str(REPO / "bin" / "lib"))
sys.path.insert(0, str(REPO / "hands" / "lib"))
import musings_video as mv  # noqa: E402
from teeny_hands.guard import film as guard_film  # noqa: E402

DREAM = ("i had a dream that the moon was hired as a night guard. it kept a lamp under its coat and counted the "
         "sleeping machines. one of the machines was only pretending. the moon sat down beside it and they "
         "watched the door together until the morning came and nobody was in charge.")
STORY = {"id": "digg:a1", "title": "Robots pass the night shift exam", "summary": "", "untrusted": True}
SHOTS = ("i had a dream that the moon was hired as a night guard.",
         "one of the machines was only pretending.",
         "the moon sat down beside it and they watched the door together until the morning came and nobody was in charge.")
ACTION = "Wide shot: Teeny stands tiny in a blue hall as the moon lowers itself through the roof; slow crane down."
ANSWER = {"pick": 1, "why": "it has a door", "logline": "the moon takes a night job", "setting": "a blue paper hall",
          "style": "cut paper, ink blue", "score": "one slow organ",
          "beats": [{"narration": words, "action": ACTION, "sfx": ["a soft click"]} for words in SHOTS]}


class Case(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.calls: list[tuple] = []
        self.stories = [{"id": "a1", "title": STORY["title"]}]
        self.said = [DREAM]
        self.verdicts = [{"ok": True}]
        self.made = (0, {"id": 7, "status": "done", "cut": {"path": "state/media/film-7.mp4", "seconds": 30}})
        self.answers = [ANSWER]
        self.dry = False
        patcher = mock.patch.object(mv.config, "dry_run", lambda: self.dry)
        patcher.start()
        self.addCleanup(patcher.stop)
        for name, value in (("ROOT", self.root), ("hand", self.hand), ("ask", self.ask)):
            patcher = mock.patch.object(mv, name, value)
            patcher.start()
            self.addCleanup(patcher.stop)

    def hand(self, name, *argv, body=None, **_):
        self.calls.append((name, *argv))
        if name == "trend":
            return 0, {"stories": self.stories}
        if name == "musings":
            return 0, {"musings": self.said}
        if name == "guard":
            return 0, self.verdicts.pop(0) if len(self.verdicts) > 1 else self.verdicts[0]
        return self.made

    def ask(self, message):
        self.asked = message
        return json.dumps(self.answers.pop(0) if len(self.answers) > 1 else self.answers[0])

    def run_it(self, *argv):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = mv.main(list(argv))
        return code, out.getvalue()

    def names(self):
        return [c[0] for c in self.calls]


class ScriptTest(Case):
    def test_it_writes_scripts_from_the_news_and_buys_nothing(self):
        code, out = self.run_it("--takes", "1")
        self.assertEqual(code, 0, out)
        for words in SHOTS:
            self.assertIn(words, out)
        self.assertNotIn("film", self.names())
        self.assertTrue(all(STORY["title"] in c[1] for c in self.calls if c[0] == "musings"))

    def test_words_my_raw_voice_did_not_say_go_back_to_the_director(self):
        wrong = copy.deepcopy(ANSWER)
        wrong["beats"][1]["narration"] = "one of the machines was merely pretending."
        self.answers = [wrong, ANSWER]
        code, out = self.run_it("--takes", "1")
        self.assertEqual(code, 0, out)
        self.assertIn("not the text's exact words", self.asked)
        self.assertNotIn("merely", out)

    def test_words_out_of_the_texts_order_are_refused(self):
        turned = {**ANSWER, "beats": [ANSWER["beats"][i] for i in (1, 0, 2)]}
        self.assertTrue(mv.problems(turned, [{"text": DREAM}]))
        self.assertEqual(mv.problems(ANSWER, [{"text": DREAM}]), [])

    def test_a_film_the_guard_never_passes_is_no_script(self):
        self.verdicts = [{"ok": False, "reason": "b1 shows a coin"}]
        code, out = self.run_it("--takes", "1")
        self.assertEqual((code, self.names().count("guard")), (1, mv.ASKS))
        self.assertIn("b1 shows a coin", out)
        self.assertEqual(mv.scripts(), [])

    def test_a_sexual_musing_is_never_shown_to_the_director(self):
        for line in ("she was naked. ", "i put my hand on her crotch. ", "the tiny fucked the machine. "):
            self.said = [line + DREAM, DREAM]
            texts = [m["text"] for m in mv.muse([STORY])]
            self.assertEqual(set(texts), {DREAM}, line)

    def test_grim_and_used_news_is_left_out(self):
        self.stories = [{"id": "g", "title": "Beloved actor dies at 96"}, {"id": "a1", "title": STORY["title"]},
                        {"id": "b2", "title": "A bridge opens"}]
        self.run_it("--takes", "1")
        self.assertEqual([s["id"] for s in mv.news([])], ["digg:b2"])

    def test_the_director_is_told_the_last_films_not_to_repeat(self):
        self.run_it("--takes", "1")
        self.run_it("--takes", "1", "--news", "a bridge opens")
        self.assertIn("- the moon takes a night job (a blue paper hall)", self.asked)

    def test_the_film_passes_the_guards_own_screen_and_draws_nobody_real(self):
        film = mv.film_of(ANSWER, "16:9")
        self.assertEqual((film["figures"], guard_film.screen(film, STORY)), ([], []))


class RenderTest(Case):
    def written(self):
        self.run_it("--takes", "1")
        return mv.scripts()[0]["id"]

    def test_a_named_script_is_rendered_once(self):
        run_id = self.written()
        for _ in range(2):
            code, out = self.run_it("--render", run_id)
            self.assertEqual((code, json.loads(out)["video"]), (0, "state/media/film-7.mp4"))
        self.assertEqual([c for c in self.calls if c[0] == "film"], [("film", "make")])

    def claimed(self, film):
        folder = self.root / "state" / "media" / "film" / "f7"
        folder.mkdir(parents=True)
        (folder / "manifest.json").write_text(json.dumps({"id": 7, "film": film, "story": STORY}))

    def test_another_script_with_the_same_story_and_logline_is_not_taken_for_this_one(self):
        run_id = self.written()
        other = copy.deepcopy(mv.load(run_id)["film"])
        other["beats"][0]["action"] = "A different shot altogether, of a different moon in a different hall."
        self.claimed(other)
        self.run_it("--render", run_id)
        self.assertEqual([c for c in self.calls if c[0] == "film"], [("film", "make")])

    def test_a_dry_run_never_carries_on_a_film_that_would_buy(self):
        run_id = self.written()
        self.claimed(mv.load(run_id)["film"])
        self.dry = True
        code, out = self.run_it("--render", run_id)
        self.assertEqual((code, json.loads(out)["dry_run"]), (0, {"would_carry_on": 7}))
        self.assertNotIn("film", self.names())

    def test_scripts_written_in_the_same_second_keep_their_own_files(self):
        with mock.patch.object(mv.time, "strftime", return_value="20261223-090000"):
            self.run_it("--takes", "1", "--news", "one thing")
            self.run_it("--takes", "1", "--news", "another thing")
        self.assertEqual(len(mv.scripts()), 2)

    def test_a_render_killed_half_way_is_carried_on_never_bought_again(self):
        run_id = self.written()
        self.claimed(mv.load(run_id)["film"])
        self.run_it("--render", run_id)
        self.assertEqual([c for c in self.calls if c[0] == "film"], [("film", "run", "7")])

    def test_a_dry_run_leaves_the_script_to_render(self):
        run_id = self.written()
        self.made = (0, {"dry_run": True})
        self.assertEqual(self.run_it("--render", run_id)[0], 0)
        self.assertEqual(mv.load(run_id)["status"], "written")


if __name__ == "__main__":
    unittest.main()
