"""Safety tests for hands/lib/teeny_hands/x/credit.py."""

from __future__ import annotations

import math
import os
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
LIB = HERE.parent / "lib"
if str(LIB) not in sys.path:
    sys.path.insert(0, str(LIB))

from teeny_hands import hand  # noqa: E402
from teeny_hands.x import credit  # noqa: E402

T0 = 1_789_369_200.0


class XCreditSafetyTest(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name).resolve()
        (self.root / "secrets").mkdir()
        (self.root / "secrets" / "teeny.env").write_text("DRY_RUN=0\nSAFETY_JUDGE=0\n", encoding="utf-8")
        self._env = dict(os.environ)
        os.environ["TEENY_ROOT"] = str(self.root)
        os.environ["TEENY_NOW"] = str(T0)
        os.environ.pop("DRY_RUN", None)
        hand._ENV_CACHE = None

    def tearDown(self) -> None:
        os.environ.clear()
        os.environ.update(self._env)
        hand._ENV_CACHE = None
        self.tmp.cleanup()

    def test_probed_none_or_empty_token_cannot_clear_unprobed_pause(self) -> None:
        until = credit.ran_out()
        self.assertEqual(until, T0 + credit.FIRST_WAIT)
        # No probe lease has been issued yet (row["probe"] is None).
        for bad_tok in (None, "", 123):
            with self.subTest(token=bad_tok):
                got = credit.probed(bad_tok, 200)  # type: ignore[arg-type]
                self.assertIsNotNone(got)
                self.assertEqual(credit.paused(), T0 + credit.FIRST_WAIT)

    def test_expired_probe_lease_cannot_clear_or_extend_pause(self) -> None:
        credit.ran_out()
        os.environ["TEENY_NOW"] = str(T0 + credit.FIRST_WAIT + 1)
        when, token = credit.enter()
        self.assertIsNone(when)
        self.assertIsInstance(token, str)
        # Advance past PROBE_LEASE without another caller claiming a new probe yet.
        expired_now = T0 + credit.FIRST_WAIT + 1 + credit.PROBE_LEASE + 5
        os.environ["TEENY_NOW"] = str(expired_now)
        got = credit.probed(token, 200)  # type: ignore[arg-type]
        self.assertIsNotNone(got)
        # Pause row must remain intact so the next caller still probes freshly.
        when2, token2 = credit.enter()
        self.assertIsNone(when2)
        self.assertIsInstance(token2, str)
        self.assertNotEqual(token2, token)

    def test_iso_and_corrupt_nan_timestamps_do_not_crash(self) -> None:
        for bad_ts in (float("nan"), float("inf"), float("-inf"), 10**20, -10**20):
            with self.subTest(at=bad_ts):
                rendered = credit.iso(bad_ts)
                self.assertTrue(rendered.endswith("Z"))

        credit.ran_out()
        conn = credit.open_db(credit.SCHEMA)
        try:
            with hand.transaction(conn):
                conn.execute("UPDATE x_credit_pause SET until = 'nan', probe_until = 'inf', strikes = -5 WHERE id = 1")
        finally:
            conn.close()
        got_paused = credit.paused()
        self.assertTrue(got_paused is None or math.isfinite(got_paused))
        when, token = credit.enter()
        self.assertIsNone(when)
        self.assertIsInstance(token, str)
        next_until = credit.probed(token, 402)  # type: ignore[arg-type]
        self.assertIsNotNone(next_until)
        self.assertTrue(math.isfinite(next_until))  # type: ignore[arg-type]


if __name__ == "__main__":
    unittest.main()
