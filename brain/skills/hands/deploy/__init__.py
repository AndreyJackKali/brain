"""Validator for hands/deploy verb kinds, operator command fences, and static site folders."""

from __future__ import annotations

import re
import shlex
from typing import Any, Iterable

MAX_DEPLOY_LIST = 100
SITE_FOLDERS = ("site", "public", "dist", "docs")
DEFAULT_DEPLOY_ROOT = "state/sites/"

VERB_KINDS: dict[str, str] = {
    "publish": "A",
    "list": "R",
    "unpublish": "O",
}

_JOB_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,63}$")
_ENV_ASSIGN_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*=")
_SECRET_FLAG_RE = re.compile(r"^--(?:api[-_]?key|secret|token|password|private[-_]?key)(?:=|$)", re.IGNORECASE)


def _scan_single_shell_command(command: str) -> str | None:
    """Reject unquoted separators, active substitutions, subshells, and redirections."""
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
        if ch in (";", "|", "&", "\n"):
            return "chained_command_forbidden"
        if ch in ("`", "(", ")", "<", ">", "{", "}") or (ch == "$" and i + 1 < n and command[i + 1] == "("):
            return "unsupported_shell_syntax"
        i += 1
    if quote is not None:
        return "malformed_shell_quoting"
    return None


def classify_deploy_verb(verb: str) -> str:
    """Return the documented verb kind (A, R, O) for a hands/deploy verb."""
    if not isinstance(verb, str) or not verb.strip():
        raise ValueError("verb must be a non-empty string")
    key = verb.strip()
    if key not in VERB_KINDS:
        raise ValueError(f"unknown hands/deploy verb: {key!r}")
    return VERB_KINDS[key]


def validate_deploy_command(command: str) -> dict[str, Any]:
    """Validate a mind shell invocation of hands/deploy from the repository root."""
    if not isinstance(command, str) or not command.strip():
        return {"ok": False, "reason": "empty_command"}
    syntax_err = _scan_single_shell_command(command.strip())
    if syntax_err is not None:
        return {"ok": False, "reason": syntax_err}
    try:
        tokens = shlex.split(command.strip(), posix=True)
    except ValueError:
        return {"ok": False, "reason": "malformed_shell_quoting"}
    if not tokens:
        return {"ok": False, "reason": "empty_command"}
    if _ENV_ASSIGN_RE.match(tokens[0]):
        return {"ok": False, "reason": "env_override_forbidden"}
    if tokens[0] != "hands/deploy":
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
    kind = VERB_KINDS[verb]
    if kind == "O":
        return {"ok": False, "reason": "operator_only_verb", "verb": verb}
    if any(a in ("--help", "-h") for a in args):
        return {"ok": True, "verb": verb, "args": args, "kind": "R"}

    if verb == "publish":
        if len(args) != 1 or not _JOB_ID_RE.match(args[0]):
            return {"ok": False, "reason": "invalid_publish_job"}
        return {"ok": True, "verb": verb, "args": args, "kind": kind, "job": args[0]}

    i = 0
    while i < len(args):
        tok = args[i]
        if tok == "--max" or tok.startswith("--max="):
            raw = tok.split("=", 1)[1] if "=" in tok else (args[i + 1] if i + 1 < len(args) else "")
            if not raw or len(raw) > 6:
                return {"ok": False, "reason": "invalid_max_limit"}
            try:
                limit = int(raw, 10)
            except ValueError:
                return {"ok": False, "reason": "invalid_max_limit"}
            if not 1 <= limit <= MAX_DEPLOY_LIST:
                return {"ok": False, "reason": "invalid_max_limit"}
            i += 1 if "=" in tok else 2
            continue
        return {"ok": False, "reason": "unexpected_argument"}
    return {"ok": True, "verb": verb, "args": args, "kind": kind}


def resolve_publish_folder(present_entries: Iterable[str]) -> str | None:
    """Return the first static folderhands/deploy publish selects: site, public, dist, or docs."""
    normalized = {
        entry.strip().rstrip("/")
        for entry in present_entries
        if isinstance(entry, str) and entry.strip()
    }
    for candidate in SITE_FOLDERS:
        if candidate in normalized:
            return candidate
    return None


def interpret_deploy_exit(exit_code: int, stdout_obj: Any = None) -> dict[str, Any]:
    """Interpret hands/deploy JSON exit codes (0 success, 2 refusal, other error)."""
    if isinstance(exit_code, bool) or not isinstance(exit_code, int):
        raise TypeError("exit_code must be an integer")
    body = stdout_obj if isinstance(stdout_obj, dict) else {}
    if exit_code == 0:
        url = body.get("url") if isinstance(body.get("url"), str) else None
        return {"outcome": "ok", "retry_unchanged": False, "url": url, "rule": None, "reason": None}
    if exit_code == 2:
        msg = body.get("refused") if isinstance(body.get("refused"), str) else body.get("reason")
        return {
            "outcome": "refused",
            "retry_unchanged": False,
            "url": None,
            "rule": body.get("rule") if isinstance(body.get("rule"), str) else None,
            "reason": msg if isinstance(msg, str) else None,
        }
    return {
        "outcome": "error",
        "retry_unchanged": False,
        "url": None,
        "rule": None,
        "reason": body.get("error") if isinstance(body.get("error"), str) else None,
    }
