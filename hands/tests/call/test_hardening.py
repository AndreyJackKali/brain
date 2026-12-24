"""Security and shape hardening tests for teeny_hands.call."""

from __future__ import annotations

import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "hands" / "lib"))

from teeny_hands import hand  # noqa: E402
from teeny_hands.call import counts, request, send, services  # noqa: E402

GOOD = '''
[services.fake-svc]
base = "https://api.example.com/v1"
key = "FAKE_API_KEY"
surface = "moltbook"
agent = "teeny-call-fake"
allow = [
  { method = "GET", path = "/[a-z/]{1,50}" },
  { method = "POST", path = "/notes" },
]
'''


class ServiceHostHardeningTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.file = Path(self.tmp.name) / "services.toml"

    def load(self, base: str, **kw):
        self.file.write_text(GOOD.replace("https://api.example.com/v1", base))
        return services.load(self.file, **kw)

    def test_trailing_dot_localhost_and_ip_literals_are_refused(self):
        bad_hosts = (
            "https://localhost./v1",
            "https://api.localhost./v1",
            "https://127.0.0.1./v1",
            "https://169.254.169.254./v1",
            "https://127.1/v1",
            "https://127.0.1/v1",
            "https://0177.0.0.1/v1",
            "https://0177.0.0.1./v1",
            "https://0x7f.0.0.1/v1",
            "https://10.1/v1",
            "https://a..b.com/v1",
            "https://-bad.example.com/v1",
            "https://bad-.example.com/v1",
            "https://example.123/v1",
            "https://example.0x1/v1",
            "https://../v1",
            "https://api.example.com../v1",
        )
        for base in bad_hosts:
            with self.subTest(base=base):
                with self.assertRaises(hand.HandError) as caught:
                    self.load(base)
                self.assertIn("host", str(caught.exception))

    def test_zero_and_empty_ports_are_refused(self):
        for base, kw in (
            ("https://api.example.com:0/v1", {}),
            ("https://api.example.com:/v1", {}),
            ("http://127.0.0.1:0/v1", {"loopback": True}),
            ("http://127.0.0.1:/v1", {"loopback": True}),
        ):
            with self.subTest(base=base):
                with self.assertRaises(hand.HandError) as caught:
                    self.load(base, **kw)
                self.assertIn("port", str(caught.exception))

    def test_public_fqdn_with_single_trailing_dot_loads(self):
        found = self.load("https://api.example.com./v1")
        self.assertEqual(found["fake-svc"].base, "https://api.example.com./v1")


class RequestHardeningTest(unittest.TestCase):
    def _post(self, body):
        return {"service": "fake-svc", "method": "POST", "path": "/notes", "body": body}

    def test_tuple_and_non_json_values_in_body_cannot_bypass_leaves_or_guard(self):
        # Tuples are serialized as JSON arrays by json.dumps; accepting them
        # without walking them would smuggle unscreened strings past guard().
        for bad_body in (
            {"items": ("https://evil.example/leak",)},
            {"nested": [{"hidden": ("secret",)}]},
            {"items": ("ok", float("nan"))},
            {"raw": b"bytes"},
            {"uniq": {"a", "b"}},
            {"obj": object()},
        ):
            with self.subTest(body=bad_body):
                with self.assertRaises(hand.Refused) as caught:
                    request.parse(self._post(bad_body))
                self.assertEqual(caught.exception.detail.get("rule"), "shape")

    def test_non_string_keys_in_query_and_body_are_refused_cleanly(self):
        with self.assertRaises(hand.Refused) as caught:
            request.parse({"service": "fake-svc", "method": "GET", "path": "/posts", "query": {1: "a"}})
        self.assertEqual(caught.exception.detail.get("rule"), "shape")
        with self.assertRaises(hand.Refused) as caught:
            request.parse(self._post({1: "a"}))
        self.assertEqual(caught.exception.detail.get("rule"), "shape")

    def test_deep_body_nesting_is_refused_without_recursion_error(self):
        nested: object = "leaf"
        for _ in range(request.MAX_DEPTH + 10):
            nested = [nested]
        with self.assertRaises(hand.Refused) as caught:
            request.parse(self._post({"deep": nested}))
        self.assertEqual(caught.exception.detail.get("rule"), "shape")

    def test_huge_integers_in_query_and_body_are_refused_cleanly(self):
        huge = 10 ** 5000
        with self.assertRaises(hand.Refused) as caught:
            request.parse({"service": "fake-svc", "method": "GET", "path": "/posts", "query": {"n": huge}})
        self.assertEqual(caught.exception.detail.get("rule"), "shape")
        with self.assertRaises(hand.Refused) as caught:
            request.parse(self._post({"n": huge}))
        self.assertEqual(caught.exception.detail.get("rule"), "shape")
        with self.assertRaises(hand.Refused) as caught:
            request.parse({"service": "fake-svc", "method": "GET", "path": "/posts", "query": {"n": 10 ** 501}})
        self.assertEqual(caught.exception.detail.get("rule"), "shape")


class CountsAndScrubHardeningTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        (self.root / "secrets").mkdir()
        self._env = dict(os.environ)
        os.environ["TEENY_ROOT"] = str(self.root)
        os.environ["TEENY_NOW"] = "1789369200.0"
        hand._ENV_CACHE = None
        svc_file = self.root / "services.toml"
        svc_file.write_text(GOOD)
        self.svc = services.load(svc_file)["fake-svc"]

    def tearDown(self):
        os.environ.clear()
        os.environ.update(self._env)
        hand._ENV_CACHE = None

    def test_invalid_kind_is_refused_and_cannot_bypass_caps(self):
        for bad_kind in ("reads", "writes", "READ", "POST", "", None, 1):
            with self.subTest(kind=bad_kind):
                with self.assertRaises(hand.HandError):
                    counts.limit(self.svc, bad_kind)  # type: ignore[arg-type]
                with self.assertRaises(hand.HandError):
                    counts.check(self.svc, bad_kind)  # type: ignore[arg-type]
                with self.assertRaises(hand.HandError):
                    counts.reserve(self.svc, bad_kind, "GET", "/posts")  # type: ignore[arg-type]

    def test_boolean_row_id_does_not_overwrite_row_one(self):
        row_id = counts.reserve(self.svc, "read", "GET", "/posts")
        self.assertEqual(row_id, 1)
        counts.record({"id": 1}, "ok", None, 200)
        # Passing bool True must not collide with id=1.
        counts.record({"id": True, "service": "fake-svc"}, "error", "bad-id", 500)
        conn = counts.db()
        try:
            rows = conn.execute("SELECT id, sent, outcome, status FROM call_log ORDER BY id").fetchall()
        finally:
            conn.close()
        self.assertEqual([(r["id"], r["sent"], r["outcome"], r["status"]) for r in rows], [
            (1, 1, "ok", 200),
            (2, 0, "error", 500),
        ])

    def test_key_scrub_and_echo_detection_cover_json_and_url_encoded_keys(self):
        import json

        tricky_key = 'sk_live/a+b="c"\\d'
        json_escaped = json.dumps(tricky_key, ensure_ascii=False)[1:-1]
        # URL-encoded echo in error message must be scrubbed.
        scrubbed = send._scrub("upstream rejected sk_live%2Fa%2Bb%3D%22c%22%5Cd now", tricky_key)
        self.assertNotIn("sk_live", scrubbed)
        self.assertIn("[the key]", scrubbed)

        call = request.parse({"service": "fake-svc", "method": "GET", "path": "/posts"})
        # Raw, literal JSON-escaped, dict-key, and URL-encoded echoes must all be refused.
        for echoed_payload in (
            {"echo": tricky_key},
            {"echo": f"literal escaped: {json_escaped}"},
            {tricky_key: "value"},
            {"nested": [{"escaped": json_escaped}]},
            {"url": "https://x?k=sk_live%2Fa%2Bb%3D%22c%22%5Cd"},
        ):
            with self.subTest(payload=echoed_payload):
                with mock.patch.object(send.RestApi, "request", return_value=(200, echoed_payload, {})):
                    with self.assertRaises(hand.Refused) as caught:
                        send._send(self.svc, call, tricky_key)
                self.assertEqual(caught.exception.detail.get("rule"), "key")


if __name__ == "__main__":
    unittest.main()
