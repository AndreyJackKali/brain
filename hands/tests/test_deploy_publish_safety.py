"""Safety regression tests for teeny_hands.deploy.publish."""

from __future__ import annotations

import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from teeny_hands import hand
from teeny_hands.deploy import publish


class DeployPublishSafetyTest(unittest.TestCase):
    def test_domain_rejects_malformed_labels_ips_and_localhost(self):
        for bad in (".example.com", "example.com.", "a..b.com", "-bad.com", "bad-.com",
                    "127.0.0.1", "127.1", "localhost", "foo.localhost", "singlelabel"):
            with self.subTest(domain=bad):
                with mock.patch("teeny_hands.hand.setting", return_value=bad):
                    with self.assertRaises(hand.HandError):
                        publish.domain()
        for good in ("teeny.enamakel.com", "sub.example.co.uk", "site.xn--p1ai"):
            with self.subTest(domain=good):
                with mock.patch("teeny_hands.hand.setting", return_value=good):
                    self.assertEqual(publish.domain(), good)

    def test_unpublish_refuses_symlink_directory(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            sites = root / "state" / "sites"
            sites.mkdir(parents=True)
            outside = root / "outside"
            outside.mkdir()
            (outside / "keep.txt").write_text("precious")
            (sites / "mysite").symlink_to(outside)
            old_root = os.environ.get("TEENY_ROOT")
            os.environ["TEENY_ROOT"] = str(root)
            hand._ENV_CACHE = None
            try:
                with self.assertRaises(hand.Refused):
                    publish.unpublish("mysite", "take down")
                self.assertTrue((outside / "keep.txt").exists())
            finally:
                if old_root is None:
                    os.environ.pop("TEENY_ROOT", None)
                else:
                    os.environ["TEENY_ROOT"] = old_root
                hand._ENV_CACHE = None


if __name__ == "__main__":
    unittest.main()
