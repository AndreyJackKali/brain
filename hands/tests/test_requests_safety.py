"""Safety and edge-case regression tests for teeny_hands.requests."""

from __future__ import annotations

import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
LIB = HERE.parent / "lib"
for p in (str(LIB), str(HERE)):
    if p not in sys.path:
        sys.path.insert(0, p)

from teeny_hands import hand, mind_home, requests, stimuli  # noqa: E402

T0 = 1_789_369_200.0


class RequestsSafetyBase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name).resolve()
        (self.root / "secrets").mkdir()
        self._env = dict(os.environ)
        os.environ["TEENY_ROOT"] = str(self.root)
        os.environ["TEENY_NOW"] = str(T0)
        os.environ.pop("DRY_RUN", None)
        hand._ENV_CACHE = None

    def tearDown(self):
        os.environ.clear()
        os.environ.update(self._env)
        hand._ENV_CACHE = None
        self.tmp.cleanup()

    def add_req(self, source_id: str = "101", text: str = "can you build me a small cli?") -> int:
        requests.record("x:mentions", source_id, "fren", text)
        return requests.ask("x:mentions", source_id, "fren", text)


class PickAtomicityTest(RequestsSafetyBase):
    def test_pick_uses_single_transaction_for_check_and_update(self):
        rid = self.add_req("1")
        tx_count = 0
        real_tx = hand.transaction

        def counting_tx(conn):
            nonlocal tx_count
            tx_count += 1
            return real_tx(conn)

        with mock.patch.object(hand, "transaction", side_effect=counting_tx):
            out = requests.pick({"id": rid, "reason": "single tx"})
        self.assertEqual(out["status"], "picked")
        self.assertEqual(tx_count, 1)


class ResetClearsOutcomeMetadataTest(RequestsSafetyBase):
    def test_reset_clears_pr_outcome_at_and_told_at(self):
        rid = self.add_req("2")
        with mock.patch.object(stimuli, "add", side_effect=OSError("disk full")):
            out = requests.outcome(rid, "in_pr", "opened", pr=42, by="broker")
        self.assertFalse(out["told"])
        requests.reset(rid, "starting over")
        got = requests.get(rid)["request"]
        self.assertEqual(got["status"], "pending")
        self.assertNotIn("pr", got)
        self.assertNotIn("outcome_at", got)
        self.assertNotIn("told_at", got)
        # Reset request must not linger in tell_owed or inherit old PR #42.
        self.assertEqual(requests.tell_owed(), [])
        declined = requests.outcome(rid, "declined", "not needed")
        self.assertNotIn("pr", declined)
        self.assertNotIn("pr", requests.get(rid)["request"])


class IdAndPrParsingSafetyTest(RequestsSafetyBase):
    def test_unicode_digits_and_int64_overflow_raise_hand_error(self):
        rid = self.add_req("3")
        for bad_id in ("²", "٣", 0, -1, True, 1 << 63, str(1 << 63), "1" * 5000, "0" * 5000):
            with self.subTest(bad_id=bad_id), self.assertRaises(hand.HandError):
                requests.pick({"id": bad_id, "reason": "bad"})
        for bad_pr in ("²", "#²", 0, -5, True, 1 << 63, f"#{1 << 63}", "1" * 5000, "#" + "1" * 5000):
            with self.subTest(bad_pr=bad_pr), self.assertRaises(hand.HandError):
                requests.outcome(rid, "in_pr", "bad pr", pr=bad_pr)
        for bad_direct in (0, -1, True, False, 1 << 63):
            with self.subTest(bad_direct=bad_direct):
                with self.assertRaises(hand.HandError):
                    requests.get(bad_direct)
                with self.assertRaises(hand.HandError):
                    requests.mark(bad_direct, "skipped")
                with self.assertRaises(hand.HandError):
                    requests.reset(bad_direct)
                with self.assertRaises(hand.HandError):
                    requests.release_pr(bad_direct, "why")

    def test_x_mentions_link_rejects_unicode_digits(self):
        path = Path(requests.note_for_mind("x:mentions", "²", "fren", "build me a tool"))
        self.assertNotIn("https://x.com/i/status/", path.read_text())


class CrlfRequestOfTest(RequestsSafetyBase):
    def test_request_of_handles_crlf_headers_and_ignores_body(self):
        self.assertEqual(requests.request_of("from: x\r\nrequest: 7\r\n\r\nbody\r\nrequest: 99\r\n"), 7)
        self.assertIsNone(requests.request_of("from: x\r\n\r\n\nrequest: 99\n"))
        self.assertIsNone(requests.request_of("from: x\nrequest: 99999999999999999999\n\nbody"))


class TellRaceAndErrorSafetyTest(RequestsSafetyBase):
    def test_tell_catches_oserror_and_does_not_stamp_stale_outcome(self):
        rid = self.add_req("4")
        with mock.patch.object(stimuli, "add", side_effect=OSError("disk full")):
            out = requests.outcome(rid, "declined", "temporary io failure")
        self.assertFalse(out["told"])
        self.assertNotIn("told_at", requests.get(rid)["request"])

        # Simulate a concurrent newer outcome arriving while stimuli.add runs.
        def supersede(*args, **kwargs):
            conn = requests._db()
            try:
                with hand.transaction(conn):
                    conn.execute(
                        "UPDATE build_requests SET status = 'in_pr', pr = 55, outcome_at = ?, told_at = NULL"
                        " WHERE id = ?",
                        (T0 + 10, rid),
                    )
            finally:
                conn.close()

        with mock.patch.object(stimuli, "add", side_effect=supersede):
            self.assertFalse(requests.tell(rid))
        # Newer outcome must still have told_at=None so tell_owed delivers it.
        self.assertNotIn("told_at", requests.get(rid)["request"])
        self.assertEqual(requests.tell_owed(), [rid])

    def test_self_note_marks_failed_on_oserror(self):
        with mock.patch.object(mind_home, "write", side_effect=OSError("disk full")):
            with self.assertRaises(hand.HandError):
                requests.self_note({"text": "improve retries"})
        rows = requests.listing()["requests"]
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["status"], "failed")


class ListingAndWindowValidationTest(RequestsSafetyBase):
    def test_empty_status_invalid_limit_and_nonfinite_windows_raise_hand_error(self):
        self.add_req("5")
        with self.assertRaises(hand.HandError):
            requests.listing(status="")
        for bad_limit in (0, -1, True, False, "10", 1 << 63):
            with self.subTest(limit=bad_limit), self.assertRaises(hand.HandError):
                requests.listing(limit=bad_limit)
        for bad_window in (float("nan"), float("inf"), float("-inf"), -1.0, True, 10**400):
            with self.subTest(window=bad_window):
                with self.assertRaises(hand.HandError):
                    requests.waiting(bad_window)
                with self.assertRaises(hand.HandError):
                    requests.workarounds(bad_window)
                with self.assertRaises(hand.HandError):
                    requests.sweep(bad_window)
        for bad_since in (float("nan"), float("inf"), float("-inf"), True, 10**400, -(10**400)):
            with self.subTest(since=bad_since):
                with self.assertRaises(hand.HandError):
                    requests.filed_since("x:mentions", bad_since)
                with self.assertRaises(hand.HandError):
                    requests.settled_since(bad_since)


    def test_reset_and_redone_outcome_gets_distinct_notification_identity(self):
        req_id = self.add_req("dm-77", "please add widget")
        first = requests.outcome(req_id, "declined", "first reason", by="mind")
        self.assertTrue(first["told"])
        requests.outcome(req_id, "in_pr", "opened pr", pr=42, by="broker")
        requests.reset(req_id, "try again")
        second = requests.outcome(req_id, "declined", "revised reason after reset", by="mind")
        self.assertTrue(second["told"])
        rows = stimuli.pending()
        declined = [r for r in rows if (r.get("payload") or {}).get("request") == req_id and (r.get("payload") or {}).get("status") == "declined"]
        self.assertEqual(len(declined), 2, rows)
        texts = [r.get("text") or r.get("summary") or "" for r in declined]
        self.assertTrue(any("first reason" in t for t in texts), texts)
        self.assertTrue(any("revised reason after reset" in t for t in texts), texts)


if __name__ == "__main__":
    unittest.main()
