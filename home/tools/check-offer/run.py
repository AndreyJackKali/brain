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
import re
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

_ASCII_PUNCT = frozenset("!\"#$%&'()*+,-./:;<=>?@[\\]^_`{|}~")
_THEMATIC_BREAK_RE = re.compile(r"^(?:\*[ \t]*){3,}$|^(?:-[ \t]*){3,}$|^(?:_[ \t]*){3,}$")
_SETEXT_UNDERLINE_RE = re.compile(r"^(?:=+|-+)[ \t]*$")
_LIST_ANY_RE = re.compile(r"^(?:[-*+]|[0-9]{1,9}[.)])(?:[ \t]+.*|$)")
_LIST_INTERRUPT_RE = re.compile(r"^(?:[-*+]|1[.)])[ \t]+\S")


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


def _is_atx_heading(stripped_lead):
    if not stripped_lead or stripped_lead[0] != "#":
        return False
    hashes = len(stripped_lead) - len(stripped_lead.lstrip("#"))
    return 1 <= hashes <= 6 and (
        hashes == len(stripped_lead) or stripped_lead[hashes] in " \t"
    )


def _is_opening_fence(candidate):
    if not candidate or candidate[0] not in "`~":
        return None, 0
    run = len(candidate) - len(candidate.lstrip(candidate[0]))
    if run >= 3 and not (candidate[0] == "`" and "`" in candidate[run:]):
        return candidate[0], run
    return None, 0


def _comment_close_end(s, open_pos):
    """Index right after the closing '>' of an HTML comment opened at open_pos, or -1."""
    if s.startswith("<!-->", open_pos):
        return open_pos + 5
    if s.startswith("<!--->", open_pos):
        return open_pos + 6
    end = s.find("-->", open_pos + 4)
    return end + 3 if end != -1 else -1


def _strip_inline_comments(text):
    """Remove CommonMark inline <!-- ... --> spans outside code spans and backslash escapes."""
    if "<!--" not in text:
        return text
    out = []
    i, n = 0, len(text)
    while i < n:
        ch = text[i]
        if ch == "\\" and i + 1 < n and text[i + 1] in _ASCII_PUNCT:
            out.append(text[i:i + 2])
            i += 2
            continue
        if ch == "`":
            run = 1
            while i + run < n and text[i + run] == "`":
                run += 1
            ticks = "`" * run
            j = i + run
            closed = -1
            while j < n:
                k = text.find(ticks, j)
                if k == -1:
                    break
                end_k = k + run
                if (k == i + run or text[k - 1] != "`") and (end_k == n or text[end_k] != "`"):
                    closed = end_k
                    break
                while end_k < n and text[end_k] == "`":
                    end_k += 1
                j = end_k
            if closed != -1:
                out.append(text[i:closed])
                i = closed
                continue
            out.append(ticks)
            i += run
            continue
        if text.startswith("<!--", i):
            close_end = _comment_close_end(text, i)
            if close_end != -1:
                i = close_end
                continue
        out.append(ch)
        i += 1
    return "".join(out)


def _visible_blocks(page):
    """Return (visible_lines, headings) outside fenced code blocks and HTML comments.

    Block boundaries follow CommonMark 0.31.2: fenced code blocks (section 4.5),
    type-2 HTML comment blocks (section 4.6), ATX headings (section 4.2), blank
    lines, thematic breaks / setext underlines, blockquotes, and list starters
    are classified before stripping inline comments within each paragraph or
    heading block.
    """
    lines = []
    headings = set()
    fence_char = None
    fence_len = 0
    in_block_comment = False
    para_lines = []
    para_blockquote = False

    def flush_paragraph():
        nonlocal para_lines, para_blockquote
        if not para_lines:
            return
        raw = "\n".join(para_lines)
        cleaned = _strip_inline_comments(raw)
        if cleaned == raw:
            lines.extend(para_lines)
        else:
            for part in cleaned.splitlines():
                if part.strip():
                    lines.append(part)
        para_lines = []
        para_blockquote = False

    for idx, line in enumerate(page.splitlines()):
        if idx == 0:
            line = line.removeprefix("\ufeff")
        if in_block_comment:
            in_block_comment = "-->" not in line
            continue
        cols = _indent_cols(line)
        stripped_lead = line.lstrip(" \t") if cols <= 3 else ""
        candidate = stripped_lead.rstrip(" \t")

        if fence_char is not None:
            if candidate and set(candidate) == {fence_char} and len(candidate) >= fence_len:
                fence_char = None
                fence_len = 0
            continue

        if not line.strip():
            flush_paragraph()
            lines.append(line)
            continue

        if cols <= 3:
            if candidate.startswith("<!--"):
                flush_paragraph()
                in_block_comment = _comment_close_end(candidate, 0) == -1
                continue

            f_char, f_len = _is_opening_fence(candidate)
            if f_char is not None:
                flush_paragraph()
                fence_char, fence_len = f_char, f_len
                continue

            if _is_atx_heading(stripped_lead):
                flush_paragraph()
                cleaned = _strip_inline_comments(line)
                if cleaned.strip() or "<!--" not in line:
                    lines.append(cleaned)
                    if _indent_cols(cleaned) <= 3 and _is_atx_heading(cleaned.lstrip(" \t")):
                        headings.add(cleaned.strip())
                continue

            if para_lines and _SETEXT_UNDERLINE_RE.match(stripped_lead):
                flush_paragraph()
                lines.append(line)
                continue

            if _THEMATIC_BREAK_RE.match(stripped_lead):
                flush_paragraph()
                lines.append(line)
                continue

            if stripped_lead.startswith(">"):
                if not para_blockquote:
                    flush_paragraph()
                    para_blockquote = True
                para_lines.append(line)
                continue

            if (para_lines and _LIST_INTERRUPT_RE.match(stripped_lead)) or (
                not para_lines and _LIST_ANY_RE.match(stripped_lead)
            ):
                flush_paragraph()
                para_lines.append(line)
                continue

            para_lines.append(line)
        else:
            # 4+ columns continues an open paragraph; otherwise it is an indented code block.
            if para_lines:
                para_lines.append(line)
            else:
                lines.append(line)

    flush_paragraph()
    return lines, headings


def _visible_lines(page):
    """Lines outside fenced code blocks and HTML comments."""
    lines, _ = _visible_blocks(page)
    return lines


def check_offer(page_path, readme_path):
    """Return (ok, missing): the list of required sections/links not found."""
    missing = []
    try:
        page = Path(page_path).read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError, ValueError) as e:
        return False, [f"cannot read offer page {page_path}: {e}"]
    lines, headings = _visible_blocks(page)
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
