"""The desk: how a scheduled agent takes and hands back its work with
nothing but file tools.

A cron shell job (bin/tasks-desk) runs a hand's `desk`
verb outside any model turn. It first settles: reads the report the agent
left in state/workbench/desk/<name>-done.json and passes it to the hand's
own `done`, with every rule that applies there. Then it claims: the hand's
`next`, written to state/workbench/desk/<name>.json for the agent's next
run. The agent reads one file and writes one file, inside state/workbench/,
the only folder its file tools reach (docs/architecture.md, section 6a).

A report the hand refuses is kept beside it as <name>-done.rejected.json
with the reason, and the reason is put on the next offer, so the agent sees
why and the desk never loops on it. That holds for anything left under the
report's name: a link, a folder, a pipe or JSON no parser can take is set
aside the same way, never followed or waited on.

A settled report takes its offer off the desk before the next claim, so a
claim that fails never leaves finished work out to be done twice. One pass
runs at a time per desk (state/locks/desk-<name>.lock).

A report left while the desk offered nothing (its job or task was null)
that names no job or task either only says there was nothing to do: it is
removed and noted in the desk's result as `discarded`, never refused, never
put on the next offer and never told to the mind.

Either way the outcome goes into Teeny's mind's inbox (teeny_hands.stimuli)
as an `operator` report: the mind asked for the work, so it
hears how it went. A settled report that already wrote its own stimulus
(`stimulus` in what `done` answered, as a finished news task does) is not
told twice.
"""

from __future__ import annotations

import errno
import json
import os
import shutil
import stat
import sys
from pathlib import Path
from typing import Any, Callable, Mapping

from . import hand

#: The desk's name -> who reports, as the mind's inbox names them.
#: (The builder's `build` desk is retired, 2026-11-24.)
REPORTERS = {"task": "operator"}
#: The desk's name -> the key its offer puts the work under; the report
#: names it as `<key>_id`.
OFFERED = {"task": "task"}
#: The most of a report (or offer) the desk reads; a real one is a few KB.
MAX_FILE_BYTES = 1024 * 1024
#: The most of a refusal's reason the next offer and the inbox carry: it may
#: quote the report.
REASON_CHARS = 2000


def folder() -> Path:
    path = hand.state_dir() / "workbench" / "desk"
    path.mkdir(parents=True, exist_ok=True)
    return path


def _relative(path: Path) -> str:
    return str(path.resolve().relative_to(hand.root().resolve()))


def _unprotect_tree(root: Path) -> None:
    """Restore owner rwx on directories under `root` so rmtree can clear
    read-only or unsearchable subtrees, never following symlinks."""
    stack = [root]
    while stack:
        cur = stack.pop()
        try:
            st = os.lstat(cur)
        except OSError:
            continue
        if not stat.S_ISDIR(st.st_mode):
            continue
        if (st.st_mode & stat.S_IRWXU) != stat.S_IRWXU:
            try:
                os.chmod(cur, stat.S_IMODE(st.st_mode) | stat.S_IRWXU)
            except OSError:
                continue
        try:
            with os.scandir(cur) as entries:
                for entry in entries:
                    try:
                        if entry.is_dir(follow_symlinks=False):
                            stack.append(Path(entry.path))
                    except OSError:
                        pass
        except OSError:
            pass


def _remove(path: Path) -> None:
    """Takes whatever is at `path` away, if anything: a folder whole, a link
    itself and never what it points to."""
    if path.is_dir() and not path.is_symlink():
        try:
            shutil.rmtree(path)
        except PermissionError:
            _unprotect_tree(path)
            shutil.rmtree(path)
    else:
        path.unlink(missing_ok=True)


def _move(source: Path, target: Path) -> None:
    """Renames `source` over `target`, whatever kind either is: os.replace
    alone refuses a file over a folder and a folder over a file."""
    if (target.is_dir() and not target.is_symlink()) or (source.is_dir() and not source.is_symlink()):
        _remove(target)
    os.replace(source, target)


def _write(path: Path, payload: Mapping[str, Any]) -> None:
    text = json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True, allow_nan=False) + "\n"
    tmp = path.with_suffix(".tmp")
    # The agent can write in this folder, so the name is cleared and made
    # anew ("x"): a link left there is never written through.
    _remove(tmp)
    try:
        with open(tmp, "x", encoding="utf-8") as fh:
            fh.write(text)
        _move(tmp, path)
    except BaseException:
        tmp.unlink(missing_ok=True)
        raise


def _read(path: Path) -> Any:
    """The JSON in a file the agent can write. Refused unless it is a plain
    file of at most MAX_FILE_BYTES (a link is not followed, a pipe is not
    waited on); ValueError when it is not JSON."""
    try:
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK | os.O_CLOEXEC)
    except OSError as exc:
        if exc.errno in (errno.ELOOP, errno.ENXIO):  # a link, a socket
            raise hand.Refused(f"{path.name} must be a plain file") from exc
        raise
    try:
        if not stat.S_ISREG(os.fstat(fd).st_mode):
            raise hand.Refused(f"{path.name} must be a plain file")
        with open(fd, "rb", closefd=False) as fh:
            raw = fh.read(MAX_FILE_BYTES + 1)
    finally:
        os.close(fd)
    if len(raw) > MAX_FILE_BYTES:
        raise hand.Refused(f"{path.name} is over {MAX_FILE_BYTES} bytes")
    try:
        return json.loads(raw.decode("utf-8"))
    except RecursionError:
        raise ValueError(f"{path.name} is nested too deeply") from None


def _reason(exc: Exception) -> str:
    """Why a report was refused, as text that can be written anywhere: a
    reason may quote the report, and JSON's \\ud800 is a character no UTF-8
    file, database or stdout takes."""
    text = exc.reason if isinstance(exc, hand.Refused) else str(exc)
    return text[:REASON_CHARS].encode("utf-8", "replace").decode("utf-8")


def run(name: str, settle: Callable[[Any], Mapping[str, Any]], claim: Callable[[bool], Mapping[str, Any]],
        shape: str, present: Callable[[dict[str, Any]], dict[str, Any]] | None = None) -> dict[str, Any]:
    """Settles `<name>-done.json` with `settle`, then writes `claim(turned_away)`
    to `<name>.json`, telling the agent where and how to report. `turned_away`
    is True when this pass refused the report the run left: that run did
    report, so its claim is still the agent's to resume. `present`, when
    given, rewrites the offer into what the agent is shown (paths relative
    to its own root, for an agent rooted below the checkout)."""
    # Two passes at once (cron's and one by hand) would settle one report twice.
    with hand.lock(f"desk-{name}"):
        return _pass(name, settle, claim, shape, present)


def _pass(name: str, settle: Callable[[Any], Mapping[str, Any]], claim: Callable[[bool], Mapping[str, Any]],
          shape: str, present: Callable[[dict[str, Any]], dict[str, Any]] | None) -> dict[str, Any]:
    """One pass of the desk (`run`), under its lock."""
    desk = folder()
    offer_path, report_path = desk / f"{name}.json", desk / f"{name}-done.json"
    rejected_path = desk / f"{name}-done.rejected.json"
    reason_path = desk / f"{name}-done.rejected.reason.json"
    settled: dict[str, Any] | None = None
    rejected: str | None = None
    discarded: str | None = None
    # lexists: a link to nowhere is still something left under the report's name.
    if os.path.lexists(report_path) and _nothing_to_report(name, offer_path, report_path):
        report_path.unlink()
        discarded = f"{report_path.name} named no {OFFERED[name]} and none was offered"
    elif os.path.lexists(report_path):
        try:
            settled = dict(settle(_read(report_path)))
        except (ValueError, OverflowError, RecursionError, OSError, hand.Refused, hand.HandError) as exc:
            # A path in the report too long for the system is the report's
            # fault. Any other OSError (a full disk) is the box's: the report
            # stays for the next pass.
            if isinstance(exc, OSError) and exc.errno != errno.ENAMETOOLONG:
                raise
            rejected = _reason(exc)
            _move(report_path, rejected_path)
            _write(reason_path, {"reason": rejected})
        else:
            # The offer first: from here on its work is done, and an agent
            # that starts before the next claim is written must not redo it.
            for path in (offer_path, report_path, rejected_path, reason_path):
                _remove(path)
    if rejected is None and not os.path.lexists(rejected_path):
        # A reason with no refused report beside it is about an earlier job.
        # The agent lists this folder, and on 2026-11-22 the (since retired) builder took a
        # reason eight days old as the verdict on the job in front of it.
        _remove(reason_path)
    _tell_the_mind(name, settled, rejected)
    offer = dict(claim(rejected is not None))
    offer["report_to"] = _relative(report_path)
    # The same file, absolute, for an agent rooted at the checkout. A
    # `present` that roots the agent elsewhere (as the retired builder was,
    # at state/workbench/) drops it, so the agent has one path and no second form.
    offer["report_to_path"] = str(report_path.resolve())
    offer["report_shape"] = shape
    if rejected:
        offer["last_report_rejected"] = rejected
    if present is not None:
        offer = present(offer)
    _write(offer_path, offer)
    return {"settled": settled, "rejected": rejected, "discarded": discarded, "offer": _relative(offer_path),
            "offered": offer.get("job", offer.get("task"))}


def _cron_store() -> Any:
    """bin/lib/cron_store.py: the one reader of the core's cron jobs and runs (the scheduler is
    OpenClaw's automations; bin/lib/cron_store.py says how they are read)."""
    import importlib.util

    loaded = sys.modules.get("cron_store")
    if loaded is not None:
        return loaded
    path = Path(__file__).resolve().parents[3] / "bin" / "lib" / "cron_store.py"
    spec = importlib.util.spec_from_file_location("cron_store", path)
    module = importlib.util.module_from_spec(spec)  # type: ignore[arg-type]
    sys.modules["cron_store"] = module
    spec.loader.exec_module(module)  # type: ignore[union-attr]
    return module


def last_run(job: str, since: float) -> str | None:
    """What the newest ended run of the cron job JOB that started at or after
    SINCE said, whole: the agent's final message. None when there is none, or
    the core's cron history cannot be read. Read-only, as bin/crons reads it."""
    store = _cron_store()
    try:
        ids = {j["id"] for j in store.jobs() if j.get("name") == job}
        runs = store.runs()
    except store.Unavailable:
        return None
    ended = [r for r in runs if str(r.get("job_id")) in ids and isinstance(r.get("started_ms"), (int, float))
             and r["started_ms"] >= int(since * 1000) and r.get("finished_ms") is not None]
    if not ended:
        return None
    newest = max(ended, key=lambda r: r.get("seq") or 0)
    said = str(newest.get("output") or "").strip()
    return said or None


def _nothing_to_report(name: str, offer_path: Path, report_path: Path) -> bool:
    """True when the desk last offered no work and the report names none:
    the agent ran idle and wrote about it. Anything unreadable is not this
    case; it goes to the hand's `done` and is refused there as before."""
    key = OFFERED.get(name)
    if key is None:
        return False
    try:
        offer = _read(offer_path)
        report = _read(report_path)
    except (OSError, ValueError, hand.Refused):
        return False
    if not isinstance(offer, dict) or not isinstance(report, dict):
        return False
    return key in offer and offer[key] is None and report.get(f"{key}_id") is None


def _tell_the_mind(name: str, settled: Mapping[str, Any] | None, rejected: str | None) -> None:
    """A report that landed (or was turned away) becomes one stimulus. The
    inbox is a side channel: failing to write it never fails the desk."""
    if (settled is None and rejected is None) or (settled is not None and settled.get("stimulus")):
        return
    from . import stimuli

    who = REPORTERS.get(name, name)
    if who not in stimuli.SURFACES:
        return
    try:
        if settled is not None:
            work = settled.get("job_id", settled.get("task_id", "?"))
            status = settled.get("status", "done")
            detail = {k: v for k, v in settled.items() if k not in ("job_id", "task_id", "status")}
            text = f"the {who} reported on {name} {work}: {status}"
            if detail:
                text += "\n" + json.dumps(detail, ensure_ascii=False, sort_keys=True)[:1500]
            stimuli.add(who, "report", f"{name}:{work}:{status}", text, payload=dict(settled))
        else:
            stimuli.add(who, "report_rejected", f"{name}:{hand.now():.0f}",
                        f"the {who}'s report was turned away: {rejected}", payload={"reason": rejected})
    except Exception as exc:  # noqa: BLE001 - a side channel (a locked hands.db is sqlite3.Error)
        print(f"desk: could not tell the mind about the {name} report: {exc}", file=sys.stderr)
