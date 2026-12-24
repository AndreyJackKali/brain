"""What a push would publish that looks like a secret.

A push from Teeny's workbench publishes every file git would add and every
commit already made there, so all of that is read: the paths (an env file,
a key, anything under secrets/ or state/) and the contents (the shapes of
the tokens Teeny could plausibly have in reach). One finding refuses the
whole push and names the file and the rule, never the secret itself.
"""

from __future__ import annotations

import fnmatch
import os
import re
from dataclasses import dataclass

# Paths that never leave the box, matched against every component and the
# whole path (case-insensitively).
_PATH_RULES: tuple[tuple[str, str], ...] = (
    (".env*", "an env file"),
    ("*.pem", "a PEM key"),
    ("id_*", "an SSH key"),
    ("*.key", "a key file"),
)
_DIR_RULES: tuple[tuple[str, str], ...] = (
    ("secrets", "the secrets folder"),
    ("state", "the state folder"),
    (".ssh", "an SSH folder"),
)
_TEENY_SECRET_FILES: frozenset[str] = frozenset({
    "teeny.env",
    "keychain.env",
    "core.token",
    "openhuman.key",
})

_CONTENT_RULES: tuple[tuple[re.Pattern[str], str], ...] = (
    (re.compile(r"(?<![A-Za-z0-9])ghp_[A-Za-z0-9]{20,}"), "a GitHub token (ghp_)"),
    (re.compile(r"(?<![A-Za-z0-9])gh[osur]_[A-Za-z0-9]{20,}"), "a GitHub token"),
    (re.compile(r"(?<![A-Za-z0-9])github_pat_[A-Za-z0-9_]{20,}"), "a GitHub token (github_pat_)"),
    (re.compile(r"(?<![A-Za-z0-9])sk-(?:ant-|proj-)?[A-Za-z0-9_-]{20,}"), "an API key (sk-)"),
    (re.compile(r"(?<![A-Za-z0-9])xox[abposr]-[A-Za-z0-9-]{10,}"), "a Slack token (xox)"),
    (re.compile(r"(?<![A-Za-z0-9])(?:AKIA|ASIA)[0-9A-Z]{16}(?![A-Za-z0-9])"), "an AWS access key (AKIA)"),
    (re.compile(r"-----BEGIN (?:[A-Z0-9]+ )*PRIVATE KEY(?: BLOCK)?-----", re.IGNORECASE), "a private key"),
    (re.compile(r"(?<![A-Za-z0-9])am_[A-Za-z0-9]{24,}"), "an AgentMail key"),
)


@dataclass(frozen=True)
class Finding:
    path: str
    rule: str

    def as_dict(self) -> dict[str, str]:
        return {"path": self.path, "rule": self.rule}


def _as_path_str(path: str | os.PathLike[str]) -> str:
    return os.fspath(path)


def path_finding(path: str | os.PathLike[str]) -> Finding | None:
    """Why a path may not be published, or None."""
    raw = _as_path_str(path)
    parts = [p for p in raw.replace("\\", "/").split("/") if p]
    for part in parts:
        part_lower = part.lower()
        for name, rule in _DIR_RULES:
            if part_lower == name:
                return Finding(raw, rule)
    if parts:
        leaf_lower = parts[-1].lower()
        for pattern, rule in _PATH_RULES:
            # .pub halves of SSH keys are public.
            if fnmatch.fnmatchcase(leaf_lower, pattern) and not (pattern == "id_*" and leaf_lower.endswith(".pub")):
                return Finding(raw, rule)
        if leaf_lower in _TEENY_SECRET_FILES:
            return Finding(raw, "a Teeny secret file")
    return None


def content_finding(path: str | os.PathLike[str], text: str | bytes | bytearray | None) -> Finding | None:
    """Why a file's (or a patch's) text may not be published, or None."""
    raw = _as_path_str(path)
    if text is None:
        return None
    if isinstance(text, (bytes, bytearray)):
        text = text.decode("utf-8", errors="replace")
    elif not isinstance(text, str):
        return None
    for pattern, rule in _CONTENT_RULES:
        if pattern.search(text):
            return Finding(raw, rule)
    return None


def scan(paths: list[str], contents: dict[str, str | bytes | bytearray]) -> list[Finding]:
    """Every path finding, then every content finding, one per path."""
    findings: list[Finding] = []
    seen: set[str] = set()
    for path in paths:
        raw = _as_path_str(path)
        found = path_finding(raw)
        if found is not None and raw not in seen:
            findings.append(found)
            seen.add(raw)
    for path, text in contents.items():
        raw = _as_path_str(path)
        if raw in seen:
            continue
        found = path_finding(raw) or content_finding(raw, text)
        if found is not None:
            findings.append(found)
            seen.add(raw)
    return findings
