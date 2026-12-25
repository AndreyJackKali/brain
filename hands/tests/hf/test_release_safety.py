"""Safety regressions for hf/release.py: malformed or empty leak-probe output
entries, null/malformed checks JSON on queued rows, and invalid status limits."""

from __future__ import annotations

import json
import subprocess
import unittest

from .support import Scratch
from teeny_hands import hand
from teeny_hands.hf import release


class ReleaseSafetyTest(Scratch):
    def test_probe_refuses_non_dict_entries_and_all_empty_answers(self):
        self.bundle()
        self.assertEqual(self.publish()[0], 0)

        def non_dict_probe(argv, **kw):
            if argv[0].endswith("python"):
                return subprocess.CompletedProcess(argv, 0, json.dumps({"outputs": ["not-a-dict"]}), "")
            return self.fakes(argv, **kw)

        release.subprocess.run = non_dict_probe
        code, out = self.release()
        self.assertEqual((code, out.get("rule")), (2, "probe"), out)
        self.assertEqual(release.status(5)["releases"][0]["status"], "refused")

        self.bundle(name="baby")
        self.assertEqual(self.publish(repo="baby", dir="baby")[0], 0)

        def silent_probe(argv, **kw):
            if argv[0].endswith("python"):
                return subprocess.CompletedProcess(
                    argv, 0, json.dumps({"outputs": [{"prompt": "hi", "text": ""}]}), ""
                )
            return self.fakes(argv, **kw)

        release.subprocess.run = silent_probe
        code2, out2 = self.release()
        self.assertEqual((code2, out2.get("rule")), (2, "probe"), out2)

    def test_release_handles_null_checks_column_without_leaving_row_queued(self):
        self.bundle()
        self.assertEqual(self.publish()[0], 0)
        conn = release._db()
        try:
            conn.execute("UPDATE hf_releases SET checks = NULL WHERE id = 1")
            conn.commit()
        finally:
            conn.close()
        code, out = self.release()
        self.assertEqual(code, 0, out)
        self.assertEqual(release.status(5)["releases"][0]["status"], "uploaded")

    def test_status_rejects_boolean_or_out_of_bounds_limits(self):
        for bad in (True, False, 0, -1, 101, "5"):
            with self.assertRaises(hand.Refused) as ctx:
                release.status(bad)  # type: ignore[arg-type]
            self.assertEqual(ctx.exception.detail["rule"], "limit")


if __name__ == "__main__":
    unittest.main()
