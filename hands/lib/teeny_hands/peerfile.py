"""A brain-owned peers file: one name a line, `#` starts a comment (the rest
of the line is a note, such as a `# community` tag). Teeny may edit these
files (they are under brain/, not frozen). Read by hands/moltbook
(`brain/moltbook-peers.txt`) and hands/x (`brain/x-peers.txt`), each with its
own idea of what a valid name is.
"""

from __future__ import annotations

from pathlib import Path
from typing import Callable

from . import hand


def _safe_peer_path(root: Path, relative: str) -> Path | None:
    if not isinstance(relative, str) or not relative.strip() or "\x00" in relative:
        return None
    rel = Path(relative)
    if rel.is_absolute() or ".." in rel.parts:
        return None
    cur = root
    for part in rel.parts:
        cur = cur / part
        if cur.is_symlink():
            return None
    try:
        resolved_root = root.resolve()
        resolved_target = cur.resolve()
    except OSError:
        return None
    if resolved_target == resolved_root or not resolved_target.is_relative_to(resolved_root):
        return None
    return cur


def _scrub_skipped(text: str) -> str:
    cleaned = "".join(
        ch if ch.isprintable() and not (0xD800 <= ord(ch) <= 0xDFFF) else "?"
        for ch in text
    )
    return cleaned[:60]


def names(relative: str, parse: Callable[[str], str]) -> tuple[list[str], list[str]]:
    """The file's names, in order and once each (compared without case), and
    the lines that are not names (left out, and said so). `parse` turns a
    line into a name or raises `hand.HandError`. No file is no peers."""
    path = _safe_peer_path(hand.root(), relative)
    if path is None:
        return [], []
    try:
        if not path.is_file():
            return [], []
        raw = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return [], []
    lines = raw.lstrip("\ufeff").splitlines()
    kept: list[str] = []
    seen: set[str] = set()
    skipped: list[str] = []
    for line in lines:
        text = line.split("#", 1)[0].strip()
        if not text:
            continue
        try:
            name = parse(text)
        except hand.HandError:
            skipped.append(_scrub_skipped(text))
            continue
        if name.lower() not in seen:
            seen.add(name.lower())
            kept.append(name)
    return kept, skipped
