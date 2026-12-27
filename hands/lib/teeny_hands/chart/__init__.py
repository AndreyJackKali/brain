"""The chart hand: candles of the token Teeny holds in, a PNG and the numbers a post may quote out."""
from __future__ import annotations

from collections.abc import Sequence
import itertools
import os
import sys
from pathlib import Path
from typing import Any
import unicodedata

__all__ = ["DAYS", "DEFAULT_COIN", "draw", "fetch", "main", "path_for", "read", "rows"]

DEFAULT_COIN = "tiny-humans-ai"
DAYS = (1, 7, 14, 30, 90, 180, 365)
_MAX_COIN_LEN = 64
_MAX_ARGV_LEN = 32
_INVISIBLE_FILLERS = frozenset(
    {"\u115f", "\u1160", "\u17b4", "\u17b5", "\u180e", "\u2800", "\u3164", "\uffa0"}
)


def _has_control_or_invisible(value: str) -> bool:
    if not value.isprintable():
        return True
    for ch in value:
        code = ord(ch)
        cat = unicodedata.category(ch)
        if (
            code < 0x20
            or 0x7F <= code <= 0x9F
            or 0xD800 <= code <= 0xDFFF
            or ch in _INVISIBLE_FILLERS
            or 0xFE00 <= code <= 0xFE0F
            or 0xE0100 <= code <= 0xE01EF
            or cat in ("Cf", "Cc", "Cs", "Zl", "Zp")
        ):
            return True
    return False


def _has_any_symlink(target: Path) -> bool:
    current = target
    seen: set[Path] = set()
    while current not in seen:
        seen.add(current)
        try:
            if current.is_symlink():
                return True
        except OSError:
            return True
        parent = current.parent
        if parent == current:
            break
        current = parent
    return False


def _clean_coin(coin: Any) -> str:
    from .. import hand

    if (
        not isinstance(coin, str)
        or not coin
        or len(coin) > _MAX_COIN_LEN
        or not all(ch.isascii() and (ch.isalnum() or ch in "-_") for ch in coin)
    ):
        raise hand.HandError("coin must be 1..64 ASCII letters, digits, - or _")
    return coin


def _clean_days(days: Any) -> int:
    from .. import hand

    if isinstance(days, bool) or not isinstance(days, int) or days not in DAYS:
        allowed = ", ".join(str(d) for d in DAYS)
        raise hand.HandError(f"days is one of {allowed}")
    return days


def fetch(coin: str = DEFAULT_COIN, days: int = 7) -> dict[str, Any]:
    from . import candles

    return candles.fetch(_clean_coin(coin), _clean_days(days))


def rows(coin: str = DEFAULT_COIN, days: int = 7) -> list[tuple]:
    from . import candles

    return candles.rows(_clean_coin(coin), _clean_days(days))


def path_for(coin: str = DEFAULT_COIN, days: int = 7) -> Path:
    from . import render as _render

    return _render.path_for(_clean_coin(coin), _clean_days(days))


def draw(candles_data: Any, path: str | os.PathLike[str]) -> dict[str, Any]:
    from .. import hand
    from . import render as _render

    if not isinstance(path, (str, os.PathLike)):
        raise hand.Refused("chart: invalid output path")
    try:
        raw_path = os.fspath(path)
    except (TypeError, ValueError):
        raise hand.Refused("chart: invalid output path") from None
    if not isinstance(raw_path, str) or not raw_path.strip() or _has_control_or_invisible(raw_path):
        raise hand.Refused("chart: invalid output path")
    target = Path(raw_path)
    if _has_any_symlink(target):
        raise hand.Refused("chart: invalid output path")
    try:
        if target.exists() and target.is_dir():
            raise hand.Refused("chart: invalid output path")
    except OSError:
        raise hand.Refused("chart: invalid output path") from None
    return _render.render(candles_data, target)


def read(coin: str = DEFAULT_COIN, days: int = 7) -> dict[str, Any]:
    clean_c = _clean_coin(coin)
    clean_d = _clean_days(days)
    fetched = fetch(clean_c, clean_d)
    drawn = draw(rows(clean_c, clean_d), path_for(clean_c, clean_d))
    return {**drawn, "coin": fetched["coin"], "days": fetched["days"]}


def main(argv: Sequence[str] | None = None) -> int:
    from . import cli

    if argv is None:
        return cli.main(sys.argv[1:])
    if isinstance(argv, (str, bytes, bytearray, memoryview, range)) or not isinstance(argv, Sequence):
        return cli.main(None)  # type: ignore[arg-type]
    bounded = list(itertools.islice(argv, _MAX_ARGV_LEN + 1))
    if len(bounded) > _MAX_ARGV_LEN:
        return cli.main(None)  # type: ignore[arg-type]
    return cli.main(bounded)
