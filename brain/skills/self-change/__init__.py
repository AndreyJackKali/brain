"""Preflight validator for `brain/skills/self-change` (frozen paths, diff caps, links, and stands_in_for)."""
from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
import fnmatch
import io
import json
import os
from pathlib import Path, PurePosixPath
import re
import sys

REPO_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_FROZEN_LIST = REPO_ROOT / "evals" / "frozen.txt"
MAX_CANDIDATE_FILES = 100
MAX_CANDIDATE_LINES = 3_000
JAILED_PREFIXES = ("brain/", "docs/", "home/")
HAND_NAME_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*\Z")
TOKEN_RE = re.compile(r"^[A-Za-z0-9._:/-]+\Z")

__all__ = [
    "MAX_CANDIDATE_FILES",
    "MAX_CANDIDATE_LINES",
    "StandsInFor",
    "classify_merge_tier",
    "load_frozen_patterns",
    "main",
    "parse_stands_in_for",
    "validate_candidate_tree",
]


@dataclass(frozen=True)
class StandsInFor:
    hand: str
    verb: str
    rule: str
    why: str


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


def _has_unsafe_char(value: str) -> bool:
    for ch in value:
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


def load_frozen_patterns(frozen_file: Path | str | None = None) -> tuple[str, ...]:
    target = DEFAULT_FROZEN_LIST if frozen_file is None else Path(frozen_file)
    lines = target.read_text(encoding="utf-8").splitlines()
    out: list[str] = []
    for raw in lines:
        stripped = raw.strip()
        if not stripped or stripped.startswith("#"):
            continue
        out.append(stripped.lstrip("/"))
    return tuple(out)


def _normalize_rel_path(path: str) -> str:
    if not isinstance(path, str) or not path or _has_unsafe_char(path) or "\\" in path:
        raise ValueError(f"invalid candidate path: {path!r}")
    if path.startswith("/") or path.endswith("/"):
        raise ValueError(f"path must be repo-relative file path: {path!r}")
    pure = PurePosixPath(path)
    parts = pure.parts
    if not parts or any(p in ("", ".", "..", ".git") for p in parts):
        raise ValueError(f"forbidden path segment in: {path!r}")
    return "/".join(parts)


def _glob_to_regex(pattern: str) -> re.Pattern[str]:
    pat = pattern.rstrip("/")
    out: list[str] = ["^"]
    i = 0
    while i < len(pat):
        if pat[i : i + 2] == "**":
            out.append(".*")
            i += 2
        elif pat[i] == "*":
            out.append("[^/]*")
            i += 1
        elif pat[i] == "?":
            out.append("[^/]")
            i += 1
        else:
            out.append(re.escape(pat[i]))
            i += 1
    out.append("(?:$|/.*)")
    return re.compile("".join(out))


def _matches_frozen(norm_path: str, patterns: Sequence[str]) -> str | None:
    for pat in patterns:
        clean = pat.rstrip("/")
        if _glob_to_regex(clean).match(norm_path):
            return pat
        if clean.endswith(".py"):
            pkg_shadow = clean[:-3]
            if norm_path == pkg_shadow or norm_path.startswith(pkg_shadow + "/"):
                return pat
        if fnmatch.fnmatchcase(norm_path, pat):
            return pat
    return None


def classify_merge_tier(path: str, patterns: Sequence[str] | None = None) -> str:
    norm = _normalize_rel_path(path)
    pats = load_frozen_patterns() if patterns is None else patterns
    if _matches_frozen(norm, pats) is not None:
        return "frozen"
    if any(norm.startswith(prefix) for prefix in JAILED_PREFIXES):
        return "self-merge"
    return "operator-approval"


def parse_stands_in_for(line: str) -> StandsInFor:
    if not isinstance(line, str) or _has_unsafe_char(line):
        raise ValueError("invalid stands_in_for text")
    body = line.strip()
    if body.startswith("stands_in_for:"):
        body = body[len("stands_in_for:") :].strip()
    sep = "—" if "—" in body else ("--" if "--" in body else None)
    if sep is None:
        raise ValueError("stands_in_for must include '— why' separator")
    lhs, why = body.split(sep, 1)
    why_clean = why.strip()
    tokens = lhs.strip().split()
    if len(tokens) != 3 or not why_clean:
        raise ValueError("expected '<hand> <verb> <rule> — why'")
    hand_name, verb, rule = tokens
    if not HAND_NAME_RE.fullmatch(hand_name):
        raise ValueError(f"invalid hand name: {hand_name!r}")
    if not TOKEN_RE.fullmatch(verb) or not TOKEN_RE.fullmatch(rule):
        raise ValueError("invalid verb or rule token")
    return StandsInFor(hand=hand_name, verb=verb, rule=rule, why=why_clean)


def validate_candidate_tree(
    repo_dir: Path | str,
    changed_paths: Sequence[str],
    *,
    changed_lines: int = 0,
    patterns: Sequence[str] | None = None,
) -> dict[str, object]:
    if isinstance(changed_lines, bool) or not isinstance(changed_lines, int) or changed_lines < 0:
        raise ValueError("changed_lines must be a non-negative int")
    root = Path(repo_dir)
    if root.is_symlink() or not root.is_dir():
        return {"ok": False, "reasons": ["repo root is missing or symlinked"], "tiers": {}}
    reasons: list[str] = []
    if (root / ".git").exists() or (root / ".git").is_symlink():
        reasons.append("git metadata (.git) must not exist inside repo/")
    if len(changed_paths) > MAX_CANDIDATE_FILES:
        reasons.append(f"too many changed files ({len(changed_paths)} > {MAX_CANDIDATE_FILES})")
    if changed_lines > MAX_CANDIDATE_LINES:
        reasons.append(f"too many changed lines ({changed_lines} > {MAX_CANDIDATE_LINES})")

    pats = load_frozen_patterns() if patterns is None else patterns
    root_real = root.resolve()
    tiers: dict[str, str] = {}
    for raw_path in changed_paths:
        try:
            norm = _normalize_rel_path(raw_path)
        except ValueError as exc:
            reasons.append(str(exc))
            continue
        cur = root
        escaped = False
        for part in norm.split("/"):
            cur = cur / part
            if cur.is_symlink():
                reasons.append(f"symlink refused in candidate tree: {norm}")
                escaped = True
                break
        if not escaped and cur.exists():
            try:
                cur.resolve().relative_to(root_real)
            except ValueError:
                reasons.append(f"path escapes repo root: {norm}")
        tier = classify_merge_tier(norm, pats)
        tiers[norm] = tier
        if tier == "frozen":
            reasons.append(f"frozen path refused: {norm}")
    return {"ok": len(reasons) == 0, "reasons": reasons, "tiers": tiers}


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
    if any(not isinstance(a, str) or _has_unsafe_char(a) for a in raw):
        return 2
    if _stdout_broken(sys.stdout):
        return 1
    saved = sys.stdout
    proxy = _BoundaryStdout(saved)
    sys.stdout = proxy  # type: ignore[assignment]
    try:
        if len(raw) == 2 and raw[0] == "--classify":
            tier = classify_merge_tier(raw[1])
            proxy.write(json.dumps({"path": raw[1], "tier": tier}) + "\n")
            proxy.flush()
            return 1 if tier == "frozen" else 0
        if len(raw) == 2 and raw[0] == "--stands-in-for":
            parsed = parse_stands_in_for(raw[1])
            proxy.write(json.dumps(parsed.__dict__) + "\n")
            proxy.flush()
            return 0
        return 2
    except _StdoutBoundaryError:
        return 1
    except ValueError:
        return 2
    finally:
        sys.stdout = saved
