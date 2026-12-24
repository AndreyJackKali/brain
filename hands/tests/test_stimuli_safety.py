"""Regression tests for stimuli and stimuli_cli hardening."""

from __future__ import annotations

import argparse
import os
import sys
import tempfile
import unittest
from pathlib import Path

_LIB = str(Path(__file__).resolve().parent.parent / "lib")
if _LIB not in sys.path:
    sys.path.insert(0, _LIB)

from teeny_hands import hand, stimuli, stimuli_cli  # noqa: E402


class StimuliSafetyTest(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self._env = dict(os.environ)
        os.environ["TEENY_ROOT"] = self._tmp.name
        os.environ["TEENY_STATE"] = self._tmp.name
        os.environ["TEENY_NOW"] = "1700000000"

    def tearDown(self) -> None:
        os.environ.clear()
        os.environ.update(self._env)
        self._tmp.cleanup()

    def test_add_has_again_strip_id_consistently(self):
        self.assertTrue(stimuli.add("x", " mention ", " 123 ", "hello"))
        self.assertFalse(stimuli.add("x", "mention", "123", "dup"))
        self.assertTrue(stimuli.has("x", "mention", "123"))
        self.assertTrue(stimuli.has("x", " mention ", " 123 "))
        taken = stimuli.take()
        stimuli.settle(taken["tick"])
        self.assertTrue(stimuli.again("x", " mention ", " 123 ", {"retry": 1}))
        # Legacy rows written with untrimmed id must still match add/has/again.
        conn = stimuli.db()
        try:
            conn.execute(
                "INSERT INTO stimuli (id, surface, kind, ref, who, text, payload, at, status, updated_at)"
                " VALUES ('x: mention : 999 ', 'x', 'mention', '999', NULL, 'old', '{}', 1700000000, 'done', 1700000000)"
            )
            conn.commit()
        finally:
            conn.close()
        self.assertTrue(stimuli.has("x", "mention", "999"))
        self.assertFalse(stimuli.add("x", "mention", "999", "dup"))
        self.assertTrue(stimuli.again("x", "mention", "999", {"legacy": True}))

    def test_follow_up_rejects_nan_inf_bool(self):
        for bad in (float("nan"), float("inf"), float("-inf"), True, False, "1800000000"):
            with self.assertRaises(hand.HandError):
                stimuli.follow_up(bad, "check back")

    def test_add_rejects_non_finite_at_and_nan_payload(self):
        with self.assertRaises(hand.HandError):
            stimuli.add("x", "mention", "1", "hi", at=float("nan"))
        with self.assertRaises(hand.HandError):
            stimuli.add("x", "mention", "1", "hi", at=True)
        with self.assertRaises(hand.HandError):
            stimuli.add("x", "mention", "1", "hi", payload={"bad": float("nan")})

    def test_corrupt_payload_in_db_does_not_crash_reads(self):
        stimuli.add("x", "mention", "1", "hi")
        conn = stimuli.db()
        try:
            conn.execute("UPDATE stimuli SET payload = '{corrupt' WHERE ref = '1'")
            conn.commit()
        finally:
            conn.close()
        items = stimuli.pending()
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0]["payload"], {})

    def test_limits_and_ids_reject_invalid_values(self):
        for bad in (0, -1, True, False, "5"):
            with self.assertRaises(hand.HandError):
                stimuli.take(max_items=bad)
            with self.assertRaises(hand.HandError):
                stimuli.pending(max_items=bad)
            with self.assertRaises(hand.HandError):
                stimuli.recent(max_items=bad)
            with self.assertRaises(hand.HandError):
                stimuli.notes(max_items=bad)
        with self.assertRaises(hand.HandError):
            stimuli.drop_follow_up(id=True)
        with self.assertRaises(hand.HandError):
            stimuli.drop_follow_up(id=0)
        with self.assertRaises(hand.HandError):
            stimuli.follow_ups(status="bogus")
        with self.assertRaises(hand.HandError):
            stimuli.close("unknown", "1")
        with self.assertRaises(hand.HandError):
            stimuli.close("x", "   ")

    def test_cli_validators_reject_bool_nan_non_str_and_unicode_digits(self):
        parse = stimuli_cli._bounded(1, 200, "--max")
        self.assertEqual(parse("20"), 20)
        for bad in ("0", "1_0", "٥", "²", "-5"):
            with self.assertRaises(argparse.ArgumentTypeError):
                parse(bad)
        with self.assertRaises(hand.HandError):
            stimuli_cli._follow_up(argparse.Namespace(), {"in_hours": True, "about": "x"})
        with self.assertRaises(hand.HandError):
            stimuli_cli._follow_up(argparse.Namespace(), {"in_hours": float("nan"), "about": "x"})
        with self.assertRaises(hand.HandError):
            stimuli_cli._follow_up(argparse.Namespace(), {"in_hours": 1, "about": None})
        with self.assertRaises(hand.HandError):
            stimuli_cli._add(argparse.Namespace(), {"surface": "x", "kind": None, "ref": "1", "text": "hi"})
        with self.assertRaises(hand.HandError):
            stimuli_cli._close(argparse.Namespace(), {"surface": "x", "ref": "   "})


if __name__ == "__main__":
    unittest.main()
