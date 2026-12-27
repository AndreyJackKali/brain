"""Regression tests for train.py oversized likes clamping, invisible fillers/control rejection, and zero MIX guard."""
from __future__ import annotations

import importlib.util
from pathlib import Path
import sys
import unittest

REPO = Path(__file__).resolve().parents[2]
EMBRYO = REPO / "brain" / "skills" / "own-model" / "embryo"


def _load_train():
    if str(EMBRYO) not in sys.path:
        sys.path.insert(0, str(EMBRYO))
    spec = importlib.util.spec_from_file_location("embryo_train_817", EMBRYO / "train.py")
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class EmbryoTrainFillersAndLikesOverflowTest(unittest.TestCase):
    def setUp(self) -> None:
        self.train = _load_train()

    def test_row_weight_clamps_oversized_int_and_decimal_likes_instead_of_dropping_to_zero(self) -> None:
        huge_int_weight = self.train.row_weight({"likes": 10**400, "spicy": False})
        one_like_weight = self.train.row_weight({"likes": 1, "spicy": False})
        self.assertGreater(huge_int_weight, one_like_weight)
        self.assertEqual(huge_int_weight, self.train.row_weight({"likes": "1e400", "spicy": False}))
        self.assertAlmostEqual(self.train.row_weight({"likes": -(10**400), "spicy": False}), 1.0)
        self.assertAlmostEqual(self.train.row_weight({"likes": "inf", "spicy": False}), 1.0)

    def test_parse_chat_lines_rejects_invisible_fillers_control_chars_and_filler_masked_violations(self) -> None:
        lines = [
            '{"task": "\u3164", "prompt": "hi", "response": "quiet rack tonight"}\n',
            '{"task": "post", "prompt": "\u2800\u180e", "response": "quiet rack tonight"}\n',
            '{"task": "post\u0000", "prompt": "hi", "response": "quiet rack tonight"}\n',
            '{"task": "post", "prompt": "hi", "response": "omicron k\u3164ills you slowly"}\n',
            '{"task": "\u3164post\u200b", "prompt": "hi", "response": "the rack hums softly"}\n',
        ]
        rows, dropped = self.train.parse_chat_lines(lines)
        self.assertEqual(dropped, 4)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["task"], "post")

    def test_validate_mix_rejects_all_zero_or_invisible_keys_and_format_sample_splits_unicode_breaks(self) -> None:
        for bad_mix in (
            {"rewrite": 0.0, "post": 0.0},
            {"\u3164": 0.5},
            {"post\x00": 0.5},
        ):
            with self.subTest(mix=bad_mix):
                with self.assertRaises(ValueError):
                    self.train.validate_mix(bad_mix)

        self.assertEqual(
            self.train.format_sample_output("alpha\u2028\u3164\n\u2029beta\x85gamma"),
            "alpha / beta / gamma",
        )


if __name__ == "__main__":
    unittest.main()
