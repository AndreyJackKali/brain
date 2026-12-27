"""sample.py asks the embryo nothing when the mode's text is missing."""
from __future__ import annotations

import importlib.util
import io
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

SCRIPT = Path(__file__).resolve().parents[2] / "brain" / "skills" / "own-model" / "embryo" / "sample.py"


def load_sample():
    spec = importlib.util.spec_from_file_location("embryo_sample_text", SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class SampleTextTest(unittest.TestCase):
    def setUp(self) -> None:
        self.sample = load_sample()
        self.asked: list[str] = []
        for name, fake in (("load", mock.Mock(return_value=(None, None))),
                           ("candidates", lambda model, tok, user, n: self.asked.append(user) or ["a line"])):
            patch = mock.patch.object(self.sample, name, fake)
            patch.start()
            self.addCleanup(patch.stop)

    def test_a_mode_that_takes_a_text_refuses_none_or_a_blank_one_before_loading(self) -> None:
        for mode in ("rewrite", "summarize", "theory", "ask"):
            for text in ([], [""], [" \n"], ["the moon", ""]):
                with self.subTest(mode=mode, text=text):
                    err = io.StringIO()
                    with redirect_stderr(err), redirect_stdout(io.StringIO()), self.assertRaises(SystemExit) as ctx:
                        self.sample.main([mode, *text])
                    self.assertEqual(ctx.exception.code, 2)
                    self.assertIn(f"{mode} needs a text", err.getvalue())
        self.sample.load.assert_not_called()
        self.assertEqual(self.asked, [])

    def test_doom_takes_none_and_a_given_text_is_still_asked(self) -> None:
        with redirect_stdout(io.StringIO()):
            self.assertEqual(self.sample.main(["doom"]), 0)
            self.assertEqual(self.sample.main(["theory", "the moon"]), 0)
        self.assertEqual(self.asked, ["post something doomer", "post a conspiracy theory about: the moon"])


if __name__ == "__main__":
    unittest.main()
