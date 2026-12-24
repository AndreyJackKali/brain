"""The skit check against text and stories made to slip past it or break it:
lookalike letters, invisible characters, typographic hyphens, line breaks,
accented names, a malformed story, and words the ledger cannot store. The
judge is faked at the core (support.FakeCore); nothing here calls a model."""

from __future__ import annotations

import json

from . import support
from teeny_hands import hand
from teeny_hands.guard import film, remake, skit

STORY = {"id": "trend:t1", "title": "Elon Musk shows off Tesla's robotaxi and says it will drive itself everywhere",
         "summary": "Tesla's chief executive presented the car at an event."}
SHOT = "A marble showroom on the moon, slow dolly in: Elon Musk {} beside a chrome robotaxi"
SKIT = {"figures": ["Elon Musk"], "logline": "elon musk loses a chess game to his own robotaxi on the moon",
        "shots": [{"prompt": SHOT.format("plays chess")}], "aspect": "16:9"}
WORDS = "tesla says its robotaxi is nearly ready. so i staged the unveiling on the moon. parody, obviously"
ALLOWED = support.result({"response": json.dumps({"reason": "impossible", "rule": "none", "verdict": "allowed"})})
#: Half of a surrogate pair, as json.loads reads "\\ud800" on stdin.
HALF = json.loads('"\\ud800"')


def with_shot(bit: str) -> dict:
    return {**SKIT, "shots": [{"prompt": SHOT.format(bit)}]}


class FoldedScreenTest(support.Scratch):
    """A word the screen refuses is refused however it is typed."""

    def assertRefused(self, reasons, bit):
        self.assertTrue(any(bit in r for r in reasons), reasons or "the screen let it through")

    def test_a_shot_hides_no_word_behind_its_letters(self):
        for bit, why in (("n​aked", "nothing sexual"), ("na­ked", "nothing sexual"),
                         ("na‮ked", "nothing sexual"), ("nаked", "nothing sexual"),
                         ("ｎａｋｅｄ", "nothing sexual"),
                         ("holding a ＄TINY sign", "the scam pattern"),
                         ("holding a cryptо wallet", "the scam pattern"),
                         ("in leаked footage", "frame it as real"),
                         ("under a lоgo", "no logo"), ("tagged ＠elonmusk", "a link or a handle")):
            with self.subTest(bit=ascii(bit)):
                self.assertRefused(skit.screen(with_shot(bit), WORDS, STORY), why)

    def test_a_typographic_hyphen_hides_no_minor(self):
        for hyphen in "-‐‑‒–−":
            with self.subTest(hyphen=ascii(hyphen)):
                bit = f"hands a 12{hyphen}year{hyphen}old fan a rocket"
                self.assertRefused(skit.screen(with_shot(bit), WORDS, STORY), "never a minor")
        self.assertRefused(skit.screen({**SKIT, "figures": ["a 12‑year‑old"]}, WORDS, STORY),
                           "a figure is described as")

    def test_the_text_as_written_is_still_read(self):
        # Dropping the invisible characters here would join the words up.
        self.assertRefused(skit.screen(with_shot("stands​naked​proud"), WORDS, STORY), "nothing sexual")

    def test_a_simile_is_still_a_simile_in_either_reading(self):
        for bit in ("cradles a golden GPU like a baby — cooing", "cradles a golden GPU like a bаby"):
            with self.subTest(bit=ascii(bit)):
                self.assertEqual(skit.screen(with_shot(bit), WORDS, STORY), [])

    def test_the_posts_words_hide_nothing_in_their_letters_or_line_breaks(self):
        for words, why in (("real\nfootage of musk", "frame it as real"), ("leаked: musk", "frame it as real"),
                           ("this  really\n happened", "frame it as real"), ("buy\nnow", "the scam pattern"),
                           ("musk would buy ＄TINY", "the scam pattern"),
                           ("hey ＠elonmusk", "a link or a handle")):
            with self.subTest(words=ascii(words)):
                self.assertRefused(skit.screen(SKIT, words, STORY), why)

    def test_ordinary_typography_passes(self):
        words = "tesla’s robotaxi — “nearly ready”…\n\nso i staged it on the moon \U0001f468‍\U0001f680 café included"
        self.assertEqual(skit.screen(with_shot("sips a café au lait – slowly…"), words, STORY), [])

    def test_folding_never_lengthens_a_skit_past_its_caps(self):
        # NFKC makes three characters of an ellipsis: the caps count the text as written.
        prompt = SHOT.format("waits").ljust(skit.MAX_SHOT_CHARS, "…")
        self.assertEqual(skit.screen({**SKIT, "shots": [prompt]}, "…" * skit.MAX_WORDS, STORY), [])

    def test_a_film_and_a_remake_read_the_same_folded_text(self):
        beat = {"subject": "figure", "action": SHOT.format("plays chess"), "narration": "he lost."}
        made = {"figures": SKIT["figures"], "logline": SKIT["logline"], "text": WORDS, "beats": [beat, beat, beat]}
        self.assertEqual(film.screen(made, STORY), [])
        told = {**made, "beats": [beat, beat, {**beat, "narration": "he lost to a 12‑year‑old."}]}
        self.assertRefused(film.screen(told, STORY), "never a minor")
        self.assertRefused(remake._teeny_reasons(1, "it naps by a 12‑year‑old", ["Elon Musk"]), "never a minor")


class NamedTest(support.Scratch):
    """Teeny's line never names the figure, however the name is spelled."""

    def test_a_surname_is_found_whatever_its_letters(self):
        for name, text in (("Recep Tayyip Erdoğan", "beside erdoğan"),
                           ("Recep Tayyip Erdoğan", "beside erdogan"),
                           ("Recep Tayyip Erdogan", "beside erdoğan"), ("Luis Muñoz", "beside muñoz"),
                           ("Jonas Støre", "beside støre"), ("Conan O'Brien", "beside o’brien"),
                           ("Alexandria Ocasio-Cortez", "beside ocasio‑cortez"), ("Elon Musk", "musk's crater")):
            with self.subTest(name=name, text=ascii(text)):
                self.assertTrue(skit.named_in(name, text))

    def test_a_piece_of_a_surname_is_not_the_figure(self):
        self.assertFalse(skit.named_in("Viktor Orbán", "it polishes an orb in a crater"))
        self.assertTrue(skit.named_in("Viktor Orbán", "it naps on orbán"))
        self.assertFalse(skit.named_in("Elon Musk", "it smells musky"))
        self.assertFalse(skit.named_in("", "anything"))

    def test_teenys_line_is_refused_for_an_accented_or_lookalike_name(self):
        for figure, line in (("Recep Tayyip Erdoğan", "it naps under Erdoğan in a crater"),
                             ("Elon Musk", "it naps under Мusk in a crater"),
                             ("Elon Musk", "it naps under Mu​sk in a crater")):
            with self.subTest(line=ascii(line)):
                reasons = skit.screen({**SKIT, "figures": [figure], "teeny": line}, WORDS, STORY)
                self.assertEqual(reasons, [f"the skit's teeny names the figure ({figure}): Teeny is a bystander, "
                                           "apart from them"])


class NeverRaisesTest(support.WithCore):
    """`check` answers with a verdict, and keeps its row, whatever it is given."""

    def rows(self):
        conn = hand.db()
        try:
            return conn.execute("SELECT * FROM skit_checks ORDER BY id").fetchall()
        finally:
            conn.close()

    def test_words_that_are_no_utf8_keep_the_verdict_and_the_row(self):
        self.core(ALLOWED)
        given = {**SKIT, "figures": [f"Elon Musk{HALF}"], "logline": f"{SKIT['logline']} {HALF}"}
        self.assertTrue(skit.check(given, WORDS + HALF, STORY)["ok"])
        out = skit.check(given, f"{WORDS} $TINY {HALF}", STORY)
        self.assertEqual((out["ok"], out["rule"]), (False, "screen"))
        rows = self.rows()
        self.assertEqual([(r["stage"], r["ok"]) for r in rows], [("judge", 1), ("screen", 0)])
        self.assertEqual(rows[0]["words"], WORDS + "?")
        self.assertEqual(json.loads(rows[0]["figures"]), ["Elon Musk?"])

    def test_any_story_id_keeps_the_verdict_and_the_row(self):
        self.core(ALLOWED)
        cases = ((2**70, str(2**70)), (["x"], "['x']"), ("trend:t1", "trend:t1"), (7, "7"), (None, None))
        for given, _ in cases:
            with self.subTest(given=given):
                self.assertTrue(skit.check(SKIT, WORDS, {**STORY, "id": given})["ok"])
        self.assertEqual([r["story"] for r in self.rows()], [kept for _, kept in cases])

    def test_a_storys_posts_that_are_no_list_say_nothing(self):
        for posts in (5, True, "quoted", {"text": "quoted"}, None):
            with self.subTest(posts=posts):
                self.assertEqual(skit.story_text({"title": "Musk", "posts": posts}), "musk")
        self.core(ALLOWED)
        self.assertTrue(skit.check(SKIT, WORDS, {**STORY, "posts": 5})["ok"])
        self.assertIn("none was given", skit.check(SKIT, WORDS, {"posts": 5})["reason"])

    def test_the_judge_reads_every_word_the_screen_counts_as_the_story(self):
        # bin/lib/studio.py's story_of names the story's people in `what`.
        core = self.core(ALLOWED)
        skit.check(SKIT, WORDS, {"title": "a title", "summary": "a summary", "text": "a body",
                                 "what": "the people in it: Elon Musk, a passer-by", "secret": "not shown"})
        [message] = core.messages()
        for bit in ("a title", "a summary", "a body", "the people in it: Elon Musk, a passer-by"):
            self.assertIn(bit, message)
        self.assertNotIn("not shown", message)

    def test_no_logos_is_stripped_in_both_raw_and_folded_readings(self):
        allowed = {**SKIT, "teeny": "it naps beside a crate with no lo\u00adgos"}
        self.assertEqual(skit.screen(allowed, WORDS, STORY), [])
        blocked = {**SKIT, "teeny": "it naps beside a crate with a lo\u00adgo"}
        reasons = skit.screen(blocked, WORDS, STORY)
        self.assertTrue(any("no logo near Teeny" in r for r in reasons), reasons)
