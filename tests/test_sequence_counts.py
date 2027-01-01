"""Explicit held-out schedules on invented dates and deterministic score triples."""

from __future__ import annotations

import json
import unittest
from copy import deepcopy
from itertools import permutations
from unittest.mock import patch

from solver.referee import PERSONAS
from tools import sequence_counts as counts

_DAYS = ("2001-05-03", "2001-05-01", "2001-05-04", "2001-05-05", "2001-05-02")
_OUTCOMES = (
    ([5, 6, 5], [8, 8, 8]),
    ([6, 7, 3], [8, 8, 8]),
    ([5, 6, 5], [8, 8, 8]),  # A different choice with the same scores.
    ([0, 6, 1], [3, 8, 7]),  # Two early stops and six untried entries.
    ([7, 5, 4], [8, 8, 8]),
    ([4, 7, 6], [7, 8, 8]),  # Same total distance as the preceding triple.
)


def _board(day, choice):
    scores, attempts = _OUTCOMES[choice]
    return {
        "day": day,
        "choice": f"{choice:064x}",
        "scores": scores.copy(),
        "attempts": attempts.copy(),
        "ignored": "optional trace",
    }


def _pick(test, train):
    # Depend on position, the held-out date, and each prior training date.
    return (test + len(train) ** 2 + sum(i * (v + 1) for i, v in enumerate(train, 2))) % len(_OUTCOMES)


def _fixture(days, depth, pick=_pick):
    layers, boards, seen = [], [], {}
    for length in range(1, depth + 2):
        layer = []
        for sequence in permutations(range(len(days)), length):
            test = sequence[-1]
            key = days[test], pick(test, sequence[:-1])
            if key not in seen:
                seen[key] = len(boards)
                boards.append(_board(*key))
            layer.append(seen[key])
        layers.append(layer)
    return layers, boards


def _expected(schedules, k, readers):
    """Directly score actual test sequences, with no indexing or prefix weights."""
    changed = closer = tied = worse = joint = 0
    hits, skipped, loss = [], 0, 0

    def cost(choice):
        scores = _OUTCOMES[choice][0]
        return sum(min(abs(scores[i] - 5), abs(scores[i] - 6)) for i in readers)

    for sequence in schedules:
        choice = sequence[k]
        scores, attempts = _OUTCOMES[choice]
        hits.extend(scores[i] for i in readers)
        skipped += sum(8 - attempts[i] for i in readers)
        after = cost(choice)
        loss += after
        joint += after == 0
        if k:
            before = cost(sequence[k - 1])
            changed += sequence[k - 1] != choice
            closer += after < before
            tied += after == before
            worse += after > before
    return {
        "updates": k,
        "schedules": len(schedules),
        "reader_cases": len(hits),
        "distance_sum": loss,
        "distance": loss / len(hits),
        "joint": joint,
        "below": sum(v < 5 for v in hits),
        "in_band": sum(v in (5, 6) for v in hits),
        "above": sum(v > 6 for v in hits),
        "skipped": skipped,
        "changed": changed,
        "closer": closer,
        "tied": tied,
        "worse": worse,
    }


class SequenceCountsTests(unittest.TestCase):
    def test_every_held_out_transition_matches_direct_scoring_without_rank_calculations(self):
        for size, depth in [(1, 0), (4, 1), (4, 3), (5, 3), (5, 4)]:
            with self.subTest(size=size, updates=depth):
                days = _DAYS[:size]
                layers, boards = _fixture(days, depth)
                original = deepcopy((layers, boards))
                result = counts.summarize(days, layers, boards)
                self.assertEqual((layers, boards), original)
                selected = {day: [] for day in days}
                for train in permutations(range(size), depth):
                    for test, day in enumerate(days):
                        if test not in train:
                            selected[day].append([_pick(test, train[:k]) for k in range(depth + 1)])
                schedules = [row for group in selected.values() for row in group]
                self.assertEqual(result["schedules"], len(schedules))
                for k in range(depth + 1):
                    self.assertEqual(result["overall"][k], _expected(schedules, k, range(3)))
                    for day in days:
                        self.assertEqual(result["dates"][day][k], _expected(selected[day], k, range(3)))
                    for i, who in enumerate(PERSONAS):
                        self.assertEqual(result["readers"][who][k], _expected(schedules, k, [i]))

    def test_order_can_change_choice_scores_or_joint_success_separately(self):
        def pick(test, training):
            if len(training) < 2:
                return 0
            # Date 0 changes only the choice. Date 1 changes the scores
            # with no change in joint success. Date 2 changes all three.
            variants = [(0, 2), (4, 5), (0, 3), (0, 0)]
            return variants[test][int(training[0] > training[1])]

        days = _DAYS[:4]
        result = counts.summarize(days, *_fixture(days, 2, pick))
        self.assertEqual((result["schedules"], result["scored_positions"]), (24, 72))
        self.assertEqual(result["prefix_positions"], 4 + 12 + 24)
        self.assertEqual(
            result["order_effect"],
            {
                "groups": 12,
                "orders_per_group": 2,
                "choice_changed": 9,
                "scores_changed": 6,
                "joint_changed": 3,
                "mean_range": 0.75,
                "max_range": 3,
            },
        )
        zero, one, two = result["overall"]
        self.assertEqual((zero["changed"], zero["tied"]), (0, 0))
        self.assertEqual((one["changed"], one["tied"]), (0, 24))
        self.assertEqual((two["changed"], two["tied"], two["worse"], two["skipped"]), (12, 15, 9, 21))
        self.assertEqual(result["readers"][PERSONAS[0]][2]["changed"], 12)

    def test_same_dimensions_as_registered_schedule_using_only_synthetic_outcomes(self):
        days = [f"2002-03-{i:02d}" for i in range(1, 11)]
        # At every depth, an odd last training index adds one word of mean
        # distance. Starting from zero, exactly half the schedules worsen.
        # Two different adjacent dates have opposite parity in 5/9 of cases.
        layers, boards = _fixture(days, 5, lambda _, train: train[-1] % 2 if train else 0)
        result = counts.summarize(days, layers, boards)
        self.assertEqual(result["schedules"], 151_200)
        self.assertEqual(result["scored_positions"], 907_200)
        self.assertEqual(result["prefix_positions"], 187_300)
        self.assertEqual(result["order_effect"]["groups"], 1_260)
        self.assertEqual(result["order_effect"]["orders_per_group"], 120)
        # Each held-out date leaves exactly one training set whose five
        # indices all have the same parity. Only these ten groups are fixed.
        for key in ("choice_changed", "scores_changed", "joint_changed"):
            self.assertEqual(result["order_effect"][key], 1_250)
        self.assertEqual(result["order_effect"]["mean_range"], 1_250 / 1_260)
        self.assertEqual(result["order_effect"]["max_range"], 1)
        for k, overall in enumerate(result["overall"]):
            self.assertEqual(overall["schedules"], 151_200)
            self.assertEqual(overall["reader_cases"], 453_600)
            self.assertEqual(overall["joint"], 75_600 if k else 151_200)
            self.assertEqual(overall["distance"], 0.5 if k else 0)
            transitions = tuple(overall[key] for key in ("changed", "closer", "tied", "worse"))
            expected = [(0, 0, 0, 0), (75_600, 0, 75_600, 75_600), (84_000, 42_000, 67_200, 42_000)]
            self.assertEqual(transitions, expected[min(k, 2)])
            for day in days:
                self.assertEqual(result["dates"][day][k]["schedules"], 15_120)

    def test_matching_grand_total_does_not_hide_a_mismatched_transition(self):
        original = counts._prefix_counts

        def altered(*args):
            result = original(*args)
            left, right = list(result[-1])[:2]
            result[-1][left] -= 1
            result[-1][right] += 1
            return result

        with (
            patch.object(counts, "_prefix_counts", side_effect=altered),
            self.assertRaisesRegex(ValueError, "explicit schedule"),
        ):
            counts.summarize(_DAYS, *_fixture(_DAYS, 2))

    def test_reject_malformed_layers_and_invalid_board_assignments(self):
        days = _DAYS[:3]
        layers, boards = _fixture(days, 2)
        for invalid in [(), days[:2] + days[:1], ["20010501"], [False], ["2001-02-29"]]:
            with self.subTest(days=invalid), self.assertRaises(ValueError):
                counts.summarize(invalid, layers, boards)
        for invalid in [[], layers + [[]], [layers[0], layers[1][1:]], [None]]:
            with self.subTest(layers=invalid), self.assertRaises(ValueError):
                counts.summarize(days, invalid, boards)
        for index in [None, -1, 1.5, False, len(boards), layers[0][1]]:
            bad = deepcopy(layers)
            bad[0][0] = index
            with self.subTest(index=index), self.assertRaises(ValueError):
                counts.summarize(days, bad, boards)
        for changes in [
            {"day": "2001-06-01"},
            {"choice": "a" * 63},
            {"choice": "p" * 64},
            {"scores": [5, False, 5]},
            {"scores": [1, 2]},
            {"attempts": None},
            {"attempts": [7, 7, 7]},
            {"scores": [0, 0, 0], "attempts": [8, 8, 8]},
        ]:
            bad = [{**boards[0], **changes}, *boards[1:]]
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                counts.summarize(days, layers, bad)
        with self.assertRaisesRegex(ValueError, "inconsistent results"):
            counts.summarize(days, layers, boards + [{**boards[0], "scores": [8, 8, 8]}])

    def test_markdown_preserves_adverse_steps_signs_and_ties(self):
        for choices, sign in [
            ((0, 3, 1), "+1.000000"),
            ((1, 3, 0), "-1.000000"),
            ((0, 3, 0), "0.000000"),
        ]:
            days = _DAYS[:3]
            layers, boards = _fixture(days, 2, lambda _, train, picks=choices: picks[len(train)])
            result = counts.summarize(days, layers, boards)
            report = dict(
                result,
                actual_plays=3 * len(boards),
                actual_attempts=sum(sum(row["attempts"]) for row in boards),
                distinct_boards=len(boards),
                table_digest="d" * 64,
            )
            article = counts.markdown(report)
            self.assertIn(sign, article.split("\n\n")[1])
            self.assertIn("| 1 | 3.000000 |", article)
            self.assertIn("Current affairs", article)
            self.assertIn("sequence_table.jsonl.gz", article)
            self.assertIn("tools.sequence_study --check --replay", article)
            self.assertEqual(counts.markdown(json.loads(json.dumps(report, sort_keys=True))), article)
