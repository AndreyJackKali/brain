"""Command preflight checker backed by the live checked lists in `brain/skills/shell/SKILL.md`."""
from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
import io
import json
import os
from pathlib import Path
import re
import shlex
import sys

SKILL_MD = Path(__file__).resolve().parent / "SKILL.md"
_START_MARKER = "<!-- The lists between these markers"
_END_MARKER = "<!-- end of checked lists -->"
_SAFE_CAT_ARG_RE = re.compile(r'^"\$\(cat [A-Za-z0-9._/-]+\)"\Z')
_FORBIDDEN_GIT_FLAGS = ("--exec", "--upload-pack", "--config", "--output")

__all__ = ["ShellPolicy", "check_shell_command", "load_shell_policy", "main"]


@dataclass(frozen=True)
class ShellPolicy:
    allowed_programs: frozenset[str]
    git_subcommands: frozenset[str]
    refused_runners: frozenset[str]
    closed_hands: frozenset[str]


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


def _has_unsafe_char(value: str, *, allow_newline: bool = False) -> bool:
    for ch in value:
        if allow_newline and ch == "\n":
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


def load_shell_policy(skill_md: Path | str | None = None) -> ShellPolicy:
    path = SKILL_MD if skill_md is None else Path(skill_md)
    text = path.read_text(encoding="utf-8")
    start = text.index(_START_MARKER)
    end = text.index(_END_MARKER, start)
    block = text[start:end]

    programs: set[str] = set()
    git_subs: set[str] = set()
    runners: set[str] = set()
    closed: set[str] = set()

    for line in block.splitlines():
        tokens = re.findall(r"`([^`]+)`", line)
        if line.startswith("|") and any(line.startswith(f"| {k} ") for k in ("Read", "Write", "Tools", "Limits")):
            for tok in tokens:
                programs.add(tok.split()[0])
        elif line.startswith("Git subcommands:"):
            git_subs.update(tokens)
        elif line.startswith("Refused package runners:"):
            runners.update(tokens)
        elif line.startswith("Hands closed to your shell:"):
            closed.update(tokens)

    return ShellPolicy(
        allowed_programs=frozenset(programs),
        git_subcommands=frozenset(git_subs),
        refused_runners=frozenset(runners),
        closed_hands=frozenset(closed),
    )


def _scan_unquoted_syntax(command: str) -> list[str]:
    reasons: list[str] = []
    quote: str | None = None
    i = 0
    n = len(command)
    while i < n:
        ch = command[i]
        if quote is None:
            if ch in ("'", '"'):
                if ch == '"':
                    end_q = command.find('"', i + 1)
                    seg = command[i : (end_q + 1 if end_q >= 0 else n)]
                    if "$" in seg and not _SAFE_CAT_ARG_RE.fullmatch(seg):
                        reasons.append("variable or command expansion in double quotes is refused")
                    if "`" in seg:
                        reasons.append("backtick command substitution is refused")
                quote = ch
            elif ch == "`":
                reasons.append("backtick command substitution is refused")
            elif ch == "$":
                reasons.append("shell expansion ($VAR or $(...)) is refused")
            elif ch in ("(", ")", "{", "}"):
                reasons.append("subshells and brace groups are refused")
            elif ch in ("*", "?", "["):
                reasons.append("unquoted glob characters are refused")
            elif ch == "<" and i + 1 < n and command[i + 1] in ("<", "("):
                reasons.append("here-documents and process substitutions are refused")
            elif ch == "&":
                prev_ch = command[i - 1] if i > 0 else ""
                next_ch = command[i + 1] if i + 1 < n else ""
                if prev_ch not in ("&", ">") and next_ch != "&":
                    reasons.append("background execution (&) is refused")
        elif ch == quote:
            quote = None
        i += 1
    if quote is not None:
        reasons.append("unclosed quote in command")
    return reasons


def _split_segments(command: str) -> list[str]:
    normalized = command.replace("2>&1", " ")
    parts: list[str] = []
    cur: list[str] = []
    quote: str | None = None
    i = 0
    while i < len(normalized):
        ch = normalized[i]
        if quote is None:
            if ch in ("'", '"'):
                quote = ch
                cur.append(ch)
            elif normalized[i : i + 2] in ("&&", "||"):
                parts.append("".join(cur).strip())
                cur = []
                i += 2
                continue
            elif ch in (";", "|"):
                parts.append("".join(cur).strip())
                cur = []
            else:
                cur.append(ch)
        else:
            if ch == quote:
                quote = None
            cur.append(ch)
        i += 1
    if cur:
        parts.append("".join(cur).strip())
    return [p for p in parts if p]


def check_shell_command(command: str, policy: ShellPolicy | None = None) -> dict[str, object]:
    if not isinstance(command, str) or not command.strip():
        return {"ok": False, "reasons": ["command must be a non-empty string"], "programs": []}
    if "\n" in command or "\r" in command:
        return {"ok": False, "reasons": ["newlines are refused; run one command per call"], "programs": []}
    if _has_unsafe_char(command):
        return {"ok": False, "reasons": ["control or invisible format characters are refused"], "programs": []}

    pol = load_shell_policy() if policy is None else policy
    reasons = _scan_unquoted_syntax(command)
    seen_programs: list[str] = []

    for seg in _split_segments(command):
        try:
            words = shlex.split(seg, posix=True)
        except ValueError as exc:
            reasons.append(f"shell parse error: {exc}")
            continue
        if not words:
            continue
        if re.match(r"^[A-Za-z_][A-Za-z0-9_]*=", words[0]):
            reasons.append("inline environment assignment (VAR=value) is refused")
            continue
        if words[0] == "timeout" and len(words) >= 3:
            words = words[2:]
        prog = words[0]
        seen_programs.append(prog)

        if prog in pol.refused_runners:
            reasons.append(f"package runner {prog!r} is refused")
            continue
        if prog.startswith("hands/"):
            hand_name = prog.split("/", 1)[1]
            if not hand_name or "/" in hand_name:
                reasons.append(f"invalid hand invocation: {prog}")
            elif hand_name in pol.closed_hands:
                reasons.append(f"hand {prog!r} is closed to shell; use bin/teeny do")
            continue
        if prog == "bin/teeny":
            continue
        if prog not in pol.allowed_programs:
            reasons.append(f"program {prog!r} is not on the shell allowlist")
            continue

        if prog in ("npm", "pnpm", "yarn") and len(words) >= 2 and words[1] in pol.refused_runners:
            reasons.append(f"{prog} subcommand {words[1]!r} is a refused package runner")
        elif prog == "git":
            idx = 1
            bad_git = False
            while idx < len(words) and words[idx].startswith("-"):
                if words[idx] == "-C":
                    idx += 2
                elif words[idx] in ("-c", "--config") or any(words[idx].startswith(f) for f in _FORBIDDEN_GIT_FLAGS):
                    reasons.append(f"git option {words[idx]!r} is refused")
                    bad_git = True
                    break
                else:
                    idx += 1
            if not bad_git:
                if idx >= len(words) or words[idx] not in pol.git_subcommands:
                    sub = words[idx] if idx < len(words) else "<missing>"
                    reasons.append(f"git subcommand {sub!r} is not allowed")
                elif any(a == "-c" or any(a.startswith(f) for f in _FORBIDDEN_GIT_FLAGS) for a in words[idx + 1 :]):
                    reasons.append("dangerous git option in arguments is refused")
        elif prog == "find" and any(a in ("-exec", "-execdir", "-delete") or a.startswith("-fprint") for a in words[1:]):
            reasons.append("find -exec/-delete/-fprint options are refused")
        elif prog == "sort" and any(a == "-o" or a.startswith("-o") for a in words[1:]):
            reasons.append("sort -o is refused")
        elif prog == "jq" and any(a in ("-f", "-L", "--from-file") for a in words[1:]):
            reasons.append("jq -f/-L options are refused")

    dedup_reasons = list(dict.fromkeys(reasons))
    return {"ok": len(dedup_reasons) == 0, "reasons": dedup_reasons, "programs": seen_programs}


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
        if len(raw) == 2 and raw[0] == "--check":
            res = check_shell_command(raw[1])
            proxy.write(json.dumps(res) + "\n")
            proxy.flush()
            return 0 if res["ok"] else 1
        return 2
    except _StdoutBoundaryError:
        return 1
    finally:
        sys.stdout = saved
