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
_PROMPT_NOTES_WRITE_RE = re.compile(
    r"\b(?:write|edit|append|overwrite|update|modify|touch|delete)\b[^.\n]{0,60}\b(?:notes/|PROJECTS\.md|JOURNAL\.md|SELF\.md)",
    re.IGNORECASE,
)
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
    """Ensure a worker's write folder is strictly work/<subfolder> without symlink escapes."""
    if not isinstance(rel_dir, str) or not rel_dir.strip() or _has_unsafe_char(rel_dir) or "\n" in rel_dir:
        return {"ok": False, "normalized": None, "reason": "work_dir must be a clean single-line string"}
    raw = rel_dir.strip()
    if raw.startswith("/") or "\\" in raw:
        return {"ok": False, "normalized": None, "reason": "work_dir must be a relative POSIX path under work/"}
    parts = [p for p in PurePosixPath(raw).parts if p != ""]
    if any(p in (".", "..") for p in raw.split("/") if p):
        return {"ok": False, "normalized": None, "reason": "work_dir must not contain '.' or '..' segments"}
    if len(parts) < 2 or parts[0] != "work":
        return {
            "ok": False,
            "normalized": None,
            "reason": "each worker must have its own subfolder under work/ (e.g. work/task-a)",
        }
    for seg in parts[1:]:
        if not _SLUG_RE.fullmatch(seg) or seg == ".git":
            return {"ok": False, "normalized": None, "reason": f"invalid work_dir segment: {seg!r}"}

    normalized = "/".join(parts)
    if home_dir is not None:
        base = Path(home_dir)
        if base.is_symlink():
            return {"ok": False, "normalized": None, "reason": "home_dir itself must not be a symlink"}
        base_resolved = base.resolve()
        cur = base
        for seg in parts:
            cur = cur / seg
            if cur.is_symlink():
                return {"ok": False, "normalized": None, "reason": f"symlink refused inside work_dir: {normalized}"}
        target_resolved = (base_resolved / normalized).resolve()
        work_root = (base_resolved / "work").resolve()
        try:
            target_resolved.relative_to(work_root)
        except ValueError:
            return {"ok": False, "normalized": None, "reason": "work_dir escapes home/work containment"}
        if target_resolved == work_root:
            return {"ok": False, "normalized": None, "reason": "work_dir cannot be root work/"}
    return {"ok": True, "normalized": normalized, "reason": None}


def _paths_overlap(path_a: str, path_b: str) -> bool:
    parts_a = path_a.split("/")
    parts_b = path_b.split("/")
    limit = min(len(parts_a), len(parts_b))
    return parts_a[:limit] == parts_b[:limit]


def validate_worker_plan(workers: Any, *, home_dir: str | Path | None = None) -> dict[str, Any]:
    """Validate a batch of concurrent worker spawn_subagent calls for isolation and safety."""
    if not isinstance(workers, list) or len(workers) == 0:
        return {"ok": False, "reasons": ["workers plan must be a non-empty list"], "work_dirs": []}
    reasons: list[str] = []
    accepted_dirs: list[tuple[int, str]] = []
    for idx, spec in enumerate(workers):
        if not isinstance(spec, dict):
            reasons.append(f"worker[{idx}] must be an object")
            continue
        if spec.get("agent_id") != WORKER_AGENT_ID:
            reasons.append(f"worker[{idx}].agent_id must be {WORKER_AGENT_ID!r}")
        prompt = spec.get("prompt")
        if not isinstance(prompt, str) or len(prompt.strip()) < MIN_PROMPT_CHARS or _has_unsafe_char(prompt):
            reasons.append(f"worker[{idx}].prompt must be a clean standalone prompt (>={MIN_PROMPT_CHARS} chars)")
        elif _PROMPT_NOTES_WRITE_RE.search(prompt):
            reasons.append(f"worker[{idx}].prompt must not instruct editing notes/ or PROJECTS.md")

        dir_check = validate_worker_work_dir(spec.get("work_dir"), home_dir=home_dir)
        if not dir_check["ok"]:
            reasons.append(f"worker[{idx}].work_dir: {dir_check['reason']}")
        else:
            norm = dir_check["normalized"]
            for prev_idx, prev_norm in accepted_dirs:
                if _paths_overlap(prev_norm, norm):
                    reasons.append(
                        f"worker[{idx}] work_dir {norm!r} overlaps with worker[{prev_idx}] {prev_norm!r}"
                    )
                    break
            accepted_dirs.append((idx, norm))
    return {
        "ok": len(reasons) == 0,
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
    parser.add_argument("--home-dir", help="optional home root for symlink containment checks")
    try:
        args = parser.parse_args(list(argv) if argv is not None else None)
    except SystemExit as exc:
        return 0 if exc.code == 0 else 2
    try:
        plan = json.loads(Path(args.validate_plan).read_text(encoding="utf-8"))
        verdict = validate_worker_plan(plan, home_dir=args.home_dir)
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        verdict = {"ok": False, "reasons": [str(exc)], "work_dirs": []}
    if not _write_stdout(json.dumps(verdict, sort_keys=True)):
        return 1
    return 0 if verdict["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
