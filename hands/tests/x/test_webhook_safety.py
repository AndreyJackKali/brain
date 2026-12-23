"""Regression tests for hands/lib/teeny_hands/x/webhook.py."""

from __future__ import annotations

import json
import unittest
from unittest import mock

from teeny_hands.x import webhook


class XWebhookSafetyTest(unittest.TestCase):
    def test_valid_signature_rejects_empty_secret_and_non_string_header(self):
        body = b"{}"
        sig_empty = webhook.signature("", body)
        self.assertFalse(webhook.valid_signature("", body, sig_empty))
        self.assertFalse(webhook.valid_signature("secret", body, None))
        self.assertFalse(webhook.valid_signature("secret", body, 123))  # type: ignore[arg-type]
        self.assertTrue(webhook.valid_signature("secret", body, webhook.signature("secret", body)))

    def test_parse_content_length_rejects_negative_and_non_ascii_digits(self):
        self.assertEqual(webhook._parse_content_length(None), 0)
        self.assertEqual(webhook._parse_content_length(""), 0)
        self.assertEqual(webhook._parse_content_length(" 42 "), 42)
        self.assertEqual(webhook._parse_content_length("0" * 30 + "42"), 42)
        self.assertGreater(webhook._parse_content_length("9" * 5000), webhook.MAX_BODY)
        for bad in ("-1", "-100", "+10", "abc", "1_000", "\u0661\u0660"):
            with self.subTest(bad=bad):
                self.assertIsNone(webhook._parse_content_length(bad))

    def test_handle_returns_400_on_invalid_utf8_and_recursion_error(self):
        receiver = webhook.Receiver("secret", {"id": "1000", "username": "bot"})
        bad_utf8 = b"\xff\xfe"
        status, payload = receiver.handle(
            "POST",
            "/webhooks/x",
            {"x-twitter-webhooks-signature": webhook.signature("secret", bad_utf8)},
            bad_utf8,
        )
        self.assertEqual(status, 400)
        self.assertEqual(payload, {"error": "not JSON"})

        nested = b"[]"
        with mock.patch.object(json, "loads", side_effect=RecursionError("too deep")):
            status2, payload2 = receiver.handle(
                "POST",
                "/webhooks/x",
                {"x-twitter-webhooks-signature": webhook.signature("secret", nested)},
                nested,
            )
        self.assertEqual(status2, 400)
        self.assertEqual(payload2, {"error": "not JSON"})


if __name__ == "__main__":
    unittest.main()
