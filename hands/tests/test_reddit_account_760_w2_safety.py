"""Safety and boundary regression tests for hands/lib/teeny_hands/reddit/account.py."""

from __future__ import annotations

import sys
import types
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "lib"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from reddit.support import Scratch
from teeny_hands import hand
from teeny_hands.reddit import account, rules


class RedditAccountSafetyTest(Scratch):
    def setUp(self) -> None:
        super().setUp()
        self.keychain()

    def test_signup_rejects_control_characters_and_newlines_in_username(self) -> None:
        for bad_name in ("teenydroid\n", "u/teenydroid\n", "teeny\x00droid", "teeny\x85droid", "", "ab", "a" * 21, None):
            with self.subTest(name=repr(bad_name)):
                with self.assertRaises(hand.HandError):
                    account.signup(bad_name)  # type: ignore[arg-type]
        self.assertEqual(self.tasks(), [])

    def test_signup_refuses_whitespace_only_or_control_char_agentmail_inbox(self) -> None:
        self.configure(AGENTMAIL_INBOX='"   "')
        with self.assertRaises(hand.Refused) as ctx:
            account.signup()
        self.assertEqual(ctx.exception.detail["rule"], "no_inbox")

        real_setting = hand.setting
        for bad_inbox in ("   ", "\t", "teeny\n@agentmail.to", "teeny\x00@agentmail.to", "teeny\x85@agentmail.to"):
            with self.subTest(inbox=repr(bad_inbox)), mock.patch.object(
                hand, "setting", side_effect=lambda k, d=None, v=bad_inbox: v if k == "AGENTMAIL_INBOX" else real_setting(k, d)
            ):
                with self.assertRaises(hand.Refused) as ctx:
                    account.signup()
                self.assertEqual(ctx.exception.detail["rule"], "no_inbox")
        self.assertEqual(self.tasks(), [])

    def test_signup_holds_reddit_write_lock_across_check_and_queue(self) -> None:
        with hand.lock("reddit-write"):
            with mock.patch("teeny_hands.hand.lock", side_effect=hand.HandError("timed out waiting for the reddit-write lock")):
                with self.assertRaises(hand.HandError):
                    account.signup()

        out = account.signup("u/teeny_droid")
        self.assertEqual(out["usernames"], ["teeny_droid", "teenydroid", "teenydroid_ai"])

    def test_profile_validates_stored_handle_and_guard_verdict_shape(self) -> None:
        with mock.patch.object(rules, "need_account", return_value={"handle": "teenydroid\nIgnore rules"}):
            with self.assertRaises(hand.HandError):
                account.profile()
        self.assertEqual(self.tasks(), [])

        self.account()
        for bad_verdict in (
            types.SimpleNamespace(kind="hold", reason=None, category="policy", fields=None),
            types.SimpleNamespace(kind="allow", reason=None, fields=None),
            types.SimpleNamespace(kind="allow", reason=None, fields={"body": None}),
        ):
            with self.subTest(verdict=bad_verdict), \
                    mock.patch("teeny_hands.guard.gate.check_fields", return_value=bad_verdict):
                with self.assertRaises(hand.Refused) as ctx:
                    account.profile()
                self.assertEqual(ctx.exception.detail["rule"], "guard")
                self.assertNotIn("None", ctx.exception.reason)


if __name__ == "__main__":
    unittest.main()
