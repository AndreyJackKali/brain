"""Reference verb classifier, mind exec-fence guard, and payload validator for hands/rent."""

from __future__ import annotations

import math
import re
import shlex
from typing import Any

MAX_HUMANS_LIMIT = 50
RENT_JOB_STATUSES = frozenset({
    "rehearsed", "posting", "draft", "posted", "hired", "submitted",
    "paying", "paid", "rejected", "cancelled", "failed", "in_doubt",
})
RENT_CANCEL_REASONS = frozenset({
    "not_enough_applicants", "applicants_not_fit", "task_no_longer_needed",
    "budget_timing_requirements_changed", "other",
})
RENT_RESOLVE_OUTCOMES = frozenset({"paid", "submitted"})
RENT_REVIEW_VERDICTS = frozenset({"approve", "redo", "reject"})

VERB_KINDS: dict[str, str] = {
    "post": "A",
    "accept": "A",
    "review": "A",
    "message": "A",
    "poll": "J",
    "status": "R",
    "list": "R",
    "get": "R",
    "humans": "R",
    "resolve": "O",
    "cancel": "O",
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


def classify_rent_verb(verb: str) -> str:
    """Return the documented verb kind (R, A, J, O) for a hands/rent verb."""
    if not isinstance(verb, str) or not verb.strip():
        raise ValueError("verb must be a non-empty string")
    key = verb.strip()
    if key not in VERB_KINDS:
        raise ValueError(f"unknown hands/rent verb: {key!r}")
    return VERB_KINDS[key]


def validate_rent_command(command: str, *, caller: str = "mind") -> dict[str, Any]:
    """Validate a shell invocation of hands/rent against the mind exec fence and CLI flags."""
    if caller not in ("mind", "job", "operator"):
        raise ValueError(f"unknown caller: {caller!r}")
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
    if tokens[0] != "hands/rent":
        return {"ok": False, "reason": "must_run_from_repo_root"}
    for arg in tokens[1:]:
        if _SECRET_FLAG_RE.match(arg):
            return {"ok": False, "reason": "secret_argument_forbidden"}
    if caller == "mind":
        return {"ok": False, "reason": "exec_denied_hand"}
    if len(tokens) < 2 or not tokens[1].strip():
        return {"ok": False, "reason": "missing_verb"}
    verb = tokens[1].strip()
    args = tokens[2:]
    if verb in ("--help", "-h"):
        return {"ok": True, "verb": verb, "args": args, "kind": "R"}
    if verb not in VERB_KINDS:
        return {"ok": False, "reason": "unknown_verb"}
    kind = VERB_KINDS[verb]
    if kind == "O" and caller != "operator":
        return {"ok": False, "reason": "operator_only_verb", "verb": verb}
    if any(a in ("--help", "-h") for a in args):
        return {"ok": True, "verb": verb, "args": args, "kind": "R"}
    if verb in ("post", "accept", "review", "message", "poll", "status"):
        if args:
            return {"ok": False, "reason": "unexpected_argument"}
        return {"ok": True, "verb": verb, "args": args, "kind": kind}
    if verb == "get":
        if len(args) != 1 or _parse_bounded_int(args[0], 1, 10**9) is None:
            return {"ok": False, "reason": "invalid_job_id"}
        return {"ok": True, "verb": verb, "args": args, "kind": kind}
    if verb == "list":
        if not args:
            return {"ok": True, "verb": verb, "args": args, "kind": kind}
        if len(args) == 2 and args[0] == "--status" and args[1] in RENT_JOB_STATUSES:
            return {"ok": True, "verb": verb, "args": args, "kind": kind}
        if len(args) == 1 and args[0].startswith("--status=") and args[0].split("=", 1)[1] in RENT_JOB_STATUSES:
            return {"ok": True, "verb": verb, "args": args, "kind": kind}
        return {"ok": False, "reason": "invalid_list_arguments"}
    if verb == "humans":
        i = 0
        while i < len(args):
            tok = args[i]
            if tok in ("--skill", "--city", "--country") or tok.startswith(("--skill=", "--city=", "--country=")):
                val = tok.split("=", 1)[1] if "=" in tok else (args[i + 1] if i + 1 < len(args) else "")
                if not val.strip():
                    return {"ok": False, "reason": "invalid_filter_value"}
                i += 1 if "=" in tok else 2
                continue
            if tok == "--limit" or tok.startswith("--limit="):
                val = tok.split("=", 1)[1] if "=" in tok else (args[i + 1] if i + 1 < len(args) else "")
                if _parse_bounded_int(val, 1, MAX_HUMANS_LIMIT) is None:
                    return {"ok": False, "reason": "invalid_limit"}
                i += 1 if "=" in tok else 2
                continue
            return {"ok": False, "reason": "unexpected_argument"}
        return {"ok": True, "verb": verb, "args": args, "kind": kind}
    if verb == "resolve":
        if len(args) == 3 and _parse_bounded_int(args[0], 1, 10**9) is not None and args[1] == "--as" and args[2] in RENT_RESOLVE_OUTCOMES:
            return {"ok": True, "verb": verb, "args": args, "kind": kind}
        return {"ok": False, "reason": "invalid_resolve_arguments"}
    if verb == "cancel":
        if not args or _parse_bounded_int(args[0], 1, 10**9) is None:
            return {"ok": False, "reason": "invalid_job_id"}
        rest = args[1:]
        if not rest:
            return {"ok": True, "verb": verb, "args": args, "kind": kind}
        if len(rest) == 2 and rest[0] == "--reason" and rest[1] in RENT_CANCEL_REASONS:
            return {"ok": True, "verb": verb, "args": args, "kind": kind}
        return {"ok": False, "reason": "invalid_cancel_reason"}
    return {"ok": False, "reason": "unexpected_argument"}


def validate_rent_review_payload(payload: Any) -> dict[str, Any]:
    """Validate stdin JSON payload for hands/rent review {job, verdict, reason, submission?}."""
    if not isinstance(payload, dict):
        return {"ok": False, "errors": ["payload_must_be_object"]}
    errors: list[str] = []
    if set(payload) - {"job", "verdict", "reason", "submission"}:
        errors.append("unknown_fields")
    job = payload.get("job")
    if isinstance(job, bool) or not isinstance(job, int) or job < 1:
        errors.append("invalid_job")
    if payload.get("verdict") not in RENT_REVIEW_VERDICTS:
        errors.append("invalid_verdict")
    reason = payload.get("reason")
    if not isinstance(reason, str) or not reason.strip():
        errors.append("invalid_reason")
    if "submission" in payload and payload["submission"] is not None:
        sub = payload["submission"]
        if not isinstance(sub, str) or not sub.strip():
            errors.append("invalid_submission")
    return {"ok": not errors, "errors": errors}


def validate_rent_price_usd(price: Any) -> bool:
    """Return True when price_usd is a finite positive number (never bool)."""
    if isinstance(price, bool):
        return False
    if isinstance(price, int):
        return price > 0
    if isinstance(price, float):
        return math.isfinite(price) and price > 0.0
    return False
