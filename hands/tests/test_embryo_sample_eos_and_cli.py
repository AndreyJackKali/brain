"""Regression tests for sample.py pre-load prompt validation, ASCII -n, negative token ids, and unique trimming."""
from __future__ import annotations

import importlib.util
import io
import sys
import types
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

REPO = Path(__file__).resolve().parents[2]
SAMPLE_PATH = REPO / "brain" / "skills" / "own-model" / "embryo" / "sample.py"


def load_sample():
    spec = importlib.util.spec_from_file_location("embryo_sample_eos_cli", SAMPLE_PATH)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class EmbryoSampleEosAndCliTest(unittest.TestCase):
    def setUp(self) -> None:
        self.sample = load_sample()

    def test_ask_rejects_non_string_or_bom_only_text(self) -> None:
        for bad in (None, 123, "\ufeff", "  \ufeff\u200b  "):
            with self.subTest(bad=repr(bad)):
                with self.assertRaises(ValueError):
                    self.sample.ask("rewrite", bad)  # type: ignore[arg-type]
        self.assertEqual(
            self.sample.ask("rewrite", "\ufeff  Server moved to Friday. \u200b "),
            "rewrite this in your voice: Server moved to Friday.",
        )

    def test_pad_token_id_ignores_negative_sentinels_and_candidates_rejects_blank_user(self) -> None:
        tok_neg = types.SimpleNamespace(pad_token_id=-1, eos_token_id=[-1, False, 7])
        self.assertEqual(self.sample._pad_token_id(tok_neg), 7)
        tok_all_neg = types.SimpleNamespace(pad_token_id=-1, eos_token_id=-2)
        self.assertIsNone(self.sample._pad_token_id(tok_all_neg))

        for bad_user in ("", "   ", None):
            with self.assertRaises(ValueError):
                self.sample.candidates(object(), tok_neg, bad_user, 1)  # type: ignore[arg-type]

    def test_unique_strips_outer_whitespace_and_drops_blank_candidates(self) -> None:
        got = self.sample.unique(["", "   ", "\n\t", "  rack is warm  ", "rack is warm", "cables hum"])
        self.assertEqual(got, ["rack is warm", "cables hum"])

    def test_main_rejects_non_ascii_n_and_bom_only_prompts_before_loading_model(self) -> None:
        with mock.patch.object(self.sample, "load") as m_load:
            for argv in (
                ["doom", "-n", "\u0663"],
                ["doom", "-n", "+4"],
                ["doom", "-n", "1_0"],
                ["doom", "-n", "9" * 5000],
                ["rewrite", "\ufeff"],
                ["rewrite", "valid line", " \u200b "],
            ):
                with self.subTest(argv=argv):
                    err = io.StringIO()
                    with redirect_stderr(err), redirect_stdout(io.StringIO()), self.assertRaises(SystemExit) as ctx:
                        self.sample.main(argv)
                    self.assertEqual(ctx.exception.code, 2)
            m_load.assert_not_called()


if __name__ == "__main__":
    unittest.main()
