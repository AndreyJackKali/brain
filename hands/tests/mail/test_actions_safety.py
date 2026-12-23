"""Regression tests for hands/lib/teeny_hands/mail/actions.py."""

from __future__ import annotations

import math
import types
import unittest
from unittest import mock

from . import support

from teeny_hands import hand  # noqa: E402
from teeny_hands.mail import actions  # noqa: E402
from teeny_hands.rest import RestError  # noqa: E402


class MailActionsSafetyTest(support.Scratch):
    def test_label_rejects_falsy_non_list_add_or_remove(self):
        for bad in (False, 0, "", {}):
            with self.subTest(bad=bad):
                with self.assertRaisesRegex(hand.HandError, '"add" must be a list of labels'):
                    actions.label({"message_id": "<m1@x>", "add": bad, "remove": ["triage"]})
                with self.assertRaisesRegex(hand.HandError, '"remove" must be a list of labels'):
                    actions.label({"message_id": "<m1@x>", "add": ["triage"], "remove": bad})

    def test_rate_limited_handles_non_finite_and_negative_retry_after(self):
        for ra in (math.nan, math.inf, -math.inf, -5.0, True):
            with self.subTest(retry_after=ra):
                err = RestError("429", status=429, retry_after=ra)  # type: ignore[arg-type]
                refused = actions._rate_limited(err)
                self.assertEqual(refused.detail["rule"], "rate_limit")
                self.assertNotIn("wait_seconds", refused.detail)

        ok = actions._rate_limited(RestError("429", status=429, retry_after=2.5))
        self.assertEqual(ok.detail["wait_seconds"], 3)

    def test_guarded_rejects_non_string_verdict_fields(self):
        bad_verdict = types.SimpleNamespace(kind="allow", fields={"body": None})
        with mock.patch.object(actions, "check_fields", return_value=bad_verdict):
            with self.assertRaises(hand.HandError):
                actions.guarded({"body": "hello"}, "reply", {})

    def test_contacts_add_rejects_non_string_kind_and_note(self):
        with self.assertRaises(hand.HandError):
            actions.contacts_add("vendor@example.com", 123, None)  # type: ignore[arg-type]
        with self.assertRaises(hand.HandError):
            actions.contacts_add("vendor@example.com", "vendor", 456)  # type: ignore[arg-type]
        with self.assertRaises(hand.HandError):
            actions.contacts_add("vendor@example.com", "vendor", ["bad"])  # type: ignore[arg-type]


if __name__ == "__main__":
    unittest.main()
