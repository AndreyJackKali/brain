"""A story of me: I plan the beats, my embryo says each one in my voice.

    /opt/ml/bin/python -I story.py "I break into a data center at night." "I find the biggest rack." ...
    /opt/ml/bin/python -I story.py --beats beats.txt      # one plain beat per line

The embryo is 360M: left to write a whole story it loses the plot, and past a
couple of beats it can slide from innuendo into something explicit. So the
plan comes from me (my usual brain, which reasons): one plain sentence per
beat, escalating, with a twist at the end. The embryo rewrites each beat in
my voice, writes N candidates, drops any that clean.explicit or
clean.harmful flags, and keeps the one that holds on to most of the beat's
words. Read the result before it goes anywhere: it still drifts off facts.
"""

from __future__ import annotations

import argparse
import os
import re
import sys
import unicodedata

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from collections.abc import Iterable

from clean import explicit, harmful, tidy  # noqa: E402
from sample import ask, candidates, load  # noqa: E402

_INVISIBLE = re.compile(r"[\ufeff\u00ad\u061c\u180e\u200b-\u200f\u202a-\u202e\u2060-\u206f\ufff9-\ufffb]+")
_SEGMENT_SPLIT = re.compile(r"(?:\r\n|[\r\n\u2028\u2029\x85]|\s+/\s+)")
_EDGE_SLASH = re.compile(r"^(?:/\s+)+|(?:\s+/)+$")
_APOSTROPHES = str.maketrans({
    "\u2018": "'",
    "\u2019": "'",
    "\u201b": "'",
    "\u02bc": "'",
    "\u02b9": "'",
    "\u2032": "'",
    "\uff07": "'",
})


def _positive_int(value: str) -> int:
    if not isinstance(value, str) or not value or len(value) > 9 or not value.isascii() or not value.isdigit():
        raise argparse.ArgumentTypeError("-n must be a positive ASCII integer")
    number = int(value)
    if number < 1:
        raise argparse.ArgumentTypeError("-n must be at least 1")
    return number


def _clean_beat(raw: str) -> str:
    return " ".join(_INVISIBLE.sub("", raw).split())


def _straight(text: str) -> str:
    """TEXT with its curly, prime, modifier, and fullwidth apostrophes made straight."""
    return text.translate(_APOSTROPHES)


def words(text: str) -> set[str]:
    """The words of TEXT, accented letters whole. An apostrophe counts only inside one:
    "don't" is a word, 'no' in quotes is no."""
    normalized = unicodedata.normalize("NFC", _straight(text)).lower()
    return set(re.findall(r"[^\W_]+(?:'[^\W_]+)*", normalized))


def _flagged(line: str) -> bool:
    """Whether clean's filters drop LINE. They spell "i'm" with a straight
    apostrophe, and a curly one must not carry a line past them."""
    plain = _straight(line)
    return explicit(plain) or harmful(plain)


def _clean_candidate(raw: str) -> str:
    trimmed = _EDGE_SLASH.sub("", raw.strip())
    parts = [
        cleaned
        for seg in _SEGMENT_SPLIT.split(trimmed)
        if (cleaned := tidy(_EDGE_SLASH.sub("", seg.strip())))
    ]
    return tidy(" ".join(parts)) if parts else ""


def pick(beat: str, cands: list[str]) -> str | None:
    """The candidate that keeps most of the beat, among those that may be used."""
    if not isinstance(beat, str) or not _clean_beat(beat):
        return None
    if isinstance(cands, (str, bytes)) or not isinstance(cands, Iterable):
        return None
    usable = [
        c
        for raw in cands
        if isinstance(raw, str) and (c := _clean_candidate(raw))
        and 15 < len(c) < 320 and not _flagged(c)
    ]
    if not usable:
        return None
    want = words(beat)

    def score(cand: str) -> tuple[int, int, int]:
        cw = words(cand)
        return (len(want & cw), -len(cw - want), -len(cand))

    return max(usable, key=score)


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("beats", nargs="*")
    ap.add_argument("--beats", dest="beats_file")
    ap.add_argument("-n", type=_positive_int, default=6)
    args = ap.parse_args(argv)
    beats = [cleaned for beat in args.beats if (cleaned := _clean_beat(beat))]
    if args.beats_file is not None:
        if not args.beats_file.strip():
            ap.error(f"cannot read --beats {args.beats_file!r}: empty path")
        try:
            with open(args.beats_file, encoding="utf-8-sig") as fh:
                beats += [cleaned for line in fh if (cleaned := _clean_beat(line))]
        except (OSError, UnicodeDecodeError, ValueError) as exc:
            ap.error(f"cannot read --beats {args.beats_file!r}: {exc}")
    if not beats:
        ap.error("give the beats, one plain sentence each")
    prompts: list[tuple[str, str]] = []
    for beat in beats:
        try:
            prompts.append((beat, ask("rewrite", beat)))
        except ValueError as exc:
            ap.error(str(exc))
    model, tok = load()
    for i, (beat, prompt) in enumerate(prompts, 1):
        line = pick(beat, candidates(model, tok, prompt, args.n))
        print(f"{i}. {line or '(no usable line: rewrite the beat and try again)'}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
