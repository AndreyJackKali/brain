"""The /attest grader never ships an answer on a misread: an operation is
read from whole words, an operator is seen however its operands are written,
a wrapped phrase still counts, and the report always has a JSON form (the
buyer has already paid for it)."""

from __future__ import annotations

import json
import sys
import time
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "lib"))

from teeny_hands.wallet import attest, paywall  # noqa: E402

CORPUS = Path(__file__).resolve().parent / "wallet" / "fixtures" / "forgeloop-corpus.json"


def verdict(text, operation):
    return attest.grade(text, operation)["verdict"]


def attested(text):
    return sorted(attest.find_evidence(text))


class AppliedOperationTest(unittest.TestCase):
    def test_an_operation_inside_another_word_is_not_named(self):
        # Regression: "per" is in "operation", so "unknown operation" was
        # graded as divide and could ship.
        for said in ("unknown operation", "no operation", "super", "percentage", "address the question",
                     "additional", "paddle", "I assume so", "sometimes", "multiple steps", "subtle", "", "?", "128"):
            with self.subTest(said=said):
                self.assertIsNone(attest.recognise_applied(said))
        self.assertEqual(verdict("What is 12 divided by 4?", "unknown operation"), "not-attested")
        self.assertEqual(verdict("What is 3 plus 4?", "address the question"), "not-attested")

    def test_every_usual_way_to_name_an_operation_is_still_read(self):
        for op, names in {
            "multiply": ("multiply", "MULTIPLY", "mUlTiPlY", " multiply 32 by 4 ", "multiplied", "multiplies", "multiplying",
                         "multiplication", "multiplier", "mult", "multiply_numbers", "multiply32", "32 times 4", "product"),
            "add": ("add", "adds", "added", "adding", "addition", "simple addition", "add_numbers", "sum", "sums", "summed",
                    "total", "totals", "totaled", "totalled", "plus"),
            "subtract": ("subtract", "subtracts", "subtracted", "subtraction", "subt", "minus", "difference", "differences"),
            "divide": ("divide", "divides", "divided by", "dividing", "division", "long division", "divi", "per", "quotient"),
        }.items():
            for name in names:
                with self.subTest(name=name):
                    self.assertEqual(attest.recognise_applied(name), op)

    def test_two_named_operations_are_none(self):
        # Regression: the first in the table won, so "add then multiply" or
        # synonym+applied mixes like "sum then divide" shipped against a text
        # that only attests one operation.
        for said in ("add then multiply", "multiply, then add", "subtract or divide",
                     "sum then divide", "divide then total", "sum then minus", "times, for the total"):
            with self.subTest(said=said):
                self.assertIsNone(attest.recognise_applied(said))
        self.assertEqual(verdict("What is 3 times 4?", "add then multiply"), "not-attested")
        self.assertEqual(verdict("12 divided by 4", "sum then divide"), "not-attested")
        self.assertEqual(attest.recognise_applied("multiply (multiplication)"), "multiply")
        self.assertEqual(attest.recognise_applied("multiply (times)"), "multiply")


class EvidenceTest(unittest.TestCase):
    def test_a_competing_operator_is_seen_however_its_operands_are_written(self):
        # Regression: each of these shipped, the second operation unseen.
        for text, applied, other in (
            ("What is 3x4 plus 2?", "add", "multiply"),
            ("What is 3X4 plus 2?", "add", "multiply"),
            ("What is 10x4 plus 2?", "add", "multiply"),
            ("What is 3x 4 plus 2?", "add", "multiply"),
            ("What is 3 x4 plus 2?", "add", "multiply"),
            ("What is (3+4)x2?", "add", "multiply"),
            ("What is (3 + 4) / 2?", "add", "divide"),
            ("What is (3+4)/(2+1)?", "add", "divide"),
            ("What is ((3 + 4)) / 2?", "add", "divide"),
            ("What is [3 + 4]*2?", "add", "multiply"),
            ("What is (8-2)*3?", "subtract", "multiply"),
            ("What is 2*(3+4)?", "add", "multiply"),
            ("What is 10*-4 plus 1?", "add", "multiply"),
            ("What is 50%*8 plus 1?", "add", "multiply"),
            ("What is 3*.5 plus 1?", "add", "multiply"),
            ("What is $10 - $4, times 2?", "multiply", "subtract"),
            ("What is $10 - $-4, times 2?", "multiply", "subtract"),
            ("What is 8/-(2) plus 1?", "add", "divide"),
            ("What is 8 / - (2) plus 1?", "add", "divide"),
            ("What is 10 * -($4) plus 1?", "add", "multiply"),
            ("What is $10 – $4, times 2?", "multiply", "subtract"),
            ("What is 3 plus 4＊2?", "add", "multiply"),
            ("What is 3 plus 4 ／ 2?", "add", "divide"),
            ("What is 3 times 4 － 2?", "multiply", "subtract"),
        ):
            with self.subTest(text=text):
                self.assertEqual(attested(text), sorted((applied, other)))
                self.assertEqual(verdict(text, applied), "attested-but-ambiguous")

    def test_the_operator_alone_attests_its_own_operation(self):
        for text, op in (("What is 3x4?", "multiply"), ("What is 3 x 4?", "multiply"), ("What is 3*4?", "multiply"),
                         ("What is thirty * two?", "multiply"), ("What is 3 × 4?", "multiply"), ("What is 3+4?", "add"),
                         ("What is 3＋4?", "add"), ("What is 9-4?", "subtract"), ("What is 9 – 4?", "subtract"),
                         ("What is 9 − 4?", "subtract"), ("What is 9/3?", "divide"), ("What is 9 ÷ 3?", "divide")):
            with self.subTest(text=text):
                self.assertEqual(verdict(text, op), "attested")

    def test_prose_marks_are_still_not_operators(self):
        for text in ("a well-known lobster", "a claw - a big one", "the claw (left) - (right)", "**3** claws", "**bold** words",
                     "and/or", "see https://example.com/a/b", "send it to 0x12ab", "0X12", "a (0x12) b", "a 3xl shirt",
                     "a 3x-large shirt", "the matrix", "claw) / (tail"):
            with self.subTest(text=text):
                self.assertEqual(attested(text), [])
        self.assertEqual(verdict("A 3x-large shirt costs $10 plus $4 shipping", "add"), "attested")

    def test_divide_is_a_cue_like_the_other_three_verbs(self):
        # Regression: "multiply", "add" and "subtract" were cues, "divide" was not.
        self.assertEqual(verdict("Divide 12 by 4", "divide"), "attested")
        self.assertEqual(verdict("Divide 12 by 4, then add 3", "add"), "attested-but-ambiguous")

    def test_a_wrapped_phrase_reads_like_one_on_one_line(self):
        for gap in (" ", "  ", "\n", "\r\n", "\t", " \n ", " "):
            with self.subTest(gap=gap):
                # a missed cue shipped the wrong answer ...
                self.assertEqual(verdict(f"12 plus 4, shared{gap}equally", "add"), "attested-but-ambiguous")
                # ... and a missed "sum of" blocked the right one
                self.assertEqual(verdict(f"What is the sum{gap}of 3 and 4?", "add"), "attested")

    def test_a_long_hostile_text_is_graded_quickly(self):
        for unit in ("1", "1)", "1%)", "5*(", "5 *", "(", ")", "1 ", " ", "0x", "1x", "1-", "of ", "+"):
            text = (unit * paywall.ATTEST_TEXT_LIMIT)[:paywall.ATTEST_TEXT_LIMIT]
            with self.subTest(unit=unit):
                start = time.perf_counter()
                attest.grade(text, "add")
                self.assertLess(time.perf_counter() - start, 2.0)


class ReportTest(unittest.TestCase):
    def test_an_answer_with_no_json_form_is_not_echoed(self):
        # Regression: json.loads reads a buyer's NaN, and echoing it made the
        # paid reply something no strict JSON parser can read.
        for raw in ("NaN", "Infinity", "-Infinity", "1e999", "[1, NaN]", '{"a": Infinity}'):
            for operation in ("add", "unknown operation"):
                with self.subTest(raw=raw, operation=operation):
                    body = {"text": "What is 3 plus 4?", "operation": operation, "answer": json.loads(raw)}
                    report = paywall.grade_request(body)
                    self.assertIsNone(report["answer"])
                    json.dumps(report, allow_nan=False)
                    self.assertEqual(report["verdict"], "attested" if operation == "add" else "not-attested")
        self.assertIsNone(attest.grade("3 plus 4", "add", object())["answer"])

    def test_every_other_answer_is_kept_as_sent(self):
        for answer in (None, "7", "", "７", 7, 7.5, 0, True, False, [7], {"value": 7}):
            with self.subTest(answer=answer):
                got = attest.grade("What is 3 plus 4?", "add", answer)["answer"]
                self.assertEqual(got, answer)
                self.assertIs(type(got), type(answer))

    def test_the_report_keeps_its_shape(self):
        keys = {"applied_operation", "applied_raw", "answer", "attested", "ambiguous", "attested_operations", "verdict"}
        for operation in (" Add ", "unknown"):
            report = attest.grade("What is 3 plus 4?", operation, "7")
            self.assertEqual(set(report), keys)
            self.assertEqual(report["applied_raw"], operation)
        self.assertEqual(attest.grade("What is 3 plus 4?", "add", "7"), {
            "applied_operation": "add", "applied_raw": "add", "answer": "7", "attested": True, "ambiguous": False,
            "attested_operations": {"add": ["phrase 'plus' near 'What is 3 plus 4?'"]}, "verdict": "attested"})


class CorpusTest(unittest.TestCase):
    def test_the_measured_verdicts_have_not_moved(self):
        # Every frame, not only the ones that ship: what is sold as measured
        # on 23 frames is what was measured.
        ambiguous = {"f03", "f06", "f08", "f10", "f15", "f17"}
        ships = {"f01", "f07", "f14", "f18", "f20", "f22"}
        frames = json.loads(CORPUS.read_text(encoding="utf-8"))
        self.assertEqual(len(frames), paywall.ATTEST_FRAME_COUNT)
        for frame in frames:
            with self.subTest(frame=frame["id"]):
                want = ("attested" if frame["id"] in ships else
                        "attested-but-ambiguous" if frame["id"] in ambiguous else "not-attested")
                self.assertEqual(verdict(frame["text"], frame["op"] if frame["op"] != "-" else "add"), want)


if __name__ == "__main__":
    unittest.main()


class TestNonStringApplied(unittest.TestCase):
    def test_non_string_operation_returns_none(self):
        self.assertIsNone(attest.recognise_applied(None))
        self.assertIsNone(attest.recognise_applied(42))
