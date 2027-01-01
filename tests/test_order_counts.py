"""Independent exact counts on invented eight-slot chains and constant scores."""

from __future__ import annotations

import json
import unittest
from copy import deepcopy
from fractions import Fraction
from itertools import permutations
from math import factorial, prod

from solver.referee import PERSONAS
from tools.order_counts import Summary, markdown, validate_board

_TOTAL = factorial(8)
_DAY = "2001-01-08"
_NEXT = "2001-01-09"


def _one_bin(value):
    return [_TOTAL if i == value else 0 for i in range(9)]


def _constant(*hits):
    # Every slot is always right or always wrong. At most two misses are
    # available, so no reader can hit the consecutive miss limit.
    return [[n, n, _one_bin(n), [0] * 9, _one_bin(8)] for n in hits]


def _all_miss():
    return [[0, 0, _one_bin(0), _one_bin(0), _one_bin(limit)] for limit in (3, 4, 6)]


def _enumerate(limit, first, last, actual):
    """A later hit is possible only when the preceding chain link was solved."""
    scores, stops, attempts = ([0] * 9 for _ in range(3))
    distance = in_range = gave_up = early = untried = 0
    for order in permutations(range(8)):
        hits, misses, tried = set(), 0, 0
        for slot in order:
            tried += 1
            if slot < first or (slot < last and slot - 1 in hits):
                hits.add(slot)
                misses = 0
            else:
                misses += 1
                if misses == limit:
                    break
        solved = len(hits)
        scores[solved] += 1
        stops[solved] += misses == limit
        attempts[tried] += 1
        # Independent sums over actual orders, including every untried suffix.
        distance += min(abs(solved - 5), abs(solved - 6))
        in_range += solved in (5, 6)
        gave_up += misses == limit
        early += tried < 8
        untried += 8 - tried
    return [actual, first, scores, stops, attempts], (distance, in_range, gave_up, early, untried)


class OrderCountsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.five, cls.five_counts = _enumerate(3, 5, 5, 5)
        # Slots 0..3 always work. Slots 4, 5 and 6 need the previous one.
        # The order 0,1,2,3,5,4,6,7 gets five. Playing 0..7 gets seven.
        cls.chain, cls.measured = [], []
        for limit in (3, 4, 6):
            row, counts = _enumerate(limit, 4, 7, 5)
            cls.chain.append(row)
            cls.measured.append(counts)

    def test_all_permutations_agree_with_reference_means_and_products(self):
        summary = Summary()
        summary.add(_DAY, self.chain, _constant(8, 8, 8))
        report = summary.report()
        self.assertEqual(report["orders_per_reader"], _TOTAL)
        overall = report["overall"]
        self.assertEqual(report["dates"][_DAY], overall)
        self.assertEqual(overall["reader_cases"], 3)
        learned = overall["learning"]
        self.assertEqual(learned["actual_joint"], 1)
        self.assertEqual(learned["joint_possible"], 1)
        self.assertEqual(learned["actual_in_band"], 3)
        self.assertEqual(learned["actual_distance_sum"], 0)
        self.assertEqual(learned["actual_histogram"], [0, 0, 0, 0, 0, 3, 0, 0, 0])
        self.assertEqual(learned["order_dependent"], 3)
        self.assertEqual(learned["first_wave"], 12)
        self.assertEqual(learned["crossing_hits"], 9)
        self.assertEqual(learned["ceiling_hits"], 21)
        self.assertEqual(learned["actual_hits"], 15)
        self.assertEqual(learned["gap_to_max"], 6)
        self.assertEqual(overall["actual_delta"], -2)
        self.assertEqual(overall["fixed"]["high"], 3)
        joint = prod(Fraction(row[1], _TOTAL) for row in self.measured)
        self.assertEqual(learned["uniform_joint_rate"], float(joint))
        self.assertEqual(learned["uniform_joint_numerator"], prod(row[1] for row in self.measured))
        self.assertEqual(learned["uniform_joint_denominator"], _TOTAL**3)
        mean = Fraction(sum(row[0] for row in self.measured), 3 * _TOTAL)
        self.assertEqual(learned["uniform_distance"], float(mean))
        self.assertEqual(overall["uniform_delta"], float(mean - 2))
        for who, row, measured in zip(PERSONAS, self.chain, self.measured, strict=True):
            part = report["readers"][who]["learning"]
            distance, target, stops, early, skipped = measured
            self.assertEqual(part["score_histogram"], row[2])
            self.assertEqual(part["stop_histogram"], row[3])
            self.assertEqual(part["attempt_histogram"], row[4])
            self.assertEqual(part["uniform_distance"], distance / _TOTAL)
            self.assertEqual(part["uniform_joint_rate"], target / _TOTAL)
            self.assertEqual(part["uniform_stop_rate"], stops / _TOTAL)
            self.assertEqual(part["uniform_early_stop_rate"], early / _TOTAL)
            self.assertEqual(part["uniform_untried"], skipped / _TOTAL)

    def test_joint_probability_averages_board_products_not_marginal_rates(self):
        summary = Summary()
        a, b, both = _constant(6, 8, 6), _constant(8, 6, 6), _constant(6, 6, 6)
        summary.add(_NEXT, a, both)
        summary.add(_DAY, b, both)
        # Every reader can reach the target on at least one board. They
        # cannot do so together on either of the two learning boards.
        self.assertEqual(summary.report()["overall"]["learning"]["uniform_joint_rate"], 0)
        summary.add(_DAY, both, both)
        report = summary.report()
        self.assertEqual(list(report["dates"]), [_DAY, _NEXT])
        self.assertEqual(report["pairs"], 3)
        self.assertEqual(report["dates"][_DAY]["pairs"], 2)
        self.assertEqual(report["dates"][_DAY]["learning"]["uniform_joint_rate"], 0.5)
        learned = report["overall"]["learning"]
        self.assertEqual(learned["joint_possible"], 1)
        self.assertEqual(learned["actual_joint"], 1)
        self.assertEqual(learned["uniform_joint_rate"], 1 / 3)
        self.assertEqual(learned["every_order"], 7)
        self.assertEqual(learned["no_order"], 2)
        self.assertEqual(learned["high"], 2)
        self.assertEqual(report["overall"]["actual_delta"], 4 / 9)
        self.assertEqual(report["overall"]["uniform_delta"], 4 / 9)
        self.assertEqual(report["overall"]["fixed"]["every_order"], 9)

    def test_stopping_on_the_last_slot_has_no_untried_suffix(self):
        summary = Summary()
        sports = [self.five, *_constant(6, 6)]
        summary.add(_DAY, sports, _all_miss())
        report = summary.report()
        actual = report["readers"][PERSONAS[0]]["learning"]
        final_stops = factorial(5) * factorial(3)
        self.assertEqual(actual["stop_histogram"][5], final_stops)
        self.assertEqual(actual["stop_histogram"][0], final_stops)
        self.assertEqual(actual["uniform_untried_sum"], self.five_counts[-1])
        self.assertAlmostEqual(
            actual["uniform_stop_rate"] - actual["uniform_early_stop_rate"], final_stops / _TOTAL
        )
        misses = report["overall"]["fixed"]
        self.assertEqual(misses["uniform_stop_rate"], 1)
        self.assertEqual(misses["uniform_early_stop_rate"], 1)
        self.assertEqual(misses["uniform_untried"], 5 + 4 + 2)
        self.assertEqual(misses["uniform_mean_untried"], 11 / 3)
        self.assertEqual(misses["low"], 3)
        self.assertEqual(misses["no_order"], 3)

    def test_reject_malformed_rows_and_inconsistent_histograms(self):
        good = _constant(6, 6, 6)
        validate_board(good)
        for board in [None, (), [], good[0], good[:-1], [None, *good[1:]]]:
            with self.subTest(board=board), self.assertRaises(ValueError):
                validate_board(board)
        for field, value in [
            (0, False),
            (0, 5),
            (1, 7),
            (1, 1.5),
            (2, None),
            (2, [0] * 8),
            (2, [0] * 9),
            (2, [False, *_one_bin(6)[1:]]),
            (3, [-1, 1] + [0] * 7),
            (3, _one_bin(6)),
            (4, _one_bin(7)),
            (4, _one_bin(8) + [0]),
        ]:
            board = deepcopy(good)
            board[0][field] = value
            with self.subTest(field=field, value=value), self.assertRaises(ValueError):
                validate_board(board)
        perfect = _constant(8, 8, 8)
        perfect[0][1] = 7
        with self.assertRaisesRegex(ValueError, "perfect"):
            validate_board(perfect)

    def test_reject_impossible_length_assignments_even_when_totals_match(self):
        for length, count, reason in [(3, 120, "Zero"), (4, 1, "suffix"), (4, 24, "length")]:
            board = [deepcopy(self.five), *_constant(7, 7)]
            attempts = board[0][4]
            attempts[length] -= count
            attempts[8] += count
            with self.subTest(length=length, count=count), self.assertRaisesRegex(ValueError, reason):
                validate_board(board)
        board = [deepcopy(self.five), *_constant(7, 7)]
        board[0][3][1] -= 1
        with self.assertRaisesRegex(ValueError, "finish"):
            validate_board(board)

    def test_invalid_pair_is_atomic_and_snapshots_are_independent(self):
        summary = Summary()
        with self.assertRaises(ValueError):
            summary.report()
        fixed = _constant(7, 7, 7)
        summary.add(_DAY, fixed, fixed)
        previous = summary.report()
        for day in [None, "20010108", 1, "yesterday", "2001-02-29"]:
            with self.subTest(day=day), self.assertRaises(ValueError):
                summary.add(day, fixed, fixed)
        with self.assertRaises(ValueError):
            summary.add(_NEXT, fixed, [])
        self.assertEqual(summary.report(), previous)
        fixed[0][2][7] = 0
        previous["overall"]["learning"]["score_histogram"][7] = 0
        self.assertEqual(summary.report()["overall"]["learning"]["score_histogram"][7], 3 * _TOTAL)

    def test_markdown_handles_both_directions_and_ties(self):
        target, over = _constant(6, 6, 6), _constant(8, 8, 8)
        for learning, fixed, word in [
            (target, over, "closer"),
            (over, target, "farther"),
            (target, target, "tied"),
        ]:
            with self.subTest(word=word):
                summary = Summary()
                summary.add(_DAY, learning, fixed)
                report = dict(
                    summary.report(),
                    trials=1,
                    distinct_boards=1 if learning == fixed else 2,
                    digest="a" * 64,
                )
                result = markdown(report)
                self.assertIn(word, result.split("\n\n")[1])
                self.assertIn(_DAY, result)
                self.assertIn("40,320", result)
                self.assertIn("order_plan.md", result)
                self.assertIn("tools.order_study --check --replay", result)
                self.assertEqual(markdown(json.loads(json.dumps(report, sort_keys=True))), result)

    def test_opposite_directions_survive_rounding_and_rendering(self):
        # The usual five-hit chain beats a fixed board costing one word
        # across three readers. Under equal orders, the first dependent
        # slot comes too early half the time for each reader.
        summary = Summary()
        summary.add(_DAY, self.chain, _constant(6, 6, 7))
        report = dict(summary.report(), trials=1, distinct_boards=2, digest="b" * 64)
        self.assertEqual(report["overall"]["actual_delta"], -1 / 3)
        self.assertGreater(report["overall"]["uniform_delta"], 0)
        result = markdown(report)
        first = result.split("\n\n")[1]
        self.assertIn("closer", first)
        self.assertIn("farther", first)
        self.assertIn("-0.33333", result)
        self.assertIn(f"{report['overall']['uniform_delta']:+.5f}", result)
