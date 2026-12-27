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


def _comment_close_end(s, open_pos):
    """Index right after the closing '>' of an HTML comment opened at open_pos, or -1."""
    if s.startswith("<!-->", open_pos):
        return open_pos + 5
    if s.startswith("<!--->", open_pos):
        return open_pos + 6
    end = s.find("-->", open_pos + 4)
    return end + 3 if end != -1 else -1


def _strip_inline_comments(line, in_inline_comment):
    """Remove inline <!-- ... --> spans outside backtick code spans on one non-indented line."""
    out = []
    i, n = 0, len(line)
    while i < n:
        if in_inline_comment:
            end = line.find("-->", i)
            if end == -1:
                return "".join(out), True
            i = end + 3
            in_inline_comment = False
            continue
        if line[i] == "`":
            run = 1
            while i + run < n and line[i + run] == "`":
                run += 1
            ticks = "`" * run
            j = i + run
            closed = -1
            while j < n:
                k = line.find(ticks, j)
                if k == -1:
                    break
                end_k = k + run
                if (k == i + run or line[k - 1] != "`") and (end_k == n or line[end_k] != "`"):
                    closed = end_k
                    break
                while end_k < n and line[end_k] == "`":
                    end_k += 1
                j = end_k
            if closed != -1:
                out.append(line[i:closed])
                i = closed
                continue
            out.append(line[i:i + run])
            i += run
            continue
        if line.startswith("<!--", i):
            close_end = _comment_close_end(line, i)
            if close_end == -1:
                return "".join(out), True
            i = close_end
            continue
        out.append(line[i])
        i += 1
    return "".join(out), False


def _visible_lines(page):
    """Lines outside fenced code blocks and HTML comments.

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
    in_block_comment = False
    in_inline_comment = False
    for idx, line in enumerate(page.splitlines()):
        if idx == 0:
            line = line.removeprefix("\ufeff")
        if in_block_comment:
            in_block_comment = "-->" not in line
            continue
        if in_inline_comment and not line.strip():
            # CommonMark inline HTML comments cannot cross a blank paragraph break.
            in_inline_comment = False
        cols = _indent_cols(line)
        stripped_lead = line.lstrip(" \t") if cols <= 3 else ""
        candidate = stripped_lead.rstrip(" \t")
        if fence_char is None:
            # A CommonMark type-2 HTML comment block opens at 0-3 columns with <!--
            # and spans through the entire line containing -->.
            if not in_inline_comment and candidate.startswith("<!--"):
                in_block_comment = _comment_close_end(candidate, 0) == -1
                continue
            if not in_inline_comment and candidate and candidate[0] in "`~":
                run = len(candidate) - len(candidate.lstrip(candidate[0]))
                if run >= 3 and not (candidate[0] == "`" and "`" in candidate[run:]):
                    fence_char, fence_len = candidate[0], run
                    continue
            if in_inline_comment or (cols <= 3 and "<!--" in line):
                was_inline = in_inline_comment
                cleaned, in_inline_comment = _strip_inline_comments(line, in_inline_comment)
                if cleaned.strip() or not (was_inline or "<!--" in line):
                    lines.append(cleaned)
            else:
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
