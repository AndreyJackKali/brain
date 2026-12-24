"""Safety, concurrency, and input-hardening tests for teeny_hands.beat_asks."""

from __future__ import annotations

import json
import os
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "lib"))

from teeny_hands import beat_asks, hand, requests, stimuli  # noqa: E402

T0 = 1_789_369_200.0
HOUR = 3600.0


class BeatAsksSafetyTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        (self.root / "secrets").mkdir()
        self._env = dict(os.environ)
        os.environ["TEENY_ROOT"] = str(self.root)
        os.environ.pop("DRY_RUN", None)
        self.at(T0)

    def tearDown(self):
        os.environ.clear()
        os.environ.update(self._env)
        hand._ENV_CACHE = None

    def at(self, when: float) -> None:
        os.environ["TEENY_NOW"] = str(when)
        hand._ENV_CACHE = None

    def told(self) -> list[dict]:
        conn = stimuli.db()
        try:
            rows = conn.execute("SELECT surface, kind, ref, text, payload FROM stimuli ORDER BY at, id").fetchall()
        finally:
            conn.close()
        return [{**dict(r), "payload": json.loads(r["payload"])} for r in rows]

    def test_record_refuses_bad_ref_intent_thread_or_last(self):
        for bad_ref in ("", "   ", None, 123):
            with self.assertRaises(hand.HandError):
                beat_asks.record("hand_to_mind", bad_ref, "about")  # type: ignore[arg-type]
        for bad_intent in (None, 123, "unknown"):
            with self.assertRaises(hand.HandError):
                beat_asks.record(bad_intent, "request:1", "about")  # type: ignore[arg-type]
        with self.assertRaises(hand.HandError):
            beat_asks.record("hand_to_mind", "request:1", "about", thread=123)  # type: ignore[arg-type]
        with self.assertRaises(hand.HandError):
            beat_asks.record("hand_to_mind", "request:1", "about", last=123)  # type: ignore[arg-type]

    def test_unicode_and_oversized_ref_ids_do_not_crash_or_alias_real_rows(self):
        real_id = requests.ask("tick", "tick-real", "tick", "real ask")
        # Create unicode superscript/Arabic-Indic digit and huge integer refs
        # alongside a valid open ask.
        beat_asks.record("hand_to_mind", "request:\u00b2", "superscript digit")
        beat_asks.record("hand_to_mind", "request:\u0661", "arabic-indic one")
        beat_asks.record("hand_to_mind", "request:" + "9" * 5000, "5000 digits")
        beat_asks.record("queue_task", "task:99999999999999999999999999", "overflow int64")
        beat_asks.record("hand_to_mind", f"request:{real_id}", "valid ask")

        closed = beat_asks.refresh()
        self.assertEqual(len(closed), 4)
        for item in closed:
            self.assertEqual(item["ended"], "its ref names no ledger")
        # The valid ask must still be open and updated cleanly.
        [still_open] = beat_asks.waiting()
        self.assertEqual(still_open["ref"], f"request:{real_id}")
        self.assertEqual(still_open["last"], "with the mind, no outcome yet")

    def test_concurrent_refresh_closes_and_notifies_pitch_exactly_once(self):
        beat_asks.record("pitch_x", "pitch:race", "concurrent pitch")
        self.at(T0 + 25 * HOUR)

        barrier = threading.Barrier(2)
        real_pitch_ended = beat_asks._pitch_ended

        def synced_pitch_ended(created: float) -> str:
            barrier.wait(timeout=5)
            return real_pitch_ended(created)

        results: list[list[dict]] = [[], []]
        errors: list[BaseException] = []

        def worker(idx: int) -> None:
            try:
                results[idx] = beat_asks.refresh()
            except BaseException as exc:  # pragma: no cover
                errors.append(exc)

        with mock.patch.object(beat_asks, "_pitch_ended", side_effect=synced_pitch_ended):
            t1 = threading.Thread(target=worker, args=(0,))
            t2 = threading.Thread(target=worker, args=(1,))
            t1.start()
            t2.start()
            t1.join(timeout=10)
            t2.join(timeout=10)
            self.assertFalse(t1.is_alive())
            self.assertFalse(t2.is_alive())

        self.assertEqual(errors, [])
        # Exactly one caller wins the close transition; total closed across both is 1.
        self.assertEqual(len(results[0]) + len(results[1]), 1)
        self.assertEqual(len(self.told()), 1)

    def test_stale_open_update_does_not_overwrite_closed_ask_last(self):
        asked = requests.ask("tick", "tick-stale", "tick", "stale update")
        ask_id = beat_asks.record("hand_to_mind", f"request:{asked}", "stale update")

        def close_concurrently(_req_id: int) -> tuple[str, str | None]:
            conn = beat_asks._db()
            try:
                with hand.transaction(conn):
                    conn.execute(
                        "UPDATE beat_asks SET status = 'closed', ended = 'already done', last = 'already done',"
                        " closed_at = ? WHERE id = ?",
                        (T0 + 10, ask_id),
                    )
            finally:
                conn.close()
            return "with the mind, no outcome yet", None

        with mock.patch.object(beat_asks, "_request_state", side_effect=close_concurrently):
            self.assertEqual(beat_asks.refresh(), [])

        conn = beat_asks._db()
        try:
            row = conn.execute("SELECT status, last, ended FROM beat_asks WHERE id = ?", (ask_id,)).fetchone()
        finally:
            conn.close()
        self.assertEqual((row["status"], row["last"], row["ended"]), ("closed", "already done", "already done"))

    def test_corrupt_created_at_does_not_crash_waiting_or_refresh(self):
        ask_id = beat_asks.record("pitch_x", "pitch:badts", "corrupt timestamp")
        conn = beat_asks._db()
        try:
            conn.execute("UPDATE beat_asks SET created_at = 'not-a-number' WHERE id = ?", (ask_id,))
        finally:
            conn.close()

        waiting = beat_asks.waiting()
        self.assertEqual(len(waiting), 1)
        self.assertEqual(waiting[0]["age"], 0.0)

        closed = beat_asks.refresh()
        self.assertEqual(len(closed), 1)
        self.assertEqual(closed[0]["ended"], "its created_at timestamp is invalid")

    def test_closed_since_refuses_non_finite_and_bool(self):
        for bad in (True, False, float("nan"), float("inf"), float("-inf"), "bad", None):
            with self.assertRaises(hand.HandError):
                beat_asks.closed_since(bad)  # type: ignore[arg-type]


if __name__ == "__main__":
    unittest.main()
