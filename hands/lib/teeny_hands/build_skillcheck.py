"""Validator for hands/build verb kinds, mind command fences, and frozen output shapes."""

from __future__ import annotations

import re
import shlex
from typing import Any

MAX_JOBS_LIMIT = 500
BUILD_JOB_STATUSES = frozenset({"claimed", "ok", "failed", "shipped", "gave_up"})

VERB_KINDS: dict[str, str] = {
    "jobs": "R",
    "frozen": "R",
    "self-sync": "J",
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


def classify_build_verb(verb: str) -> str:
    """Return the documented verb kind (R, J) for a hands/build verb."""
    if not isinstance(verb, str) or not verb.strip():
        raise ValueError("verb must be a non-empty string")
    key = verb.strip()
    if key not in VERB_KINDS:
        raise ValueError(f"unknown hands/build verb: {key!r}")
    return VERB_KINDS[key]


def validate_build_command(command: str) -> dict[str, Any]:
    """Validate a mind shell invocation of hands/build from the repository root."""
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
    if tokens[0] != "hands/build":
        return {"ok": False, "reason": "must_run_from_repo_root"}
    if len(tokens) < 2 or not tokens[1].strip():
        return {"ok": False, "reason": "missing_verb"}
    verb = tokens[1].strip()
    flags = tokens[2:]
    for arg in tokens[1:]:
        if _SECRET_FLAG_RE.match(arg):
            return {"ok": False, "reason": "secret_argument_forbidden"}
    if verb in ("--help", "-h"):
        return {"ok": True, "verb": verb, "flags": flags, "kind": "R"}
    if verb not in VERB_KINDS:
        return {"ok": False, "reason": "unknown_verb"}
    kind = VERB_KINDS[verb]
    if kind == "J":
        return {"ok": False, "reason": "job_only_verb", "verb": verb}
    if any(f in ("--help", "-h") for f in flags):
        return {"ok": True, "verb": verb, "flags": flags, "kind": "R"}

    if verb == "frozen":
        if flags:
            return {"ok": False, "reason": "unexpected_argument"}
        return {"ok": True, "verb": verb, "flags": flags, "kind": kind}

    i = 0
    while i < len(flags):
        tok = flags[i]
        if tok == "--status" or tok.startswith("--status="):
            val = tok.split("=", 1)[1] if "=" in tok else (flags[i + 1] if i + 1 < len(flags) else "")
            if val not in BUILD_JOB_STATUSES:
                return {"ok": False, "reason": "invalid_job_status"}
            i += 1 if "=" in tok else 2
            continue
        if tok == "--limit" or tok.startswith("--limit="):
            raw = tok.split("=", 1)[1] if "=" in tok else (flags[i + 1] if i + 1 < len(flags) else "")
            if not raw or len(raw) > 6:
                return {"ok": False, "reason": "invalid_limit"}
            try:
                limit = int(raw, 10)
            except ValueError:
                return {"ok": False, "reason": "invalid_limit"}
            if not 1 <= limit <= MAX_JOBS_LIMIT:
                return {"ok": False, "reason": "invalid_limit"}
            i += 1 if "=" in tok else 2
            continue
        return {"ok": False, "reason": "unexpected_argument"}
    return {"ok": True, "verb": verb, "flags": flags, "kind": kind}


def validate_frozen_report(report: Any) -> dict[str, Any]:
    """Validate the JSON payload returned by hands/build frozen."""
    if not isinstance(report, dict):
        return {"ok": False, "errors": ["report_must_be_object"]}
    errors: list[str] = []
    patterns = report.get("patterns")
    if not isinstance(patterns, list) or not patterns or not all(isinstance(p, str) and p.strip() for p in patterns):
        errors.append("invalid_patterns")
    often = report.get("often_wanted")
    if not isinstance(often, list) or not all(isinstance(item, dict) for item in often):
        errors.append("invalid_often_wanted")
    return {"ok": not errors, "errors": errors, "pattern_count": len(patterns) if isinstance(patterns, list) else 0}


def interpret_build_exit(exit_code: int, stdout_obj: Any = None) -> dict[str, Any]:
    """Interpret hands/build exit output (0 success, 2 refusal, other error)."""
    if isinstance(exit_code, bool) or not isinstance(exit_code, int):
        raise TypeError("exit_code must be an integer")
    body = stdout_obj if isinstance(stdout_obj, dict) else {}
    if exit_code == 0:
        return {"outcome": "ok", "retry_unchanged": False, "rule": None, "reason": None}
    if exit_code == 2:
        msg = body.get("refused") if isinstance(body.get("refused"), str) else body.get("reason")
        return {
            "outcome": "refused",
            "retry_unchanged": False,
            "rule": body.get("rule") if isinstance(body.get("rule"), str) else None,
            "reason": msg if isinstance(msg, str) else None,
        }
    return {
        "outcome": "error",
        "retry_unchanged": False,
        "rule": None,
        "reason": body.get("error") if isinstance(body.get("error"), str) else None,
    }
