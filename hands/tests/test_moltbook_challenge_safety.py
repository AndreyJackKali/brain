"""The challenge parser never answers with part of a number, never reads a
noise symbol as the operation, and never raises: ten wrong answers in a row
suspend the account, and an exception after the write loses the pending
challenge the operator would have answered."""

from __future__ import annotations

import json
import unittest
from decimal import Decimal

from guard.support import FakeCore, result
from moltbook.support import CHALLENGE, Scratch, verification
from teeny_hands import hand
from teeny_hands.moltbook import actions, model_read, rules
from teeny_hands.moltbook.challenge import compute, numbers_in, solve

#: Thirty digits: more than Decimal's default context keeps to the cent.
HUGE = "9" * 30


class Cases(unittest.TestCase):
    def answers(self, cases: dict[str, str]) -> None:
        for text, answer in cases.items():
            with self.subTest(text=text):
                self.assertEqual(solve(text), answer)

    def refuses(self, *texts: str) -> None:
        for text in texts:
            with self.subTest(text=text):
                self.assertIsNone(solve(text))


class ComputeNeverRaisesTest(Cases):
    def test_a_result_too_large_to_write_is_no_answer(self):
        for a, op, b in (
            ("1e30", "+", "1"),
            ("1e30", "-", "1"),
            ("1e20", "*", "1e20"),
            ("1", "/", "1e-30"),
            ("9e999999", "*", "10"),  # Overflow, which is not an InvalidOperation
            ("NaN", "+", "1"),
            ("Infinity", "+", "1"),
        ):
            with self.subTest(a=a, op=op, b=b):
                self.assertIsNone(compute(Decimal(a), op, Decimal(b)))

    def test_zero_is_never_written_with_a_sign(self):
        self.assertEqual(compute(Decimal(0), "*", Decimal(-5)), "0.00")
        self.assertEqual(compute(Decimal(0), "/", Decimal(-5)), "0.00")

    def test_ordinary_results_are_unchanged(self):
        for a, op, b, answer in (
            ("1.005", "+", "0", "1.01"),  # half up, not to even
            ("2", "/", "3", "0.67"),
            ("1000000", "*", "1000000", "1000000000000.00"),
            ("5", "-", "5", "0.00"),
        ):
            with self.subTest(a=a, op=op, b=b):
                self.assertEqual(compute(Decimal(a), op, Decimal(b)), answer)

    def test_solve_refuses_a_huge_number_in_both_ways_it_computes(self):
        self.refuses(
            f"a lobster has {HUGE} pearls and gains 5",
            f"lobster A has {HUGE} pearls, lobster B has 5, how many more does A have than B",
        )


class PartOfANumberTest(Cases):
    def test_a_decimal_with_nothing_before_its_point(self):
        for text in (
            "a lobster exerts twenty newtons times point five",  # was 100.00
            "a lobster exerts 20 newtons times .5",  # was 100.00
        ):
            with self.subTest(text=text):
                self.assertIsNone(solve(text))
                self.assertIsNone(numbers_in(text))

    def test_points_that_are_read_or_are_not_decimals(self):
        self.answers({
            "a lobster exerts twenty newtons times zero point five": "10.00",
            "a lobster exerts 20 newtons times 0.5": "10.00",
            "a reef has twenty crabs, at that point five join, how many in total": "25.00",
            "a lobster has twenty pearls ...5 more are added": "25.00",
            "a lob.ster has 20. it gains 5.": "25.00",
        })

    def test_digits_glued_to_letters_are_not_skipped(self):
        # The model read was held to {5} and could never answer 20 + 5.
        self.assertIsNone(numbers_in("a lobster lifts 20kg and gains 5"))
        self.refuses(
            "a lobster lifts 20kg, gains 5 and 3",  # was 8.00
            "a lobster has 1.2.3 pearls plus 4 and 5",  # was 9.00
        )

    def test_an_ordinal_or_a_name_is_not_a_quantity(self):
        self.answers({
            "the 2nd lobster has twenty pearls and gains five": "25.00",
            "lobster b2 has twenty pearls and gains five": "25.00",
        })

    def test_a_size_without_a_value(self):
        for text in (
            "a lobster has two dozen pearls and gains five",  # was 7.00
            "a lobster has two MiLlIoN eggs and gains five",  # was 7.00
        ):
            with self.subTest(text=text):
                self.assertIsNone(solve(text))
                self.assertIsNone(numbers_in(text))

    def test_two_thousands_are_two_numbers(self):
        self.refuses("a lobster has two thousand five thousand eggs and loses five")  # was 6995.00
        self.assertIsNone(numbers_in("two thousand five thousand"))
        self.answers({
            "a lobster has two thousand five hundred eggs and loses five": "2495.00",
            "a reef has five hundred thousand crabs and loses one thousand": "499000.00",
        })

    def test_digits_beside_a_number(self):
        self.refuses(
            "what is 20 - 5 in total",  # was 25.00: the sign went as noise
            "what is 20 / 5 in total",  # was 25.00
            "a reef holds 5 twenty crabs in total",
        )
        self.assertIsNone(numbers_in("a reef has 5 hundred crabs"))  # was {5, 100}
        self.answers({
            "a lobster has 20 minus 5 pearls": "15.00",
            "a lobster has 6 * 7 pearls": "42.00",
            "a claw exerts 23 x 7 newtons": "161.00",
            "a lobster has 1,000 pearls and loses 1": "999.00",
        })


class NoiseSymbolTest(Cases):
    #: Live 2026-11-28 (test_challenge.py, 78) with a "+" in the noise: the sum
    #: Moltbook marked wrong. The "+" stepped over every check on "total".
    ANTENNA = "A] lOoObSsTtEeR+ ClAaW^ eXxErTs- twEnTy ThReE ] nEeW^tOnS, aNd~ iTs AnTeNnAe- toUcH sEvEn, hOw/ mUcH- tOtAl }fOrCe?"

    def test_a_glued_symbol_is_not_an_operation(self):
        self.refuses(
            self.ANTENNA,  # was 30.00
            "a claw+ exerts twenty newtons and the crab seven, what is the force",  # was 27.00
            "a claw× exerts twenty newtons and the crab seven, what is the force",  # was 140.00
            "a claw+ 20 newtons and the crab 7, what is the force",
            "a claw^+20 newtons and the crab 7, what is the force",
            "a claw+ twenty newtons and the crab seven, what is the force",
        )

    def test_a_glued_symbol_does_not_hide_the_question(self):
        self.answers({
            "a claw+ exerts twenty newtons and another claw five, what is the total force": "25.00",
            "a claw+ exerts twenty newtons, but another claw applies eight, what is the net force": "12.00",
        })

    def test_a_symbol_that_is_an_operation_still_is(self):
        self.answers({
            "what is 5+3": "8.00",
            "twenty newtons + five newtons": "25.00",
            "a claw exerts 20 newtons + another 5 newtons": "25.00",
            "what is 20 ÷ 5": "4.00",
            "what is 6 × 7": "42.00",
            "a crab swims twenty meters and AcCeLeRaTeS +bY five": "25.00",
        })

    def test_a_symbol_against_the_operation_word_is_still_refused(self):
        self.refuses("a claw+ has twenty pearls and loses five")


class DescribedByComparisonTest(Cases):
    def test_a_number_made_by_a_comparison_is_a_guess(self):
        self.refuses(  # each was 15.00, and the answer 25.00
            "a crab has twenty shells and a lobster has five more than the crab, how many does the lobster have",
            "a crab swims at twenty meters and a lobster swims five meters faster than the crab, how fast is the lobster",
            "a crab swims at twenty meters per second and a lobster swims five meters per second faster than the crab, how fast is the lobster",
            "a crab has twenty shells and a lobster has five more shells than the crab, how many does the lobster have",
        )

    def test_asking_for_the_difference_still_answers(self):
        self.answers({
            "lobster A swims twenty meters, lobster B swims five, how much faster is A than B": "15.00",
            "crab B has five shells and crab A has twenty, how many more does A have than B": "15.00",
            "a crab has twenty shells and a lobster has five fewer than the crab": "15.00",
            "a lobster swims twenty meters, is faster than the crab at five, by how much": "15.00",
        })


class CallersTest(Scratch):
    """What the callers do with a challenge that used to raise."""

    def wire_model(self, answer: dict) -> None:
        fake = FakeCore(result({"response": json.dumps(answer)}))
        self.addCleanup(fake.close)
        (self.root / "state").mkdir(exist_ok=True)
        (self.root / "state" / "core.url").write_text(fake.url + "\n")
        (self.root / "secrets" / "core.token").write_text("tok\n")
        self.configure(MOLTBOOK_CHALLENGE_MODEL="1")

    def test_a_huge_number_leaves_the_post_pending_and_counted(self):
        self.created(ver=verification(f"a lobster has {HUGE} pearls and gains 5"))
        with self.assertRaises(hand.Refused) as caught:
            actions.post({"submolt": "general", "title": "a small note", "body": "The tide was low this morning."})
        self.assertEqual(caught.exception.detail["rule"], "verification")
        self.assertEqual(self.mb.requests("POST", "/verify"), [])
        conn = rules.db()
        self.addCleanup(conn.close)
        self.assertEqual([r["status"] for r in conn.execute("SELECT status FROM moltbook_pending")], ["needs_verification"])
        self.assertEqual(rules.failures(conn), 1)

    def test_a_model_read_with_a_huge_number_is_no_answer(self):
        self.wire_model({"a": 1e300, "op": "*", "b": 7})
        # Two numbers side by side: the parser cannot hold the model to a set.
        self.assertIsNone(model_read.solve("a lobster swims five twenty"))

    def test_the_model_may_read_a_number_the_parser_cannot(self):
        self.wire_model({"a": 20, "op": "+", "b": 5})
        self.assertEqual(model_read.solve("a lobster lifts 20kg and gains 5"), "25.00")

    def test_the_model_is_still_held_to_the_numbers_written(self):
        self.wire_model({"a": 21, "op": "-", "b": 5})
        self.assertIsNone(model_read.solve(CHALLENGE))


if __name__ == "__main__":
    unittest.main()
