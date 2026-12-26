"""Edge-case tests for home/tools/check-offer/run.py."""
from __future__ import annotations

import importlib.util
import io
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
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
    spec = importlib.util.spec_from_file_location("check_offer_edge", TOOL)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class CheckOfferEdgeTest(unittest.TestCase):
    def setUp(self) -> None:
        self.co = load_tool()
        self._tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self._tmp.name)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_readme_link_inside_fenced_code_block_does_not_count(self) -> None:
        page = self.dir / "offer.md"
        readme = self.dir / "README.md"
        page.write_text(VALID_PAGE, encoding="utf-8")
        readme.write_text("# Demo\n\n```\ndocs/offer.md\n```\n", encoding="utf-8")
        ok, missing = self.co.check_offer(page, readme)
        self.assertFalse(ok)
        self.assertTrue(any("README" in m for m in missing))

    def test_commented_out_requirements_do_not_count(self) -> None:
        page = self.dir / "offer.md"
        readme = self.dir / "README.md"
        hidden = VALID_PAGE.replace("## Price", "   <!-- old terms\n\n## Price\n-->")
        page.write_text(hidden.replace("[order]", "<!-- [order] -->"), encoding="utf-8")
        readme.write_text("\ufeff<!-- [offer](docs/offer.md) -->\n", encoding="utf-8")
        ok, missing = self.co.check_offer(page, readme)
        self.assertFalse(ok)
        self.assertEqual(missing, ["offer page is missing '## Price'",
                                   "offer page is missing '[order]'",
                                   "README does not link to docs/offer.md"])

    def test_comments_and_fences_cannot_open_inside_each_other(self) -> None:
        page = self.dir / "offer.md"
        readme = self.dir / "README.md"
        readme.write_text("[offer](docs/offer.md)\n", encoding="utf-8")
        examples = "<!--\n~~~\n-->\n\n```html\n<!--\n```\n\n"
        page.write_text(examples + VALID_PAGE, encoding="utf-8")
        self.assertEqual(self.co.check_offer(page, readme), (True, []))

    def test_an_unclosed_comment_hides_the_rest_of_the_page(self) -> None:
        page = self.dir / "offer.md"
        readme = self.dir / "README.md"
        page.write_text(VALID_PAGE.replace("## How to order", "<!--\n## How to order"), encoding="utf-8")
        readme.write_text("[offer](docs/offer.md)\n", encoding="utf-8")
        ok, missing = self.co.check_offer(page, readme)
        self.assertFalse(ok)
        self.assertEqual(missing, ["offer page is missing '## How to order'",
                                   "offer page is missing '[order]'"])

    def test_indented_code_block_heading_is_not_counted_as_section(self) -> None:
        page = self.dir / "offer.md"
        readme = self.dir / "README.md"
        for indented in ("    ## Price", "\t## Price", " \t## Price"):
            page.write_text(VALID_PAGE.replace("## Price", indented), encoding="utf-8")
            readme.write_text("See [offer](docs/offer.md).\n", encoding="utf-8")
            ok, missing = self.co.check_offer(page, readme)
            self.assertFalse(ok, msg=repr(indented))
            self.assertTrue(any("## Price" in m for m in missing), msg=repr(indented))


    def test_missing_flag_value_reports_requires_a_value(self) -> None:
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = self.co.main(["--page"])
        self.assertEqual(code, 1)
        self.assertIn("requires a value", err.getvalue())


if __name__ == "__main__":
    unittest.main()
