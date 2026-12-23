"""Edge-case validation tests for teeny_hands.chan.client."""
from __future__ import annotations

import unittest

from teeny_hands import hand
from teeny_hands.chan import client
from .support import Scratch


class ClientValidationTest(Scratch):
    def test_base_refuses_malformed_url_and_query_or_fragment(self) -> None:
        for bad in (
            "http://[::1",
            "https://a.4cdn.org?x=1",
            "https://a.4cdn.org/api#frag",
            "https://a.4cdn.org?",
            "https://a.4cdn.org#",
            "http://:8080",
        ):
            self.configure(CHAN_API_BASE=bad)
            with self.assertRaises(hand.HandError, msg=bad):
                client._base()
        self.configure(CHAN_API_BASE="  https://a.4cdn.org  ")
        self.assertEqual(client._base(), "https://a.4cdn.org")

    def test_thread_no_refuses_underscores_and_non_ascii_digits(self) -> None:
        self.assertEqual(client.thread_no("12345"), 12345)
        self.assertEqual(client.thread_no(12345), 12345)
        for bad in ("9" * 5000, "1_000", "١٢٣", "+123", "-5", "0", True, False):
            with self.assertRaises(hand.HandError, msg=repr(bad)):
                client.thread_no(bad)


if __name__ == "__main__":
    unittest.main()
