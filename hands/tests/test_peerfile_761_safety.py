"""Safety regression tests for hands/lib/teeny_hands/peerfile.py."""
from __future__ import annotations

import os
import re
import tempfile
import unittest
from pathlib import Path

from teeny_hands import hand, peerfile

_HANDLE = re.compile(r"^[A-Za-z0-9_]{2,20}$")


def _parse_handle(raw: str) -> str:
    cleaned = raw.removeprefix("@")
    if not _HANDLE.fullmatch(cleaned):
        raise hand.HandError("invalid handle")
    return cleaned


class Peerfile761SafetyTest(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name).resolve()
        (self.root / "brain").mkdir()
        self._env = dict(os.environ)
        os.environ["TEENY_ROOT"] = str(self.root)
        hand._ENV_CACHE = None

    def tearDown(self) -> None:
        os.environ.clear()
        os.environ.update(self._env)
        hand._ENV_CACHE = None
        self.tmp.cleanup()

    def test_names_handles_utf8_bom_invalid_bytes_and_sanitizes_skipped_controls(self) -> None:
        target = self.root / "brain" / "x-peers.txt"
        target.write_bytes(b"\xef\xbb\xbf@Alice # lead\n@alice\nbad\x1b[31m\xffname\n@Bob_2\n")
        kept, skipped = peerfile.names("brain/x-peers.txt", _parse_handle)
        self.assertEqual(kept, ["Alice", "Bob_2"])
        self.assertEqual(len(skipped), 1)
        self.assertNotIn("\x1b", skipped[0])
        skipped[0].encode("utf-8")

    def test_names_refuses_traversal_symlinks_and_directories_without_raising(self) -> None:
        outside = Path(self.tmp.name).parent / f"peer_outside_{os.getpid()}.txt"
        outside.write_text("secret_user\n", encoding="utf-8")
        try:
            link = self.root / "brain" / "linked-peers.txt"
            link.symlink_to(outside)
            self.assertEqual(peerfile.names("brain/linked-peers.txt", _parse_handle), ([], []))
            self.assertEqual(peerfile.names("../" + outside.name, _parse_handle), ([], []))
            self.assertEqual(peerfile.names(str(outside), _parse_handle), ([], []))
            self.assertEqual(peerfile.names("brain", _parse_handle), ([], []))
        finally:
            outside.unlink(missing_ok=True)


if __name__ == "__main__":
    unittest.main()
