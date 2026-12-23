"""Safety regression tests for teeny_hands.rest."""

from __future__ import annotations

import http.client
import unittest
from unittest import mock

from teeny_hands import rest


class RestSafetyTest(unittest.TestCase):
    def test_retry_after_rejects_non_finite_and_overflowing_values(self):
        self.assertIsNone(rest._retry_after({"Retry-After": "inf"}, None))
        self.assertIsNone(rest._retry_after({"Retry-After": "nan"}, None))
        self.assertEqual(rest._retry_after({"Retry-After": "inf"}, {"retry_after_seconds": 12}), 12.0)
        self.assertIsNone(rest._retry_after(None, {"retry_after_seconds": 10**400}))
        self.assertIsNone(rest._retry_after(None, {"retry_after_minutes": 1e308}))
        self.assertIsNone(rest._retry_after(None, {"retry_after_seconds": float("nan")}))
        self.assertEqual(rest._retry_after(None, {"retry_after_minutes": 2}), 120.0)

    def test_parse_handles_deeply_nested_json_without_recursion_error(self):
        with mock.patch("teeny_hands.rest.json.loads", side_effect=RecursionError("too deep")):
            self.assertIsNone(rest._parse(b"[[[]]]"))

    def test_non_http_scheme_and_bad_port_raise_rest_error_without_url_leak(self):
        for bad_base in ("file:///etc/passwd", "ftp://secret.internal/x", "http://secret.internal:abc"):
            api = rest.RestApi("svc", bad_base, "secret-key", "agent")
            with self.assertRaises(rest.RestError) as caught:
                api.call("GET", "/v1")
            msg = str(caught.exception)
            self.assertIn("could not reach svc", msg)
            self.assertNotIn("secret", msg)
            self.assertNotIn("/etc/passwd", msg)
            self.assertIsNone(caught.exception.__cause__)

    def test_http_exception_is_converted_to_rest_error(self):
        api = rest.RestApi("svc", "https://api.example.com", "secret-key", "agent")
        with mock.patch.object(rest._OPENER, "open", side_effect=http.client.BadStatusLine("bad")):
            with self.assertRaises(rest.RestError) as caught:
                api.call("GET", "/v1")
        self.assertIn("BadStatusLine", str(caught.exception))
        self.assertNotIn("api.example.com", str(caught.exception))


if __name__ == "__main__":
    unittest.main()
