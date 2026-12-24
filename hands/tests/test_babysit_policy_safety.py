"""teeny_hands.babysit.policy fails closed: who counts as a person, which
switch drops a check, which paths and branches a fence holds, and what the
frozen check answers when its list or its code is not there."""

from __future__ import annotations

import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "lib"))

from teeny_hands import hand  # noqa: E402
from teeny_hands.babysit import policy  # noqa: E402

REPO = Path(__file__).resolve().parents[2]
BRAIN, DIARY = "tiny-terminal/brain", "tiny-terminal/diary"


class PolicyCase(unittest.TestCase):
    def configure(self, **settings: str) -> None:
        """The operator's file holds exactly `settings`."""
        patcher = mock.patch.object(hand, "secrets", lambda: settings)
        patcher.start()
        self.addCleanup(patcher.stop)

    def setUp(self) -> None:
        self.configure()


class TierTest(PolicyCase):
    def test_teenys_own_account_is_never_an_operator(self):
        self.configure(BABYSIT_OPERATORS="senamakel,tiny-terminal", BABYSIT_MAINTAINERS="tiny-terminal")
        for login in ("tiny-terminal", "Tiny-Terminal"):
            self.assertEqual(policy.tier(login, lambda who: "admin"), policy.TEENY)
        self.assertEqual(policy.tier("senamakel"), policy.OPERATOR)

    def test_a_renamed_account_is_teeny_too(self):
        self.configure(GITHUB_USER="@other", BABYSIT_OPERATORS="other")
        self.assertEqual(policy.tier("Other"), policy.TEENY)

    def test_a_bot_is_a_stranger_whatever_names_it(self):
        bot = policy.PR_AGENT_LOGIN
        self.configure(BABYSIT_OPERATORS=bot, BABYSIT_MAINTAINERS=bot)
        self.assertEqual(policy.tier(bot, lambda who: "admin"), policy.STRANGER)

    def test_people_stand_where_they_did(self):
        self.configure(BABYSIT_OPERATORS="@Sena", BABYSIT_MAINTAINERS="alice")
        self.assertEqual(policy.tier("sena"), policy.OPERATOR)
        self.assertEqual(policy.tier("Alice"), policy.MAINTAINER)
        self.assertEqual(policy.tier("bob", lambda who: "write"), policy.MAINTAINER)
        for role in ("read", "triage", None):
            self.assertEqual(policy.tier("bob", lambda who, r=role: r), policy.STRANGER)
        for nobody in (None, ""):
            self.assertEqual(policy.tier(nobody, lambda who: "admin"), policy.STRANGER)


class WatchedTest(PolicyCase):
    def test_the_answer_is_spelled_as_the_list_spells_it(self):
        for said in (BRAIN, "Tiny-Terminal/Brain", "tiny-terminal/BRAIN"):
            self.assertEqual(policy.watched(said), ("tiny-terminal", "brain", BRAIN))

    def test_a_repository_named_twice_is_watched_once(self):
        self.configure(BABYSIT_REPOS=f"{BRAIN}, Tiny-Terminal/Brain,{DIARY},{BRAIN}")
        self.assertEqual(policy.repos(), (BRAIN, DIARY))

    def test_anything_else_is_refused(self):
        self.configure(BABYSIT_REPOS=f"{BRAIN},someone/brain")
        self.assertEqual(policy.repos(), (BRAIN,))
        for repo in ("someone/brain", DIARY):
            with self.assertRaises(hand.Refused) as refused:
                policy.watched(repo)
            self.assertEqual(refused.exception.detail["rule"], "not_watched")
        with self.assertRaises(hand.HandError):
            policy.watched("tiny-terminal/brain/pulls")


class SitterSwitchTest(PolicyCase):
    ON = {"BABYSIT_SELF_MERGE": "1", "BABYSIT_SELF_MERGE_ALL": "1"}

    def test_only_an_explicit_off_turns_the_agent_off(self):
        for value in ("0", "false", "No", " OFF "):
            self.configure(**self.ON, BABYSIT_SITTER=value)
            self.assertFalse(policy.sitter_on(), value)
        for value in ("1", "true", "", "y", "enabled", "2", "1 # reads each one"):
            self.configure(**self.ON, BABYSIT_SITTER=value)
            self.assertTrue(policy.sitter_on(), value)
        self.configure(**self.ON)
        self.assertTrue(policy.sitter_on())

    def test_it_is_still_off_without_the_self_merge_switches(self):
        for missing in self.ON:
            self.configure(**{**self.ON, missing: "0"}, BABYSIT_SITTER="1")
            self.assertFalse(policy.sitter_on(), missing)

    def test_a_switch_that_loosens_still_needs_a_clear_yes(self):
        self.configure(BABYSIT_SELF_MERGE="enabled", BABYSIT_SELF_MERGE_ALL="1")
        self.assertFalse(policy.self_merge_on())
        self.assertFalse(policy.self_merge_all_on())


class FrozenBranchTest(PolicyCase):
    def test_whatever_follows_the_prefix_is_a_frozen_branch(self):
        for ref in ("teeny/frozen-x", "teeny/frozen-", "teeny/frozen-Fix", "teeny/frozen-a+b",
                    "teeny/frozen-" + "x" * 200, "teeny/frozen-é"):
            self.assertTrue(policy.is_frozen_branch(ref), ref)

    def test_other_branches_are_not(self):
        for ref in ("teeny/mind-frozen-x", "teeny/frozenx", "x/teeny/frozen-x", "main", "", None, 3):
            self.assertFalse(policy.is_frozen_branch(ref), ref)


class PathTest(PolicyCase):
    def test_every_image_and_requirements_file_is_sensitive(self):
        for path in ("Dockerfile", "deploy/reel.Dockerfile", "home/tools/x/Dockerfile.dev"):
            self.assertEqual(policy.sensitive(path), "the image", path)
        for path in (".dockerignore", "deploy/reel.Dockerfile.dockerignore", "web/.dockerignore"):
            self.assertEqual(policy.sensitive(path), "the image", path)
        for path in ("requirements.txt", "requirements-dev.txt", "deploy/ml-requirements.txt",
                     "home/tools/x/dev-requirements.txt", "core/npm-shrinkwrap.json", "core/package-lock.json"):
            self.assertEqual(policy.sensitive(path), "dependencies", path)

    def test_the_repositorys_own_are_all_caught(self):
        listed = subprocess.run(["git", "-C", str(REPO), "ls-files"], capture_output=True, text=True)
        if listed.returncode != 0:
            self.skipTest("not a git checkout")
        for path in listed.stdout.splitlines():
            if path.endswith(("Dockerfile", ".dockerignore", "requirements.txt")):
                self.assertIsNotNone(policy.sensitive(path), path)

    def test_ordinary_files_are_not_sensitive(self):
        for path in ("docs/mind.md", "bin/test/dockerfile_test.sh", "docs/requirements.md", "hands/x", "github/x"):
            self.assertIsNone(policy.sensitive(path), path)

    def test_a_path_that_climbs_out_is_outside_the_jail(self):
        for path in ("brain/../hands/x", "home/tools/../../bin/spine", "docs/../../x", "brain/./../bin/act",
                     "/brain/x", "../brain/x", "brainy/x", "hands/x", "", "."):
            self.assertTrue(policy.outside_the_jail(path), path)
        for path in ("brain/cron.toml", "docs/mind.md", "home/tools/x/run.py", "brain/a..b/c"):
            self.assertFalse(policy.outside_the_jail(path), path)

    def test_the_other_fences_read_through_dots_too(self):
        self.assertEqual(policy.sensitive("docs/../.github/workflows/check.yml"), "CI workflows and repository settings")
        self.assertEqual(policy.sensitive("./.gitmodules"), "submodules")
        self.assertTrue(policy.prompt_surface("docs/../brain/SOUL.md"))
        self.assertTrue(policy.prompt_surface("./DIRECTIVE.md"))
        self.assertTrue(policy.module_shadow("hands//lib/json.py"))
        self.assertTrue(policy.module_shadow("./json.py"))
        self.assertFalse(policy.module_shadow("hands/lib/teeny_hands/x/api.py"))

    def test_a_removed_site_test_is_a_removed_test(self):
        for path in ("web/src/lib/api.test.ts", "web/src/app/layout.test.tsx", "web/a.spec.mjs",
                     "core/test/cron/a.ts", "hands/tests/test_x.py", "bin/test/doctor_test.sh"):
            self.assertTrue(policy.is_test_removal(path, "removed"), path)
            self.assertFalse(policy.is_test_removal(path, "modified"), path)
        for path in ("web/src/lib/api.ts", "web/src/lib/latest.ts", "docs/x.test.md", "web/contest.ts"):
            self.assertFalse(policy.is_test_removal(path, "removed"), path)


class FrozenCheckerTest(PolicyCase):
    PATHS = ("bin/spine", "docs/mind.md", "anything")

    def checkout(self, *, code: str | None = None, listed: bytes | None = None) -> None:
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        root = Path(folder.name)
        (root / "bin" / "lib").mkdir(parents=True)
        (root / "evals").mkdir()
        if code is not None:
            (root / "bin" / "lib" / "frozen.py").write_text(code)
        if listed is not None:
            (root / "evals" / "frozen.txt").write_bytes(listed)
        patcher = mock.patch.object(policy, "CHECKOUT", root)
        patcher.start()
        self.addCleanup(patcher.stop)

    def real_code(self) -> str:
        return (REPO / "bin" / "lib" / "frozen.py").read_text()

    def test_a_list_with_no_pattern_freezes_everything(self):
        for text in ("", "\n \n", "# only a comment\n"):
            check = policy.frozen_checker(text)
            for path in self.PATHS:
                self.assertEqual(check(path), "evals/frozen.txt (empty)", (text, path))

    def test_a_local_list_that_cannot_be_read_freezes_everything(self):
        for listed in (None, b"bin/**\n\xff\xfe\n"):
            self.checkout(code=self.real_code(), listed=listed)
            check = policy.frozen_checker(None)
            for path in self.PATHS:
                self.assertEqual(check(path), "evals/frozen.txt (unreadable)", (listed, path))

    def test_a_missing_or_broken_checker_is_a_hand_error(self):
        # audit.queue catches a HandError per pull request; anything else ends the sweep.
        for code in (None, "def parse_patterns(:\n", "raise RuntimeError('x')\n"):
            self.checkout(code=code, listed=b"bin/**\n")
            with self.assertRaises(hand.HandError, msg=code) as raised:
                policy.frozen_checker("bin/**\n")
            self.assertIn("bin/lib/frozen.py", str(raised.exception))

    def test_a_good_list_answers_as_before(self):
        check = policy.frozen_checker("# mine\nbin/**\n")
        self.assertEqual(check("bin/spine"), "bin/**")
        self.assertEqual(check("brain/../bin/spine"), "bin/**")
        self.assertIsNone(check("docs/mind.md"))
        self.assertIsNotNone(policy.frozen_checker(None)("evals/frozen.txt"))


class DiaryLayoutTest(PolicyCase):
    def test_only_ascii_digits_make_a_date(self):
        arabic = "".join(chr(0x660 + int(d)) if d.isdigit() else d for d in "2026-12-24")
        for path in (f"days/{arabic}.md", f"stats/{arabic}.json", f"world/{arabic}.json",
                     "giveaways/drop-١.json", "accounts/2026-W１２.json"):
            self.assertFalse(policy.any_match(path, policy.DIARY_LAYOUT), path)

    def test_the_diarys_files_still_match(self):
        for path in ("receipts/2026/12/2026-12-24.jsonl", "days/2026-12-24.md", "stats/latest.json",
                     "world/2026-12-24.json", "accounts/2026-W52.json", "giveaways/drop-12.json", "README.md"):
            self.assertTrue(policy.any_match(path, policy.DIARY_LAYOUT), path)


if __name__ == "__main__":
    unittest.main()


class TestPolicyLedgerSlugConsistency(unittest.TestCase):
    def test_mixed_case_babysit_repos_matches_recorded_slugs(self):
        from teeny_hands.gh.client import recorded_slugs
        with mock.patch.object(policy.hand, "setting", side_effect=lambda k: "Tiny-Terminal/Brain" if k == "BABYSIT_REPOS" else None), \
             mock.patch.object(policy, "user", return_value="tiny-terminal"):
            self.assertEqual(policy.repos(), ("tiny-terminal/brain",))
            owner, name, listed = policy.watched("tiny-terminal/brain")
            self.assertEqual((owner, name, listed), ("tiny-terminal", "brain", "tiny-terminal/brain"))
            self.assertIn(listed, recorded_slugs(listed))
