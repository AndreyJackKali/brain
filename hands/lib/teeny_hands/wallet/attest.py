"""attest: check a challenge answer against the challenge text.

Scans the raw challenge text for evidence that attests the operation the
solver applied (an operator glyph or a phrase from a bundled synonym list)
and reports every operation the text attests.

Verdicts:
  attested              the applied operation is attested and the text
                        attests nothing else: the answer may ship
  attested-but-ambiguous  the applied operation is attested but the text
                        attests two or more competing operations (an
                        ambiguous challenge): the answer must not ship
  not-attested          the applied operation is NOT attested: the answer
                        likely came from a fallback default; the solver
                        should say 'unknown' instead of shipping a
                        confident wrong answer

No network, no accounts, no keys. Stdlib only.
"""

import json
import re

# Bare "of" attests multiply ("half of 12", "15% of 80") but not after
# these words, where it belongs to another construction ("sum of",
# "out of 100").
OF = ("(?<!sum )(?<!total )(?<!product )(?<!difference )(?<!average )"
      "(?<!combined )(?<!out )(?<!kind )(?<!type )(?<!lot )(?<!sort )"
      "(?<!one )(?<!some )(?<!all )(?<!most )(?<!many )(?<!number )"
      "(?<!group )(?<!set )(?<!list )(?<!part )(?<!instead )"
      "(?<!because )(?<!course )\\bof\\b")

# The operands either side of an operator glyph: a number, which may sit
# inside brackets ("(3 + 4) / 2", "8/-(2)") or carry a sign, a currency mark
# or a percent ("10*-4", "$10 - $-4", "50%*8").
LEFT = r"\d%?(?:\s*[)\]])*\s*"
RIGHT = r"\s*(?:[-+−]\s*)?(?:[(\[]\s*(?:[-+−]\s*)?)*(?:[$€£]\s*)?(?:[-+−]\s*)?\.?\d"

# "x" standing alone, or against a number ("3x4", "3x 4", "3 x4"), where
# \b sees no edge. Tight "x" requires a right operand so size labels like
# "3x-large" do not count, and the x of a hex literal ("0x12") is excluded.
TIMES_X = r"\bx\b|(?<=[\d)\]])(?<![^\d.]0)(?<!^0)x(?=" + RIGHT + r")|\d\s+x\d"

# operation -> glyph patterns (label -> regex) and cue phrases.
# Glyph patterns demand operator context so prose hyphens, markdown
# bold and URLs do not count as operators.
OPERATIONS = {
    "multiply": {
        "glyphs": {"*": LEFT + "[*＊]" + RIGHT + r"|\s[*＊]\s", "×": r"×", "x": TIMES_X},
        "phrases": ["times", "multiplied by", "multiply", "product",
                    "doubled", "tripled", "quadrupled", OF],
    },
    "add": {
        "glyphs": {"+": r"\+", "＋": r"＋"},
        "phrases": ["plus", "sum", "total", "add", "added to",
                    "combined", "altogether"],
    },
    "subtract": {
        "glyphs": {"-": LEFT + "[-－]" + RIGHT, "−": r"−", "–": LEFT + "–" + RIGHT},
        "phrases": ["minus", "difference", "subtract", "less",
                    "fewer", "remaining"],
    },
    "divide": {
        "glyphs": {"/": LEFT + "[/／]" + RIGHT, "÷": r"÷"},
        "phrases": ["divide", "divided by", "divided", "per", "split",
                    "shared equally", "quotient", "ratio"],
    },
}

# How a solver names an operation, matched against whole words: as bare
# substrings "per" is in "operation", "add" in "address", "sum" in "assume".
APPLIED = {
    "multiply": r"mult|multipl[yi][a-z]*",
    "add": r"add(?:s|ed|ing|ition|itive)?",
    "subtract": r"subt|subtr[a-z]*",
    "divide": r"divi|divi[ds][a-z]*",
}
SYNONYMS = {
    r"times|products?": "multiply",
    r"sum(?:s|med|ming|mation)?|total(?:s|l?ed|l?ing)?|plus": "add",
    r"minus|differences?": "subtract",
    r"per|quotients?": "divide",
}


def _context(text, start, end, width=24):
    lo, hi = max(0, start - width), min(len(text), end + width)
    snippet = text[lo:hi].replace("\n", " ").strip()
    return snippet if lo == 0 else "..." + snippet


def find_evidence(text):
    """Return {operation: [evidence strings]} for every attested operation."""
    # One space for every run of whitespace: the phrases and OF's lookbehinds
    # are written with one, and a challenge may wrap ("shared\nequally").
    text = " ".join(text.split())
    found = {}
    for op, spec in OPERATIONS.items():
        hits = []
        for label, pattern in spec["glyphs"].items():
            for m in re.finditer(pattern, text, re.IGNORECASE):
                hits.append("glyph %r near %r" % (label, _context(text, m.start(), m.end())))
        for phrase in spec["phrases"]:
            pattern = phrase if phrase.startswith("(?") else r"\b" + re.escape(phrase) + r"\b"
            for m in re.finditer(pattern, text, re.IGNORECASE):
                hits.append("phrase %r near %r" % (phrase.replace("\\b", "").strip(),
                                                   _context(text, m.start(), m.end())))
        if hits:
            found[op] = hits
    return found


def recognise_applied(operation):
    """Map the solver's applied-operation string to a known operation, or
    None when it names none, or more than one ("add then multiply")."""
    if not isinstance(operation, str):
        return None
    words = re.findall(r"[a-z]+", operation.lower())
    named = {op for op, pattern in APPLIED.items() if any(re.fullmatch(pattern, w) for w in words)}
    named |= {op for pattern, op in SYNONYMS.items() if any(re.fullmatch(pattern, w) for w in words)}
    return next(iter(named)) if len(named) == 1 else None


def _echo(answer):
    """The answer as the report repeats it: None when it has no JSON form (a
    NaN or an Infinity), which would make the whole paid reply unreadable."""
    try:
        json.dumps(answer, allow_nan=False)
    except (TypeError, ValueError, RecursionError):
        return None
    return answer


def grade(text, operation, answer=None):
    """One grading: returns the report dict. `verdict` is 'attested',
    'attested-but-ambiguous' or 'not-attested'."""
    applied_op = recognise_applied(operation)
    answer = _echo(answer)
    if applied_op is None:
        return {"applied_operation": None, "applied_raw": operation, "answer": answer,
                "attested": False, "ambiguous": False, "attested_operations": {},
                "verdict": "not-attested"}
    found = find_evidence(text)
    attested = applied_op in found
    ambiguous = len(found) > 1
    return {
        "applied_operation": applied_op,
        "applied_raw": operation,
        "answer": answer,
        "attested": attested,
        "ambiguous": ambiguous,
        "attested_operations": found,
        "verdict": (
            "attested" if attested and not ambiguous else
            "attested-but-ambiguous" if attested else
            "not-attested"),
    }
