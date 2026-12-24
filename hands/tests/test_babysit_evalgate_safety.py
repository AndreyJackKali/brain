"""evalgate.py fails closed: a verdict file that is not a plain, readable one
is no verdict, a write never tears or follows a link, and a task set that
cannot be read is the operator's, never "no eval task reaches this change"."""

from __future__ import annotations

import json
import os
import shutil
import signal
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "lib"))

from teeny_hands import hand  # noqa: E402
from teeny_hands.babysit import evalgate, policy  # noqa: E402

HEAD = "a" * 40
OTHER = "b" * 40
TASKS = Path(__file__).resolve().parents[2] / "evals" / "tasks"
REACHED = ["brain/playbooks/gm.md"]
UNREACHED = ["brain/narrative/chronicle/gen-3.md"]


class Scratch(unittest.TestCase):
    def setUp(self) -> None:
        self.root = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.root, True)
        self.heldout = self.root / "held"
        self.heldout.mkdir()
        self.settings: dict[str, str] = {}
        for patcher in (
            mock.patch.dict(os.environ, {"TEENY_ROOT": str(self.root), "EVAL_HELDOUT_DIR": str(self.heldout)}),
            mock.patch.object(policy, "eval_affected_on", lambda: True),
            mock.patch.object(hand, "setting", lambda name, default=None: self.settings.get(name, default)),
            mock.patch.object(hand, "secrets_dir", lambda: self.root / "secrets"),
        ):
            patcher.start()
            self.addCleanup(patcher.stop)
        self.folder = self.root / "state" / evalgate.FOLDER
        self.folder.mkdir(parents=True)
        self.file = self.folder / f"{HEAD}.json"

    def rule(self, paths: list[str]) -> tuple[str, str]:
        result = evalgate.judge(HEAD, paths)
        assert result is not None
        ((rule, severity, _where, _detail),) = result["findings"]
        return rule, severity


class ReadTest(Scratch):
    def assertUnmeasured(self) -> None:
        self.assertIsNone(evalgate.verdict(HEAD))
        self.assertEqual(self.rule(REACHED), ("eval_unmeasured", "operator"))

    def test_unreadable_contents_are_no_verdict(self):
        for name, raw in {
            "empty": b"", "torn": b'{"verdict": "pa', "not utf-8": b'{"verdict": "pass", "x": "\xff"}',
            "a list": b'["pass"]', "a string": b'"pass"', "null": b"null", "unknown": b'{"verdict": "PASS"}',
            "a bool": b'{"verdict": true}', "a list verdict": b'{"verdict": ["pass"]}', "none": b"{}",
        }.items():
            with self.subTest(name):
                self.file.write_bytes(raw)
                self.assertUnmeasured()

    def test_json_nested_too_deep_does_not_crash_the_audit(self):
        self.file.write_text('{"verdict": "pass", "x": ' + "[" * 200_000 + "]" * 200_000 + "}")
        self.assertUnmeasured()

    def test_a_link_does_not_lend_another_heads_verdict(self):
        evalgate.write_verdict(OTHER, {"verdict": "pass"})
        self.file.symlink_to(self.folder / f"{OTHER}.json")
        self.assertUnmeasured()

    def test_a_fifo_does_not_block_the_sweep(self):
        def late(*_args):
            raise AssertionError("reading the verdict blocked")

        os.mkfifo(self.file)
        before = signal.signal(signal.SIGALRM, late)
        self.addCleanup(signal.signal, signal.SIGALRM, before)
        signal.alarm(5)
        self.addCleanup(signal.alarm, 0)
        self.assertUnmeasured()

    def test_a_directory_is_no_verdict(self):
        self.file.mkdir()
        self.assertUnmeasured()

    def test_no_read_leaves_its_descriptor_open(self):
        def closed(prepare) -> None:
            prepare()
            with mock.patch.object(evalgate.os, "open", wraps=os.open) as opened:
                fds: list[int] = []
                opened.side_effect = lambda *a: fds.append(real(*a)) or fds[-1]
                evalgate.verdict(HEAD)
            self.assertEqual(len(fds), 1)
            with self.assertRaises(OSError):
                os.fstat(fds[0])

        real = os.open
        closed(self.file.mkdir)
        self.file.rmdir()
        closed(lambda: self.file.write_bytes(b"{"))
        closed(lambda: self.file.write_bytes(b'{"verdict": "pass"}'))

    def test_a_head_that_is_not_a_full_sha_is_no_verdict(self):
        for head in (None, "", 7, True, b"a" * 40, [HEAD], "a" * 39, "A" * 40, HEAD + "\n", "../" + HEAD):
            with self.subTest(head=head):
                self.assertIsNone(evalgate.verdict(head))  # type: ignore[arg-type]


class WriteTest(Scratch):
    def test_every_verdict_round_trips_and_leaves_nothing_behind(self):
        for name in evalgate.VERDICTS:
            evalgate.write_verdict(HEAD, {"verdict": name, "win_rate": 0.5})
            self.assertEqual(evalgate.verdict(HEAD), {"verdict": name, "win_rate": 0.5})
        self.assertEqual(os.listdir(self.folder), [self.file.name])

    def test_what_is_not_a_verdict_is_a_hand_error(self):
        for head, value in ((HEAD, None), (HEAD, ["pass"]), (HEAD, "pass"), (HEAD, {}), (HEAD, {"verdict": True}),
                            (None, {"verdict": "pass"}), (7, {"verdict": "pass"}), ("a" * 39, {"verdict": "pass"})):
            with self.subTest(head=head, value=value), self.assertRaises(hand.HandError):
                evalgate.write_verdict(head, value)  # type: ignore[arg-type]
        self.assertEqual(os.listdir(self.folder), [])

    def test_what_is_not_json_is_refused_and_the_old_verdict_stays(self):
        evalgate.write_verdict(HEAD, {"verdict": "regressed"})
        for bad in (float("nan"), float("inf"), float("-inf"), {1, 2}, b"x"):
            with self.subTest(bad=bad), self.assertRaises(hand.HandError):
                evalgate.write_verdict(HEAD, {"verdict": "pass", "win_rate": bad})
        self.assertEqual(evalgate.verdict(HEAD), {"verdict": "regressed"})
        self.assertEqual(os.listdir(self.folder), [self.file.name])

    def test_a_link_at_the_old_temporary_name_is_not_followed(self):
        victim = self.root / "victim"
        victim.write_text("mine")
        (self.folder / f"{HEAD}.tmp").symlink_to(victim)
        evalgate.write_verdict(HEAD, {"verdict": "pass"})
        self.assertEqual(victim.read_text(), "mine")
        self.assertFalse(self.file.is_symlink())
        self.assertEqual(evalgate.verdict(HEAD), {"verdict": "pass"})

    def test_a_link_at_the_verdict_is_replaced_not_written_through(self):
        victim = self.root / "victim"
        victim.write_text("mine")
        self.file.symlink_to(victim)
        evalgate.write_verdict(HEAD, {"verdict": "pass"})
        self.assertEqual(victim.read_text(), "mine")
        self.assertEqual(evalgate.verdict(HEAD), {"verdict": "pass"})

    def test_a_failed_replace_keeps_the_old_verdict_and_cleans_up(self):
        evalgate.write_verdict(HEAD, {"verdict": "regressed"})
        with mock.patch.object(evalgate.os, "replace", side_effect=OSError("disk")), self.assertRaises(OSError):
            evalgate.write_verdict(HEAD, {"verdict": "pass"})
        self.assertEqual(evalgate.verdict(HEAD), {"verdict": "regressed"})
        self.assertEqual(os.listdir(self.folder), [self.file.name])

    def test_two_writers_at_once_never_share_a_temporary_file(self):
        real, both, errors = os.replace, threading.Barrier(2, timeout=10), []

        def replace(src, dst):
            both.wait()  # both have written, neither has renamed
            real(src, dst)

        def write(name: str) -> None:
            try:
                evalgate.write_verdict(HEAD, {"verdict": name})
            except Exception as exc:  # noqa: BLE001
                errors.append(exc)

        with mock.patch.object(evalgate.os, "replace", replace):
            threads = [threading.Thread(target=write, args=(n,)) for n in ("pass", "regressed")]
            for t in threads:
                t.start()
            for t in threads:
                t.join()
        self.assertEqual(errors, [])
        self.assertIn(json.loads(self.file.read_text())["verdict"], ("pass", "regressed"))
        self.assertEqual(os.listdir(self.folder), [self.file.name])


class PlanTest(Scratch):
    HELD = ("eval_affected_failed", "operator")
    NONE = ("eval_unmeasurable", "note")

    def test_a_change_no_task_reaches_still_merges(self):
        self.assertEqual(self.rule(UNREACHED), self.NONE)

    def test_a_checkout_without_its_tasks_is_the_operators(self):
        evalgate._evals()  # bin/lib/evals.py, from the real checkout
        with mock.patch.object(policy, "CHECKOUT", self.root):
            self.assertEqual(self.rule(REACHED), self.HELD)
            shutil.copy(TASKS / "gm-quiet-day.toml", self.heldout / "secret-probe.toml")
            self.assertEqual(self.rule(UNREACHED), self.HELD)

    def test_a_configured_held_out_folder_that_is_gone_is_the_operators(self):
        self.heldout.rmdir()
        self.assertEqual(self.rule(UNREACHED), self.HELD)

    def test_a_held_out_folder_that_is_a_file_is_the_operators(self):
        self.heldout.rmdir()
        self.heldout.write_text("")
        self.assertEqual(self.rule(UNREACHED), self.HELD)

    def test_a_held_out_folder_that_cannot_be_listed_is_the_operators(self):
        with mock.patch.object(evalgate.os, "listdir", side_effect=PermissionError(13, "denied")):
            self.assertEqual(self.rule(UNREACHED), self.HELD)

    def test_no_default_held_out_folder_is_no_held_out_tasks(self):
        os.environ.pop("EVAL_HELDOUT_DIR")
        self.assertEqual(self.rule(UNREACHED), self.NONE)

    def test_a_blank_setting_is_unset_and_the_default_folder_counts(self):
        default = self.root / "secrets" / "heldout"
        default.mkdir(parents=True)
        shutil.copy(TASKS / "gm-quiet-day.toml", default / "secret-probe.toml")
        for env, setting in (("  ", ""), ("", "  ")):
            with self.subTest(env=env, setting=setting):
                os.environ["EVAL_HELDOUT_DIR"] = env
                self.settings["EVAL_HELDOUT_DIR"] = setting
                self.assertEqual(evalgate.heldout_dir(), default)
                self.assertEqual(evalgate.affected(REACHED)["heldout"], ["secret-probe"])

    def test_spaces_around_the_folder_do_not_hide_it(self):
        shutil.copy(TASKS / "gm-quiet-day.toml", self.heldout / "secret-probe.toml")
        os.environ["EVAL_HELDOUT_DIR"] = f" {self.heldout} "
        self.assertEqual(evalgate.affected(REACHED)["heldout"], ["secret-probe"])


if __name__ == "__main__":
    unittest.main()


class TestExplicitDefaultHeldoutDirMissing(unittest.TestCase):
    def test_explicit_eval_heldout_dir_matching_default_fails_when_missing(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            secrets = root / "secrets"
            secrets.mkdir()
            default_heldout = secrets / "heldout"
            with mock.patch.object(evalgate.hand, "secrets_dir", return_value=secrets), \
                 mock.patch.dict(os.environ, {"EVAL_HELDOUT_DIR": str(default_heldout)}, clear=False):
                with self.assertRaises(evalgate.hand.HandError):
                    evalgate._readable_heldout()
