"""Edge-case tests for giveaway/contract.py regex trailing-newline and strict JSON parity with drops.ts."""
from __future__ import annotations

import unittest

from giveaway import contract


class GiveawayContractEdgeTest(unittest.TestCase):
    def test_to_atomic_rejects_trailing_newline_and_invalid_decimals(self) -> None:
        self.assertEqual(contract.to_atomic("10.5", 6), 10_500_000)
        self.assertIsNone(contract.to_atomic("10.5\n", 6))
        self.assertIsNone(contract.to_atomic("10\n", 6))
        self.assertIsNone(contract.to_atomic("10", -1))
        self.assertIsNone(contract.to_atomic("10", True))  # type: ignore[arg-type]

    def test_regex_validators_reject_trailing_newline(self) -> None:
        self.assertIsNone(contract.HANDLE.search("alice\n"))
        self.assertIsNone(contract.ATOMIC.search("100\n"))
        self.assertIsNone(contract.HEX32.search("a" * 64 + "\n"))
        self.assertIsNone(contract.BASE58_KEY.search(contract.TINY_MINT + "\n"))
        self.assertIsNone(contract.POST_URL.search("https://x.com/alice/status/123\n"))

    def test_parse_index_and_round_reject_non_standard_json_constants_and_deep_nesting(self) -> None:
        for bad in ('{"rounds": [], "extra": NaN}', '{"rounds": [], "extra": Infinity}'):
            with self.assertRaises(contract.DropsError):
                contract.parse_index(bad)
            with self.assertRaises(contract.DropsError):
                contract.parse_round(bad)
        deep = "[" * 5000 + "]" * 5000
        with self.assertRaises(contract.DropsError):
            contract.parse_index(deep)
        with self.assertRaises(contract.DropsError):
            contract.parse_round(deep)


if __name__ == "__main__":
    unittest.main()
