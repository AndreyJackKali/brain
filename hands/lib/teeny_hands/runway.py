"""Runway as a sense (docs/roadmap.md, S2): how many days the wallet's USDC
lasts at the current burn, and the tier that cuts optional spend when it is
low. Frozen (evals/frozen.txt), and the tiers are frozen config
(evals/runway.toml, read from this checkout, never from the brain).

  measure   USDC held (Solana, and every EVM network on mainnet) over the
            last 7 days' cost a day (`hands/wallet costs --days 7`)
  daily     measures, writes state/runway.json, and files one
            `health · runway` stimulus a UTC day: the days, the tier, and
            what the tier cuts. `bin/health runway`, the pinned `runway` job
  limits    what the tier in force allows: `media` (pictures and clips) and
            `evolve_candidates`. Read by hands/image and hands/video
            (media/assets.py), bin/evolve and the mind's beat header

Off unless RUNWAY=1 in secrets/teeny.env: `daily` is skipped (exit 0) and
`limits` cuts nothing. On, a runway not measured for STALE_DAYS (a balance
or a cost that could not be read) counts as the `low` tier: an unread
balance is not money, and spending less is the safe side to err on.

Only ever less: a tier lowers what Teeny may spend on optional things. It
never lifts a cap, and nothing here spends or signs.
"""

from __future__ import annotations

import datetime as _dt
import json
import math
import os
import tempfile
import tomllib
from pathlib import Path
from typing import Any

from . import hand, stimuli

Json = dict[str, Any]

TIERS_FILE = Path(__file__).resolve().parents[3] / "evals" / "runway.toml"
STALE_DAYS = 3
BURN_DAYS = 7
#: What a tier may set, and what "no tier" means for each.
UNCUT: Json = {"media": True, "evolve_candidates": None}
DAY = 86400.0


def _finite_number(value: Any) -> float | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    try:
        num = float(value)
    except OverflowError:
        return None
    return num if math.isfinite(num) else None


def _reject_json_constant(token: str) -> Any:
    raise ValueError(f"non-finite JSON constant: {token}")


def _fallback_tier(table: list[Json]) -> Json | None:
    return next((t for t in table if t["name"] == "low"), table[-1] if table else None)


def tiers(path: Path | None = None) -> list[Json]:
    """The tiers, lowest `below_days` first. A file that does not parse is an
    error, not an empty list: frozen config never fails open."""
    target = path or TIERS_FILE
    try:
        data = tomllib.loads(target.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, tomllib.TOMLDecodeError) as exc:
        raise hand.HandError(f"evals/runway.toml: {exc}") from None
    raw_tiers = data.get("tiers")
    if raw_tiers is None:
        raw_tiers = {}
    if not isinstance(raw_tiers, dict):
        raise hand.HandError("evals/runway.toml: tiers must be a table")
    out = []
    for name, tier in raw_tiers.items():
        if not isinstance(tier, dict):
            raise hand.HandError(f"evals/runway.toml: tier {name} must be a table")
        below = tier.get("below_days")
        if isinstance(below, bool) or not isinstance(below, (int, float)) or not math.isfinite(below) or below <= 0:
            raise hand.HandError(f"evals/runway.toml: tier {name} needs below_days above zero")
        media = tier.get("media", True)
        cands = tier.get("evolve_candidates")
        if not isinstance(media, bool) or (cands is not None and (isinstance(cands, bool) or not isinstance(cands, int) or cands < 1)):
            raise hand.HandError(f"evals/runway.toml: tier {name} has a bad media or evolve_candidates")
        out.append({"name": name, "below_days": float(below), "media": media, "evolve_candidates": cands})
    return sorted(out, key=lambda t: t["below_days"])


def tier_for(days: float | None, table: list[Json]) -> Json | None:
    """The lowest tier the runway is under; None above them all.
    Non-finite or invalid days fail closed to the fallback tier."""
    if days is None:
        return None
    val = _finite_number(days)
    if val is None:
        return _fallback_tier(table)
    for tier in table:
        if val < tier["below_days"]:
            return tier
    return None


def _path() -> Path:
    return hand.state_dir() / "runway.json"


def measure() -> Json:
    """USDC held and the burn a day. Raises HandError when either cannot be
    read (an incomplete cost report counts as unread)."""
    from .wallet import reads

    balance = reads.balance()
    try:
        usdc_raw = balance["usdc"]["raw"]
        if isinstance(usdc_raw, bool):
            raise ValueError("bool usdc raw")
        micro = int(usdc_raw)
        for network in ((balance.get("evm") or {}).get("networks") or {}).values():
            if isinstance(network, dict) and isinstance(network.get("usdc"), dict):
                net_raw = network["usdc"]["raw"]
                if isinstance(net_raw, bool):
                    raise ValueError("bool evm usdc raw")
                micro += int(net_raw)
    except (KeyError, TypeError, ValueError) as exc:
        raise hand.HandError(f"wallet balance could not be read: {exc}") from None
    if micro < 0:
        raise hand.HandError("wallet USDC balance is negative")
    parts = reads.cost_parts(BURN_DAYS)
    if not parts.get("complete"):
        raise hand.HandError("a cost source could not be read in full")
    spent = parts["models"]["micro"] + parts["x402"]["micro"] + sum(b["share_micro"] for b in parts["bills"])
    burn = spent / BURN_DAYS
    days = None if burn <= 0 else micro / burn
    return {"usdc_micro": micro, "burn_micro_per_day": round(burn), "days": None if days is None else round(days, 1)}


def _cuts(tier: Json | None) -> str:
    if tier is None:
        return "nothing is cut"
    cut = []
    if not tier["media"]:
        cut.append("no pictures or clips")
    if tier["evolve_candidates"]:
        cut.append(f"at most {tier['evolve_candidates']} evolve candidate(s) a generation")
    return ", ".join(cut) or "nothing is cut"


def daily() -> Json:
    """Measures, saves, and files one `health · runway` stimulus a UTC day."""
    if not hand.flag("RUNWAY", False):
        return {"skipped": "the runway sense is off (RUNWAY=1 in secrets/teeny.env turns it on)"}
    table = tiers()
    now = hand.now()
    day = _dt.datetime.fromtimestamp(now, _dt.timezone.utc).strftime("%Y-%m-%d")
    try:
        got = measure()
    except hand.HandError as exc:
        state = load()
        out = {"date": day, "measured": False, "error": str(exc)[:200]}
        lim = limits()
        text = (f"Your runway could not be measured today ({out['error']}). "
                f"Until it is, you spend as the {lim['tier']} tier: {_cuts(lim)}." if lim["tier"] else
                f"Your runway could not be measured today ({out['error']}).")
        out["filed"] = stimuli.add("health", "runway", day, text, payload={"measured": False, "tier": lim["tier"]})
        out["last"] = state
        return out
    tier = tier_for(got["days"], table)
    state = {**got, "tier": tier["name"] if tier else None, "at": now}
    path = _path()
    path.parent.mkdir(parents=True, exist_ok=True)
    encoded = json.dumps(state, sort_keys=True, allow_nan=False)
    tmp_path: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent,
                                         prefix=".runway.", suffix=".tmp", delete=False) as fh:
            tmp_path = Path(fh.name)
            fh.write(encoded)
        os.replace(tmp_path, path)
    except BaseException:
        if tmp_path is not None:
            tmp_path.unlink(missing_ok=True)
        raise
    usdc = got["usdc_micro"] / 1e6
    burn = got["burn_micro_per_day"] / 1e6
    if got["days"] is None:
        text = f"Runway: you hold {usdc:.2f} USDC and nothing cost money this week, so it does not run down."
    else:
        text = (f"Runway: you hold {usdc:.2f} USDC and running you cost {burn:.2f} a day this week: "
                f"{got['days']:g} days at this rate.")
    text += f" Tier: {state['tier'] or 'none'}; {_cuts(tier)}."
    out = {"date": day, "measured": True, **state}
    out["filed"] = stimuli.add("health", "runway", day, text, payload={k: v for k, v in state.items() if k != "at"})
    return out


def load() -> Json | None:
    try:
        state = json.loads(_path().read_text(encoding="utf-8"), parse_constant=_reject_json_constant)
    except (OSError, UnicodeDecodeError, ValueError):
        return None
    return state if isinstance(state, dict) else None


def limits() -> Json:
    """What the tier in force allows. Off: nothing is cut. On and stale or
    never measured: the `low` tier (else the highest tier there is)."""
    if not hand.flag("RUNWAY", False):
        return {**UNCUT, "tier": None, "days": None, "why": None}
    table = tiers()
    state = load()
    now = hand.now()
    at_ts = _finite_number(state.get("at")) if state is not None else None
    fresh = at_ts is not None and (now - STALE_DAYS * DAY) <= at_ts <= (now + DAY)
    days: float | None = None
    if fresh and state is not None:
        if "days" not in state:
            fresh = False
        else:
            raw_days = state["days"]
            if raw_days is not None:
                days = _finite_number(raw_days)
                if days is None:
                    fresh = False
    if fresh and state is not None:
        raw_tier = state.get("tier")
        stored = next((t for t in table if t["name"] == raw_tier), None) if isinstance(raw_tier, str) else None
        derived = tier_for(days, table)
        if raw_tier is not None and stored is None:
            tier = derived or _fallback_tier(table)
        elif stored is not None and derived is not None:
            tier = min(stored, derived, key=lambda t: t["below_days"])
        else:
            tier = stored or derived
    else:
        tier = _fallback_tier(table)
        days = None
    if tier is None:
        return {**UNCUT, "tier": None, "days": days, "why": None}
    if fresh and days is not None and days < tier["below_days"]:
        why = f"runway {days:g} days, under {tier['below_days']:g}"
    elif fresh:
        why = f"runway state invalid; defaulting to {tier['name']} tier"
    else:
        why = f"runway not measured in the last {STALE_DAYS} days"
    return {"media": tier["media"], "evolve_candidates": tier["evolve_candidates"], "tier": tier["name"], "days": days, "why": why}


def cap_candidates(n: int) -> tuple[int, str | None]:
    """`n` candidates, cut to the tier's most; and why, when cut."""
    if isinstance(n, bool) or not isinstance(n, int) or n < 0:
        raise hand.HandError("candidate count must be a non-negative integer")
    lim = limits()
    most = lim["evolve_candidates"]
    if most is not None and n > most:
        return most, f"{lim['tier']} tier ({lim['why']}): {most} candidate(s), not {n}"
    return n, None


def header_line() -> str | None:
    """The line in the mind's beat header, or None when the sense is off."""
    if not hand.flag("RUNWAY", False):
        return None
    try:
        lim = limits()
    except (hand.HandError, OSError, ValueError):
        return None
    if lim["tier"] is None:
        days = lim["days"]
        return None if days is None else f"Runway: {days:g} days at the current burn."
    return f"Runway: {lim['why']}. You are on the {lim['tier']} tier: {_cuts(lim)}."
