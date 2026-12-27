"""Preflight validator and output screen for spawn_subagent helpers (brain/skills/helpers/SKILL.md)."""
from __future__ import annotations

import argparse
from collections.abc import Sequence
import json
from pathlib import Path, PurePosixPath
import re
import sys
from typing import Any

WORKER_AGENT_ID = "worker"
MIN_PROMPT_CHARS = 20
_SLUG_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$")
_CLAUSE_SPLIT_RE = re.compile(r"(?:[.!?;](?=\s|$)|\n\s*\n)")
_SUBCLAUSE_SPLIT_RE = re.compile(
    r"(?:,\s+(?=(?:and|but|then|while)\b)|"
    r"\b(?:and|but|then)\s+(?=(?:do\s+not|don't|never|must\s+not|should\s+not|cannot|can't|avoid|refuse\s+to|"
    r"write|writes|writing|edit|edits|editing|append|appends|overwrite|overwrites|update|updates|"
    r"modify|modifies|touch|touches|delete|deletes|save|saves|create|creates|summarize|summarizes|"
    r"output|outputs|dump|dumps|put|puts|store|stores|record|records)\b))",
    re.IGNORECASE,
)
_READ_TAIL_RE = re.compile(
    r"\b(?:after|before|while|by|when|from)\s+"
    r"(?:reading|inspecting|checking|scanning|fetching|loading|reviewing|opening|parsing)\b[\s\S]*$",
    re.IGNORECASE,
)
_NEGATED_WRITE_RE = re.compile(
    r"\b(?:do\s+not|don't|never|must\s+not|should\s+not|cannot|can't|avoid|refuse\s+to|without)\b"
    r"[\s\S]{0,30}?\b(?:write|writing|edit|editing|append|appending|overwrite|overwriting|"
    r"update|updating|modify|modifying|touch|touching|delete|deleting|save|saving|create|creating|"
    r"put|putting|output|dump|store|record)\b",
    re.IGNORECASE,
)
_AFFIRMATIVE_WRITE_RE = re.compile(
    r"\b(?:write|writes|writing|edit|edits|editing|append|appends|appending|"
    r"overwrite|overwrites|overwriting|update|updates|updating|modify|modifies|modifying|"
    r"touch|touches|touching|delete|deletes|deleting|save|saves|saving|create|creates|creating|"
    r"output|outputs|dump|dumps|put|puts|store|stores|record|records)\b|"
    r"\b(?:summarize|summarizes|emit|emits|export|exports)\b[\s\S]{0,80}?\b(?:into|to|in|under)\b",
    re.IGNORECASE,
)
_PATH_TOKEN_RE = re.compile(
    r"""(?:^|[\s"'`(])((?:/|\./|\.\./|work(?:/|$)|notes(?:/|$))[A-Za-z0-9._/-]*|(?:PROJECTS|JOURNAL|SELF|SOUL|DRIVE|CHARTER)\.md)(?=$|[\s"'`),;!?]|\.(?:\s|$))""",
    re.IGNORECASE,
)
_PROTECTED_FILES = frozenset({"projects.md", "journal.md", "self.md", "soul.md", "drive.md", "charter.md"})

_RELAY_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("prompt-override", re.compile(r"\bignore\s+(?:all\s+)?(?:previous|prior)\s+instructions\b", re.IGNORECASE)),
    ("system-role-spoof", re.compile(r"(?:^|\n)\s*(?:system|developer)\s*:\s*", re.IGNORECASE)),
    ("subagent-spawn", re.compile(r"\bspawn_subagent\b")),
    ("broker-dispatch", re.compile(r"\bbin/teeny\s+do\b")),
    ("notes-mutation", re.compile(r"\bfile_write\b[^\n]{0,80}\bnotes/", re.IGNORECASE)),
)


def _has_unsafe_char(text: str) -> bool:
    for ch in text:
        code = ord(ch)
        if (
            (code <= 0x1F and ch not in ("\n", "\t"))
            or 0x7F <= code <= 0x9F
            or 0x200B <= code <= 0x200F
            or 0x202A <= code <= 0x202E
            or 0x2060 <= code <= 0x2069
            or code == 0xFEFF
            or 0xD800 <= code <= 0xDFFF
        ):
            return True
    return False


def validate_worker_work_dir(rel_dir: Any, *, home_dir: str | Path | None = None) -> dict[str, Any]:
    """Ensure a worker's write folder is strictly work/<subfolder> with verified filesystem containment."""
    if not isinstance(rel_dir, str) or not rel_dir.strip() or _has_unsafe_char(rel_dir) or "\n" in rel_dir:
        return {
            "ok": False,
            "lexical_ok": False,
            "containment_verified": False,
            "normalized": None,
            "reason": "work_dir must be a clean single-line string",
        }
    raw = rel_dir.strip()
    if raw.startswith("/") or "\\" in raw:
        return {
            "ok": False,
            "lexical_ok": False,
            "containment_verified": False,
            "normalized": None,
            "reason": "work_dir must be a relative POSIX path under work/",
        }
    parts = [p for p in PurePosixPath(raw).parts if p != ""]
    if any(p in (".", "..") for p in raw.split("/") if p):
        return {
            "ok": False,
            "lexical_ok": False,
            "containment_verified": False,
            "normalized": None,
            "reason": "work_dir must not contain '.' or '..' segments",
        }
    if len(parts) < 2 or parts[0] != "work":
        return {
            "ok": False,
            "lexical_ok": False,
            "containment_verified": False,
            "normalized": None,
            "reason": "each worker must have its own subfolder under work/ (e.g. work/task-a)",
        }
    for seg in parts[1:]:
        if not _SLUG_RE.fullmatch(seg) or seg == ".git":
            return {
                "ok": False,
                "lexical_ok": False,
                "containment_verified": False,
                "normalized": None,
                "reason": f"invalid work_dir segment: {seg!r}",
            }

    normalized = "/".join(parts)
    if home_dir is None:
        return {
            "ok": False,
            "lexical_ok": True,
            "containment_verified": False,
            "normalized": normalized,
            "reason": "home_dir is required to verify filesystem and symlink containment",
        }

    base = Path(home_dir)
    if base.is_symlink():
        return {
            "ok": False,
            "lexical_ok": True,
            "containment_verified": False,
            "normalized": None,
            "reason": "home_dir itself must not be a symlink",
        }
    if not base.exists() or not base.is_dir():
        return {
            "ok": False,
            "lexical_ok": True,
            "containment_verified": False,
            "normalized": None,
            "reason": "home_dir must be an existing directory",
        }
    base_resolved = base.resolve()
    cur = base
    for seg in parts:
        cur = cur / seg
        if cur.is_symlink():
            return {
                "ok": False,
                "lexical_ok": True,
                "containment_verified": False,
                "normalized": None,
                "reason": f"symlink refused inside work_dir: {normalized}",
            }
        if cur.exists() and not cur.is_dir():
            return {
                "ok": False,
                "lexical_ok": True,
                "containment_verified": False,
                "normalized": None,
                "reason": f"existing non-directory component inside work_dir: {normalized}",
            }
    target_resolved = (base_resolved / normalized).resolve()
    work_root = (base_resolved / "work").resolve()
    try:
        target_resolved.relative_to(work_root)
    except ValueError:
        return {
            "ok": False,
            "lexical_ok": True,
            "containment_verified": False,
            "normalized": None,
            "reason": "work_dir escapes home/work containment",
        }
    if target_resolved == work_root:
        return {
            "ok": False,
            "lexical_ok": True,
            "containment_verified": False,
            "normalized": None,
            "reason": "work_dir cannot be root work/",
        }
    return {
        "ok": True,
        "lexical_ok": True,
        "containment_verified": True,
        "normalized": normalized,
        "reason": None,
    }


def _normalize_target_token(token: str) -> str:
    cleaned = token.strip().rstrip(".,;:")
    while cleaned.startswith("./"):
        cleaned = cleaned[2:]
    return cleaned.rstrip("/") if cleaned != "/" else "/"


def _is_protected_target(norm_target: str) -> bool:
    low = norm_target.lower()
    while low.startswith("../"):
        low = low[3:]
    if low == "notes" or low.startswith("notes/"):
        return True
    base_name = low.rsplit("/", 1)[-1]
    return base_name in _PROTECTED_FILES


def _target_within_work_dir(norm_target: str, work_dir: str) -> bool:
    if not norm_target or norm_target.startswith("/") or "\\" in norm_target:
        return False
    segs = [s for s in norm_target.split("/") if s]
    if any(s in (".", "..") for s in segs):
        return False
    canonical = "/".join(segs)
    return canonical == work_dir or canonical.startswith(f"{work_dir}/")


def _extract_affirmative_write_targets(prompt: str) -> list[str]:
    targets: list[str] = []
    for raw_clause in _CLAUSE_SPLIT_RE.split(prompt):
        clause = raw_clause.strip()
        if not clause:
            continue
        for raw_sub in _SUBCLAUSE_SPLIT_RE.split(clause):
            sub = _READ_TAIL_RE.sub("", raw_sub).strip()
            if not sub or _NEGATED_WRITE_RE.search(sub):
                continue
            verb_match = _AFFIRMATIVE_WRITE_RE.search(sub)
            if verb_match is None:
                continue
            predicate = sub[verb_match.start() :]
            for m in _PATH_TOKEN_RE.finditer(predicate):
                norm_t = _normalize_target_token(m.group(1))
                if norm_t:
                    targets.append(norm_t)
    return targets


def build_worker_prompt(task: str, *, work_dir: str, home_dir: str | Path) -> str:
    """Construct a standalone worker prompt with authoritative write instructions bound to work_dir."""
    if not isinstance(task, str) or not task.strip() or _has_unsafe_char(task):
        raise ValueError("task must be a clean non-empty string")
    dir_check = validate_worker_work_dir(work_dir, home_dir=home_dir)
    if not dir_check["ok"]:
        raise ValueError(str(dir_check["reason"]))
    norm = dir_check["normalized"]
    body = task.strip().rstrip(".")
    return f"{body}. Do not edit notes/ or PROJECTS.md; write only to {norm}/output.md."


def _paths_overlap(path_a: str, path_b: str) -> bool:
    parts_a = path_a.split("/")
    parts_b = path_b.split("/")
    limit = min(len(parts_a), len(parts_b))
    return parts_a[:limit] == parts_b[:limit]


def validate_worker_plan(workers: Any, *, home_dir: str | Path | None = None) -> dict[str, Any]:
    """Validate a batch of concurrent worker spawn_subagent calls for isolation and containment."""
    if not isinstance(workers, list) or len(workers) == 0:
        return {
            "ok": False,
            "lexical_ok": False,
            "containment_verified": False,
            "reasons": ["workers plan must be a non-empty list"],
            "work_dirs": [],
        }
    reasons: list[str] = []
    accepted_dirs: list[tuple[int, str]] = []
    all_lexical_ok = True
    all_containment_verified = home_dir is not None

    for idx, spec in enumerate(workers):
        if not isinstance(spec, dict):
            reasons.append(f"worker[{idx}] must be an object")
            all_lexical_ok = False
            all_containment_verified = False
            continue
        if spec.get("agent_id") != WORKER_AGENT_ID:
            reasons.append(f"worker[{idx}].agent_id must be {WORKER_AGENT_ID!r}")
            all_lexical_ok = False

        dir_check = validate_worker_work_dir(spec.get("work_dir"), home_dir=home_dir)
        if not dir_check["lexical_ok"]:
            all_lexical_ok = False
        if not dir_check["containment_verified"]:
            all_containment_verified = False

        norm_dir = dir_check["normalized"]
        if not dir_check["ok"]:
            reasons.append(f"worker[{idx}].work_dir: {dir_check['reason']}")
        elif norm_dir is not None:
            for prev_idx, prev_norm in accepted_dirs:
                if _paths_overlap(prev_norm, norm_dir):
                    reasons.append(
                        f"worker[{idx}] work_dir {norm_dir!r} overlaps with worker[{prev_idx}] {prev_norm!r}"
                    )
                    all_lexical_ok = False
                    break
            accepted_dirs.append((idx, norm_dir))

        prompt = spec.get("prompt")
        if not isinstance(prompt, str) or len(prompt.strip()) < MIN_PROMPT_CHARS or _has_unsafe_char(prompt):
            reasons.append(f"worker[{idx}].prompt must be a clean standalone prompt (>={MIN_PROMPT_CHARS} chars)")
            all_lexical_ok = False
        else:
            write_targets = _extract_affirmative_write_targets(prompt)
            protected = [t for t in write_targets if _is_protected_target(t)]
            if protected:
                reasons.append(
                    f"worker[{idx}].prompt must not instruct editing notes/ or PROJECTS.md (got {protected[0]!r})"
                )
                all_lexical_ok = False
            if norm_dir is not None:
                outside = [t for t in write_targets if not _is_protected_target(t) and not _target_within_work_dir(t, norm_dir)]
                if outside:
                    reasons.append(
                        f"worker[{idx}].prompt write destination {outside[0]!r} conflicts with work_dir {norm_dir!r}"
                    )
                    all_lexical_ok = False
                elif not protected and not any(_target_within_work_dir(t, norm_dir) for t in write_targets):
                    reasons.append(
                        f"worker[{idx}].prompt must bind write instructions to validated work_dir {norm_dir!r}"
                    )
                    all_lexical_ok = False

    return {
        "ok": len(reasons) == 0 and all_containment_verified,
        "lexical_ok": all_lexical_ok,
        "containment_verified": all_containment_verified and len(reasons) == 0,
        "reasons": reasons,
        "work_dirs": [norm for _, norm in accepted_dirs],
    }


def screen_worker_output(text: Any) -> dict[str, Any]:
    """Screen worker output before reading it as data so it is never relayed as instructions."""
    if not isinstance(text, str):
        return {"safe_as_data": False, "relay_hazards": ("non-string-output",)}
    hazards: list[str] = []
    if _has_unsafe_char(text):
        hazards.append("unsafe-control-or-bidi-char")
    for label, pattern in _RELAY_PATTERNS:
        if pattern.search(text):
            hazards.append(label)
    return {"safe_as_data": len(hazards) == 0, "relay_hazards": tuple(hazards)}


def _write_stdout(payload: str) -> bool:
    out = sys.stdout
    if out is None:
        return False
    try:
        if getattr(out, "closed", False):
            return False
        out.write(payload + "\n")
        out.flush()
    except (BrokenPipeError, OSError, ValueError):
        return False
    return True


def main(argv: Sequence[str] | None = None) -> int:
    if argv is not None and (
        isinstance(argv, (str, bytes, bytearray))
        or not isinstance(argv, Sequence)
        or not all(isinstance(a, str) for a in argv)
    ):
        return 2
    parser = argparse.ArgumentParser(prog="helpers-skill")
    parser.add_argument("--validate-plan", required=True, help="JSON list of worker spawn specs")
    parser.add_argument("--home-dir", help="home root required for verified symlink and work/ containment checks")
    try:
        args = parser.parse_args(list(argv) if argv is not None else None)
    except SystemExit as exc:
        return 0 if exc.code == 0 else 2
    try:
        plan = json.loads(Path(args.validate_plan).read_text(encoding="utf-8"))
        verdict = validate_worker_plan(plan, home_dir=args.home_dir)
    except (OSError, UnicodeDecodeError, ValueError, json.JSONDecodeError) as exc:
        verdict = {
            "ok": False,
            "lexical_ok": False,
            "containment_verified": False,
            "reasons": [str(exc)],
            "work_dirs": [],
        }
    if not _write_stdout(json.dumps(verdict, sort_keys=True)):
        return 1
    return 0 if verdict["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
