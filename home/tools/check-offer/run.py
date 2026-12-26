#!/usr/bin/env python3
"""check-offer: check the offer page has every required section and link.

Reads docs/offer.md and README.md (from the checkout this tool ships in)
and reports what is missing:

    python3 run.py [--page <path>] [--readme <path>]

Exit 0 when the page is complete, 1 when anything is missing. Prints one
JSON object: {"ok": true|false, "missing": [...]}.
"""
import json
import os
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
DEFAULT_PAGE = REPO / "docs" / "offer.md"
DEFAULT_README = REPO / "README.md"

REQUIRED_SECTIONS = (
    "Taking requests, not payment",
    "## What it is",
    "## What's included",
    "## What's not included",
    "## Price",
    "## Delivery",
    "## Sample report",
    "## How to order",
    "[order]",
)


def _visible_lines(page):
    """Lines outside fenced code blocks and HTML comment blocks.

    Fence rules follow CommonMark 0.31.2 section 4.5: an opening fence is
    indented 0-3 spaces with a run of at least three backticks or tildes,
    and a backtick fence's info string must not contain a backtick, so an
    inline-code line like ```example``` never opens a block. A block closes
    only on a line indented 0-3 spaces of the same fence character, at least
    as long as the opening run, with only optional spaces or tabs after it.
    """
    lines = []
    fence_char = None
    fence_len = 0
    in_comment = False
    for idx, line in enumerate(page.splitlines()):
        if idx == 0:
            line = line.removeprefix("\ufeff")
        if in_comment:
            in_comment = "-->" not in line
            continue
        lead = len(line) - len(line.lstrip(" "))
        candidate = line[lead:].rstrip(" \t") if lead <= 3 else ""
        if fence_char is None:
            # A comment block can span blank lines and contain example fences.
            # Inside a fence the same marker is literal text.
            if candidate.startswith("<!--"):
                in_comment = "-->" not in candidate[4:]
                continue
            if candidate and candidate[0] in "`~":
                run = len(candidate) - len(candidate.lstrip(candidate[0]))
                if run >= 3 and not (candidate[0] == "`" and "`" in candidate[run:]):
                    fence_char, fence_len = candidate[0], run
                    continue
            lines.append(line)
        elif candidate and set(candidate) == {fence_char} and len(candidate) >= fence_len:
            fence_char = None
            fence_len = 0
    return lines


def check_offer(page_path, readme_path):
    """Return (ok, missing): the list of required sections/links not found."""
    missing = []
    try:
        page = Path(page_path).read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError, ValueError) as e:
        return False, [f"cannot read offer page {page_path}: {e}"]
    lines = _visible_lines(page)
    def _indent_cols(s):
        col = 0
        for ch in s:
            if ch == " ":
                col += 1
            elif ch == "\t":
                col += 4 - (col % 4)
            else:
                break
        return col

    headings = {
        line.strip()
        for line in lines
        if _indent_cols(line) <= 3
    }
    text = "\n".join(lines)
    for section in REQUIRED_SECTIONS:
        # A required heading must be a heading: as a substring, "## Price"
        # also matches "### Price" and "## Prices and fees". A heading (or
        # line) inside a fenced code block is an example, not a section.
        present = section in headings if section.startswith("## ") else section in text
        if not present:
            missing.append(f"offer page is missing {section!r}")
    try:
        readme = Path(readme_path).read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError, ValueError) as e:
        return False, missing + [f"cannot read README {readme_path}: {e}"]
    if "docs/offer.md" not in "\n".join(_visible_lines(readme)):
        missing.append("README does not link to docs/offer.md")
    return not missing, missing


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    page = str(DEFAULT_PAGE)
    readme = str(DEFAULT_README)
    i = 0
    while i < len(argv):
        if argv[i] in ("--page", "--readme"):
            if i + 1 >= len(argv):
                print(f"check-offer: {argv[i]} requires a value", file=sys.stderr)
                return 1
            if argv[i] == "--page":
                page = argv[i + 1]
            else:
                readme = argv[i + 1]
            i += 2
        else:
            print(f"check-offer: unknown argument {argv[i]!r}", file=sys.stderr)
            return 1
    ok, missing = check_offer(page, readme)
    print(json.dumps({"ok": ok, "missing": missing}, sort_keys=True))
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
