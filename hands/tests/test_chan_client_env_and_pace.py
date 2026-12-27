"""Regression tests for chan.client _base(), board()/boards(), and pace() clock edge cases."""
from __future__ import annotations

import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "lib"))

from teeny_hands import hand  # noqa: E402
from teeny_hands.chan import client  # noqa: E402


class ChanClientEnvAndPaceTest(unittest.TestCase):
    def test_boards_rejects_empty_string_and_non_string_values(self) -> None:
        for bad in ("", "   ", 123, ["x"], True):
            with self.subTest(bad=bad):
                with self.assertRaises(hand.HandError):
                    client.boards(bad)  # type: ignore[arg-type]

    def test_board_allows_single_surrounding_slashes_but_rejects_multi_slash_paths(self) -> None:
        self.assertEqual(client.board("x"), "x")
        self.assertEqual(client.board("/x/"), "x")
        self.assertEqual(client.board("/lit"), "lit")
        self.assertEqual(client.board("sci/"), "sci")
        for bad in ("//x//", "///x", "x///", "/x/lit/"):
            with self.subTest(bad=bad):
                with self.assertRaises(hand.HandError):
                    client.board(bad)

    def test_base_rejects_empty_or_zero_port_backslashes_controls_surrogates_and_dot_segments(self) -> None:
        for bad in (
            "https://a.4cdn.org:",
            "http://127.0.0.1:",
            "http://[::1]:",
            "https://a.4cdn.org:0",
            "http://127.0.0.1:0",
            "https://a.4cdn.org\\evil",
            "https://a.4cdn.org/\x85",
            "https://a.4cdn.org/\ud800",
            "https://a.4cdn.org/../x",
            "https://a.4cdn.org/;param=1",
        ):
            with self.subTest(url=bad), mock.patch.object(hand, "setting", return_value=bad):
                with self.assertRaises(hand.HandError):
                    client._base()

    def test_pace_never_sleeps_on_first_request_or_backward_clock_jump(self) -> None:
        saved = list(client._last_request)
        self.addCleanup(lambda: client._last_request.__setitem__(0, saved[0]))

        # Fresh state on a low monotonic clock (< 1.1s): first call must not sleep.
        client._last_request[0] = None
        with mock.patch.object(hand, "number", return_value=1100), \
                mock.patch("teeny_hands.chan.client.time.monotonic", side_effect=[0.2, 0.2, 0.5, 1.3]), \
                mock.patch("teeny_hands.chan.client.time.sleep") as sleep_mock:
            client.pace()
            sleep_mock.assert_not_called()
            client.pace()
            sleep_mock.assert_called_once()
            self.assertAlmostEqual(sleep_mock.call_args[0][0], 0.8, places=6)

        # If a previous test left _last_request far ahead of current monotonic time, do not hang.
        client._last_request[0] = 10_000.0
        with mock.patch.object(hand, "number", return_value=1100), \
                mock.patch("teeny_hands.chan.client.time.monotonic", side_effect=[10.0, 10.0]), \
                mock.patch("teeny_hands.chan.client.time.sleep") as sleep_mock2:
            client.pace()
            sleep_mock2.assert_not_called()
            self.assertEqual(client._last_request[0], 10.0)


if __name__ == "__main__":
    unittest.main()
