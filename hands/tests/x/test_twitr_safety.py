"""Safety and validation tests for teeny_hands.x.twitr."""

from __future__ import annotations

import json
import sys
import unittest
from unittest import mock
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "hands" / "lib"))

from teeny_hands import hand  # noqa: E402
from teeny_hands.x import twitr  # noqa: E402
from teeny_hands.x.model import SearchOptions  # noqa: E402


class TwitrSafetyTest(unittest.TestCase):
    def test_usd_to_atomic_rejects_sub_atomic_huge_and_non_string(self):
        for bad in ("0", "-0.01", "0.0000001", "1e9999", "NaN", "Infinity", "abc", None, 123):
            with self.subTest(raw=bad):
                with self.assertRaises(hand.HandError):
                    twitr._usd_to_atomic(bad, "TWITR_MAX_PER_CALL_USD")  # type: ignore[arg-type]
        self.assertEqual(twitr._usd_to_atomic("0.000001", "CAP"), 1)
        self.assertEqual(twitr._usd_to_atomic("0.05", "CAP"), 50_000)

    def test_int_and_search_page_handle_unicode_digits_and_non_list_items(self):
        self.assertIsNone(twitr._int("\u00b2"))
        self.assertIsNone(twitr._int("\u0665"))
        self.assertIsNone(twitr._int("9" * 5000))
        self.assertIsNone(twitr._int(True))
        self.assertIsNone(twitr._int(-1))
        self.assertEqual(twitr._int("42"), 42)

        api = twitr.TwitrApi("https://twitr.sh", "teeny", twitr.DEFAULT_NETWORK, 50_000)
        # Non-list items (truthy string/dict) must not iterate characters/keys.
        with mock.patch.object(api, "tool", return_value={"items": "corrupt-string"}):
            res = api.search_page("test", SearchOptions(max_results=5, since_id="\u00b2"))
        self.assertEqual(res["posts"], [])
        self.assertIsNone(res["newestId"])

        # Unicode / huge post IDs must not crash since_id filtering or newestId selection.
        with mock.patch.object(
            api,
            "tool",
            return_value={
                "items": [
                    {"id": "\u00b2", "text": "super"},
                    {"id": "9" * 5000, "text": "huge"},
                    {"id": "105", "text": "ok", "authorUsername": ["not-a-str"], "createdAt": 12345},
                    {"id": "100", "text": "old"},
                ]
            },
        ):
            res = api.search_page("test", SearchOptions(max_results=5, since_id="100"))
        self.assertEqual([p["id"] for p in res["posts"]], ["105"])
        self.assertEqual(res["newestId"], "105")
        self.assertNotIn("authorUsername", res["posts"][0])
        self.assertNotIn("createdAt", res["posts"][0])

    def test_call_rejects_bad_price_bool_status_non_2xx_and_non_mapping_answer(self):
        api = twitr.TwitrApi("https://twitr.sh", "teeny", twitr.DEFAULT_NETWORK, 50_000)
        for bad_price in (0, -100, True, False, "100"):
            with self.subTest(price=bad_price):
                with self.assertRaises(hand.HandError):
                    api.call("GET", "/api/x-accounts", price=bad_price)  # type: ignore[arg-type]

        from teeny_hands.wallet import x402 as wallet_x402

        for bad_answer in (
            None,
            "not-a-dict",
            {"status": True, "body": "{}"},
            {"status": False, "body": "{}"},
            {"status": 302, "body": "{}"},
            {"status": 0, "body": "{}"},
        ):
            with self.subTest(answer=bad_answer):
                with mock.patch.object(wallet_x402, "fetch", return_value=bad_answer):
                    with self.assertRaises(twitr.TwitrError):
                        api.call("GET", "/api/x-accounts", price=twitr.FREE, sign_in=True)

    def test_connect_accounts_and_search_max_results_validation(self):
        api = twitr.TwitrApi("https://twitr.sh", "teeny", twitr.DEFAULT_NETWORK, 50_000)
        for bad_handle in ("", "   ", "@", None):
            with self.assertRaises(hand.HandError):
                api.connect(bad_handle)  # type: ignore[arg-type]
        with self.assertRaises(hand.HandError):
            api.search_page("q", SearchOptions(max_results=True))  # type: ignore[arg-type]
        with mock.patch.object(api, "call", return_value={"accounts": "not-a-list"}):
            self.assertEqual(api.accounts(), {"accounts": []})


if __name__ == "__main__":
    unittest.main()
