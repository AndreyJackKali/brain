"""Edge-case tests for teeny_hands.dripsplan.config."""
from __future__ import annotations

import unittest

from teeny_hands.dripsplan import config


class DripsplanConfigEdgeTest(unittest.TestCase):
    def test_non_ascii_digits_and_newline_strings_are_not_coerced_to_int(self) -> None:
        doc = config.read_text("entries:\n  - a/b\nweights: [١٠٠]\n")
        with self.assertRaises(config.ConfigError):
            config.validate(doc)
        doc2 = config.read_text('entries:\n  - a/b\nweights: ["100\\n"]\n')
        with self.assertRaises(config.ConfigError):
            config.validate(doc2)

    def test_unescaped_single_quote_in_single_quoted_scalar_is_refused(self) -> None:
        with self.assertRaises(config.ConfigError):
            config.read_text("note: 'it's invalid'\nentries: [a/b]\nweights: [100]\n")
        doc = config.read_text("note: 'it''s valid'\nentries: [a/b]\nweights: [100]\n")
        self.assertEqual(doc["note"], "it's valid")

    def test_non_standard_json_nan_or_infinity_is_refused(self) -> None:
        for raw in (
            '{"entries": ["a/b"], "weights": [100], "note": NaN}',
            '{"entries": ["a/b"], "weights": [Infinity]}',
        ):
            with self.assertRaises(config.ConfigError, msg=raw):
                config.read_text(raw)


if __name__ == "__main__":
    unittest.main()
