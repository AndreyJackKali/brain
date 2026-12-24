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

    def test_a_number_too_long_for_python_is_a_config_error(self) -> None:
        huge = "9" * 5000
        for raw in (
            f"entries: [a/b]\nweights: [{huge}]\n",
            f"entries: [a/b]\nweights:\n  - -{huge}\n",
            f'{{"entries": ["a/b"], "weights": [{huge}]}}',
        ):
            with self.assertRaisesRegex(config.ConfigError, "number too long"):
                config.read_text(raw)

    def test_weights_whose_sum_is_too_long_to_print_are_a_config_error(self) -> None:
        # Each one parses (4300 digits); their sum has one digit too many.
        nines = "9" * 4300
        doc = config.read_text(f"entries: [a/b, c/d]\nweights: [{nines}, {nines}]\n")
        with self.assertRaisesRegex(config.ConfigError, r"weights\[1\]: must be 100 or fewer"):
            config.validate(doc)

    def test_only_yaml_line_breaks_end_a_line(self) -> None:
        base = "entries: [a/b]\nweights: [100]\n"
        for sep in ("\u2028", "\u2029", "\x85", "\x0b", "\x0c", "\x1c"):
            for quote in ("", "'"):
                with self.subTest(sep=sep, quote=quote):
                    note = f"one{sep}recipient: eve"
                    doc = config.validate(config.read_text(f"{base}note: {quote}{note}{quote}\n"))
                    self.assertEqual(doc["note"], note)
                    self.assertEqual(doc["recipient"], "")
        for newline in ("\n", "\r\n", "\r"):
            with self.subTest(newline=newline):
                doc = config.validate(config.read_text(base.replace("\n", newline)))
                self.assertEqual(doc["weights"], [100])

    def test_a_tab_indented_key_is_not_read_as_top_level(self) -> None:
        with self.assertRaisesRegex(config.ConfigError, "line 2: indent with spaces"):
            config.read_text("entries: [a/b]\n\tweights: [100]\n")
        for mixed in (
            "entries: [a/b]\nweights:\n \t- 100\n",
            "entries: [a/b]\n  \tweights: [100]\n",
        ):
            with self.subTest(mixed=mixed):
                with self.assertRaisesRegex(config.ConfigError, "indent with spaces"):
                    config.read_text(mixed)
        # A line that is only a tab, or a tab and a comment, is still blank.
        doc = config.read_text("entries: [a/b]\n\t\n\t# why\nweights: [100]\n")
        self.assertEqual(config.validate(doc)["weights"], [100])


if __name__ == "__main__":
    unittest.main()
