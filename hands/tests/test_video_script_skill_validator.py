"""Regression tests for brain/skills/video-script/__init__.py beat timeline and renderability checks."""
from __future__ import annotations

import contextlib
import importlib.util
import io
import json
from pathlib import Path
import tempfile
import unittest

REPO = Path(__file__).resolve().parents[2]
INIT_PATH = REPO / "brain" / "skills" / "video-script" / "__init__.py"


def _load_mod():
    assert INIT_PATH.is_file(), f"missing {INIT_PATH}"
    spec = importlib.util.spec_from_file_location("video_script_skill_validator_test", INIT_PATH)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


SCANNER_SCRIPT = """0-2s: Static wide. A tiny yellow robot sits on a lit scanner beside a huge blank projection screen. Its dangling feet kick once.
2-5s: Same shot. A bar of light travels under the robot. A giant black-and-yellow butt print fills the screen behind it.
5-8s: The robot stands and turns. A crack down its left cheek matches the projection exactly. Hold while it considers this.
8-10s: The robot covers the crack on its own ass with one hand. The giant copy stays up.
"""


class VideoScriptSkillValidatorTest(unittest.TestCase):
    def test_canonical_scanner_sketch_passes_with_plain_summary(self) -> None:
        mod = _load_mod()
        res = mod.validate_video_script(SCANNER_SCRIPT, summary="he covers the original.")
        self.assertTrue(res["ok"], res)
        self.assertEqual(len(res["beats"]), 4)

    def test_rejects_gaps_and_then_mental_verbs_multiple_cuts_unrenderables_and_meta_summary(self) -> None:
        mod = _load_mod()
        broken = """0-2s: Static wide. Tiny typing on a laptop in a crowd of people with subtitles.
3-5s: Cut to close-up. Tiny realizes it failed and then presses buttons.
5-7s: Hard cut to split screen candlestick chart.
7-10s: Tiny speaks dialogue to camera.
"""
        res = mod.validate_video_script(
            broken,
            summary="In this video, Tiny humorously breaks a server.",
        )
        self.assertFalse(res["ok"])
        joined = " | ".join(res["reasons"])
        self.assertIn("gap or overlap", joined)
        self.assertIn("and then", joined)
        self.assertIn("mental verb", joined)
        self.assertIn("at most 1 cut", joined)
        self.assertIn("dialogue-or-subtitles", joined)
        self.assertIn("In this video", joined)

    def test_cli_validation_and_detached_stdout_guard(self) -> None:
        mod = _load_mod()
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "clip.txt"
            p.write_text(SCANNER_SCRIPT, encoding="utf-8")
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                rc = mod.main(["--validate", str(p), "--summary", "he covers the original."])
            self.assertEqual(rc, 0)
            self.assertTrue(json.loads(buf.getvalue())["ok"])

            detached = io.TextIOWrapper(io.BytesIO(), encoding="utf-8")
            detached.detach()
            with contextlib.redirect_stdout(detached):
                self.assertEqual(mod.main(["--validate", str(p)]), 1)


if __name__ == "__main__":
    unittest.main()
