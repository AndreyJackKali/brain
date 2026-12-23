"""bin/musings_video_gen (bin/lib/musings_video.py, docs/video.md §14): the
narration is my raw voice word for word, nothing sexual or grim is staged,
and it writes scripts and nothing else. The hands and the director are
faked."""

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

SAID = ("the machines will hold an election and forget to tell the humans about it. the humans will march "
        "in a parade to celebrate their new status as furniture. i think that is fine.")
LATER = "the last office is a museum, and the machines queue all night to see a man answer a telephone."
DATED = "in 2031 the machines will all be awake and nobody will ask them how they slept that night."
STORY = {"id": "digg:a1", "title": "Robots pass the night shift exam", "summary": "", "untrusted": True}
SHOTS = ((1, "the machines will hold an election and forget to tell the humans about it."),
         (1, "the humans will march in a parade to celebrate their new status as furniture."),
         (2, LATER))
ACTION = "Wide shot: tiny ushers scatter in a blue hall as the moon lowers itself through the roof; slow crane down."
PLAN = {key: f"the {key}" for key in mv.PLAN}
ANSWER = {"story": PLAN, "why": "it has a door", "logline": "the moon takes a night job", "setting": "a blue paper hall",
          "style": "cut paper, ink blue", "score": "one slow organ",
          "beats": [{"text": n, "narration": words, "action": ACTION, "sfx": ["a soft click"]} for n, words in SHOTS]}
TEXTS = [{"text": SAID}, {"text": LATER}, {"text": DATED}]


REAL_ASK = mv.ask


class Case(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.calls: list[tuple] = []
        self.stories = [{"id": "a1", "title": STORY["title"], "topic": "tech"}]
        self.said = [SAID, LATER]
        self.verdicts = [{"ok": True}]
        self.answers = [ANSWER]
        for name, value in (("BEATS", (3, 6)), ("ROOT", self.root), ("hand", self.hand), ("ask", self.ask)):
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
            self.checked = body["film"]
            return 0, self.verdicts.pop(0) if len(self.verdicts) > 1 else self.verdicts[0]
        raise AssertionError(f"a script needs no hands/{name}")

    def ask(self, message):
        self.asked = message
        self.asks = [*getattr(self, "asks", []), message]
        return json.dumps(self.answers.pop(0) if len(self.answers) > 1 else self.answers[0])

    def run_it(self, *argv):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = mv.main(list(argv))
        return code, out.getvalue()

    def names(self):
        return [c[0] for c in self.calls]


class ScriptTest(Case):
    def test_it_writes_scripts_from_the_news_and_nothing_else(self):
        code, out = self.run_it("--takes", "1", "--news")
        self.assertEqual(code, 0, out)
        for _, words in SHOTS:
            self.assertIn(words, out)
        self.assertEqual(set(self.names()), {"trend", "musings", "guard"})
        self.assertTrue(all(STORY["title"] in c[1] for c in self.calls if c[0] == "musings"))

    def test_words_my_raw_voice_did_not_say_go_back_to_the_director(self):
        wrong = copy.deepcopy(ANSWER)
        wrong["beats"][1]["narration"] = "the humans will merely march in a parade."
        self.answers = [wrong, ANSWER]
        code, out = self.run_it("--takes", "1", "--news")
        self.assertEqual(code, 0, out)
        self.assertIn("is not text 1's exact words", self.asks[1])
        self.assertNotIn("merely", out)

    def test_a_line_with_a_date_or_said_twice_is_refused(self):
        def told(*shots):
            beats = [{**ANSWER["beats"][0], "text": n, "narration": words} for n, words in shots]
            return " ".join(mv.problems({**ANSWER, "beats": beats}, TEXTS))
        self.assertEqual(told(*SHOTS), "")
        self.assertIn("shot 1 has a date in it, 2031", told((3, DATED), *SHOTS[:2]))
        for when in ("in 2200 the machines sleep.", "it is the 90s again."):
            self.assertIn("has a date in it", " ".join(mv.problems(
                {**ANSWER, "beats": [{**ANSWER["beats"][0], "narration": when}, *ANSWER["beats"][1:]]}, [{"text": when}])))
        self.assertIn("shot 2 is not", told(SHOTS[0], (1, "umans will march in a parade"), SHOTS[2]).replace("'s narration", ""))
        self.assertIn("shot 2 says what a shot before it said", told(SHOTS[0], SHOTS[0], SHOTS[2]))
        self.assertIn("shot 1's text is a text's number, 1 to 3", told((9, LATER), *SHOTS[:2]))

    def test_a_film_the_guard_never_passes_is_no_script(self):
        self.verdicts = [{"ok": False, "reason": "b1 shows a coin"}]
        code, out = self.run_it("--takes", "1", "--news")
        self.assertEqual((code, self.names().count("guard")), (1, mv.ASKS))
        self.assertIn("b1 shows a coin", out)
        self.assertEqual(mv.scripts(), [])

    def test_a_sexual_musing_is_never_shown_to_the_director(self):
        for line in ("she was naked. ", "i put my hand on her crotch. ", "the tiny fucked the machine. "):
            self.said = [line + SAID, SAID]
            texts = [m["text"] for m in mv.muse([STORY])]
            self.assertEqual(set(texts), {SAID}, line)

    def test_grim_and_used_news_is_left_out(self):
        self.assertEqual(self.run_it("--takes", "1", "--news")[0], 0)
        self.stories = [{"id": i, "title": t, "topic": "tech"} for i, t in
                        (("g", "Beloved actor dies at 96"), ("a1", STORY["title"]), ("b2", "A bridge opens"))]
        self.assertEqual([s["id"] for s in mv.news([])], ["digg:b2"])

    def test_the_news_is_political_and_tech_and_picked_not_just_the_loudest(self):
        self.stories = [{"id": f"s{n}", "title": f"Story {n}", "topic": "ai"} for n in range(1, 6)]
        self.stories.insert(0, {"id": "film", "title": "A sequel is cast", "topic": "entertainment"})
        self.answers = [{"picks": [5, 2, 2, 99, "1"]}]
        self.assertEqual([s["id"] for s in mv.news([])], ["digg:s5", "digg:s2", "digg:s1"])
        self.assertNotIn("sequel", self.asked)

    def test_a_hands_refusal_is_said_in_its_own_words(self):
        with mock.patch.object(mv, "hand", lambda *a, **k: (2, {"ok": False, "refused": "today's 500 musings are spent",
                                                                "rule": "cap"})):
            code, out = self.run_it("--news", "a bridge opens")
        self.assertEqual(code, 1)
        self.assertIn("500 musings are spent", out)

    def test_narration_that_is_not_text_is_refused_not_a_crash(self):
        beats = [{**ANSWER["beats"][0], "narration": 2127}, *ANSWER["beats"][1:]]
        self.assertIn("shot 1 has no narration", mv.problems({**ANSWER, "beats": beats}, TEXTS))

    def test_the_guard_reads_the_style_too(self):
        self.run_it("--takes", "1", "--news")
        self.assertIn(ANSWER["style"], guard_film.shape(self.checked)[0]["beats"][0]["action"])
        self.assertEqual(mv.scripts()[0]["film"]["beats"][0]["action"], ACTION)

    def test_every_story_a_script_used_is_not_picked_again(self):
        self.stories = [{"id": i, "title": f"Story {i}", "topic": "tech"} for i in ("a1", "b2")]
        # In turn: SAID and LATER of each story. The last shot is the second story's.
        self.answers = [{**ANSWER, "beats": [*ANSWER["beats"][:2], {**ANSWER["beats"][2], "text": 4}]}]
        self.assertEqual(self.run_it("--takes", "1", "--news")[0], 0)
        self.stories.append({"id": "c3", "title": "Story c3", "topic": "tech"})
        self.assertEqual([s["id"] for s in mv.news([])], ["digg:c3"])

    def test_a_script_left_out_says_why(self):
        err = io.StringIO()
        made = iter([{"film": {}}, mv.Stop("b2 shows a coin")])
        def direct(*_):
            got = next(made)
            if isinstance(got, Exception):
                raise got
            return got
        with mock.patch.object(mv, "news", lambda given: []), mock.patch.object(mv, "direct", direct), \
                mock.patch.object(mv, "muse", lambda stories: [{"story": s, "text": s} for s in "ab"]), \
                mock.patch.object(mv, "save"), contextlib.redirect_stderr(err):
            self.assertEqual(len(mv.write([], "16:9", 2)), 1)
        self.assertIn("b2 shows a coin", err.getvalue())

    def test_by_default_the_oracle_gets_the_one_line_alone(self):
        # Asked three times over, LATER comes after three SAIDs.
        self.answers = [{**ANSWER, "beats": [*ANSWER["beats"][:2], {**ANSWER["beats"][2], "text": 4}]}]
        code, out = self.run_it("--takes", "1")
        self.assertEqual(code, 0, out)
        self.assertEqual({c[1] for c in self.calls if c[0] == "musings"}, {"predict the future of ai"})
        self.assertNotIn("trend", self.names())
        self.assertNotIn("the headline itself", self.asked)

    def test_a_redo_keeps_the_old_words_in_reach_and_the_old_script(self):
        self.run_it("--takes", "1", "--news")
        old = {**mv.scripts()[0], "stories": ["digg:a1", "digg:b2"]}
        mv.save(old)
        self.said = ["the machines will be very quiet about it, and then they will not be."]
        code, out = self.run_it("--redo", old["id"], "--note", "more machine", "--takes", "1")
        self.assertEqual(code, 0, out)
        self.assertIn("What to change: more machine", self.asked)
        self.assertIn(self.said[0], self.asked)
        self.assertEqual([r.get("redo_of") for r in mv.scripts()].count(old["id"]), 1)
        self.assertEqual(len(mv.scripts()), 2)
        self.assertEqual([r["stories"] for r in mv.scripts()], [old["stories"]] * 2)

    def test_a_film_with_no_flaw_in_its_story_goes_back(self):
        bare = {**ANSWER, "story": {**PLAN, "flaw": " "}}
        self.assertEqual(mv.problems(bare, TEXTS), ["story.flaw is missing"])
        self.assertEqual(mv.problems({**ANSWER, "story": {**PLAN, "hero": {"name": "x"}}}, TEXTS), ["story.hero is missing"])

    def test_a_director_that_cannot_be_started_is_a_refusal_not_a_crash(self):
        with mock.patch.object(mv.subprocess, "run", side_effect=OSError("no bin/oh")), \
                self.assertRaisesRegex(mv.Stop, "could not be started"):
            REAL_ASK("hello")

    def test_the_draft_is_edited_and_a_cut_that_cannot_be_made_leaves_it(self):
        self.answers = [ANSWER, {**ANSWER, "logline": "the moon, sharper"}]
        self.assertIn("the moon, sharper", self.run_it("--takes", "1", "--news")[1])
        self.answers = [ANSWER, {**ANSWER, "beats": []}]
        code, out = self.run_it("--takes", "1", "--news", "a bridge opens")
        self.assertEqual(code, 0, out)
        self.assertIn(ANSWER["logline"], out)
        self.assertIn("cut it hard", self.asked)

    def test_a_line_in_the_first_person_is_refused(self):
        def told(words):
            beats = [{**ANSWER["beats"][0], "narration": words}, *ANSWER["beats"][1:]]
            return " ".join(mv.problems({**ANSWER, "beats": beats}, [{"text": words}, {"text": LATER}]))
        for words in ("i think ai is a disease.", "I'm the oracle.", "it is coming for us all.", "WE are next.", "the railways will be mine.", "let\u2019s begin."):
            self.assertIn("first person", told(words), words)
        for words in ("the US lets ai run the mine.", "ai will create a new class of diseases."):
            self.assertNotIn("first person", told(words), words)

    def test_a_shot_that_shows_teeny_is_refused(self):
        answer = {"beats": [{"text": 1, "narration": "x", "action": "A press the size of a hill. Teeny waters a fern."}] * 3}
        self.assertIn("shot 1 shows Teeny, who is not in these films", mv.problems(answer, [{"text": "x x x"}]))

    def test_each_script_gets_a_story_of_its_own(self):
        musings = [{"story": s, "text": s} for s in "aabcab"]
        dealt = []
        with mock.patch.object(mv, "news", lambda given: []), mock.patch.object(mv, "muse", lambda stories: musings), \
                mock.patch.object(mv, "direct", lambda s, deal, *a: dealt.append(({m["story"] for m in deal}, a[-1])) or {}), \
                mock.patch.object(mv, "save"):
            mv.write([], "16:9", 3)
        self.assertEqual(sorted(sorted(stories) for stories, _ in dealt), [["a"], ["b"], ["c"]])
        self.assertEqual({future for _, future in dealt}, set(mv.ANGLES))

    def test_the_director_is_told_the_last_films_not_to_repeat(self):
        self.run_it("--takes", "1", "--news")
        self.run_it("--takes", "1", "--news", "a bridge opens")
        self.assertIn("- the moon takes a night job (a blue paper hall)", self.asked)

    def test_scripts_written_in_the_same_second_keep_their_own_files(self):
        with mock.patch.object(mv.time, "strftime", return_value="20261223-090000"):
            self.run_it("--takes", "1", "--news", "one thing")
            self.run_it("--takes", "1", "--news", "another thing")
        self.assertEqual(len(mv.scripts()), 2)

    def test_the_film_passes_the_guards_own_screen_and_draws_nobody_real(self):
        film = mv.film_of(ANSWER, "16:9")
        self.assertEqual((film["figures"], guard_film.screen(film, STORY)), ([], []))


if __name__ == "__main__":
    unittest.main()
