"""Safety tests for hands/lib/teeny_hands/x/media.py."""

from __future__ import annotations

import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from . import support  # noqa: F401
from teeny_hands import hand
from teeny_hands.x import media


class XMediaSafetyTest(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name).resolve()
        (self.root / "secrets").mkdir()
        (self.root / "secrets" / "teeny.env").write_text("DRY_RUN=1\n", encoding="utf-8")
        (self.root / "state" / "media").mkdir(parents=True)
        self._env = dict(os.environ)
        os.environ["TEENY_ROOT"] = str(self.root)
        hand._ENV_CACHE = None

    def tearDown(self) -> None:
        os.environ.clear()
        os.environ.update(self._env)
        hand._ENV_CACHE = None
        self.tmp.cleanup()

    def test_resolve_upload_path_refuses_nul_bytes_non_strings_and_empty_paths(self) -> None:
        for bad in (None, 123, "", "   ", "state/media/pic.png\x00.txt"):
            with self.subTest(path=bad), self.assertRaises(hand.Refused) as ctx:
                media.resolve_upload_path(bad)  # type: ignore[arg-type]
            self.assertEqual(ctx.exception.detail["rule"], "path")

    def test_sniff_rejects_truncated_ftyp_and_non_bytes(self) -> None:
        self.assertIsNone(media.sniff(None))  # type: ignore[arg-type]
        self.assertIsNone(media.sniff(b"\x00\x00\x00\x08ftyp"))
        self.assertIsNone(media.sniff(b"\x00\x00\x00\x04ftypisom0000"))
        self.assertIsNone(media.sniff(b"\x00\x00\x00\x18ftypisom"))
        self.assertEqual(media.sniff(b"\x00\x00\x00\x14ftypisom\x00\x00\x02\x00isomiso2"), "video/mp4")

    def test_rendition_from_giphy_check_alt_and_poll_wait_guards(self) -> None:
        self.assertIsNone(media._rendition({"images": {"original": {"url": "https://media.giphy.com/a.gif", "size": True}}}))
        self.assertIsNone(media._rendition({"images": {"original": {"url": "https://media.giphy.com/a.gif", "size": "nan"}}}))
        self.assertEqual(
            media._rendition({"images": {"original": {"url": "https://media.giphy.com/a.gif", "size": "1024"}}}),
            "https://media.giphy.com/a.gif",
        )

        self.assertFalse(media._from_giphy("https://user:pass@media.giphy.com/a.gif", media.GIPHY_API_BASE))
        self.assertFalse(media._from_giphy("https://media.giphy.com/a.gif\n", media.GIPHY_API_BASE))
        self.assertFalse(media._from_giphy("https://media.giphy.com:99999/a.gif", media.GIPHY_API_BASE))
        self.assertTrue(media._from_giphy("https://media.giphy.com/media/123/giphy.gif", media.GIPHY_API_BASE))

        self.assertIsNone(media.check_alt(None))
        with self.assertRaises(hand.Refused):
            media.check_alt(123)  # type: ignore[arg-type]
        self.assertEqual(media.check_alt("a friendly\ud800robot"), "a friendly?robot")

        self.assertEqual(media._poll_wait(False, 2.0), 2.0)
        self.assertEqual(media._poll_wait(float("nan"), 2.0), 2.0)
        self.assertEqual(media._poll_wait(3, 1.0), 3.0)


if __name__ == "__main__":
    unittest.main()
