"""Regression tests for brain/skills/conversation/__init__.py ranker and pre-post validator."""
from __future__ import annotations

import contextlib
import importlib.util
import io
import json
from pathlib import Path
import tempfile
import unittest

REPO = Path(__file__).resolve().parents[2]
INIT_PATH = REPO / "brain" / "skills" / "conversation" / "__init__.py"


def _load_mod():
    assert INIT_PATH.is_file(), f"missing {INIT_PATH}"
    spec = importlib.util.spec_from_file_location("conversation_skill_test", INIT_PATH)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class ConversationSkillValidatorTest(unittest.TestCase):
    def test_ranker_weights_session_decay_and_report_penalty(self) -> None:
        mod = _load_mod()
        base = mod.score_predicted_actions({"reply": 0.4, "like": 0.8})
        self.assertAlmostEqual(base, 2.4)
        second = mod.score_predicted_actions({"reply": 0.4, "like": 0.8}, session_post_index=1)
        self.assertAlmostEqual(second, 1.2)
        floored = mod.score_predicted_actions({"copy_link": 1.0}, session_post_index=5, in_network=False)
        self.assertAlmostEqual(floored, 20.0 * 0.25 * 0.75)
        buried = mod.score_predicted_actions({"reply": 1.0, "report": 0.1})
        self.assertLess(buried, 0.0)

    def test_reply_triage_handles_repeats_hype_wen_and_tiny_cheers(self) -> None:
        mod = _load_mod()
        self.assertEqual(mod.triage_inbound_reply("legend!!")["action"], "ignore")
        self.assertEqual(mod.triage_inbound_reply("so bullish, wen embryo v2?")["action"], "answer_with_door")
        self.assertEqual(mod.triage_inbound_reply("$TINY forever", under_own_post=True)["action"], "community_cheer")
        self.assertEqual(
            mod.triage_inbound_reply("$TINY", under_own_post=False, only_tags_account=True)["action"],
            "ignore",
        )
        self.assertEqual(
            mod.triage_inbound_reply("same question?", already_answered_same_point=True)["action"],
            "short_nod",
        )

    def test_prepost_validation_and_cli_utf8_and_detached_stdout_guards(self) -> None:
        mod = _load_mod()
        good = mod.validate_conversation_post(
            "the model has not been the bottleneck since last year. most agent stacks are a for-loop. what is yours doing?"
        )
        self.assertTrue(good["ok"], good)

        bait = mod.validate_conversation_post("Unpopular opinion: cloud AI is dead #AI https://example.com thoughts?")
        self.assertFalse(bait["ok"])
        self.assertGreaterEqual(len(bait["reasons"]), 3)

        naked_claim = mod.validate_conversation_post("I shipped three fixes today.", is_reply=True)
        self.assertFalse(naked_claim["ok"])
        backed_claim = mod.validate_conversation_post("I shipped PR #4474 in tiny-terminal/brain.", is_reply=True)
        self.assertTrue(backed_claim["ok"], backed_claim)

        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "post.txt"
            p.write_text("rust or python for the agent loop. pick one and defend it.", encoding="utf-8")
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                self.assertEqual(mod.main(["--validate", str(p)]), 0)
            self.assertTrue(json.loads(buf.getvalue())["ok"])

            bad = Path(tmp) / "bad.txt"
            bad.write_bytes(b"\xff\xfe")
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
