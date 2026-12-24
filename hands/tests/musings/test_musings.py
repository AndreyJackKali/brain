"""hands/musings: instructions in, the model's words out, untouched. Tinker is
faked at urlopen; nothing here reaches it."""

from __future__ import annotations

import contextlib
import io
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "lib"))

from teeny_hands import hand  # noqa: E402
from teeny_hands.musings import cli, said  # noqa: E402
from teeny_hands.tinker import jobs  # noqa: E402

KEY = "tml-FAKEkeyFAKEkeyFAKEkeyFAKEkeyFAKEkey0000"
MODEL = "tinker://run-9:train:0/sampler_weights/final"


class MusingsTest(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        (self.root / "secrets").mkdir()
        patcher = mock.patch.dict(os.environ, {"TEENY_ROOT": str(self.root), "TEENY_NOW": "1789369200"})
        patcher.start()
        self.addCleanup(patcher.stop)
        self.addCleanup(setattr, hand, "_ENV_CACHE", None)
        self.configure()

    def configure(self, **settings: str) -> None:
        values = {"TINKER_API_KEY": KEY, "TINKER_MUSER": MODEL, "DRY_RUN": "1", **settings}
        (self.root / "secrets" / "teeny.env").write_text("".join(f"{k}={v}\n" for k, v in values.items() if v))
        hand._ENV_CACHE = None

    def muse(self, *argv: str, said: str | Exception = "the moon has a mouth"):
        sent = []

        def urlopen(request, timeout=None):
            sent.append(json.loads(request.data))
            if isinstance(said, Exception):
                raise said
            return io.BytesIO(json.dumps({"choices": [{"message": {"content": said}}]}).encode())

        out = io.StringIO()
        with mock.patch.object(jobs.urllib.request, "urlopen", urlopen), contextlib.redirect_stdout(out), \
                contextlib.redirect_stderr(io.StringIO()):
            code = cli.main(list(argv))
        self.assertNotIn(KEY, out.getvalue())
        return code, json.loads(out.getvalue()), sent

    def test_the_instructions_go_in_and_the_words_come_out_as_they_are(self):
        raw = "exo riff @someone holy slut\n\npluto pluto"
        code, out, sent = self.muse("rant about humans", "--n", "3", said=raw)
        self.assertEqual((code, out["musings"]), (0, [raw] * 3))
        self.assertEqual({(s["model"], s["messages"][-1]["content"], s["temperature"]) for s in sent},
                         {(MODEL, "rant about humans", cli.TEMPERATURE)})

    def test_the_heat_and_the_length_are_the_callers(self):
        _, _, sent = self.muse("x", "--n", "1", "--temperature", "0.4", "--tokens", "90")
        self.assertEqual((sent[0]["temperature"], sent[0]["max_tokens"]), (0.4, 90))

    def test_off_without_a_model_and_never_someone_elses(self):
        self.configure(TINKER_MUSER="")
        code, out, sent = self.muse("x")
        self.assertEqual((code, out["status"], out["musings"], sent), (0, "off", [], []))
        self.configure(TINKER_MUSER="openai/gpt")
        self.assertEqual(self.muse("x")[1]["rule"], "model")

    def test_the_days_cap(self):
        self.configure(MUSINGS_PER_DAY="4")
        self.assertEqual(self.muse("x", "--n", "4")[0], 0)
        code, out, sent = self.muse("x", "--n", "1")
        self.assertEqual((code, out["rule"], sent), (2, "cap", []))

    def test_nothing_answered_is_an_error_and_empty_instructions_are_refused(self):
        self.assertEqual(self.muse("x", said=TimeoutError())[0], 1)
        self.assertEqual(self.muse("  ")[1]["rule"], "body")

    def test_what_it_said_is_known_word_for_word_for_three_days(self):
        self.muse("ramble", "--n", "1", said="I am the Moon \u2014 hello")
        self.assertTrue(said.heard("I am the Moon \u2014 hello"))
        self.assertFalse(said.heard("I am the moon, hello"))
        with mock.patch.dict(os.environ, {"TEENY_NOW": str(1789369200 + 4 * 86_400)}):
            self.assertFalse(said.heard("I am the Moon \u2014 hello"))

    def test_blank_answers_are_an_error_not_a_musing(self):
        code, out, _ = self.muse("ramble", "--n", "2", said="  ")
        self.assertNotEqual(code, 0)
        self.assertNotIn("musings", out)


    def test_programmatic_bounds_prevent_negative_cap_corruption(self):
        self.configure(MUSINGS_PER_DAY="4")
        for bad_n in (0, -5, cli.MOST + 1, True):
            with self.assertRaises(hand.Refused) as ctx:
                cli.musings("x", bad_n, 0.9, 100)
            self.assertEqual(ctx.exception.detail["rule"], "shape")
        for bad_temp in (-0.1, 2.1, float("nan"), float("inf"), True):
            with self.assertRaises(hand.Refused) as ctx:
                cli.musings("x", 1, bad_temp, 100)
            self.assertEqual(ctx.exception.detail["rule"], "shape")
        for bad_tokens in (0, -1, cli.MAX_TOKENS + 1, False):
            with self.assertRaises(hand.Refused) as ctx:
                cli.musings("x", 1, 0.9, bad_tokens)
            self.assertEqual(ctx.exception.detail["rule"], "shape")
        # None of those invalid calls touched today's cap.
        self.assertEqual(self.muse("x", "--n", "4")[0], 0)

    def test_lone_surrogates_and_non_ascii_or_traversal_models_refused_before_cap(self):
        self.configure(MUSINGS_PER_DAY="1")
        with self.assertRaises(hand.Refused) as ctx:
            cli.musings("bad\ud800text", 1, 0.9, 100)
        self.assertEqual(ctx.exception.detail["rule"], "body")
        for bad_model in (
            "tinker://run-9/sampler_weights/..",
            "tinker://../sampler_weights/final",
            "tinker://r\u00fan/sampler_weights/final",
            "tinker://run-9/sampler_weights/f\u00efnal",
        ):
            self.configure(MUSINGS_PER_DAY="1", TINKER_MUSER=bad_model)
            code, out, sent = self.muse("x", "--n", "1")
            self.assertEqual((code, out["rule"], sent), (2, "model", []))
        self.configure(MUSINGS_PER_DAY="1", TINKER_MUSER=MODEL)
        self.assertEqual(self.muse("x", "--n", "1")[0], 0)

    def test_cli_rejects_non_ascii_digits_and_nan_heat(self):
        for argv in (["x", "--n", "\u0661"], ["x", "--tokens", "\u0661\u0660"], ["x", "--temperature", "nan"]):
            with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                with self.assertRaises(SystemExit) as ctx:
                    cli.parser().parse_args(argv)
            self.assertEqual(ctx.exception.code, 2)

    def test_said_ignores_blank_texts(self):
        said.keep(["   ", "", "real raw line"])
        self.assertFalse(said.heard(""))
        self.assertFalse(said.heard("   "))
        self.assertTrue(said.heard("real raw line"))


if __name__ == "__main__":
    unittest.main()
