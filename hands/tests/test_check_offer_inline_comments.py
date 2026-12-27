"""Regression tests for inline HTML comments in home/tools/check-offer/run.py."""
from __future__ import annotations

import importlib.util
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
TOOL = REPO / "home" / "tools" / "check-offer" / "run.py"

VALID_PAGE = """Taking requests, not payment

## What it is
ok
## What's included
ok
## What's not included
ok
## Price
ok
## Delivery
ok
## Sample report
ok
## How to order
[order](https://example.com)
"""


def load_tool():
    spec = importlib.util.spec_from_file_location("check_offer_inline", TOOL)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class CheckOfferInlineCommentsTest(unittest.TestCase):
    def setUp(self) -> None:
        self.co = load_tool()
        self._tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self._tmp.name)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_inline_comment_after_text_hides_commented_out_order_and_readme_link(self) -> None:
        page = self.dir / "offer.md"
        readme = self.dir / "README.md"
        page.write_text(
            VALID_PAGE.replace("[order](https://example.com)", "Order link: <!-- [order](https://example.com) -->"),
            encoding="utf-8",
        )
        readme.write_text("Docs: <!-- see docs/offer.md -->\n", encoding="utf-8")
        ok, missing = self.co.check_offer(page, readme)
        self.assertFalse(ok)
        self.assertEqual(
            missing,
            [
                "offer page is missing '[order]'",
                "README does not link to docs/offer.md",
            ],
        )

    def test_multiline_inline_comment_after_text_hides_section_and_link(self) -> None:
        page = self.dir / "offer.md"
        readme = self.dir / "README.md"
        page.write_text(
            VALID_PAGE.replace("## Price\nok", "Draft note: <!--\n## Price\n[order]\n-->").replace(
                "[order](https://example.com)", "soon"
            ),
            encoding="utf-8",
        )
        readme.write_text("[offer](docs/offer.md)\n", encoding="utf-8")
        ok, missing = self.co.check_offer(page, readme)
        self.assertFalse(ok)
        self.assertEqual(
            missing,
            [
                "offer page is missing '## Price'",
                "offer page is missing '[order]'",
            ],
        )

    def test_heading_with_trailing_inline_comment_and_code_span_comment_still_pass(self) -> None:
        page = self.dir / "offer.md"
        readme = self.dir / "README.md"
        annotated = VALID_PAGE.replace("## Price", "## Price <!-- verified 2026-12 -->")
        annotated += "\nInline syntax example: `<!-- not a comment` and `[order]`\n"
        page.write_text(annotated, encoding="utf-8")
        readme.write_text("Read [offer](docs/offer.md) <!-- live -->\n", encoding="utf-8")
        self.assertEqual(self.co.check_offer(page, readme), (True, []))


if __name__ == "__main__":
    unittest.main()
