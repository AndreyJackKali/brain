"""bin/health: the alarm on Teeny's memory losing its embeddings. From
2026-11-20 to -23 the embedding seller (venice-embed-1 on Surplus) answered
`503 no_healthy_sellers` for hours at a time, some 46,000 failed calls in
all; recall degraded, a turn's pack timed out, and nothing said so. Letta
reports nothing of its embedding provider, so the check searches the memory
once, which has to embed the query: no success for MEMORY_OUTAGE_SECS, on
MEMORY_FAILURES_TO_ALARM checks in a row, raises one `health` alarm and one
issue; the first success after that clears both. A blip with a recent
success is `degraded` on the line and raises nothing. Against a fake Letta,
a fake core, a fake GitHub and a pinned clock (test_health.py's
scaffolding)."""

import unittest

import test_health
from test_health import ISSUES, QUARTER, health
from x.support import FakeX

AGENTS = "/v1/agents/"
AGENT = "agent-00000000-0000-4000-8000-000000000001"
SEARCH = f"/v1/agents/{AGENT}/archival-memory/search"
BASE = test_health.HealthTest


class MemoryAlarmTest(unittest.TestCase):
    setUp_base = BASE.setUp
    tearDown = BASE.tearDown
    configure = BASE.configure
    at = BASE.at
    state = BASE.state
    inbox = BASE.inbox

    def setUp(self):
        self.setUp_base()
        self.letta = FakeX()
        self.addCleanup(self.letta.close)
        (self.root / "secrets" / "spine.env").write_text(f"LETTA_API_URL={self.letta.base}\nLETTA_API_KEY=letta-key-fake\n")

    def answer(self, search=None, status: int = 200, agents=None, agents_status: int = 200) -> None:
        """What Letta answers: to the agent's name, and to the search."""
        self.letta.routes = []
        self.letta.route("GET", AGENTS, [{"id": AGENT}] if agents is None else agents, status=agents_status)
        self.letta.route("GET", SEARCH, {"results": [], "count": 0} if search is None else search, status=status)

    def outage(self) -> None:
        """An embedding outage, as 0.16.8 answers it (2026-12-22)."""
        self.answer({"detail": "An unknown error occurred"}, status=500)

    def alarms(self) -> list[dict]:
        return [s for s in self.inbox() if s["kind"] == "alarm" and s["ref"].startswith("memory:")]

    def test_working_embeddings_raise_nothing(self):
        self.answer()
        out = health.check()
        self.assertEqual(out["memory"]["embeddings"], "ok")
        self.assertIsNone(out["memory_alarm"])
        self.assertEqual((self.alarms(), self.gh.requests("POST", ISSUES)), ([], []))

    def test_it_asks_with_the_key_and_the_key_is_in_nothing_it_says(self):
        self.answer()
        health.check()
        self.assertEqual([r.headers.get("authorization") for r in self.letta.seen], ["Bearer letta-key-fake"] * 2)
        self.answer({"detail": "Bearer letta-key-fake"}, status=500)
        for n in (1, 2):
            self.at(n * QUARTER)
            out = health.check()
        self.assertEqual(out["memory_alarm"], "raised")
        self.assertNotIn("letta-key-fake", str(out) + str(self.inbox()) + str(self.state()))

    def test_a_redirect_is_not_followed_with_the_key(self):
        elsewhere = FakeX()
        self.addCleanup(elsewhere.close)
        self.letta.routes = []
        self.letta.route("GET", AGENTS, {}, status=302, headers={"location": elsewhere.base + "/v1/agents/"})
        self.assertEqual(health.check()["memory"]["embeddings"], "unreachable")
        self.assertEqual(elsewhere.seen, [])

    def test_it_asks_for_the_agent_the_core_serves(self):
        stored = self.root / "state" / "memory-engine.json"
        stored.parent.mkdir(exist_ok=True)
        for text, agent in (('{"scope": "lab notes"}', "lab notes"), ("[]", "teeny-learnings"), ("{torn", "teeny-learnings")):
            stored.write_text(text)
            self.answer()
            health.check()
            self.assertEqual(self.letta.seen[-2].query["name"], agent)

    def test_a_blip_with_a_recent_success_is_degraded_not_an_alarm(self):
        self.answer()
        health.check()
        self.outage()
        for n in (1, 2, 3):
            self.at(n * 60)
            out = health.check()
            self.assertEqual(out["memory"]["embeddings"], "degraded")
            self.assertIsNone(out["memory_alarm"])
        self.assertEqual(self.alarms(), [])

    def test_no_embedding_for_two_checks_raises_one_alarm_and_one_issue(self):
        self.answer()
        health.check()
        self.outage()
        self.at(QUARTER)
        first = health.check()
        self.assertEqual(first["memory"]["embeddings"], "down")
        self.assertTrue(first["memory"]["last_embed_ok"], "it says when it last worked")
        self.assertIsNone(first["memory_alarm"], "one check is not an alarm")
        self.at(2 * QUARTER)
        self.assertEqual(health.check()["memory_alarm"], "raised")
        (alarm,) = self.alarms()
        self.assertIn("memory", alarm["text"])
        self.assertIn("recall", alarm["text"])
        (opened,) = self.gh.requests("POST", ISSUES)
        self.assertIn("embedding", opened.json()["title"])
        # The next check files nothing more.
        self.at(3 * QUARTER)
        self.assertEqual(health.check()["memory_alarm"], "open")
        self.assertEqual((len(self.gh.requests("POST", ISSUES)), len(self.alarms())), (1, 1))

    def test_a_letta_that_fails_refuses_the_key_or_lost_the_agent_is_unreachable(self):
        for n, broken in enumerate((dict(agents={"error": "boom"}, agents_status=503),
                                    dict(agents={"detail": "Unauthorized"}, agents_status=401),
                                    dict(agents=[]), dict(agents={"not": "a list"}), dict(agents=[{"id": 5}]))):
            self.at(n * QUARTER)
            self.answer(**broken)
            self.assertEqual(health.check()["memory"]["embeddings"], "unreachable", broken)
        self.assertEqual((len(self.alarms()), self.state()["memory_down"]), (1, 5))

    def test_a_search_that_is_not_the_expected_object_is_a_failure_not_a_crash(self):
        # A malformed answer once raised after the guarded block, so the check died before the
        # state was saved and monitoring stopped.
        for malformed in ({"results": "ok"}, ["not", "an", "object"], {"detail": "x"}):
            self.answer(malformed)
            self.assertEqual(health.check()["memory"]["embeddings"], "down", malformed)
        self.assertEqual((len(self.alarms()), self.state()["memory_down"]), (1, 3))

    def test_a_success_clears_it_and_closes_the_issue(self):
        self.outage()
        health.check()
        self.at(QUARTER)
        self.assertEqual(health.check()["memory_alarm"], "raised")
        self.at(2 * QUARTER)
        self.answer()
        out = health.check()
        self.assertEqual(out["memory_alarm"], "cleared")
        self.assertEqual(len(self.gh.requests("PATCH", f"{ISSUES}/41")), 1)
        self.assertTrue(any(s["kind"] == "recovered" and s["ref"].startswith("memory:") for s in self.inbox()))
        self.assertIsNone(self.state()["memory_alarm"])

    def test_a_failed_close_is_retried_and_the_recovery_is_told_once(self):
        # Live shape: a refused close dropped the alarm and its issue number, so the
        # issue stayed open after memory recovered and nothing could retry it.
        self.outage()
        health.check()
        self.at(QUARTER)
        self.assertEqual(health.check()["memory_alarm"], "raised")
        self.at(2 * QUARTER)
        self.answer()
        self.gh.route("PATCH", f"{ISSUES}/41", {"message": "server error"}, status=500)
        out = health.check()
        self.assertEqual(out["memory_alarm"], "closing")
        self.assertEqual(self.state()["memory_alarm"]["issue"], 41)
        self.at(3 * QUARTER)
        self.gh.route("PATCH", f"{ISSUES}/41", {"number": 41, "state": "closed"})
        self.assertEqual(health.check()["memory_alarm"], "cleared")
        self.assertIsNone(self.state()["memory_alarm"])
        recovered = [s for s in self.inbox() if s["kind"] == "recovered" and s["ref"].startswith("memory:")]
        self.assertEqual(len(recovered), 1)

    def test_no_memory_configured_is_no_check(self):
        (self.root / "secrets" / "spine.env").write_text("SPINE_MODEL=m\n")
        out = health.check()
        self.assertIsNone(out["memory"])
        self.assertIsNone(out["memory_alarm"])
        self.assertEqual(self.letta.seen, [])


if __name__ == "__main__":
    unittest.main()
