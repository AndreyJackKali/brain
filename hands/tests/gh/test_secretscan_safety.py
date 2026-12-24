"""Security and bypass-regression tests for teeny_hands.gh.secretscan."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
LIB = HERE.parent.parent / "lib"
if str(LIB) not in sys.path:
    sys.path.insert(0, str(LIB))

from teeny_hands.gh import secretscan  # noqa: E402


class SecretScanSafetyTest(unittest.TestCase):
    def test_path_finding_is_case_insensitive_and_catches_dir_leaves(self) -> None:
        for blocked in (
            "SECRETS/token.txt",
            "Secrets/keychain.env",
            "sub/STATE/hands.db",
            ".SSH/config",
            "secrets",
            "secrets/",
            "sub/state/",
            ".ssh",
            ".ENV.local",
            "certs/SERVER.PEM",
            "keys/ID_RSA",
            "tls/PRIVATE.KEY",
            "TEENY.ENV",
            "KEYCHAIN.ENV",
            "CORE.TOKEN",
            "OPENHUMAN.KEY",
            Path("Secrets/a.txt"),
        ):
            with self.subTest(path=blocked):
                self.assertIsNotNone(secretscan.path_finding(blocked))

        # Public SSH keys remain allowed regardless of case.
        self.assertIsNone(secretscan.path_finding("keys/id_ed25519.pub"))
        self.assertIsNone(secretscan.path_finding("keys/ID_RSA.PUB"))
        self.assertIsNone(secretscan.path_finding("src/app.py"))

    def test_content_finding_catches_underscore_prefixed_tokens_case_insensitive_keys_and_bytes(self) -> None:
        gh_tok = "ghp_" + "A1b2C3d4E5" * 3
        sk_tok = "sk-ant-" + "xY9z0" * 5
        aws_tok = "AKIA" + "1234567890ABCDEF"
        am_tok = "am_" + "k9m8n7p6" * 4

        for sample in (
            f"TOKEN_{gh_tok}",
            f"export_{sk_tok}",
            f"AWS_{aws_tok}",
            f"key_{am_tok}",
            "-----begin private key-----\nabc",
            b"\x80\xff" + f"MY_{gh_tok}".encode("ascii"),
        ):
            with self.subTest(sample=repr(sample)[:40]):
                self.assertIsNotNone(secretscan.content_finding("config.txt", sample))

        # Embedded inside an alphanumeric word must not trigger false positives.
        self.assertIsNone(secretscan.content_finding("notes.txt", "prefix" + gh_tok))
        self.assertIsNone(secretscan.content_finding("notes.txt", "abc" + aws_tok + "Z"))
        self.assertIsNone(secretscan.content_finding("notes.txt", None))

    def test_scan_checks_path_rules_for_contents_only_keys(self) -> None:
        findings = secretscan.scan([], {"secrets/plain.txt": "no secret token here", "KEYCHAIN.ENV": "empty"})
        self.assertEqual([f.path for f in findings], ["secrets/plain.txt", "KEYCHAIN.ENV"])


if __name__ == "__main__":
    unittest.main()
