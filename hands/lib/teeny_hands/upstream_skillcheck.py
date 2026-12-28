"""Verb classifier, command validator, and pin-proposal payload validator for hands/upstream."""

from __future__ import annotations

import re
import shlex
from typing import Any

MAX_CHANGELOG_LINES = 40
MAX_CHANGELOG_LINE_CHARS = 300
MAX_WHY_CHARS = 1500
OPENCLAW_VERSION_RE = re.compile(r"\d{4}\.\d{1,2}\.\d{1,3}")

VERB_KINDS: dict[str, str] = {
    "releases": "R",
    "propose": "A",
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


def classify_upstream_verb(verb: str) -> str:
    """Return the documented verb kind (R, A) for a hands/upstream verb."""
    if not isinstance(verb, str) or not verb.strip():
        raise ValueError("verb must be a non-empty string")
    key = verb.strip()
    if key not in VERB_KINDS:
        raise ValueError(f"unknown hands/upstream verb: {key!r}")
    return VERB_KINDS[key]


def is_valid_openclaw_version(version: Any) -> bool:
    """Match hands/lib/teeny_hands/upstream/cli.py VERSION.fullmatch."""
    return isinstance(version, str) and OPENCLAW_VERSION_RE.fullmatch(version) is not None


def compare_openclaw_versions(a: str, b: str) -> int:
    """Compare two validated openclaw YYYY.M.D versions (-1, 0, +1)."""
    if not is_valid_openclaw_version(a) or not is_valid_openclaw_version(b):
        raise ValueError("invalid openclaw version")
    ka = tuple(int(p) for p in a.split("."))
    kb = tuple(int(p) for p in b.split("."))
    return (ka > kb) - (ka < kb)


def validate_upstream_command(command: str) -> dict[str, Any]:
    """Validate a mind shell invocation of hands/upstream from the repository root."""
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
    if tokens[0] != "hands/upstream":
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
    if args:
        return {"ok": False, "reason": "unexpected_argument"}
    return {"ok": True, "verb": verb, "args": args, "kind": VERB_KINDS[verb]}


def validate_upstream_propose_payload(payload: Any) -> dict[str, Any]:
    """Validate stdin JSON payload {version, why} for hands/upstream propose."""
    if not isinstance(payload, dict):
        return {"ok": False, "errors": ["payload_must_be_object"]}
    errors: list[str] = []
    if set(payload) - {"version", "why"}:
        errors.append("unknown_fields")
    if not is_valid_openclaw_version(payload.get("version")):
        errors.append("invalid_version")
    why = payload.get("why")
    if not isinstance(why, str) or not why.strip() or len(why) > MAX_WHY_CHARS:
        errors.append("invalid_why")
    return {"ok": not errors, "errors": errors}


def validate_upstream_releases_report(report: Any) -> dict[str, Any]:
    """Validate the JSON report returned by hands/upstream releases."""
    if not isinstance(report, dict):
        return {"ok": False, "errors": ["report_must_be_object"]}
    errors: list[str] = []
    if not is_valid_openclaw_version(report.get("pin")):
        errors.append("invalid_pin")
    if not is_valid_openclaw_version(report.get("latest")):
        errors.append("invalid_latest")
    if not isinstance(report.get("newer"), bool):
        errors.append("invalid_newer")
    if "changelog" in report:
        cl = report["changelog"]
        if (
            not isinstance(cl, list)
            or len(cl) > MAX_CHANGELOG_LINES
            or not all(isinstance(line, str) and len(line) <= MAX_CHANGELOG_LINE_CHARS for line in cl)
        ):
            errors.append("invalid_changelog")
    return {"ok": not errors, "errors": errors}
