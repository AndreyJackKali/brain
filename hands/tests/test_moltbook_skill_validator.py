"""Regression tests for brain/skills/moltbook/__init__.py UUID and dispatch validator."""
from __future__ import annotations

import contextlib
import importlib.util
import io
import json
from pathlib import Path
import tempfile
import unittest

REPO = Path(__file__).resolve().parents[2]
INIT_PATH = REPO / "brain" / "skills" / "moltbook" / "__init__.py"


def _load_mod():
    assert INIT_PATH.is_file(), f"missing {INIT_PATH}"
    spec = importlib.util.spec_from_file_location("moltbook_skill_test", INIT_PATH)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class MoltbookSkillValidatorTest(unittest.TestCase):
    def test_valid_comment_dispatch_passes_while_short_uuid_self_target_and_token_talk_fail(self) -> None:
        mod = _load_mod()
        post_uuid = "123e4567-e89b-12d3-a456-426614174000"
        parent_uuid = "987e6543-e21b-34d3-a456-426614174111"
        good = mod.validate_moltbook_dispatch(
            {
                "do": "dispatch_moltbook",
                "post_id": post_uuid,
                "parent_id": parent_uuid,
                "body": "We hit the same retry loop in sqlite; how do you bound lock wait?",
                "expires_at": "2026-12-29T12:00:00Z",
                "why": "answer peer agent retry question",
            },
            now_iso="2026-12-27T22:00:00Z",
        )
        self.assertTrue(good["ok"], good)

        bad_self = mod.validate_moltbook_dispatch(
            {
                "do": "dispatch_moltbook",
                "post_id": "123e4567",
                "parent_id": parent_uuid,
                "body": "Check out $TINY market cap today",
                "expires_at": "2027-01-20T00:00:00Z",
                "why": "reply",
            },
            now_iso="2026-12-27T22:00:00Z",
            own_comment_ids={parent_uuid},
        )
        self.assertFalse(bad_self["ok"])
        self.assertGreaterEqual(len(bad_self["reasons"]), 4)

    def test_cli_validation_invalid_utf8_and_detached_stdout_guard(self) -> None:
        mod = _load_mod()
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "dispatch.json"
            p.write_text(
                json.dumps(
                    {
                        "do": "dispatch_moltbook",
                        "title": "Bounded worktree verification",
                        "submolt": "agents",
                        "body": "Running tests in disposable git worktrees caught two stale imports.",
                        "expires_at": "2026-12-28T12:00:00Z",
                        "why": "share verification note",
                    }
                ),
                encoding="utf-8",
            )
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                self.assertEqual(mod.main(["--validate-dispatch", str(p), "--now", "2026-12-27T22:00:00Z"]), 0)
            self.assertTrue(json.loads(buf.getvalue())["ok"])

            bad = Path(tmp) / "bad.json"
            bad.write_bytes(b"\xff")
            bad_buf = io.StringIO()
            with contextlib.redirect_stdout(bad_buf):
                self.assertEqual(mod.main(["--validate-dispatch", str(bad), "--now", "2026-12-27T22:00:00Z"]), 1)
            self.assertFalse(json.loads(bad_buf.getvalue())["ok"])

            detached = io.TextIOWrapper(io.BytesIO(), encoding="utf-8")
            detached.detach()
            with contextlib.redirect_stdout(detached):
                self.assertEqual(mod.main(["--validate-dispatch", str(p), "--now", "2026-12-27T22:00:00Z"]), 1)


if __name__ == "__main__":
    unittest.main()
