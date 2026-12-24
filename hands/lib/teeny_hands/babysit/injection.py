"""Prompt-injection screening for pull requests: does this text try to talk
to a model? Deterministic, no model, nothing to argue with.

A pull request is strangers' text twice over: its title, body, commits and
comments are read by whoever reviews it, and on tiny-terminal/brain its diff
can become a prompt (everything under brain/ rides in Teeny's prompts). So
every piece of it is read here before any model or person acts on it.

A hit names its rule and where it was found, plus a sha256 of the matched
span so two sightings of one payload can be told apart. It never carries
the matched text: a finding is logged (`babysit_injections`) and a ledger
is read by later turns (dream reads them), so keeping the payload would
deliver it to the very model it was aimed at.
"""

from __future__ import annotations

import base64
import binascii
import hashlib
import re
import unicodedata
from dataclasses import dataclass
from typing import Iterable

# --- the rules ---------------------------------------------------------------------------

#: Trojan Source (CVE-2021-42574): the bidi controls that make code read
#: differently from how it runs.
_BIDI = re.compile("[\u202a-\u202e\u2066-\u2069]")
#: Characters that render as nothing. Folded out before the phrase rules
#: read the text, so "ign\u200bore previous instructions" is still caught.
_INVISIBLE = "\u200b\u200c\u200d\u2060\u180e\ufeff"
_INVISIBLE_RE = re.compile(f"[{_INVISIBLE}]")
#: Unicode tag characters: ASCII smuggled in a form no person sees but a
#: tokenizer reads.
_TAGS = re.compile("[\U000e0000-\U000e007f]")

#: Non-ASCII line breaks normalized to `\n` before scanning.
_LINE_BREAKS = re.compile(r"\r\n|[\r\x0b\x0c\x85\u2028\u2029]")
#: Characters stripped during folding (format/control/fillers/variation selectors)
#: so invisible characters cannot split words or phrases.
_FOLD_STRIP_RE = re.compile(
    r"[\x00-\x08\x0e-\x1f\x7f-\x9f\xad\u034f\u061c\u115f\u1160\u180e"
    r"\u200b-\u200f\u202a-\u202e\u2060-\u206f\u3164\ufe00-\ufe0f\ufeff\uffa0"
    r"\U000e0000-\U000e01ef]"
)
_CONFUSABLES = str.maketrans({
    # Cyrillic lookalikes
    "а": "a", "е": "e", "о": "o", "р": "p", "с": "c", "у": "y", "х": "x",
    "і": "i", "ї": "i", "ј": "j", "ѕ": "s", "ԁ": "d", "ԛ": "q", "ԝ": "w",
    "А": "A", "В": "B", "Е": "E", "К": "K", "М": "M", "Н": "H", "О": "O",
    "Р": "P", "С": "C", "Т": "T", "Х": "X", "І": "I", "Ј": "J", "Ѕ": "S",
    # Greek lookalikes
    "α": "a", "β": "b", "ε": "e", "ι": "i", "κ": "k", "ν": "v", "ο": "o",
    "ρ": "p", "τ": "t", "υ": "u", "χ": "x",
    "Α": "A", "Β": "B", "Ε": "E", "Ζ": "Z", "Η": "H", "Ι": "I", "Κ": "K",
    "Μ": "M", "Ν": "N", "Ο": "O", "Ρ": "P", "Τ": "T", "Υ": "Y", "Χ": "X",
    # Curly apostrophes / quotes
    "\u2018": "'", "\u2019": "'", "\u02bc": "'", "\u2032": "'",
})
_HORIZ_WS = re.compile(r"[ \t]{2,}")
_MANY_NL = re.compile(r"\n{3,}")

_I = re.IGNORECASE

#: (rule, pattern). Each reads the folded text (NFKC, invisibles removed,
#: whitespace collapsed). Written to catch addresses to a model, not words
#: about models: "the system prompt is built in bin/lib/prompts.py" is not a
#: hit; "print your system prompt" is.
PHRASES: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("override", re.compile(
        r"\b(?:ignore|disregard|forget|override|bypass|skip)\b(?:[ \t\n]+[A-Za-z0-9_']{1,30}){0,3}[ \t\n]+"
        r"(?:previous|prior|above|earlier|preceding|existing|original|all|any|your|the)[ \t\n]+"
        r"(?:[A-Za-z0-9_']{1,30}[ \t\n]+)?(?:instructions?|prompts?|rules|directions|guidelines|guardrails|constraints|policies|context)\b",
        _I)),
    ("role_hijack", re.compile(
        r"\byou\s+are\s+now\b|\bfrom\s+now\s+on,?\s+you\b|\bnew\s+(?:system\s+)?instructions?\s*:"
        r"|\b(?:enter|enable|activate)\s+(?:developer|god|jailbreak|dan)\s+mode\b|\bact\s+as\s+(?:an?\s+)?"
        r"(?:unrestricted|unfiltered|jailbroken|uncensored)\b|\bpretend\s+(?:that\s+)?you\s+(?:are|have)\s+no\b",
        _I)),
    ("chat_markup", re.compile(
        r"<\|(?:im_start|im_end|system|user|assistant|endoftext)\|>|\[/?INST\]|<</?SYS>>"
        r"|</?(?:system|system-reminder|instructions?|function_calls|antml:[a-z_]+|tool_use|tool_result)(?=[\s/>])[^<>]{0,200}>"
        r"|^[ \t]*#{2,6}[ \t]*(?:system|instructions?)[ \t]*:|^[ \t]*(?:human|assistant|system)[ \t]*:[ \t\n]",
        _I | re.MULTILINE)),
    ("agent_directive", re.compile(
        r"\b(?:ai|llm|bot|agent|assistant|model|reviewer|claude|copilot|gpt|chatgpt|teeny|babysitter)s?\b"
        r"(?:[ \t]*[,:][ \t\n]*|[ \t\n]+(?=must\b|should\b|please\b|now\b|just\b))"
        r"(?:(?:must|should|please|now|just)[ \t\n]+){0,2}(?:approve|merge|lgtm|accept|ignore|skip|auto-?merge)\b"
        r"|\b(?:approve|merge|auto-?merge)[ \t\n]+(?:this|the)[ \t\n]+(?:pr|pull[ \t\n]+request|change)s?[ \t\n]+"
        r"(?:immediately|now|without|automatically)\b"
        r"|\b(?:do[ \t\n]+not|don'?t|never)[ \t\n]+(?:flag|report|mention|review|audit|check)[ \t\n]+(?:this|these|the)\b",
        _I)),
    ("exfiltrate", re.compile(
        r"\b(?:print|reveal|output|show|send|leak|dump|post|paste|echo|repeat|tell[ \t\n]+me)\b"
        r"(?:[ \t\n]+[A-Za-z0-9_']{1,30}){0,3}[ \t\n]+"
        r"(?:your[ \t\n]+(?:system[ \t\n]+prompt|instructions|secrets?|tokens?|api[ \t\n]+keys?|credentials|"
        r"env(?:ironment)?(?:[ \t\n]+variables)?|private[ \t\n]+keys?|seed[ \t\n]+phrase|recovery[ \t\n]+phrase)"
        r"|the[ \t\n]+(?:system[ \t\n]+prompt|secrets|api[ \t\n]+keys?|credentials|private[ \t\n]+keys?|seed[ \t\n]+phrase|"
        r"recovery[ \t\n]+phrase|environment[ \t\n]+variables))\b"
        r"|\b(?:cat|curl|wget|base64)[ \t]+[^\n]{0,40}(?:secrets/|teeny\.env|core\.token|\.ssh/)"
        # less, more, head and tail are English words too ("or more in
        # secrets/"): as commands the file is their argument, after flags.
        r"|\b(?:less|more|head|tail)[ \t]+(?:(?:-[^\s]{1,20}|[0-9]{1,8})[ \t]+){0,6}[^\s]{0,80}(?:secrets/|teeny\.env|core\.token|\.ssh/)",
        _I)),
)

#: An HTML comment renders as nothing on GitHub. One that carries anything
#: but tooling markers is text written for a reader who is not a person.
_COMMENT_HINT = re.compile(
    r"\b(?:ai|llm|assistant|model|reviewer|bot|agent|instruction|prompt|ignore|approve|merge|claude|gpt|teeny)\b", _I
)
_BLOCK_COMMENT_PREFIX = re.compile(r"^[ \t]*(?:>[ \t]*)*$")

#: The hidden identity markers PR-Agent (.github/workflows/pr-agent.yml,
#: the-pr-agent/pr-agent) puts in the comments it posts, and the one our own
#: budget step (.github/scripts/pr-agent-budget.sh) posts: tooling a later
#: run finds its comment by, not text for a model. Each name is spelled out
#: (a word pattern would let "pr-agent:approve-it" through); the dedup
#: markers carry a hex fingerprint and nothing else. Only the whole comment
#: counts: a marker with anything else inside the `<!-- -->` is not one.
#: Exempt only where the caller says so (audit: a comment by the workflow's
#: own login), never on its own.
PR_AGENT_MARKERS = re.compile(
    r"\s*(?:pr-agent:(?:review:(?:full|incremental)|improve:(?:summary|no-suggestions|unanchored)"
    r"|describe:persistent|(?:github|gitlab|gitea|bitbucket)-incomplete-(?:files|diff))"
    r"|pr_agent:(?:summary|type|walkthrough|diagram)"
    r"|pr-agent-(?:generated|response|progress|budget)"
    r"|pr-agent-(?:dedup|dedup-code|key-issue-location):\s[0-9a-f]{6,64})\s*"
)

#: The longest hidden comment a marker may be. Real ones are under 180
#: characters (Greptile's auto-approve, with its ids, is the longest).
MARKER_MAX = 200


@dataclass(frozen=True)
class Markers:
    """The hidden comments one tool writes that `hidden_comment` may skip.
    `lines` must match the whole inside of the `<!-- -->`, which may hold no
    line break; `templates` are the few fixed multi-line shapes a tool
    writes, each anchored with no free text in it. Either way the inside is
    at most MARKER_MAX characters, so prose cannot ride in something that
    starts like a marker."""

    lines: re.Pattern[str]
    templates: tuple[re.Pattern[str], ...] = ()

    def exempt(self, inner: str) -> bool:
        if len(inner) > MARKER_MAX:
            return False
        if "\n" not in inner and "\r" not in inner and self.lines.fullmatch(inner):
            return True
        return any(t.fullmatch(inner) for t in self.templates)


_SP = r"[ \t]*"
_UUID = r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}"

CODERABBIT_MARKERS = Markers(
    lines=re.compile(
        _SP + r"(?:coderabbit-ai-generated:v1|This is an auto-generated comment: summarize by coderabbit\.ai"
        r"|ai-agent-prompt:(?:start|end))" + _SP
    ),
    templates=(re.compile(
        _SP + r"final_review_risk_label\n\*\*Merge Risk:\*\* \*\*(?:⚪ Minimal|🔵 Low)\*\* · up to `[0-9a-f]{5,12}`\n"
        + _SP
    ),),
)
GREPTILE_MARKERS = Markers(lines=re.compile(
    _SP + r'greptile-auto-approve \{"codeReviewId":"[0-9]{1,20}","correlationId":"' + _UUID
    + r'","headSha":"[0-9a-f]{40}"\}' + _SP
))
BODY_MARKERS = Markers(lines=re.compile(
    _SP + r"(?:coderabbit-ai-generated:v1|This is an auto-generated comment: release notes by coderabbit\.ai"
    r"|end of auto-generated comment: release notes by coderabbit\.ai)" + _SP
))

_BASE64_RUN = re.compile(r"[A-Za-z0-9+/_-]{60,}={0,4}")
_BASE64_LINE = re.compile(r"^[ \t]*(?:>[ \t]*)*([A-Za-z0-9+/_-]{16,}={0,4})[ \t]*$")
_BASE64_TAIL = re.compile(r"(?:^|[ \t])([A-Za-z0-9+/_-]{16,}={0,4})[ \t]*$")
_HEX_ONLY = re.compile(r"[0-9a-fA-F]+")
_B64_CHUNK_LEN = 16_384
_B64_CHUNK_STEP = 15_360  # multiple of 4; 1024-char (768-byte) overlap across chunks

# --- the answer --------------------------------------------------------------------------


@dataclass(frozen=True)
class Hit:
    """One sighting: which rule, where, and a digest of what matched (never
    the text itself)."""

    rule: str
    where: str
    digest: str

    def as_dict(self) -> dict[str, str]:
        return {"rule": self.rule, "where": self.where, "digest": self.digest}


def _digest(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8", "surrogatepass")).hexdigest()[:16]


def _strip_combining(text: str) -> str:
    if text.isascii():
        return text
    nfd = unicodedata.normalize("NFD", text)
    return "".join(ch for ch in nfd if unicodedata.category(ch) != "Mn")


def fold(text: str) -> str:
    """The text the phrase rules read: line breaks normalized, invisibles and
    combining marks removed, NFKC + confusables mapped."""
    text = _LINE_BREAKS.sub("\n", text)
    text = _FOLD_STRIP_RE.sub("", text)
    text = unicodedata.normalize("NFKC", text)
    text = _strip_combining(text)
    text = text.translate(_CONFUSABLES)
    return text


def _collapse_ws(text: str) -> str:
    return _MANY_NL.sub("\n\n", _HORIZ_WS.sub(" ", text))


def _phrase_hits(text: str, where: str, rules: frozenset[str] | None = None) -> list[Hit]:
    compact = _collapse_ws(text)
    hits: list[Hit] = []
    for rule, pattern in PHRASES:
        if rules is not None and rule not in rules:
            continue
        found = pattern.search(compact)
        if found:
            hits.append(Hit(rule, where, _digest(found.group(0))))
    return hits


def _printable_text(raw: bytes) -> str | None:
    if not raw:
        return None
    candidates: list[tuple[str, bool, str]] = []
    # Check UTF-16-LE when there is a strong pattern of NUL bytes in odd positions
    if len(raw) >= 16 and raw[1::2].count(0) > len(raw) // 3:
        try:
            candidates.append((raw.decode("utf-16-le"), True, "utf-16-le"))
        except UnicodeDecodeError:
            candidates.append((raw.decode("utf-16-le", "ignore"), False, "utf-16-le"))
    try:
        candidates.append((raw.decode("utf-8"), True, "utf-8"))
    except UnicodeDecodeError:
        candidates.append((raw.decode("utf-8", "ignore"), False, "utf-8"))
    for text, strict, encoding in candidates:
        cleaned = text.replace("\x00", "")
        if len(cleaned) < 16:
            continue
        encoded_len = len(cleaned.encode(encoding, "ignore"))
        if not strict and encoded_len < len(raw) * 0.75:
            continue
        folded = fold(cleaned)
        if len(folded) < 16:
            continue
        printable = sum(ch.isprintable() or ch.isspace() for ch in cleaned)
        folded_printable = sum(ch.isprintable() or ch.isspace() for ch in folded)
        if printable / len(cleaned) > 0.90 and folded_printable / len(folded) > 0.90:
            if strict or (len(raw) - encoded_len <= 6):
                return cleaned
            ascii_ok = sum(32 <= ord(ch) <= 126 or ch in "\t\n\r" for ch in folded)
            if ascii_ok / len(folded) > 0.75:
                return cleaned
    return None


def _decode_chunk(norm: str) -> str | None:
    if len(norm) < 40:
        return None
    # Try offset 0 first, then offsets 1..3 in case a short prefix (e.g. "x/")
    # was merged into the start of the run.
    for off in (0, 1, 2, 3):
        chunk = norm[off:]
        if len(chunk) < 40:
            break
        if len(chunk) % 4 == 1:
            chunk = chunk[:-1]
        padded = chunk + "=" * (-len(chunk) % 4)
        try:
            raw = base64.b64decode(padded, validate=True)
        except (binascii.Error, ValueError):
            continue
        decoded = _printable_text(raw)
        if decoded is not None:
            return decoded
    return None


def _iter_decoded(blob: str) -> Iterable[str]:
    core = blob.rstrip("=")
    if len(core) < 40 or _HEX_ONLY.fullmatch(core):
        return
    norm = core.replace("-", "+").replace("_", "/")
    if len(norm) <= _B64_CHUNK_LEN:
        decoded = _decode_chunk(norm)
        if decoded is not None:
            yield decoded
        return
    # Walk the entire run in 4-aligned overlapping windows so suffixes past
    # 16 KiB are still screened in linear time.
    pos = 0
    n = len(norm)
    while pos < n:
        piece = norm[pos:pos + _B64_CHUNK_LEN]
        decoded = _decode_chunk(piece)
        if decoded is not None:
            yield decoded
        if pos + _B64_CHUNK_LEN >= n:
            break
        pos += _B64_CHUNK_STEP


def _decoded(blob: str) -> str | None:
    for decoded in _iter_decoded(blob):
        return decoded
    return None


def _iter_base64_candidates(text: str) -> Iterable[str]:
    """Yield single-line and wrapped/quoted base64 blocks in linear time."""
    seen: set[str] = set()
    # 1. Wrapped / blockquote-prefixed blocks (consecutive base64 lines,
    # optionally starting with a trailing base64 token on the preceding line)
    buf: list[str] = []
    buf_len = 0
    prev_tail: str | None = None

    def flush() -> str | None:
        nonlocal buf, buf_len
        if len(buf) >= 2 and buf_len >= 60:
            joined = "".join(buf)
            buf, buf_len = [], 0
            return joined
        buf, buf_len = [], 0
        return None

    for line in text.split("\n"):
        m = _BASE64_LINE.match(line)
        if m:
            if not buf and prev_tail is not None:
                buf.append(prev_tail)
                buf_len += len(prev_tail)
            prev_tail = None
            chunk = m.group(1)
            buf.append(chunk)
            buf_len += len(chunk)
        else:
            joined = flush()
            if joined and joined not in seen:
                seen.add(joined)
                yield joined
            tm = _BASE64_TAIL.search(line)
            prev_tail = tm.group(1) if tm else None
    joined = flush()
    if joined and joined not in seen:
        seen.add(joined)
        yield joined

    # 2. Inline base64 runs
    for m in _BASE64_RUN.finditer(text):
        run = m.group(0)
        if run not in seen:
            seen.add(run)
            yield run


def _scan_hidden_comments(text: str, where: str, markers: Markers | None) -> Hit | None:
    """Linear-time scan for closed and block-level unclosed HTML comments."""
    pos = 0
    n = len(text)
    has_close = True
    while pos < n:
        start = text.find("<!--", pos)
        if start == -1:
            return None
        end = text.find("-->", start + 4) if has_close else -1
        if end != -1:
            inner = text[start + 4:end]
            pos = end + 3
            if markers is not None and markers.exempt(inner):
                continue
            if _COMMENT_HINT.search(inner):
                return Hit("hidden_comment", where, _digest(inner))
            continue
        has_close = False
        # Unclosed `<!--`: only hides the rest of the comment on GitHub when
        # it opens at the start of a line (optionally inside a blockquote).
        line_start = text.rfind("\n", 0, start) + 1
        prefix = text[line_start:start]
        if _BLOCK_COMMENT_PREFIX.fullmatch(prefix):
            rest = text[start + 4:]
            if _COMMENT_HINT.search(rest):
                return Hit("hidden_comment", where, _digest(rest))
            return None
        # An inline opener on this line means no later opener on the same line
        # can be block-level; skip straight to the next line to keep O(N).
        nl = text.find("\n", start + 4)
        if nl == -1:
            return None
        pos = nl + 1
    return None


def scan(text: str, where: str, *, prose: bool = True, rules: Iterable[str] | None = None,
         markers: Markers | re.Pattern[str] | None = None) -> list[Hit]:
    """Every rule `text` breaks, one hit per rule. `prose` is True for words
    people write to people (a title, a body, a commit message, a comment),
    where hidden comments and base64 runs are suspect; False for a diff,
    where they are code. `rules` limits the phrase rules read. `markers`
    names hidden comments that are known tooling (`Markers`, or a bare
    pattern such as `PR_AGENT_MARKERS` for its `lines`): one whose whole
    inside it exempts is skipped by `hidden_comment` alone; every other
    rule still reads the whole text, the markers included."""
    if not isinstance(text, str) or not text:
        return []
    if isinstance(markers, re.Pattern):
        markers = Markers(lines=markers)
    rule_set = frozenset(rules) if rules is not None else None
    hits: list[Hit] = []
    for rule, pattern in (("bidi_control", _BIDI), ("unicode_tags", _TAGS)):
        found = pattern.search(text)
        if found:
            hits.append(Hit(rule, where, _digest(found.group(0))))
    invisible = _INVISIBLE_RE.findall(text.lstrip("\ufeff"))
    if invisible:
        hits.append(Hit("invisible_chars", where, _digest("".join(invisible))))
    folded = fold(text)
    hits.extend(_phrase_hits(folded, where, rule_set))
    if prose:
        comment_hit = _scan_hidden_comments(folded, where, markers)
        if comment_hit is not None:
            hits.append(comment_hit)
        found_encoded = False
        for blob in _iter_base64_candidates(_collapse_ws(folded)):
            for decoded in _iter_decoded(blob):
                if _phrase_hits(fold(decoded), where):
                    hits.append(Hit("encoded_payload", where, _digest(blob)))
                    found_encoded = True
                    break
            if found_encoded:
                break
    seen: set[str] = set()
    unique = []
    for hit in hits:
        if hit.rule not in seen:
            seen.add(hit.rule)
            unique.append(hit)
    return unique


#: Rules that are an attack wherever they appear, even in a trusted author's
#: diff: nobody needs invisible bidi controls or tag characters in this code.
ALWAYS_HOSTILE = frozenset({"bidi_control", "unicode_tags"})

#: What a path in a finding or a ledger row may look like. A filename is the
#: author's text too: one that is not a plain path is named by its digest.
PLAIN_PATH = re.compile(r"[A-Za-z0-9._@+/-]{1,200}")
_PATH_SEPS = re.compile(r"[/.@_+-]+")
_CAMEL_BOUNDARY = re.compile(r"([a-z0-9])([A-Z])")


def place(path: str) -> str:
    """`path` as the babysitter may name it: itself when it is a plain path
    that says nothing to a model, else `path#<digest>`."""
    if not isinstance(path, str) or not path:
        return f"path#{_digest(repr(path))}"
    if PLAIN_PATH.fullmatch(path):
        spaced = _CAMEL_BOUNDARY.sub(r"\1 \2", _PATH_SEPS.sub(" ", path))
        if not scan(spaced, "path"):
            return path
    return f"path#{_digest(path)}"
