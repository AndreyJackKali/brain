"""Regression tests for chan.client numeric TLD/hostname rejection, canonical port digits, and env CHAN_BOARDS whitespace/non-str handling."""
from __future__ import annotations

import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "lib"))

from teeny_hands import hand  # noqa: E402
from teeny_hands.chan import client  # noqa: E402


class ChanClientPortsAndEnvBoardsTest(unittest.TestCase):
    def test_base_rejects_numeric_tlds_single_number_hosts_and_unbracketed_ipv6(self) -> None:
        for bad in (
            "https://2130706433",
            "https://12345",
            "https://127.0.0.1.99",
            "https://999.999.999.999",
            "https://::1",
        ):
            with self.subTest(url=bad), mock.patch.object(hand, "setting", return_value=bad):
                with self.assertRaises(hand.HandError):
                    client._base()

    def test_base_rejects_signed_or_leading_zero_ports(self) -> None:
        for bad in (
            "https://a.4cdn.org:+443",
            "https://a.4cdn.org:-443",
            "https://a.4cdn.org:0443",
            "http://127.0.0.1:08080",
            "http://[::1]:08080",
            "http://[::1]:+8080",
        ):
            with self.subTest(url=bad), mock.patch.object(hand, "setting", return_value=bad):
                with self.assertRaises(hand.HandError):
                    client._base()

    def test_boards_trims_trailing_newlines_in_configured_env_and_skips_corrupt_entries(self) -> None:
        with mock.patch.object(hand, "setting", return_value=" /x/ , /lit/\n"):
            self.assertEqual(client.boards(), ["x", "lit"])
        with mock.patch.object(hand, "setting", return_value="x\r\n"):
            self.assertEqual(client.boards(), ["x"])
        with mock.patch.object(hand, "setting", return_value="x\x00,sci"):
            self.assertEqual(client.boards(), ["sci"])
        with mock.patch.object(hand, "setting", return_value=12345):
            self.assertEqual(client.boards(), list(client.DEFAULT_BOARDS))


if __name__ == "__main__":
    unittest.main()
