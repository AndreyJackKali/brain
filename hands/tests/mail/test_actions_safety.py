"""Regression tests for hands/lib/teeny_hands/mail/actions.py."""

from __future__ import annotations

import math
import types
import unittest
from unittest import mock

from . import support

from teeny_hands import hand  # noqa: E402
from contextlib import contextmanager
from teeny_hands.mail import actions, inbox  # noqa: E402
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
        for ra in (math.nan, math.inf, -math.inf, -5.0, True, 10**400):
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



    def test_reply_refuses_when_mark_holds_before_mail_send_lock(self):
        mid = "<m-race-mark@x>"
        # Seed a pending row so mark() can transition it to held.
        conn = inbox.db()
        try:
            conn.execute(
                "INSERT INTO mail_messages (message_id, thread_id, sender, subject, received_at, text,"
                " status, note, hold_id, seen_at, updated_at) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                (mid, "t1", "a@example.com", "hi", "2026-01-01T00:00:00Z", "hi", "pending", None, None, 1.0, 1.0),
            )
        finally:
            conn.close()

        posted = []
        fake_api = mock.Mock()
        fake_api.call.side_effect = lambda method, path, **kw: (
            posted.append((method, path)) if method == "POST" else support.message(mid)
        )
        real_lock = hand.lock
        locks_held_during_mark = []
        interleaved = False

        @contextmanager
        def racing_lock(name, *args, **kwargs):
            nonlocal interleaved
            if name == "mail-send" and not interleaved:
                interleaved = True
                # Competing mark() runs right before reply() acquires mail-send.
                inbox.mark(mid, "held", "operator hold")
            locks_held_during_mark.append(name)
            with real_lock(name, *args, **kwargs):
                yield

        with mock.patch.object(actions, "guarded", return_value={"body": "reply text"}),              mock.patch.object(hand, "lock", side_effect=racing_lock):
            with self.assertRaises(hand.Refused) as ctx:
                actions.reply({"message_id": mid, "body": "reply text"}, api=fake_api)
        self.assertEqual(ctx.exception.detail.get("rule"), "held")
        self.assertEqual(posted, [])
        self.assertEqual(locks_held_during_mark, ["mail-send", "mail-send"])

    def test_reply_refuses_when_ingest_holds_before_mail_send_lock(self):
        mid = "<m-race-ingest@x>"
        posted = []
        msg = support.message(mid, subject="sus", text="bad")
        msg["agent_armor"] = {"verdict": "review"}

        fake_api = mock.Mock()

        def fake_call(method, path, *args, **kw):
            if method == "POST":
                posted.append((method, path))
                return {"message_id": "<out@x>", "thread_id": "t1"}
            if path.endswith("/messages"):
                return {"messages": [msg]}
            return msg

        fake_api.call.side_effect = fake_call
        real_lock = hand.lock
        seen_locks = []
        interleaved = False

        @contextmanager
        def racing_lock(name, *args, **kwargs):
            nonlocal interleaved
            if name == "mail-send" and not interleaved:
                interleaved = True
                # Competing ingest() inserts a held row right before reply() acquires mail-send.
                inbox.ingest(max_results=5, offer=False, api=fake_api)
            seen_locks.append(name)
            with real_lock(name, *args, **kwargs):
                yield

        with mock.patch.object(actions, "guarded", return_value={"body": "reply text"}),              mock.patch.object(hand, "lock", side_effect=racing_lock):
            with self.assertRaises(hand.Refused) as ctx:
                actions.reply({"message_id": mid, "body": "reply text"}, api=fake_api)
        self.assertEqual(ctx.exception.detail.get("rule"), "held")
        self.assertEqual(posted, [])
        # ingest() took mail-ingest then mail-send around its DB insert; reply() took only mail-send.
        self.assertEqual(seen_locks, ["mail-ingest", "mail-send", "mail-send"])

    def test_send_refuses_when_contacts_remove_races_before_mail_send_lock(self):
        addr = "friend@example.com"
        actions.contacts_add(addr, "collaborator", None)
        posted = []
        fake_api = mock.Mock()
        fake_api.call.side_effect = lambda method, path, **kw: posted.append((method, path))
        real_lock = hand.lock
        interleaved = False

        @contextmanager
        def racing_lock(name, *args, **kwargs):
            nonlocal interleaved
            if name == "mail-send" and not interleaved:
                interleaved = True
                actions.contacts_remove(addr)
            with real_lock(name, *args, **kwargs):
                yield

        with mock.patch.object(actions, "guarded", return_value={"subject": "hi", "body": "hello"}),              mock.patch.object(hand, "lock", side_effect=racing_lock):
            with self.assertRaises(hand.Refused) as ctx:
                actions.send({"to": addr, "subject": "hi", "body": "hello"}, api=fake_api)
        self.assertEqual(ctx.exception.detail.get("rule"), "contacts")
        self.assertEqual(posted, [])

    def test_mark_and_reply_do_not_block_on_mail_ingest_lock(self):
        mid = "<m-nonblock@x>"
        conn = inbox.db()
        try:
            conn.execute(
                "INSERT INTO mail_messages (message_id, thread_id, sender, subject, received_at, text,"
                " status, note, hold_id, seen_at, updated_at) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                (mid, "t1", "a@example.com", "hi", "2026-01-01T00:00:00Z", "hi", "pending", None, None, 1.0, 1.0),
            )
        finally:
            conn.close()

        fake_api = mock.Mock()
        fake_api.call.side_effect = lambda method, path, **kw: (
            {"message_id": "<sent@x>", "thread_id": "t1"} if method == "POST" else support.message(mid)
        )

        # Simulate a slow ingest() holding mail-ingest across reads.fetch():
        # neither reply() nor mark() should block on mail-ingest.
        with hand.lock("mail-ingest"):
            with mock.patch.object(actions, "guarded", return_value={"body": "reply text"}):
                res = actions.reply({"message_id": mid, "body": "reply text"}, api=fake_api)
            self.assertEqual(res["replied"], mid)
            marked = inbox.mark(mid, "replied", "done")
            self.assertEqual(marked["status"], "replied")


if __name__ == "__main__":
    unittest.main()
