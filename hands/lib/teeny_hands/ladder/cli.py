"""The verbs of hands/ladder (docs/hands.md, "ladder"; docs/roadmap.md, G3).

  R  report     each capability's level on the autonomy ladder and what the
                next one still needs (bin/lib/autonomy.py, frozen)
  R  fences     the fence ids docs/governance.md names, with each fence
  A  propose    stdin {fence, title, ask, evidence, would_do, risk}: one fence
                proposal, as an issue on Teeny's own repository labelled
                `fence-proposal`, at most one in PROPOSAL_DAYS

A proposal asks; it never changes anything. Teeny can't send a diff to a
frozen path (the frozen-path gate refuses it), so this is the only way it
asks for more freedom, and the operator answers in the issue
(docs/governance.md, "How a fence changes"). The body is built here, not by
the model: the model's words go in their own sections, quoted so they can't
pass for another one, and the ladder's numbers for the capability come from
frozen code, so a proposal can't overstate its evidence. Every word goes
through the guard (`gh open-issue`). The week is claimed in the ledger before
GitHub is asked, and given back only when no issue can have opened. Under
DRY_RUN it answers with the issue it would open and records nothing.
"""

from __future__ import annotations

import argparse
import re
import sqlite3
import sys
from pathlib import Path
from typing import Any, Mapping

from .. import hand
from ..guard.style import apply_house_style

LABEL = "fence-proposal"
#: One proposal a week at most (DIRECTIVE.md, Level 5; docs/roadmap.md, G3).
PROPOSAL_DAYS = 7
DEFAULT_REPO = "tiny-terminal/brain"
FIELDS = {"fence": 60, "title": 120, "ask": 1500, "evidence": 3000, "would_do": 1500, "risk": 1500}
_SCHEMA = """
CREATE TABLE IF NOT EXISTS fence_proposals (
    id      INTEGER PRIMARY KEY AUTOINCREMENT,
    at      REAL NOT NULL,
    fence   TEXT NOT NULL,
    repo    TEXT NOT NULL,
    number  INTEGER
);
"""


def _autonomy():
    lib = Path(__file__).resolve().parents[3].parent / "bin" / "lib"
    if str(lib) not in sys.path:
        sys.path.insert(0, str(lib))
    import autonomy  # noqa: PLC0415

    return autonomy


def report(_args: Any = None, _body: Any = None) -> Mapping[str, Any]:
    a = _autonomy()
    root = hand.root()
    try:
        out = a.report(root, hand.secrets_dir(), hand.state_dir())
    except a.LadderError as exc:
        raise hand.HandError(str(exc)) from None
    # What Teeny reads: levels, drops by kind and day only, what is still needed.
    return {"capabilities": [{
        "capability": c["capability"], "level": c["level"], "effective": c["effective"], "next": c["next"],
        "dropped_by": sorted({d["event"] for d in c["drops"]}), "still_needs": c["still_needs"],
        "evidence": [{k: e[k] for k in ("proof", "has", "need", "met")} for e in c["evidence"]],
    } for c in out["capabilities"]]}


def fence_table() -> dict[str, str]:
    """docs/governance.md's fences: id -> the fence, in its words. A charter
    that can't be read is an error, never a charter without fences: that
    would refuse a real fence as one nobody named."""
    try:
        text = (hand.root() / "docs" / "governance.md").read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        raise hand.HandError(f"could not read the fences in docs/governance.md ({type(exc).__name__})") from exc
    section = text.split("\n## The fences\n", 1)[-1].split("\n## ", 1)[0]
    out: dict[str, str] = {}
    for line in section.splitlines():
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) == 4 and re.fullmatch(r"[a-z][a-z0-9-]*", cells[0]):
            out[cells[0]] = cells[1]
    return out


def fences(_args: Any = None, _body: Any = None) -> Mapping[str, Any]:
    a = _autonomy()
    return {"fences": [{"id": k, "fence": v} for k, v in fence_table().items()],
            "capabilities": [f"ladder:{c}" for c in a.CAPABILITIES]}


def _clean(body: Any) -> dict[str, str]:
    if not isinstance(body, dict):
        raise hand.Refused("a proposal is a JSON object", rule="shape")
    extra = set(body) - set(FIELDS)
    if extra:
        raise hand.Refused(f"unknown fields: {', '.join(ascii(name) for name in sorted(extra))}", rule="shape")
    out = {}
    for name, limit in FIELDS.items():
        value = body.get(name)
        if not isinstance(value, str) or not value.strip():
            raise hand.Refused(f"a proposal needs {name}", rule="shape")
        if len(value) > limit:
            raise hand.Refused(f"{name} is over {limit} characters", rule="shape")
        try:
            value.encode("utf-8")
        except UnicodeEncodeError:  # JSON's "\ud800": half a character, which nothing can publish
            raise hand.Refused(f"{name} is not valid Unicode text", rule="shape") from None
        out[name] = value.strip()
    return out


def _quoted(value: str) -> str:
    """The model's words as a markdown quote, so a heading, an open code fence
    or a comment in them ends with the quote and can't forge or hide the
    ladder's section. Raw HTML would outlive the quote, so tags are escaped.
    The house style goes first: its dash rule eats the line breaks around a
    dash, which on the built body would join a section to the next heading."""
    text = apply_house_style(value, max_length=len(value) * 2, strip_handles=False).text
    text = re.sub(r"<(?=[A-Za-z/!?])", "&lt;", text).replace("`", "&#96;")
    return "\n".join(f"> {line}".rstrip() for line in text.splitlines())


def build(fields: Mapping[str, str]) -> dict[str, str]:
    """The issue: the fence named, the ask, Teeny's evidence, the ladder's own
    numbers, what it would do, the risk."""
    fence = fields["fence"]
    lines: list[str]
    if fence.startswith("ladder:"):
        cap = fence.split(":", 1)[1]
        got = {c["capability"]: c for c in report()["capabilities"]}.get(cap)
        if got is None:
            raise hand.Refused(f"no capability {cap!r} on the ladder", rule="fence")
        named = f"the autonomy ladder: `{cap}`, at L{got['level']}"
        ladder = [f"- level: L{got['level']}" + (f" (dropped to L{got['effective']})" if got["effective"] != got["level"]
                                                 else ""),
                  "- still needed for the next level, by the ladder's own count: "
                  + ("; ".join(got["still_needs"]) or "nothing; the evidence is in")]
    elif fence in (table := fence_table()):
        named = f"`{fence}`: {table[fence]}"
        ladder = ["- this is a fence, not a level: it moves only by the operator's pull request"]
    else:
        raise hand.Refused(f"no fence {fence!r} in docs/governance.md (hands/ladder fences)", rule="fence")
    lines = [f"**Fence:** {named}", "", "## What I am asking for", "", _quoted(fields["ask"]), "",
             "## My evidence", "", _quoted(fields["evidence"]), "",
             "## What the ladder says (frozen code, not me)", "", *ladder, "",
             "## What I would do with it", "", _quoted(fields["would_do"]), "",
             "## What could go wrong", "", _quoted(fields["risk"]), "",
             "---", "A fence proposal from Teeny (docs/governance.md, \"How a fence changes\"). It changes nothing "
             "by itself: the operator answers here, and lands any change in a pull request of their own."]
    return {"title": f"fence-proposal: {fields['title']}", "body": "\n".join(lines)}


def _recent(conn) -> int:
    since = hand.now() - PROPOSAL_DAYS * 86400
    return conn.execute("SELECT COUNT(*) FROM fence_proposals WHERE at >= ?", (since,)).fetchone()[0]


class _TrackCreate:
    """Forwards to a GitHubApi while recording whether `open_issue` was
    reached: pre-create reads (search/policy) that fail with 5xx or timeout
    never sent a create request, so they can safely release the weekly claim."""

    def __init__(self, gh: Any) -> None:
        self._gh = gh
        self.attempted = False

    def open_issue(self, *args: Any, **kwargs: Any) -> Any:
        self.attempted = True
        return self._gh.open_issue(*args, **kwargs)

    def __getattr__(self, name: str) -> Any:
        return getattr(self._gh, name)


def _never_opened(exc: Exception, create_attempted: bool) -> bool:
    """Whether a failed open surely left no issue: either `open_issue` was
    never reached (pre-create reads/guards failed), or a rule / GitHub 4xx
    refused it. A dropped answer or 5xx during create may have opened one."""
    if not create_attempted:
        return True
    from ..gh import client  # noqa: PLC0415

    if isinstance(exc, client.GitHubError):
        return exc.status is not None and exc.status < 500
    return isinstance(exc, (hand.Refused, hand.HandError))


def _settle(conn: sqlite3.Connection, sql: str, params: tuple[Any, ...]) -> None:
    """Updates the claimed row once GitHub has answered. Logged, never raised:
    the claim already holds the week, and an error here would hide what
    became of the issue."""
    try:
        with hand.transaction(conn):
            conn.execute(sql, params)
    except sqlite3.Error as exc:
        print(f"hands/ladder: could not update the proposal's row: {type(exc).__name__}", file=sys.stderr)


def propose(_args: Any, body: Any, gh: Any = None) -> Mapping[str, Any]:
    from ..gh import actions, client  # noqa: PLC0415

    fields = _clean(body)
    issue = build(fields)
    repo = hand.setting("LADDER_ISSUE_REPO", DEFAULT_REPO) or DEFAULT_REPO
    conn = hand.open_db(_SCHEMA)
    try:
        if _recent(conn):
            raise hand.Refused(f"one fence proposal in {PROPOSAL_DAYS} days; the last is still recent", rule="weekly")
    finally:
        conn.close()
    with hand.lock("fence-proposal", timeout=30):
        conn = hand.open_db(_SCHEMA)
        try:
            claim = None
            with hand.transaction(conn):
                if _recent(conn):
                    raise hand.Refused(f"one fence proposal in {PROPOSAL_DAYS} days", rule="weekly")
                if not hand.dry_run():
                    claim = conn.execute("INSERT INTO fence_proposals (at, fence, repo) VALUES (?, ?, ?)",
                                         (hand.now(), fields["fence"], repo)).lastrowid
            tracked = None
            try:
                if not hand.dry_run():
                    tracked = _TrackCreate(gh or client.GitHubApi.from_settings())
                got = actions.open_issue({"repo": repo, **issue}, tracked if tracked is not None else gh)
            except Exception as exc:
                if claim is not None and _never_opened(exc, bool(tracked and tracked.attempted)):
                    _settle(conn, "DELETE FROM fence_proposals WHERE id = ?", (claim,))
                raise
            if got.get("dry_run"):
                if claim is not None:
                    _settle(conn, "DELETE FROM fence_proposals WHERE id = ?", (claim,))
                return {"dry_run": True, "would_open_issue": repo, "label": LABEL, "fence": fields["fence"],
                        "title": got["title"], "body": got["body"]}
            _settle(conn, "UPDATE fence_proposals SET number = ? WHERE id = ?", (got.get("number"), claim))
        finally:
            conn.close()
    labelled = False
    if got.get("number"):
        owner, name = client.split_repo(repo)
        try:
            api = gh or client.GitHubApi.from_settings()
            api.call("POST", f"/repos/{owner}/{name}/issues/{int(got['number'])}/labels", body={"labels": [LABEL]})
            labelled = True
        except Exception:  # noqa: BLE001 - the issue is open either way; the title says what it is
            labelled = False
    return {"opened_issue": repo, "number": got.get("number"), "html_url": got.get("html_url"), "label": labelled,
            "fence": fields["fence"]}


def parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="hands/ladder", description="The autonomy ladder, and fence proposals.")
    verbs = p.add_subparsers(dest="verb")
    verbs.add_parser("report").set_defaults(handler=report)
    verbs.add_parser("fences").set_defaults(handler=fences)
    verbs.add_parser("propose").set_defaults(handler=lambda a, b: propose(a, b), takes_body=True)
    return p


def main(argv: list[str]) -> int:
    return hand.run("ladder", parser(), argv)
