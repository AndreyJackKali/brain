"""The verbs of hands/story (docs/hands.md, "story").

  R  state                 the active storylines, each with its last 3 beats
  R  due [--days N]        storylines whose open question has waited N days (default 3)
  R  desk [--hours N]      what happened in the last N hours (1..168, default 24), with stakes
  R  audit [--storyline K] every beat's refs resolve to a real row or file
  A  beat                  record a posted beat (JSON on stdin); DRY_RUN writes nothing
  O  seed                  insert the seed storylines the ledger lacks
  J  record-run            keep one bin/studio run record (JSON on stdin), under DRY_RUN too
  R  runs [--limit N] [--full]  the newest studio runs (runs.py)
  J  slot-claim            a slot's one run (JSON on stdin): {claimed} (runs.py)
  J  slot-mark             the run's progress on its slot (JSON on stdin)
"""

from __future__ import annotations

import argparse
from collections.abc import Iterable, Mapping
import itertools
import json
import sys
from typing import Any, NoReturn

from .. import hand
from . import audit, desk, runs, store


class _StoryParser(argparse.ArgumentParser):
    """ArgumentParser that disables flag abbreviations, routes help/usage text
    away from stdout so stdout stays single-line JSON, and tolerates broken stderr."""

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        kwargs.setdefault("allow_abbrev", False)
        super().__init__(*args, **kwargs)

    def _print_message(self, message: str, file: Any = None) -> None:
        if not message:
            return
        target = sys.stderr if file is None or file is sys.stdout else file
        if target is None:
            return
        try:
            target.write(message)
        except (OSError, UnicodeEncodeError):
            pass

    def exit(self, status: int = 0, message: str | None = None) -> NoReturn:
        if message:
            self._print_message(message, sys.stderr)
        raise SystemExit(status or 2)


def _bounded(low: int, high: int, name: str):
    def parse(value: str) -> int:
        if not isinstance(value, str):
            raise argparse.ArgumentTypeError(f"{name} is {low}..{high}")
        neg = low < 0 and value.startswith("-")
        digits = value[1:] if neg else value
        if not digits or len(digits) > 16 or not digits.isascii() or not digits.isdigit():
            raise argparse.ArgumentTypeError(f"{name} is {low}..{high}")
        if neg and all(ch == "0" for ch in digits):
            raise argparse.ArgumentTypeError(f"{name} is {low}..{high}")
        if len(digits) > 1 and digits.startswith("0"):
            raise argparse.ArgumentTypeError(f"{name} is {low}..{high}")
        try:
            number = int(value)
        except ValueError:
            raise argparse.ArgumentTypeError(f"{name} is {low}..{high}") from None
        if not low <= number <= high:
            raise argparse.ArgumentTypeError(f"{name} is {low}..{high}")
        return number
    return parse


def parser() -> argparse.ArgumentParser:
    root = _StoryParser(prog="hands/story", description="The story so far, and the studio's desk.")
    verbs = root.add_subparsers(dest="verb", parser_class=_StoryParser)

    def verb(name: str, handler: Any, help: str, takes_body: bool = False) -> argparse.ArgumentParser:
        sub = verbs.add_parser(name, help=help)
        sub.set_defaults(handler=handler, takes_body=takes_body)
        return sub

    verb("state", lambda a, _: store.state(), "the active storylines with their last beats")
    verb("due", lambda a, _: store.due(a.days), "storylines waiting too long for a beat").add_argument(
        "--days", type=_bounded(1, 30, "--days"), default=store.DUE_DAYS)
    verb("desk", lambda a, _: desk.desk(a.hours), "what happened lately, each with its stake").add_argument(
        "--hours", type=_bounded(1, 168, "--hours"), default=24)
    verb("audit", lambda a, _: audit.audit(a.storyline), "check every beat's refs resolve").add_argument(
        "--storyline", default=None)
    verb("beat", lambda a, body: store.beat(body), "record a posted beat (JSON on stdin)", takes_body=True)
    verb("seed", lambda a, _: store.seed(), "insert the seed storylines the ledger lacks")
    verb("record-run", lambda a, body: runs.record(body), "keep one studio run record (JSON on stdin)",
         takes_body=True)
    verb("slot-claim", lambda a, body: runs.claim_slot(body), "claim a slot's one run (JSON on stdin)",
         takes_body=True)
    verb("slot-mark", lambda a, body: runs.mark_slot(body), "mark a run's progress on its slot (JSON on stdin)",
         takes_body=True)
    listed = verb("runs", lambda a, _: runs.runs(a.limit, a.full), "the newest studio runs")
    listed.add_argument("--limit", type=_bounded(1, 100, "--limit"), default=runs.LIMIT_DEFAULT)
    listed.add_argument("--full", action="store_true")
    return root


_MAX_ARGV = 64


def _safe_emit(obj: Mapping[str, Any]) -> None:
    try:
        sys.stdout.write(json.dumps(obj, ensure_ascii=False, sort_keys=True) + "\n")
        sys.stdout.flush()
    except UnicodeEncodeError:
        sys.stdout.write(json.dumps(obj, ensure_ascii=True, sort_keys=True) + "\n")
        sys.stdout.flush()


def main(argv: Iterable[str]) -> int:
    try:
        if isinstance(argv, (str, bytes, bytearray, Mapping)) or not isinstance(argv, Iterable):
            _safe_emit({"ok": False, "error": "bad arguments to hands/story"})
            return 1
        items = list(itertools.islice(iter(argv), _MAX_ARGV + 1))
        if len(items) > _MAX_ARGV or not all(isinstance(arg, str) for arg in items):
            _safe_emit({"ok": False, "error": "bad arguments to hands/story"})
            return 1
        original_emit = hand.emit
        hand.emit = _safe_emit  # type: ignore[assignment]
        try:
            return hand.run("story", parser(), items)
        except UnicodeEncodeError:
            _safe_emit({"ok": False, "error": "bad arguments to hands/story"})
            return 1
        finally:
            hand.emit = original_emit  # type: ignore[assignment]
    except BrokenPipeError:
        return 1
