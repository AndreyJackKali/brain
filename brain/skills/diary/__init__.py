"""Validator for `brain/skills/diary` (`mind/` containment, 20-file/2000-line caps, and secret scan)."""
from __future__ import annotations

from collections.abc import Mapping, Sequence
import io
import json
import os
from pathlib import Path, PurePosixPath
import re
import sys

MAX_DIARY_FILES = 20
MAX_DIARY_LINES = 2_000
CODE_OWNED_TOP_LEVEL = frozenset({"receipts", "stats", "wallet", "memory", "days", "self"})
_SECRET_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("github-token", re.compile(r"\b(?:ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9]{20,}\b|\bgithub_pat_[A-Za-z0-9_]{25,}\b")),
    ("api-key", re.compile(r"\bsk-(?:proj-|ant-)?[A-Za-z0-9_-]{20,}\b")),
    ("aws-access-key", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    ("private-key-pem", re.compile(r"-----BEGIN [A-Z0-9 ]*PRIVATE KEY-----")),
    ("bearer-secret", re.compile(r"(?i)\bAuthorization:\s*Bearer\s+[A-Za-z0-9._~+/=-]{16,}")),
)

__all__ = [
    "CODE_OWNED_TOP_LEVEL",
    "MAX_DIARY_FILES",
    "MAX_DIARY_LINES",
    "looks_like_secret",
    "main",
    "validate_diary_commit_message",
    "validate_diary_workdir",
]


class _StdoutBoundaryError(Exception):
    """Raised when writing or flushing sys.stdout fails."""


class _BoundaryStdout:
    def __init__(self, stream: object) -> None:
        self._stream = stream

    def write(self, data: str) -> int:
        try:
            return self._stream.write(data)  # type: ignore[attr-defined]
        except (BrokenPipeError, OSError, UnicodeEncodeError, ValueError) as exc:
            raise _StdoutBoundaryError from exc

    def flush(self) -> None:
        try:
            self._stream.flush()  # type: ignore[attr-defined]
        except (BrokenPipeError, OSError, UnicodeEncodeError, ValueError) as exc:
            raise _StdoutBoundaryError from exc

    def __getattr__(self, name: str) -> object:
        return getattr(self._stream, name)


def _has_unsafe_char(value: str, *, allow_whitespace: bool = False) -> bool:
    for ch in value:
        if allow_whitespace and ch in ("\n", "\t"):
            continue
        code = ord(ch)
        if (
            code <= 0x1F
            or 0x7F <= code <= 0x9F
            or 0x200B <= code <= 0x200F
            or 0x202A <= code <= 0x202E
            or 0x2060 <= code <= 0x2069
            or code == 0xFEFF
            or 0xD800 <= code <= 0xDFFF
        ):
            return True
    return False


def looks_like_secret(text: str) -> tuple[str, ...]:
    if not isinstance(text, str):
        return ("non-string-text",)
    hits: list[str] = []
    for label, pattern in _SECRET_PATTERNS:
        if pattern.search(text):
            hits.append(label)
    return tuple(hits)


def validate_diary_commit_message(message: str) -> list[str]:
    if not isinstance(message, str) or not message.strip():
        return ["commit message must be non-empty"]
    reasons: list[str] = []
    if _has_unsafe_char(message):
        reasons.append("commit message contains control or invisible format characters")
    if len(message.strip()) > 200:
        reasons.append("commit message exceeds 200 characters")
    if looks_like_secret(message):
        reasons.append("commit message contains secret-like material")
    return reasons


def _count_lines(text: str) -> int:
    if not text:
        return 0
    return text.count("\n") + (0 if text.endswith("\n") else 1)


def validate_diary_workdir(
    diary_dir: Path | str,
    *,
    changed_paths: Sequence[str] | None = None,
    message: str | None = None,
) -> dict[str, object]:
    root = Path(diary_dir)
    if root.is_symlink() or not root.is_dir():
        return {"ok": False, "reasons": ["diary root does not exist or is a symlink"], "files": 0, "lines": 0}

    reasons: list[str] = []
    if message is not None:
        reasons.extend(validate_diary_commit_message(message))
    if (root / ".git").exists() or (root / ".git").is_symlink():
        reasons.append("git directory (.git) must not exist in diary/")

    root_real = root.resolve()
    for dirpath, dirnames, filenames in os.walk(root, followlinks=False):
        cur = Path(dirpath)
        for d in list(dirnames):
            dp = cur / d
            if d == ".git":
                reasons.append("git directory (.git) must not exist in diary/")
                dirnames.remove(d)
            elif dp.is_symlink():
                reasons.append(f"symlink directory refused in diary/: {dp.relative_to(root).as_posix()}")
                dirnames.remove(d)
        for fn in filenames:
            fp = cur / fn
            if fp.is_symlink():
                reasons.append(f"symlink file refused in diary/: {fp.relative_to(root).as_posix()}")

    if changed_paths is None:
        mind_dir = root / "mind"
        rel_list = (
            sorted(p.relative_to(root).as_posix() for p in mind_dir.rglob("*") if p.is_file() and not p.is_symlink())
            if mind_dir.is_dir() and not mind_dir.is_symlink()
            else []
        )
    else:
        rel_list = list(changed_paths)

    total_files = 0
    total_lines = 0
    for raw_rel in rel_list:
        if not isinstance(raw_rel, str) or not raw_rel or "\\" in raw_rel or raw_rel.startswith("/") or _has_unsafe_char(raw_rel):
            reasons.append(f"invalid diary path: {raw_rel!r}")
            continue
        parts = PurePosixPath(raw_rel).parts
        if any(p in ("", ".", "..", ".git") for p in parts):
            reasons.append(f"forbidden segment in diary path: {raw_rel}")
            continue
        if parts[0] != "mind" or len(parts) < 2:
            owner_note = " (code-owned path)" if parts[0] in CODE_OWNED_TOP_LEVEL else ""
            reasons.append(f"diary writes are restricted to mind/{owner_note}: {raw_rel}")
            continue

        full = root.joinpath(*parts)
        if full.is_symlink() or not full.is_file():
            reasons.append(f"missing or symlinked diary file: {raw_rel}")
            continue
        try:
            full.resolve().relative_to(root_real)
        except ValueError:
            reasons.append(f"diary file escapes root: {raw_rel}")
            continue

        raw_bytes = full.read_bytes()
        if b"\x00" in raw_bytes:
            reasons.append(f"binary file refused in diary: {raw_rel}")
            continue
        try:
            content = raw_bytes.decode("utf-8")
        except UnicodeDecodeError:
            reasons.append(f"non-utf8 file refused in diary: {raw_rel}")
            continue
        if _has_unsafe_char(content, allow_whitespace=True):
            reasons.append(f"control or bidi format character refused in: {raw_rel}")
        secret_hits = looks_like_secret(content)
        if secret_hits:
            reasons.append(f"secret-like content ({', '.join(secret_hits)}) refused in: {raw_rel}")

        total_files += 1
        total_lines += _count_lines(content)

    if total_files > MAX_DIARY_FILES:
        reasons.append(f"too many diary files ({total_files} > {MAX_DIARY_FILES})")
    if total_lines > MAX_DIARY_LINES:
        reasons.append(f"too many diary lines ({total_lines} > {MAX_DIARY_LINES})")

    dedup = list(dict.fromkeys(reasons))
    return {"ok": len(dedup) == 0, "reasons": dedup, "files": total_files, "lines": total_lines}


def _stdout_broken(stream: object) -> bool:
    if stream is None:
        return True
    try:
        if bool(getattr(stream, "closed", False)):
            return True
    except ValueError:
        return True
    if isinstance(stream, io.TextIOWrapper):
        try:
            _ = stream.buffer
        except ValueError:
            return True
    try:
        fd = stream.fileno()  # type: ignore[attr-defined]
    except (AttributeError, io.UnsupportedOperation):
        return not callable(getattr(stream, "write", None))
    except (OSError, ValueError):
        return True
    if not isinstance(fd, int) or isinstance(fd, bool) or fd < 0:
        return True
    try:
        os.fstat(fd)
    except OSError:
        return True
    return False


def main(argv: Sequence[str] | None = None) -> int:
    raw = sys.argv[1:] if argv is None else argv
    if isinstance(raw, (str, bytes, bytearray, memoryview, range, Mapping)) or not isinstance(raw, Sequence):
        return 2
    if any(not isinstance(a, str) for a in raw):
        return 2
    if _stdout_broken(sys.stdout):
        return 1
    saved = sys.stdout
    proxy = _BoundaryStdout(saved)
    sys.stdout = proxy  # type: ignore[assignment]
    try:
        if len(raw) in (2, 4) and raw[0] == "--validate-dir":
            msg = raw[3] if len(raw) == 4 and raw[2] == "--message" else None
            if len(raw) == 4 and raw[2] != "--message":
                return 2
            res = validate_diary_workdir(raw[1], message=msg)
            proxy.write(json.dumps(res) + "\n")
            proxy.flush()
            return 0 if res["ok"] else 1
        return 2
    except _StdoutBoundaryError:
        return 1
    finally:
        sys.stdout = saved
