"""Verify the extra order check independently of the scoring and board engines."""

import itertools
import json
import math
import unittest
from hashlib import sha256

from tools.order_bounds import _board, classify, recount


def reader(scores, actual=None):
    counts = [0] * 9
    for score in scores:
        counts[score] += 40320 // len(scores)
    return [scores[0] if actual is None else actual, 0, counts, [], []]


class BoundsTests(unittest.TestCase):
    def test_all_relative_outcomes_match_enumerated_cross_products(self):
        labels = {
            (-1,): "always_learning",
            (-1, 0): "learning_or_tie",
            (0,): "tie",
            (0, 1): "fixed_or_tie",
            (1,): "always_fixed",
            (-1, 1): "either",
            (-1, 0, 1): "either",
        }
        # Include disconnected supports. Orders may skip the target entirely.
        cases = [s for n in range(1, 5) for s in itertools.combinations(range(4), n)]
        for a, b in itertools.product(cases, repeat=2):
            actual = tuple(sorted({(x > y) - (x < y) for x, y in itertools.product(a, b)}))
            self.assertEqual(classify((min(a), max(a)), (min(b), max(b))), labels[actual])
        self.assertEqual(classify((0, 5), (0, 5), True), "tie")

    def test_too_easy_is_outside_the_target_and_a_missing_bin_is_not_attainable(self):
        interval, data = _board([reader([4, 7]), reader([3, 5, 8]), reader([6, 8])])
        self.assertEqual(interval, (1, 5))
        self.assertEqual(data["joint_possible"], 0)
        self.assertEqual(data["actual_distance_sum"], 3)
        self.assertEqual(data["uniform_distance_sum"], 40320 * 2 + 26880 * 2)

    def test_unreachable_result_and_wrong_histogram_mass_fail(self):
        for broken in [reader([3], 5), [4, 0, [1] * 9, [], []]]:
            with self.assertRaisesRegex(ValueError, "unreachable"):
                _board([reader([8]), broken, reader([5])])

    def test_same_choices_have_same_order_and_are_counted_once_per_appearance(self):
        first = [reader([5, 4]), reader([6]), reader([6])]
        second = [reader([4]), reader([5]), reader([6])]
        boards = [["day", str(i), "", [], [], items] for i, items in enumerate((first, second))]
        raw = json.dumps([1, "", [[0, 0], [0, 1], [1, 0], [1, 1]], boards]).encode()
        n = math.factorial(8)
        expected = {
            "actual_distance_sum": 2,
            "uniform_distance_sum": 3 * n,
            "actual_joint": 2,
            "joint_possible": 2,
            "uniform_joint_numerator": n**3,
            "uniform_joint_denominator": 4 * n**3,
        }
        report = {
            "table_digest": sha256(raw).hexdigest(),
            "trials": 1,
            "pairs": 4,
            "distinct_boards": 2,
            "overall": {"learning": expected, "fixed": expected},
        }
        summary = recount([raw], report)
        self.assertEqual(summary["identical"], 2)
        self.assertEqual(summary["classes"]["tie"], 2)
        self.assertEqual(summary["classes"]["learning_or_tie"], 1)
        self.assertEqual(summary["classes"]["fixed_or_tie"], 1)
        with self.assertRaisesRegex(ValueError, "practice table"):
            recount([raw + b" "], report)
        expected["actual_joint"] = 1
        with self.assertRaisesRegex(ValueError, "Direct sums"):
            recount([raw], report)
