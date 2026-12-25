"""Regression tests for hands/lib/teeny_hands/chan/client.py."""

from __future__ import annotations

import unittest
from unittest import mock

from teeny_hands import hand
from teeny_hands.chan import client


class ChanClientSafetyTest(unittest.TestCase):
    def test_base_rejects_malformed_userinfo_query_fragment_and_whitespace(self):
        for bad in (
            "http://a.4cdn.org",
            "ftp://localhost",
            "https:///x",
            "https://user:pass@a.4cdn.org",
            "https://@a.4cdn.org",
            "https://a.4cdn.org?x=1",
            "https://a.4cdn.org#frag",
            "https://a.4cdn.org?",
            "https://a.4cdn.org#",
            "https://a.4cdn.org:99999",
            "http://[not-an-ip]",
            "https://a.4cdn.org\n",
            " https://a.4cdn.org",
        ):
            with self.subTest(url=bad), mock.patch.object(hand, "setting", return_value=bad):
                with self.assertRaises(hand.HandError):
                    client._base()

    def test_base_accepts_https_and_http_localhost(self):
        for ok in ("https://a.4cdn.org", "http://127.0.0.1:8080", "http://localhost:9000", "http://[::1]:8080"):
            with self.subTest(url=ok), mock.patch.object(hand, "setting", return_value=ok):
                self.assertEqual(client._base(), ok)

    def test_board_rejects_non_strings_and_newlines(self):
        self.assertEqual(client.board("/x/"), "x")
        self.assertIsNone(client._BOARD.match("x\n"))
        for bad in (123, None, ["x"], True, "x\nlit"):
            with self.subTest(bad=bad):
                with self.assertRaises(hand.HandError):
                    client.board(bad)

    def test_thread_no_requires_strict_ascii_digits_or_int(self):
        self.assertEqual(client.thread_no(12345), 12345)
        self.assertEqual(client.thread_no(" 12345 "), 12345)
        for bad in (True, False, 0, -1, 10**12, 12.0, "1_234", "+123", "\u0661\u0662\u0663", "1" * 5000, None, []):
            with self.subTest(bad=bad):
                with self.assertRaises(hand.HandError):
                    client.thread_no(bad)


if __name__ == "__main__":
    unittest.main()
