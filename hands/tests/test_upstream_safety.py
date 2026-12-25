"""Safety tests for hands/lib/teeny_hands/upstream/cli.py."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
LIB = HERE.parent / "lib"
if str(LIB) not in sys.path:
    sys.path.insert(0, str(LIB))

from teeny_hands import hand  # noqa: E402
from teeny_hands.upstream import cli  # noqa: E402

T0 = 1_789_369_200.0


class UpstreamSafetyTest(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name).resolve()
        (self.root / "secrets").mkdir()
        (self.root / "secrets" / "teeny.env").write_text("DRY_RUN=0\n", encoding="utf-8")
        (self.root / "core").mkdir()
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

    def test_pin_and_check_lock_reject_non_dict_entries_with_hand_error(self) -> None:
        (self.root / "core" / "package.json").write_text('{"dependencies": ["bad"]}', encoding="utf-8")
        (self.root / "core" / "package-lock.json").write_text('{"packages": "bad"}', encoding="utf-8")
        with self.assertRaises(hand.HandError):
            cli.pin()

        bad_lock = json.dumps({
            "packages": {
                "": {"dependencies": {"openclaw": "2026.11.12"}},
                "node_modules/openclaw": None,
            }
        })
        with self.assertRaises(hand.HandError):
            cli._check_lock(bad_lock, "2026.11.12")  # noqa: SLF001

    def test_contents_push_bump_and_npm_lock_wrap_decode_list_ref_and_subprocess_errors(self) -> None:
        class BadApi:
            def call(self, method, path, body=None):
                if "contents/core/package.json" in path:
                    return {"content": "!!!not-base64!!!", "sha": "abc"}
                return []

        with self.assertRaises(hand.HandError):
            cli._contents(BadApi(), "tiny-terminal/brain", "core/package.json")  # noqa: SLF001

        class ListRefApi:
            def call(self, method, path, body=None):
                if "contents/core/package.json" in path:
                    import base64
                    raw = base64.b64encode(b'{"dependencies":{"openclaw":"2026.11.10"}}').decode()
                    return {"content": raw, "sha": "s1"}
                if "contents/core/package-lock.json" in path:
                    import base64
                    raw = base64.b64encode(b'{}').decode()
                    return {"content": raw, "sha": "s2"}
                if "git/ref/heads/main" in path:
                    return [{"ref": "refs/heads/main-old"}]
                return {}

        good_lock = json.dumps({
            "packages": {
                "": {"dependencies": {"openclaw": "2026.11.12"}},
                "node_modules/openclaw": {"version": "2026.11.12", "resolved": "https://registry.npmjs.org/openclaw/-/2026.11.12.tgz"},
            }
        })
        with self.assertRaises(hand.HandError):
            cli._push_bump(ListRefApi(), "tiny-terminal/brain", "2026.11.12", "teeny/b", lambda *a: good_lock)  # noqa: SLF001

        with mock.patch("subprocess.run", side_effect=subprocess.TimeoutExpired(cmd=["npm"], timeout=300)):
            with self.assertRaises(hand.HandError):
                cli.npm_lock("{}", "{}", "2026.11.12")


if __name__ == "__main__":
    unittest.main()
