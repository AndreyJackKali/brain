"""The chart hand: candles of the token Teeny holds in, a PNG and the numbers a post may quote out."""
from __future__ import annotations

import os
import sys
from pathlib import Path
from typing import Any

__all__ = ["DAYS", "DEFAULT_COIN", "draw", "fetch", "main", "path_for", "read", "rows"]

DEFAULT_COIN = "tiny-humans-ai"
DAYS = (1, 7, 14, 30, 90, 180, 365)
_MAX_COIN_LEN = 64


def _has_control_or_surrogate(value: str) -> bool:
    return any(
        ord(ch) < 0x20 or 0x7F <= ord(ch) <= 0x9F or 0xD800 <= ord(ch) <= 0xDFFF
        for ch in value
    )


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
    raw_path = os.fspath(path)
    if not isinstance(raw_path, str) or not raw_path.strip() or _has_control_or_surrogate(raw_path):
        raise hand.Refused("chart: invalid output path")
    return _render.render(candles_data, Path(raw_path))


def read(coin: str = DEFAULT_COIN, days: int = 7) -> dict[str, Any]:
    clean_c = _clean_coin(coin)
    clean_d = _clean_days(days)
    fetched = fetch(clean_c, clean_d)
    drawn = draw(rows(clean_c, clean_d), path_for(clean_c, clean_d))
    return {**drawn, "coin": fetched["coin"], "days": fetched["days"]}


def main(argv: list[str] | None = None) -> int:
    from . import cli

    return cli.main(sys.argv[1:] if argv is None else argv)
