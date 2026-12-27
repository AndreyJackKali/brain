"""hands/dripsplan: plan and validate a Drips funding config, offline.

v1 is config-layer only: it reads a config, validates it, and emits the
ordered call plan a signer would run. It never signs, never touches the
network, and never reads a key. Drips facts beyond this file (npm package
name, split-weight unit) are unverified, so the SDK stays out by design.

  config   read and validate a Drips config (YAML or JSON)
  plan     the ordered calls: create the Drip List, set splits, fund
  cli      validate, emit
"""
from __future__ import annotations

from collections.abc import Sequence
import importlib
import itertools
import os
import sys
from typing import Any
import unicodedata

_SUBMODULES = ("cli", "config", "plan")
__all__ = ["cli", "config", "emit", "main", "plan", "validate"]
_MAX_ARGV_LEN = 16
_MAX_LABEL_LEN = 1024
_INVISIBLE_FILLERS = frozenset(
    {"\u115f", "\u1160", "\u17b4", "\u17b5", "\u180e", "\u2800", "\u3164", "\uffa0"}
)


def _is_variation_selector(code: int) -> bool:
    return 0xFE00 <= code <= 0xFE0F or 0xE0100 <= code <= 0xE01EF


def _sanitize_label(value: Any, *, what: str) -> str:
    from . import config as _config

    if not isinstance(value, (str, os.PathLike)):
        raise _config.ConfigError([f"invalid config {what}"])
    try:
        raw = os.fspath(value)
    except Exception as exc:
        raise _config.ConfigError([f"invalid config {what}"]) from exc
    if (
        not isinstance(raw, str)
        or not raw.strip()
        or len(raw) > _MAX_LABEL_LEN
        or not raw.isprintable()
    ):
        raise _config.ConfigError([f"invalid config {what}"])
    has_visible_base = False
    for ch in raw:
        code = ord(ch)
        cat = unicodedata.category(ch)
        if (
            code < 0x20
            or 0x7F <= code <= 0x9F
            or 0xD800 <= code <= 0xDFFF
            or ch in _INVISIBLE_FILLERS
            or _is_variation_selector(code)
            or cat in ("Cf", "Cc", "Cs", "Zl", "Zp")
        ):
            raise _config.ConfigError([f"invalid config {what}"])
        if not ch.isspace() and cat not in ("Mn", "Mc", "Me"):
            has_visible_base = True
    if not has_visible_base:
        raise _config.ConfigError([f"invalid config {what}"])
    return raw


def __getattr__(name: str) -> Any:
    if name in _SUBMODULES:
        mod = importlib.import_module(f"{__name__}.{name}")
        globals()[name] = mod
        return mod
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


def __dir__() -> list[str]:
    return sorted(set(globals()) | set(__all__))


def validate(doc: Any, source: Any = "<config>") -> dict[str, Any]:
    """Validate an already-parsed Drips config mapping via `dripsplan.config`."""
    from . import config as _config
    from . import plan as _plan

    raw_label = "<config>" if source is None else _sanitize_label(source, what="source")
    label = _plan._clean_source(raw_label)
    return _config.validate(doc, label)


def emit(path: Any, source: Any = None) -> dict[str, Any]:
    """Read, validate, and emit the deterministic call plan for `path`."""
    from . import plan as _plan

    clean_path = _sanitize_label(path, what="path")
    clean_source = None if source is None else _sanitize_label(source, what="source")
    return _plan.plan(clean_path, source=clean_source)


def main(argv: Sequence[str] | None = None) -> int:
    """Run the `dripsplan` CLI on a general argument sequence."""
    from . import cli as _cli

    if argv is None:
        raw_sys = sys.argv
        if isinstance(raw_sys, (str, bytes, bytearray, memoryview, range)) or not isinstance(raw_sys, Sequence):
            return _cli.main(None)
        raw: Any = raw_sys[1:]
    else:
        raw = argv
    if isinstance(raw, (str, bytes, bytearray, memoryview, range)) or not isinstance(raw, Sequence):
        return _cli.main(None)
    bounded = list(itertools.islice(raw, _MAX_ARGV_LEN + 1))
    if len(bounded) > _MAX_ARGV_LEN or not all(isinstance(arg, str) for arg in bounded):
        return _cli.main(None)
    return _cli.main(bounded)
