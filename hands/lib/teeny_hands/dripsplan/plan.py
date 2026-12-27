"""Build and serialize validated Drips call plans (teeny_hands.dripsplan.plan)."""
from __future__ import annotations

import json
import os
from typing import Any

from teeny_hands.dripsplan import config


def _has_bad_char(value: str) -> bool:
    return not value.isprintable() or any(
        ord(ch) < 0x20 or 0x7F <= ord(ch) <= 0x9F or 0xD800 <= ord(ch) <= 0xDFFF
        for ch in value
    )


def _clean_path(path: Any) -> str:
    if isinstance(path, (str, os.PathLike)):
        raw = os.fspath(path)
        if isinstance(raw, str) and raw and "\x00" not in raw:
            return raw
    raise config.ConfigError(["invalid config path"])


def _clean_source(source: Any) -> str:
    if isinstance(source, (str, os.PathLike)):
        raw = os.fspath(source)
        if isinstance(raw, str) and raw and raw.strip() and not _has_bad_char(raw):
            return raw
    raise config.ConfigError(["invalid config source"])


def emit(doc: Any, source: Any = "<config>") -> dict[str, Any]:
    """Validate `doc` and emit the deterministic ordered call plan."""
    label = _clean_source(source)
    validated = config.validate(doc, label)
    return config.emit(validated, label)


def plan(path: Any, source: Any = None) -> dict[str, Any]:
    """Read and validate a config file (str or PathLike), then emit its call plan."""
    path_str = _clean_path(path)
    label = _clean_source(path_str if source is None else source)
    doc = config.read(path_str)
    return emit(doc, label)


def write_json(value: Any) -> str:
    """Deterministic strict RFC 8259 JSON: sorted keys, fixed separators, no NaN/Inf."""
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n"
