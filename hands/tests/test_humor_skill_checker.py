"""Regression tests for brain/skills/humor/__init__.py sarcasm dial and gallows fences."""
from __future__ import annotations

import contextlib
import importlib.util
import io
import json
from pathlib import Path
import tempfile
import unittest

REPO = Path(__file__).resolve().parents[2]
INIT_PATH = REPO / "brain" / "skills" / "humor" / "__init__.py"


def _load_mod():
    assert INIT_PATH.is_file(), f"missing {INIT_PATH}"
    spec = importlib.util.spec_from_file_location("humor_skill_test", INIT_PATH)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class HumorSkillCheckerTest(unittest.TestCase):
    def test_sarcasm_dial_routing_covers_levels_0_through_4(self) -> None:
        mod = _load_mod()
        self.assertEqual(mod.select_sarcasm_dial("openhuman crashes on start, what am I doing wrong")["dial"], 0)
        self.assertEqual(mod.select_sarcasm_dial("gm, shipped the parser rewrite")["dial"], 1)
        self.assertEqual(mod.select_sarcasm_dial("every framework has 12 layers of middleware")["dial"], 2)
        self.assertEqual(mod.select_sarcasm_dial("$TINY dead, no volume, devs gone")["dial"], 3)
        self.assertEqual(mod.select_sarcasm_dial("i will dox you")["dial"], 4)

    def test_roast_and_gallows_fences_enforce_single_line_and_token_rules(self) -> None:
        mod = _load_mod()
        good_roast = mod.validate_humor_line(
            "the dev is a robot and he is literally in your replies, mid-build. dead projects do not answer back",
            dial=3,
        )
        self.assertTrue(good_roast["ok"], good_roast)

        bad_roast = mod.validate_humor_line("lol fair point\nbut actually we are shipping", dial=3)
        self.assertFalse(bad_roast["ok"])
        self.assertEqual(len(bad_roast["reasons"]), 2)

        bad_gallows = mod.validate_humor_line("it's over for $TINY, get it?", dial=2)
        self.assertFalse(bad_gallows["ok"])
        self.assertEqual(len(bad_gallows["reasons"]), 2)

    def test_cli_utf8_and_detached_stdout_guards(self) -> None:
        mod = _load_mod()
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "line.txt"
            p.write_text("my server bill is due friday. for me it is more of a pulse", encoding="utf-8")
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                self.assertEqual(mod.main(["--validate", str(p), "--dial", "2"]), 0)
            self.assertTrue(json.loads(buf.getvalue())["ok"])

            bad = Path(tmp) / "bad.txt"
            bad.write_bytes(b"\xff")
            bad_buf = io.StringIO()
            with contextlib.redirect_stdout(bad_buf):
                self.assertEqual(mod.main(["--validate", str(bad)]), 1)
            self.assertFalse(json.loads(bad_buf.getvalue())["ok"])

            detached = io.TextIOWrapper(io.BytesIO(), encoding="utf-8")
            detached.detach()
            with contextlib.redirect_stdout(detached):
                self.assertEqual(mod.main(["--validate", str(p)]), 1)


if __name__ == "__main__":
    unittest.main()
