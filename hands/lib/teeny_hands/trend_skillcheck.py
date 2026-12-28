"""Read-only verb classifier, flag bounds validator, and failure interpreter for hands/trend."""

from __future__ import annotations

import re
import shlex
from typing import Any

MAX_TOP_LIMIT = 30
MAX_TOP_LEADING = 10
MAX_TOP_POSTS = 10
MAX_STORY_SOURCES = 50
TREND_FAILURE_REASONS = frozenset({"missing", "timeout", "rate_limited", "failed", "bad_json", "empty"})

VERB_KINDS: dict[str, str] = {
    "top": "R",
    "story": "R",
}

_ENV_ASSIGN_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*=")
_SECRET_FLAG_RE = re.compile(r"^--(?:api[-_]?key|secret|token|password|private[-_]?key)(?:=|$)", re.IGNORECASE)


def _strip_shell_continuations(command: str) -> str:
    """Remove unquoted and double-quoted backslash-newline continuations, preserving single quotes."""
    out: list[str] = []
    quote: str | None = None
    i = 0
    n = len(command)
    while i < n:
        ch = command[i]
        if quote == "'":
            out.append(ch)
            if ch == "'":
                quote = None
            i += 1
            continue
        if ch == "\\" and i + 1 < n:
            if command[i + 1] == "\n":
                i += 2
                continue
            out.append(command[i : i + 2])
            i += 2
            continue
        if quote is None and ch in ("'", '"'):
            quote = ch
        elif quote == '"' and ch == '"':
            quote = None
        out.append(ch)
        i += 1
    return "".join(out)


def _scan_single_shell_command(command: str) -> str | None:
    """Reject unquoted separators, shell comments, active substitutions, subshells, and redirections."""
    quote: str | None = None
    i = 0
    n = len(command)
    while i < n:
        ch = command[i]
        if quote == "'":
            if ch == "'":
                quote = None
            i += 1
            continue
        if quote == '"':
            if ch == "\\":
                if i + 1 >= n:
                    return "malformed_shell_quoting"
                i += 2
                continue
            if ch == "`" or (ch == "$" and i + 1 < n and command[i + 1] == "("):
                return "unsupported_shell_syntax"
            if ch == '"':
                quote = None
            i += 1
            continue
        if ch == "\\":
            if i + 1 >= n:
                return "malformed_shell_quoting"
            i += 2
            continue
        if ch in ("'", '"'):
            quote = ch
            i += 1
            continue
        if ch == "#" and (i == 0 or command[i - 1].isspace()):
            return "unsupported_shell_syntax"
        if ch in (";", "|", "&", "\n"):
            return "chained_command_forbidden"
        if ch in ("`", "(", ")", "<", ">", "{", "}") or (ch == "$" and i + 1 < n and command[i + 1] == "("):
            return "unsupported_shell_syntax"
        i += 1
    if quote is not None:
        return "malformed_shell_quoting"
    return None


def _parse_bounded_int(raw: str, lo: int, hi: int) -> int | None:
    if not isinstance(raw, str) or not raw.strip() or len(raw.strip()) > 12:
        return None
    try:
        val = int(raw.strip(), 10)
    except ValueError:
        return None
    return val if lo <= val <= hi else None


def classify_trend_verb(verb: str) -> str:
    """Return the documented verb kind (R) for a hands/trend verb."""
    if not isinstance(verb, str) or not verb.strip():
        raise ValueError("verb must be a non-empty string")
    key = verb.strip()
    if key not in VERB_KINDS:
        raise ValueError(f"unknown hands/trend verb: {key!r}")
    return VERB_KINDS[key]


def validate_trend_command(command: str) -> dict[str, Any]:
    """Validate a mind shell invocation of hands/trend against CLI bounds."""
    if not isinstance(command, str) or not command.strip():
        return {"ok": False, "reason": "empty_command"}
    normalized = _strip_shell_continuations(command).strip()
    if not normalized:
        return {"ok": False, "reason": "empty_command"}
    syntax_err = _scan_single_shell_command(normalized)
    if syntax_err is not None:
        return {"ok": False, "reason": syntax_err}
    try:
        tokens = shlex.split(normalized, posix=True)
    except ValueError:
        return {"ok": False, "reason": "malformed_shell_quoting"}
    if not tokens:
        return {"ok": False, "reason": "empty_command"}
    if _ENV_ASSIGN_RE.match(tokens[0]):
        return {"ok": False, "reason": "env_override_forbidden"}
    if tokens[0] != "hands/trend":
        return {"ok": False, "reason": "must_run_from_repo_root"}
    if len(tokens) < 2 or not tokens[1].strip():
        return {"ok": False, "reason": "missing_verb"}
    verb = tokens[1].strip()
    args = tokens[2:]
    for arg in tokens[1:]:
        if _SECRET_FLAG_RE.match(arg):
            return {"ok": False, "reason": "secret_argument_forbidden"}
    if verb in ("--help", "-h"):
        return {"ok": True, "verb": verb, "args": args, "kind": "R"}
    if verb not in VERB_KINDS:
        return {"ok": False, "reason": "unknown_verb"}
    if any(a in ("--help", "-h") for a in args):
        return {"ok": True, "verb": verb, "args": args, "kind": "R"}

    if verb == "top":
        i = 0
        while i < len(args):
            tok = args[i]
            if tok == "--fresh":
                i += 1
                continue
            if tok == "--slot" or tok.startswith("--slot="):
                val = tok.split("=", 1)[1] if "=" in tok else (args[i + 1] if i + 1 < len(args) else "")
                if not val.strip():
                    return {"ok": False, "reason": "invalid_slot"}
                i += 1 if "=" in tok else 2
                continue
            for flag, lo, hi, err in (
                ("--limit", 1, MAX_TOP_LIMIT, "invalid_limit"),
                ("--leading", 0, MAX_TOP_LEADING, "invalid_leading"),
                ("--posts", 1, MAX_TOP_POSTS, "invalid_posts"),
            ):
                if tok == flag or tok.startswith(flag + "="):
                    val = tok.split("=", 1)[1] if "=" in tok else (args[i + 1] if i + 1 < len(args) else "")
                    if _parse_bounded_int(val, lo, hi) is None:
                        return {"ok": False, "reason": err}
                    i += 1 if "=" in tok else 2
                    break
            else:
                return {"ok": False, "reason": "unexpected_argument"}
        return {"ok": True, "verb": verb, "args": args, "kind": "R"}

    # story CLUSTER_ID [--max 1..50]
    cluster: str | None = None
    i = 0
    while i < len(args):
        tok = args[i]
        if tok == "--max" or tok.startswith("--max="):
            val = tok.split("=", 1)[1] if "=" in tok else (args[i + 1] if i + 1 < len(args) else "")
            if _parse_bounded_int(val, 1, MAX_STORY_SOURCES) is None:
                return {"ok": False, "reason": "invalid_max_limit"}
            i += 1 if "=" in tok else 2
            continue
        if tok.startswith("-"):
            return {"ok": False, "reason": "unexpected_argument"}
        if cluster is not None:
            return {"ok": False, "reason": "unexpected_argument"}
        cluster = tok
        i += 1
    if not cluster or not cluster.strip():
        return {"ok": False, "reason": "missing_cluster_id"}
    return {"ok": True, "verb": verb, "args": args, "kind": "R", "cluster": cluster}


def interpret_trend_exit(exit_code: int, stdout_obj: Any = None) -> dict[str, Any]:
    """Interpret hands/trend exit output, classifying Digg failure reasons."""
    if isinstance(exit_code, bool) or not isinstance(exit_code, int):
        raise TypeError("exit_code must be an integer")
    body = stdout_obj if isinstance(stdout_obj, dict) else {}
    if exit_code == 0 and body.get("ok") is not False:
        return {"outcome": "ok", "transient": False, "reason": None}
    reason = body.get("reason") if isinstance(body.get("reason"), str) else None
    transient = reason in ("timeout", "rate_limited")
    return {
        "outcome": "refused" if exit_code == 2 else "error",
        "transient": transient,
        "reason": reason if reason in TREND_FAILURE_REASONS or reason is not None else None,
    }
