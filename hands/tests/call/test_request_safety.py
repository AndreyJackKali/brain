"""Safety regression tests for call/request.py depth and value guards."""

from __future__ import annotations

import unittest

from teeny_hands import hand
from teeny_hands.call import request


class RequestSafetyTest(unittest.TestCase):
    def test_deeply_nested_body_is_refused_without_recursion_error(self):
        nested: dict = {"x": "ok"}
        for _ in range(100):
            nested = {"a": nested}
        with self.assertRaises(hand.Refused) as caught:
            request.parse({"service": "svc", "method": "POST", "path": "/notes", "body": nested})
        self.assertEqual(caught.exception.detail["rule"], "shape")
        self.assertIn("nested", caught.exception.reason)

    def test_non_string_body_key_and_huge_int_are_refused(self):
        with self.assertRaises(hand.Refused) as caught:
            request.parse({"service": "svc", "method": "POST", "path": "/notes", "body": {1: "v"}})
        self.assertEqual(caught.exception.detail["rule"], "shape")
        with self.assertRaises(hand.Refused) as caught:
            request.parse({"service": "svc", "method": "POST", "path": "/notes", "body": {"n": 10**5000}})
        self.assertEqual(caught.exception.detail["rule"], "shape")


if __name__ == "__main__":
    unittest.main()
