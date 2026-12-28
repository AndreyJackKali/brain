"""Validator for hands/babysit verb kinds, mind command fences, and stdin payloads."""

from __future__ import annotations

import re
import shlex
from typing import Any

MAX_QUEUE_LIMIT = 100
MAX_INJECTION_DAYS = 365

VERB_KINDS: dict[str, str] = {
    "queue": "R",
    "audit": "R",
    "injections": "R",
    "audits": "R",
    "triage": "A",
    "merge": "A",
    "sweep": "J",
}

_REPO_SLUG_RE = re.compile(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$")
_FULL_SHA_RE = re.compile(r"^[0-9a-fA-F]{40}$")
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


def _parse_bounded_int(raw: str, lo: int, hi: int) -> int | None:
    if not isinstance(raw, str) or not raw.strip() or len(raw.strip()) > 9:
        return None
    try:
        val = int(raw.strip(), 10)
    except ValueError:
        return None
    return val if lo <= val <= hi else None


def classify_babysit_verb(verb: str) -> str:
    """Return the documented verb kind (R, A, J) for a hands/babysit verb."""
    if not isinstance(verb, str) or not verb.strip():
        raise ValueError("verb must be a non-empty string")
    key = verb.strip()
    if key not in VERB_KINDS:
        raise ValueError(f"unknown hands/babysit verb: {key!r}")
    return VERB_KINDS[key]


def validate_babysit_command(command: str) -> dict[str, Any]:
    """Validate a mind shell invocation of hands/babysit from the repository root."""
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
    if tokens[0] != "hands/babysit":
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
    if kind == "J":
        return {"ok": False, "reason": "job_only_verb", "verb": verb}
    if any(a in ("--help", "-h") for a in args):
        return {"ok": True, "verb": verb, "args": args, "kind": "R"}

    if verb == "audit":
        if len(args) != 2:
            return {"ok": False, "reason": "invalid_audit_arguments"}
        if not _REPO_SLUG_RE.match(args[0]):
            return {"ok": False, "reason": "invalid_repo_slug"}
        if _parse_bounded_int(args[1], 1, 10_000_000) is None:
            return {"ok": False, "reason": "invalid_pr_number"}
        return {"ok": True, "verb": verb, "args": args, "kind": kind}

    if verb in ("triage", "merge"):
        if args:
            return {"ok": False, "reason": "unexpected_argument"}
        return {"ok": True, "verb": verb, "args": args, "kind": kind}

    i = 0
    while i < len(args):
        tok = args[i]
        if verb == "queue" and (tok == "--repo" or tok.startswith("--repo=")):
            val = tok.split("=", 1)[1] if "=" in tok else (args[i + 1] if i + 1 < len(args) else "")
            if not _REPO_SLUG_RE.match(val):
                return {"ok": False, "reason": "invalid_repo_slug"}
            i += 1 if "=" in tok else 2
            continue
        if verb in ("queue", "injections", "audits") and (tok == "--max" or tok.startswith("--max=")):
            val = tok.split("=", 1)[1] if "=" in tok else (args[i + 1] if i + 1 < len(args) else "")
            if _parse_bounded_int(val, 1, MAX_QUEUE_LIMIT) is None:
                return {"ok": False, "reason": "invalid_max_limit"}
            i += 1 if "=" in tok else 2
            continue
        if verb == "injections" and (tok == "--days" or tok.startswith("--days=")):
            val = tok.split("=", 1)[1] if "=" in tok else (args[i + 1] if i + 1 < len(args) else "")
            if _parse_bounded_int(val, 1, MAX_INJECTION_DAYS) is None:
                return {"ok": False, "reason": "invalid_days_window"}
            i += 1 if "=" in tok else 2
            continue
        return {"ok": False, "reason": "unexpected_argument"}
    return {"ok": True, "verb": verb, "args": args, "kind": kind}


def validate_babysit_payload(verb: str, payload: Any) -> dict[str, Any]:
    """Validate stdin JSON payloads for hands/babysit triage and merge."""
    if verb not in ("triage", "merge"):
        raise ValueError(f"verb does not accept stdin payload: {verb!r}")
    if not isinstance(payload, dict):
        return {"ok": False, "errors": ["payload_must_be_object"]}
    allowed = {"repo", "number"} if verb == "triage" else {"repo", "number", "head_sha"}
    errors: list[str] = []
    if set(payload) - allowed:
        errors.append("unknown_fields")
    repo = payload.get("repo")
    if not isinstance(repo, str) or not _REPO_SLUG_RE.match(repo.strip()):
        errors.append("invalid_repo")
    num = payload.get("number")
    if isinstance(num, bool) or not isinstance(num, int) or not (1 <= num <= 10_000_000):
        errors.append("invalid_number")
    if verb == "merge":
        sha = payload.get("head_sha")
        if not isinstance(sha, str) or not _FULL_SHA_RE.match(sha):
            errors.append("invalid_head_sha")
    return {"ok": not errors, "errors": errors}


def interpret_babysit_exit(exit_code: int, stdout_obj: Any = None) -> dict[str, Any]:
    """Interpret hands/babysit exit codes (0 success, 2 refusal, other error)."""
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
