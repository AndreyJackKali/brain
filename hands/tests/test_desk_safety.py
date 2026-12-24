"""teeny_hands.desk against what can be left in the one folder an agent
writes: nothing there may stop the desk, be followed out of it, or put
finished work back out."""

from __future__ import annotations

import contextlib
import errno
import io
import json
import os
import signal
import sqlite3
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "lib"))

# The cron readers go through bin/lib/cron_store.py; with no storage.db here they read nothing.
os.environ.setdefault("TEENY_CRON_BACKEND", "sqlite")

from teeny_hands import desk, hand, stimuli  # noqa: E402
from teeny_hands.tasks import queue  # noqa: E402

T0 = 1_789_369_200.0
DONE = {"task_id": 1, "status": "ok"}


class Scratch(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve() / "root"
        self.root.mkdir()
        self.outside = self.root.parent / "outside"
        self.outside.write_text("precious")
        env = mock.patch.dict(os.environ, {"TEENY_ROOT": str(self.root), "TEENY_NOW": str(T0),
                                           "TEENY_CRON_BACKEND": "sqlite"})
        env.start()
        self.addCleanup(env.stop)
        for name in ("TEENY_STORAGE", "OPENHUMAN_WORKSPACE", "DRY_RUN"):
            os.environ.pop(name, None)
        cache = mock.patch.object(hand, "_ENV_CACHE", None)
        cache.start()
        self.addCleanup(cache.stop)
        self.desk = desk.folder()
        self.offer = self.desk / "task.json"
        self.report = self.desk / "task-done.json"
        self.rejected = self.desk / "task-done.rejected.json"
        self.reason = self.desk / "task-done.rejected.reason.json"
        self.settled: list = []
        self.claims: list[bool] = []
        # A desk that waits on a pipe fails its test, not the whole suite.
        old = signal.signal(signal.SIGALRM, self._too_long)
        signal.alarm(20)
        self.addCleanup(signal.signal, signal.SIGALRM, old)
        self.addCleanup(signal.alarm, 0)

    @staticmethod
    def _too_long(*_):
        raise AssertionError("the desk hung")

    def settle(self, report):
        self.settled.append(report)
        return dict(DONE)

    def claim(self, turned_away):
        self.claims.append(turned_away)
        return {"task": {"task_id": 2}}

    def run_desk(self, settle=None, claim=None, **more):
        return desk.run("task", settle or self.settle, claim or self.claim, "shape", **more)

    def told(self):
        return stimuli.take(max_items=10, max_chars=50_000)["stimuli"]

    def assert_refused(self, out, words):
        """Set aside once, with its reason on the offer, and gone by the next pass."""
        self.assertIn(words, out["rejected"])
        self.assertEqual((out["settled"], self.claims), (None, [True]))
        self.assertFalse(os.path.lexists(self.report))
        self.assertTrue(os.path.lexists(self.rejected))
        self.assertEqual(json.loads(self.reason.read_text())["reason"], out["rejected"])
        self.assertEqual(json.loads(self.offer.read_text())["last_report_rejected"], out["rejected"])
        self.assertIsNone(self.run_desk()["rejected"])
        self.assertEqual(self.claims, [True, False])


class ContractTest(Scratch):
    """What every caller relies on, unchanged."""

    def test_a_report_settles_and_the_next_offer_is_written(self):
        self.offer.write_text('{"task": {"task_id": 1}}')
        self.rejected.write_text("{}")
        self.reason.write_text('{"reason": "old"}')
        self.report.write_text('{"task_id": 1, "notes": "café"}', encoding="utf-8")
        out = self.run_desk()
        self.assertEqual(self.settled, [{"task_id": 1, "notes": "café"}])
        self.assertEqual(out, {"settled": DONE, "rejected": None, "discarded": None,
                               "offer": "state/workbench/desk/task.json", "offered": {"task_id": 2}})
        self.assertEqual(json.loads(self.offer.read_text()), {
            "task": {"task_id": 2}, "report_to": "state/workbench/desk/task-done.json",
            "report_to_path": str(self.report), "report_shape": "shape"})
        self.assertEqual([p.name for p in self.desk.iterdir()], ["task.json"])
        [told] = self.told()
        self.assertEqual((told["surface"], told["kind"], told["ref"]), ("operator", "report", "task:1:ok"))

    def test_an_idle_report_is_discarded(self):
        self.offer.write_text('{"task": null}')
        self.report.write_text('{"task_id": null}')
        out = self.run_desk()
        self.assertIn("none was offered", out["discarded"])
        self.assertEqual((self.settled, out["rejected"], self.told()), ([], None, []))
        self.assertEqual([p.name for p in self.desk.iterdir()], ["task.json"])

    def test_present_rewrites_what_the_agent_is_shown(self):
        self.run_desk(present=lambda offer: {"task": offer["task"], "mine": True})
        self.assertEqual(json.loads(self.offer.read_text()), {"task": {"task_id": 2}, "mine": True})

    def test_the_offer_keeps_the_umask_so_another_user_may_read_it(self):
        old = os.umask(0o022)
        self.addCleanup(os.umask, old)
        self.run_desk()
        self.assertEqual(self.offer.stat().st_mode & 0o777, 0o644)


class NotAPlainFileTest(Scratch):
    def test_a_folder_under_the_reports_name(self):
        (self.report / "x").mkdir(parents=True)
        self.assert_refused(self.run_desk(), "plain file")

    def test_a_link_out_is_not_followed(self):
        self.outside.write_text('{"task_id": 1}')
        self.report.symlink_to(self.outside)
        self.assert_refused(self.run_desk(), "plain file")
        self.assertEqual(self.settled, [])
        self.assertEqual(self.outside.read_text(), '{"task_id": 1}')

    def test_a_link_to_nowhere(self):
        self.report.symlink_to(self.root.parent / "nowhere")
        self.assert_refused(self.run_desk(), "plain file")

    def test_a_pipe_is_not_waited_on(self):
        os.mkfifo(self.report)
        self.assert_refused(self.run_desk(), "plain file")

    def test_a_pipe_as_the_offer_is_not_waited_on(self):
        os.mkfifo(self.offer)
        self.report.write_text('{"task_id": 1}')
        self.assertEqual(self.run_desk()["settled"], DONE)
        self.assertTrue(self.offer.is_file())

    def test_a_refused_folder_makes_way_for_a_refused_file_and_back(self):
        def no(_):
            raise hand.Refused("no")

        for folder in (True, False, True):
            with self.subTest(folder=folder):
                if folder:
                    (self.report / "x").mkdir(parents=True)
                else:
                    self.report.write_text("{}")
                self.assertIsNotNone(self.run_desk(settle=no)["rejected"])
                self.assertEqual(self.rejected.is_dir(), folder)

    def test_a_settled_report_clears_a_refused_folder(self):
        self.rejected.mkdir()
        self.reason.mkdir()
        self.report.write_text('{"task_id": 1}')
        self.assertEqual(self.run_desk()["settled"], DONE)
        self.assertEqual([p.name for p in self.desk.iterdir()], ["task.json"])

    def test_a_folder_under_the_offers_name_is_replaced(self):
        (self.offer / "x").mkdir(parents=True)
        self.run_desk()
        self.assertEqual(json.loads(self.offer.read_text())["task"], {"task_id": 2})

    def test_removing_a_linked_folder_leaves_what_it_points_to(self):
        kept = self.root.parent / "kept"
        kept.mkdir()
        (kept / "file").write_text("x")
        self.rejected.symlink_to(kept)
        self.report.write_text('{"task_id": 1}')
        self.run_desk()
        self.assertFalse(os.path.lexists(self.rejected))
        self.assertTrue((kept / "file").exists())

    def test_read_only_stale_tmp_and_nested_directories_are_removed_without_following_links(self):
        outside_dir = self.root.parent / "outside_ro"
        outside_dir.mkdir()
        outside_file = outside_dir / "keep.txt"
        outside_file.write_text("precious")
        outside_dir.chmod(0o555)
        self.addCleanup(lambda: outside_dir.chmod(0o755))

        stale = self.desk / "task.tmp"
        nested = stale / "nested"
        nested.mkdir(parents=True)
        (nested / "child").write_text("junk")
        (stale / "link_out").symlink_to(outside_dir)
        nested.chmod(0o000)
        stale.chmod(0o555)
        self.addCleanup(lambda: (stale.exists() and desk._unprotect_tree(stale)))

        # Simulate non-root PermissionError even when tests run as root.
        real_rmtree = desk.shutil.rmtree
        calls = {"n": 0}

        def rmtree_enforcing_perms(target, *args, **kwargs):
            calls["n"] += 1
            if calls["n"] == 1 and (os.lstat(target).st_mode & 0o700) != 0o700:
                raise PermissionError(errno.EACCES, "Permission denied", str(target))
            return real_rmtree(target, *args, **kwargs)

        with mock.patch.object(desk.shutil, "rmtree", side_effect=rmtree_enforcing_perms):
            self.run_desk()

        self.assertFalse(os.path.lexists(stale))
        self.assertEqual(json.loads(self.offer.read_text())["task"], {"task_id": 2})
        # Symlink target permissions and contents were untouched.
        self.assertEqual(outside_dir.stat().st_mode & 0o777, 0o555)
        self.assertEqual(outside_file.read_text(), "precious")


class PoisonReportTest(Scratch):
    def test_nested_past_the_parser(self):
        self.report.write_text("[" * 200_000)
        self.assert_refused(self.run_desk(), "nested too deeply")

    def test_nested_past_the_parser_while_nothing_was_offered(self):
        self.offer.write_text('{"task": null}')
        self.report.write_text("[" * 200_000)
        self.assert_refused(self.run_desk(), "nested too deeply")

    def test_not_utf8(self):
        self.report.write_bytes(b"\xff\xfe{}")
        self.assert_refused(self.run_desk(), "utf-8")

    def test_empty_or_cut_short(self):
        for text in ("", '{"task_id": 1'):
            with self.subTest(text=text):
                self.claims.clear()
                self.report.write_text(text)
                self.assert_refused(self.run_desk(), "line 1")

    def test_the_size_is_bounded(self):
        body = '{"task_id": 1}'
        self.report.write_text(body + " " * (desk.MAX_FILE_BYTES - len(body)))
        self.assertEqual(self.run_desk()["settled"], DONE)
        self.claims.clear()
        self.report.write_text(body + " " * (desk.MAX_FILE_BYTES - len(body) + 1))
        self.assert_refused(self.run_desk(), "over")

    def test_a_reason_quoting_a_lone_surrogate_is_written_and_printed(self):
        def no(report):
            raise hand.HandError(f"unknown field {next(iter(report))}")

        self.report.write_text('{"\\ud800": 1}')
        out = self.run_desk(settle=no)
        json.dumps(out, ensure_ascii=False).encode("utf-8")  # hand.emit prints it
        self.assertEqual([s["kind"] for s in self.told()], ["report_rejected"])
        self.assert_refused(out, "unknown field ?")

    def test_a_long_reason_is_cut(self):
        def no(_):
            raise hand.Refused("k" * 50_000)

        self.report.write_text("{}")
        self.assertEqual(len(self.run_desk(settle=no)["rejected"]), desk.REASON_CHARS)

    def test_no_descriptor_is_left_open(self):
        fds = Path("/proc/self/fd")
        if not fds.is_dir():
            self.skipTest("needs /proc")
        folder, pipe, junk, big = (self.desk / n for n in ("folder", "pipe", "junk", "big"))
        folder.mkdir()
        os.mkfifo(pipe)
        junk.write_text("x")
        big.write_bytes(b" " * (desk.MAX_FILE_BYTES + 1))
        before = len(list(fds.iterdir()))
        for path in (folder, pipe, junk, big):
            with self.assertRaises((ValueError, hand.Refused)):
                desk._read(path)
        self.assertEqual(len(list(fds.iterdir())), before)


class BoxTroubleTest(Scratch):
    """Trouble that is not the report's never costs the report."""

    def test_a_full_disk_or_a_locked_store_keeps_the_report(self):
        for error in (OSError(errno.ENOSPC, "No space left on device"), sqlite3.OperationalError("database is locked")):
            with self.subTest(error=error):
                self.offer.write_text('{"task": {"task_id": 1}}')
                self.report.write_text('{"task_id": 1}')
                with self.assertRaises(type(error)):
                    self.run_desk(settle=mock.Mock(side_effect=error))
                self.assertTrue(self.report.exists())
                self.assertTrue(self.offer.exists())
                self.assertFalse(self.rejected.exists())
                self.assertEqual(self.claims, [])

    def test_an_inbox_that_cannot_be_written_never_stops_the_desk(self):
        for error in (sqlite3.OperationalError("database is locked"), OSError("disk"), TypeError("not JSON")):
            with self.subTest(error=error), mock.patch.object(stimuli, "add", side_effect=error), \
                    contextlib.redirect_stderr(io.StringIO()) as said:
                self.report.write_text('{"task_id": 1}')
                self.assertEqual(self.run_desk()["offered"], {"task_id": 2})
                self.assertIn("could not tell the mind", said.getvalue())

    def test_settled_work_is_off_the_desk_when_the_next_claim_fails(self):
        self.offer.write_text('{"task": {"task_id": 1}}')
        self.report.write_text('{"task_id": 1}')
        with self.assertRaises(hand.HandError):
            self.run_desk(claim=mock.Mock(side_effect=hand.HandError("timed out")))
        self.assertEqual(list(self.desk.iterdir()), [])

    def test_a_refused_reports_offer_stays_when_the_next_claim_fails(self):
        self.offer.write_text('{"task": {"task_id": 1}}')
        self.report.write_text("nope")
        with self.assertRaises(hand.HandError):
            self.run_desk(claim=mock.Mock(side_effect=hand.HandError("timed out")))
        self.assertEqual(json.loads(self.offer.read_text())["task"], {"task_id": 1})

    def test_two_passes_at_once_settle_a_report_once(self):
        self.report.write_text('{"task_id": 1}')
        settling, go = threading.Event(), threading.Event()
        outs, errors = [], []

        def slow(report):
            settling.set()
            go.wait(5)
            return self.settle(report)

        def one():
            try:
                outs.append(self.run_desk(settle=slow))
            except Exception as exc:  # noqa: BLE001 - asserted below
                errors.append(exc)

        first, second = threading.Thread(target=one), threading.Thread(target=one)
        first.start()
        self.assertTrue(settling.wait(5))
        second.start()
        second.join(0.3)
        go.set()
        first.join(10)
        second.join(10)
        self.assertEqual((errors, len(self.settled), len(outs)), ([], 1, 2))
        self.assertEqual([o["rejected"] for o in outs], [None, None])


class WriteTest(Scratch):
    def test_a_link_at_the_temporary_name_is_not_written_through(self):
        (self.desk / "task.tmp").symlink_to(self.outside)
        self.run_desk()
        self.assertEqual(self.outside.read_text(), "precious")
        self.assertFalse(self.offer.is_symlink())
        self.assertEqual([p.name for p in self.desk.iterdir()], ["task.json"])

    def test_a_link_at_the_offers_name_is_replaced_not_followed(self):
        self.offer.symlink_to(self.outside)
        self.run_desk()
        self.assertEqual(self.outside.read_text(), "precious")
        self.assertFalse(self.offer.is_symlink())

    def test_a_write_that_fails_keeps_the_old_file_and_no_scraps(self):
        self.offer.write_text("old")
        with mock.patch.object(desk.os, "replace", side_effect=OSError(errno.EIO, "io")), self.assertRaises(OSError):
            desk._write(self.offer, {"a": 1})
        with self.assertRaises(UnicodeEncodeError):
            desk._write(self.offer, {"a": "\ud800"})
        self.assertEqual(self.offer.read_text(), "old")
        self.assertEqual([p.name for p in self.desk.iterdir()], ["task.json"])


class OperatorDeskTest(Scratch):
    """The one real caller, hands/tasks desk: a report its `done` cannot
    take is refused, and the claim stays the operator's."""

    def test_a_report_done_chokes_on_is_refused_and_the_claim_resumed(self):
        (self.root / "deploy").mkdir()
        repo = Path(__file__).resolve().parents[2]
        for name in ("browser-allow.txt", "browser-deny.txt"):
            (self.root / "deploy" / name).write_text((repo / "deploy" / name).read_text())
        tid = queue.add({"goal": "g", "start_url": "https://github.com/tiny-terminal", "done_when": "d"},
                        source="operator")["task_id"]
        queue.desk()
        body = {"task_id": tid, "outcome": "ok", "notes": "n"}
        for label, more in (("an id past SQLite's integers", {"task_id": 10**30}),
                            ("an id that is a truth value", {"task_id": True}),
                            ("an id that is not a number", {"task_id": float("nan")}),
                            ("a path past the system's limit", {"screenshots": ["state/media/" + "a" * 300 + ".png"]}),
                            ("a field that is half a character", {"\ud800": 1})):
            with self.subTest(label):
                self.report.write_text(json.dumps({**body, **more}))
                out = queue.desk()
                self.assertTrue(out["rejected"])
                self.assertEqual((out["offered"]["task_id"], out["offered"]["resumed"]), (tid, True))
                self.assertFalse(self.report.exists())
        self.report.write_text(json.dumps(body))
        out = queue.desk()
        self.assertEqual((out["settled"]["status"], out["offered"]), ("ok", None))


if __name__ == "__main__":
    unittest.main()
