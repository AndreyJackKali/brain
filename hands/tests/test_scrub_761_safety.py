"""Safety regression tests for hands/lib/teeny_hands/scrub.py."""
from __future__ import annotations

import unittest

from teeny_hands.scrub import scrub


class Scrub761SafetyTest(unittest.TestCase):
    def test_non_positive_and_boolean_max_chars_never_slice_from_end(self) -> None:
        self.assertEqual(scrub("hello world", max_chars=0), "...")
        self.assertEqual(scrub("hello world", max_chars=-5), "...")
        self.assertEqual(scrub("   ", max_chars=0), "")
        for bad in (True, False, 1.5, "10"):
            with self.assertRaises(TypeError):
                scrub("hello", max_chars=bad)  # type: ignore[arg-type]

    def test_strips_ansi_escapes_control_chars_and_lone_surrogates_before_redaction(self) -> None:
        raw = "\x1b[31mhttps://secret.example.com/path?key=1\x1b[0m \x00sk-abcdef123456\ud800"
        got = scrub(raw)
        got.encode("utf-8")
        self.assertNotIn("\x1b", got)
        self.assertNotIn("\x00", got)
        self.assertNotIn("secret.example.com", got)
        self.assertNotIn("sk-abcdef123456", got)
        self.assertIn("[url]", got)
        self.assertIn("[redacted]", got)

    def test_embedded_ansi_and_nul_controls_inside_urls_never_leak_query_values(self) -> None:
        for raw in (
            "fetch https://example.test/?token=\x1b[31mshortsecret\x1b[0m failed",
            "fetch https://example.test/?token=abc\x00shortsecret failed",
            "\x1b[31mhttps://secret.example.com/path?key=\x1b[0m\x00shortsecret",
        ):
            with self.subTest(raw=repr(raw)):
                got = scrub(raw)
                self.assertNotIn("shortsecret", got)
                self.assertNotIn("example.test", got)
                self.assertNotIn("\x1b", got)
                self.assertNotIn("\x00", got)
                self.assertIn("[url]", got)


if __name__ == "__main__":
    unittest.main()
