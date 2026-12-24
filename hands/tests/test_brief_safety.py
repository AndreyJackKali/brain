"""Safety, surface-isolation, and concurrency regression tests for teeny_hands.briefs."""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "lib"))

from teeny_hands import briefs, hand  # noqa: E402

T0 = 1_789_369_200.0

FAKE_X = """#!/usr/bin/env python3
import json, os, sys
body = json.load(sys.stdin)
with open(os.environ["FAKE_X_LOG"], "a") as log:
    log.write(json.dumps({"argv": sys.argv[1:], "body": body}) + "\\n")
print(os.environ["FAKE_X_RAW"])
sys.exit(int(os.environ.get("FAKE_X_EXIT", "0")))
"""


class BriefsSafetyTest(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        (self.root / "secrets").mkdir()
        hands = self.root / "fake-hands"
        hands.mkdir()
        (hands / "x").write_text(FAKE_X)
        (hands / "x").chmod(0o755)
        self.log = self.root / "x.log"
        self._env = dict(os.environ)
        os.environ.update({
            "TEENY_ROOT": str(self.root),
            "TEENY_NOW": str(T0),
            "TEENY_HANDS": str(hands),
            "FAKE_X_LOG": str(self.log),
            "FAKE_X_RAW": json.dumps({"id": "1900", "text": "ok"}),
            "FAKE_X_EXIT": "0",
        })
        os.environ.pop("DRY_RUN", None)
        hand._ENV_CACHE = None

    def tearDown(self) -> None:
        os.environ.clear()
        os.environ.update(self._env)
        hand._ENV_CACHE = None
        self._tmp.cleanup()

    def test_post_refuses_non_x_leads_without_calling_x(self) -> None:
        for surface in ("moltbook", "reddit"):
            lead_id = briefs.add(f"a {surface} lead", surface=surface)["brief"]["id"]
            with self.assertRaises(hand.Refused):
                briefs.post({"id": lead_id, "text": "do not post leads to x"})
            self.assertFalse(self.log.exists())
            conn = hand.db()
            try:
                row = conn.execute("SELECT status FROM briefs WHERE id = ?", (lead_id,)).fetchone()
                self.assertEqual(row["status"], "open")
            finally:
                conn.close()

    def test_post_rejects_falsy_media_ids_non_dict_or_idless_x_output_and_overflow_ids(self) -> None:
        bid = briefs.add("topic")["brief"]["id"]
        for bad_media in (False, 0, "", ["  "], [123]):
            with self.subTest(media=bad_media), self.assertRaises(hand.HandError):
                briefs.post({"id": bid, "text": "hello", "media_ids": bad_media})

        for bad_id in (0, -5, True, 2**63):
            with self.subTest(bid=bad_id), self.assertRaises(hand.Refused):
                briefs.post({"id": bad_id, "text": "hello"})
            with self.subTest(cancel=bad_id), self.assertRaises(hand.Refused):
                briefs.cancel(bad_id)  # type: ignore[arg-type]

        # Non-dict JSON stdout or exit 0 without a post id must fail cleanly and leave the brief open.
        for raw in ("[]", '"ok"', json.dumps({"ok": True})):
            os.environ["FAKE_X_RAW"] = raw
            with self.subTest(raw=raw), self.assertRaises(hand.HandError):
                briefs.post({"id": bid, "text": "hello"})
            self.assertEqual(briefs.next_open()["brief"]["id"], bid)

    def test_add_listing_and_bounded_reject_invalid_types_and_oversized_inputs(self) -> None:
        with self.assertRaises(hand.Refused):
            briefs.add(123)  # type: ignore[arg-type]
        for bad_limit in (0, -1, True, 2**63):
            with self.subTest(limit=bad_limit), self.assertRaises(hand.HandError):
                briefs.listing(bad_limit)  # type: ignore[arg-type]

        parse = briefs._bounded(1, 100, "--max")
        self.assertEqual(parse("0042"), 42)
        for bad in ("1_0", "+5", "٠5", "9" * 5000, "0", "101"):
            with self.subTest(raw=bad), self.assertRaises(argparse.ArgumentTypeError):
                parse(bad)

    def test_cancel_serializes_with_in_flight_post_under_brief_lock(self) -> None:
        bid = briefs.add("race topic")["brief"]["id"]
        in_x = threading.Event()
        release = threading.Event()
        real_run = subprocess.run

        def slow_run(*args, **kwargs):
            in_x.set()
            release.wait(timeout=5)
            return real_run(*args, **kwargs)

        post_out: list[dict] = []
        cancel_refused: list[str] = []

        def do_post() -> None:
            post_out.append(briefs.post({"id": bid, "text": "posted cleanly"}))

        def do_cancel() -> None:
            try:
                briefs.cancel(bid)
            except hand.Refused as exc:
                cancel_refused.append(exc.reason)

        with mock.patch.object(briefs.subprocess, "run", side_effect=slow_run):
            t1 = threading.Thread(target=do_post)
            t2 = threading.Thread(target=do_cancel)
            t1.start()
            self.assertTrue(in_x.wait(timeout=5))
            t2.start()
            threading.Timer(0.15, release.set).start()
            t1.join(timeout=10)
            t2.join(timeout=10)

        self.assertFalse(t1.is_alive())
        self.assertFalse(t2.is_alive())
        self.assertEqual(len(post_out), 1)
        self.assertTrue(post_out[0]["marked"])
        self.assertEqual(len(cancel_refused), 1)


if __name__ == "__main__":
    unittest.main()
