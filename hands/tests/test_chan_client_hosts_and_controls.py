"""Regression tests for chan.client bracketed/invalid hosts, double-slash paths, control chars, and leading-zero thread numbers."""
from __future__ import annotations

import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "lib"))

from teeny_hands import hand  # noqa: E402
from teeny_hands.chan import client  # noqa: E402


class ChanClientHostsAndControlsTest(unittest.TestCase):
    def test_base_rejects_bracketed_non_ips_invalid_dns_hosts_and_double_slash_or_encoded_dot_paths(self) -> None:
        for bad in (
            "https://[not-an-ip]",
            "https://[::1%25lo]",
            "http://[::1%25lo]:8080",
            "https://.",
            "https://..",
            "https://a..4cdn.org",
            "https://-bad.example",
            "https://bad-.example",
            "https://a.4cdn.org%2fevil.com",
            "https://a.4cdn.org//v1",
            "https://a.4cdn.org/%2e%2e/x",
            "https://a.4cdn.org/.%2e/x",
        ):
            with self.subTest(url=bad), mock.patch.object(hand, "setting", return_value=bad):
                with self.assertRaises(hand.HandError):
                    client._base()

        for ok in ("https://a.4cdn.org", "https://[::1]:8443", "http://[::1]:8080", "http://127.0.0.1:8080"):
            with self.subTest(url=ok), mock.patch.object(hand, "setting", return_value=ok):
                self.assertEqual(client._base(), ok)

    def test_board_and_boards_reject_newlines_and_control_characters(self) -> None:
        self.assertEqual(client.board(" /x/ "), "x")
        self.assertEqual(client.boards("x,,lit"), ["x", "lit"])
        for bad_board in ("x\n", "\n/x/", "\r/x/", "\x1cx", "\ufeffx"):
            with self.subTest(board=bad_board):
                with self.assertRaises(hand.HandError):
                    client.board(bad_board)

        for bad_boards in ("x\n,lit", "x,\rlit", "x,\x1clit", "x,\n,lit"):
            with self.subTest(boards=bad_boards):
                with self.assertRaises(hand.HandError):
                    client.boards(bad_boards)

    def test_thread_no_rejects_newlines_control_chars_and_leading_zeros(self) -> None:
        self.assertEqual(client.thread_no(" 12345 "), 12345)
        self.assertEqual(client.thread_no("\t12345\t"), 12345)
        for bad_no in ("12345\n", "\r12345", "\x1c12345", "012345", "001", "00"):
            with self.subTest(no=bad_no):
                with self.assertRaises(hand.HandError):
                    client.thread_no(bad_no)


if __name__ == "__main__":
    unittest.main()
