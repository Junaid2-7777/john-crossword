"""Synthetic rate pools and board choices. No article, model or run storage access."""

import unittest
from collections import defaultdict
from copy import deepcopy
from fractions import Fraction
from itertools import product

from creator import policy
from creator.validation import LIMITS
from engine import stop_counts
from engine import transfer_counts as counts
from solver.referee import PERSONAS

DATES = ("2000-01-01", "2000-01-02")
BOARDS = {
    "a": ([4, 7, 5], 24, 0, 0),
    "b": ([5, 6, 5], 24, 1, 0),  # Sports reader reaches the miss limit on slot eight.
    "c": ([4, 5, 6], 23, 1, 1),
    "d": ([6, 5, 7], 24, 0, 0),
    "e": ([0, 0, 0], 13, 3, 3),
}


def _row(day, offset, ids):
    picks = {arm: letter * 64 for arm, letter in zip(counts.ARMS, ids, strict=True)}
    boards = {}
    for key in picks.values():
        scores, attempts, gave_up, early = BOARDS[key[0]]
        boards[key] = {
            "scores": scores.copy(),
            "attempts": attempts,
            "gave_up": gave_up,
            "early": early,
            "trace": key,
        }
    return {"date": day, "offset": offset, "picks": picks, "boards": boards}


def _sample():
    return [
        _row(DATES[0], 0, "aacb"),
        _row(DATES[0], 1, "acbb"),
        _row(DATES[1], 0, "cbcd"),
        _row(DATES[1], 1, "cccc"),
    ]


def _training(deltas):
    state = policy.initial_state()
    state["round"] = 5
    for key, (hits, misses) in zip(policy.CELLS, deltas, strict=True):
        state["counts"][key][0] += hits
        state["counts"][key][1] += misses
    return state


class TransferCountsTests(unittest.TestCase):
    def test_ratios_use_only_real_hits_and_preserve_each_evidence_weight(self):
        observations = [(13, 2), (5, 12), (23, 4), (7, 19), (0, 0)]
        frozen = _training(observations)
        before = deepcopy(frozen)
        initial = policy.initial_state()
        states = counts.states(frozen)
        self.assertEqual(tuple(states), ("fixed", "overall", "access", "groups"))
        self.assertEqual(states["fixed"], initial)
        self.assertEqual(states["groups"], before)
        for arm in ("overall", "access"):
            self.assertEqual(states[arm]["round"], 5)
            policy.rates(states[arm])
            for i, key in enumerate(policy.CELLS):
                pool = (
                    observations if arm == "overall" else observations[:2] if i < 2 else observations[2:]
                )
                share = Fraction(sum(h for h, _ in pool), sum(map(sum, pool)))
                a, b = initial["counts"][key]
                n = sum(observations[i])
                pair = states[arm]["counts"][key]
                self.assertTrue(all(type(v) is int for v in pair))
                self.assertEqual(Fraction(pair[0], sum(pair)), (a + n * share) / (a + b + n))
                if n == 0:
                    self.assertEqual(pair, [a, b])
        states["groups"]["counts"]["full_direct"][0] += 1
        states["access"]["counts"]["headline_partial"][0] += 1
        self.assertEqual(frozen, before)
        self.assertEqual(states["fixed"], initial)
        self.assertEqual(states["overall"]["counts"]["headline_partial"], [3, 3])

    def test_empty_pool_keeps_priors_and_single_active_cell_recovers_its_rate(self):
        frozen = _training([(0, 0), (0, 0), (0, 0), (32, 39), (0, 0)])
        strategies = counts.states(frozen)
        for arm in ("overall", "access"):
            self.assertEqual(policy.rates(strategies[arm]), policy.rates(frozen))
            for key in ("full_direct", "full_indirect"):
                self.assertEqual(strategies[arm]["counts"][key], frozen["counts"][key])

    def test_invalid_checkpoints_are_rejected(self):
        initial = policy.initial_state()
        malformed = {"round": 5, "counts": {}}
        cases = [None, initial, malformed, {**initial, "round": 6}, {**initial, "round": 5.0}]
        for pair in ([4, 2], [6, 0], [5, True], [5, 122], [1], [6.0, 1]):
            state = policy.initial_state()
            state["round"] = 5
            state["counts"]["full_direct"] = pair
            cases.append(state)
        bad = _training([(1, 0)] * 5)
        bad["counts"]["headline_partial"][1] = 2
        for value in [*cases, bad]:
            with self.subTest(value=value), self.assertRaises(ValueError):
                counts.states(value)

    def test_counts_shared_executions_and_signed_group_differences(self):
        rows = _sample()
        original = deepcopy(rows)
        summary = counts.summarize(rows, days=DATES, trials=2)
        self.assertEqual(rows, original)
        overall = summary["overall"]
        self.assertEqual(
            (overall["pairs"], overall["actual_plays"], overall["actual_attempts"]), (4, 30, 236)
        )
        self.assertEqual(
            overall["arms"]["groups"],
            {
                "plays": 12,
                "unique_puzzles": 3,
                "mean_distance": 2 / 12,
                "joint": 2,
                "in_band": 10,
                "above": 1,
                "below": 1,
                "skipped": 1,
                "early": 1,
                "gave_up": 3,
            },
        )
        self.assertEqual(
            overall["contrasts"],
            {
                "fixed": {
                    "changed": 3,
                    "closer": 2,
                    "tied": 2,
                    "worse": 0,
                    "mean_distance_delta": -4 / 12,
                },
                "overall": {
                    "changed": 3,
                    "closer": 2,
                    "tied": 1,
                    "worse": 1,
                    "mean_distance_delta": -2 / 12,
                },
                "access": {
                    "changed": 2,
                    "closer": 1,
                    "tied": 3,
                    "worse": 0,
                    "mean_distance_delta": -1 / 12,
                },
            },
        )
        first, second = summary["dates"].values()
        self.assertEqual(first["arms"]["groups"]["unique_puzzles"], 1)
        self.assertEqual(first["actual_plays"], 18)
        self.assertEqual(second["actual_plays"], 12)
        self.assertEqual(second["contrasts"]["access"]["tied"], 2)
        self.assertEqual(second["contrasts"]["access"]["changed"], 1)
        self.assertEqual(second["contrasts"]["overall"]["mean_distance_delta"], 1 / 6)
        for part in (overall, first, second):
            for stats in part["arms"].values():
                self.assertEqual(stats["plays"], stats["above"] + stats["below"] + stats["in_band"])

    def test_each_new_date_and_offset_replays_even_an_identical_choice(self):
        rows = [_row(day, i, "eeee") for day in DATES for i in range(2)]
        overall = counts.summarize(rows, days=DATES, trials=2)["overall"]
        self.assertEqual((overall["actual_plays"], overall["actual_attempts"]), (12, 52))
        for stats in overall["arms"].values():
            self.assertEqual(
                (stats["unique_puzzles"], stats["mean_distance"], stats["skipped"]), (2, 5, 44)
            )
            self.assertEqual(stats["gave_up"], 12)

    def test_stop_feasibility_matches_every_possible_hit_miss_sequence(self):
        def outcomes(persona):
            possible = set()
            for hits in product((0, 1), repeat=8):
                solved = streak = n = 0
                for result in hits:
                    n += 1
                    solved += result
                    streak = 0 if result else streak + 1
                    if streak == LIMITS[persona]:
                        break
                possible.add((solved, n, int(streak == LIMITS[persona]), int(n < 8)))
            return possible

        expected = defaultdict(set)
        for trio in product(*map(outcomes, PERSONAS)):
            scores, attempts, stops, early = zip(*trio, strict=True)
            expected[scores].add((sum(attempts), sum(stops), sum(early)))
        for scores in product(range(9), repeat=3):
            self.assertEqual(stop_counts.feasible(scores), expected[scores])

    def test_expected_order_count_and_types_are_mandatory(self):
        rows = _sample()
        for bad in (rows[:-1], rows * 2, rows[::-1], rows[1:] + rows[:1], [rows[0]] * 4, None):
            with self.assertRaises(ValueError):
                counts.summarize(bad, days=DATES, trials=2)
        for days in (DATES[::-1], DATES[:1] * 2, ("2000-02-30",), ("20000101",), (), "x", None):
            with self.assertRaises(ValueError):
                counts.summarize(rows, days=days, trials=2)
        for trials in (0, -1, 2.0, True, None):
            with self.assertRaises(ValueError):
                counts.summarize(rows, days=DATES, trials=trials)
        self.assertEqual(counts.DAYS, ("2026-12-30", "2026-12-31"))
        self.assertEqual(counts.TRIALS, 256)

    def test_resume_rejects_unknown_or_inconsistent_records(self):
        row = _row(DATES[0], 0, "aaaa")
        self.assertIsNone(counts.validate_row(row, DATES[0], 0))
        key = "a" * 64
        board = row["boards"][key]
        cases = [
            None,
            {},
            {**row, "unexpected": 0},
            {**row, "offset": False},
            {**row, "offset": 0.0},
            {**row, "date": DATES[1]},
            {**row, "boards": {}},
            {**row, "boards": {key: board, "c" * 64: board}},
            {**row, "picks": {**row["picks"], "other": key}},
            {**row, "picks": None},
            {**row, "picks": {**row["picks"], "groups": []}},
        ]
        for altered in ("a", "A" * 64, "g" * 64, key + "\n", None):
            cases.append(
                {**row, "picks": dict.fromkeys(counts.ARMS, altered), "boards": {altered: board}}
            )
        for change in (
            {"scores": [4, 7]},
            {"scores": [4, 7, True]},
            {"scores": [-1, 7, 5]},
            {"scores": [4, 9, 5]},
            {"scores": (4, 7, 5)},
            {"trace": None},
            {"trace": "A" * 64},
            {"attempts": 24.0},
            {"attempts": 25},
            {"attempts": 23},
            {"early": False},
            {"gave_up": True},
            {"gave_up": 2},
            {"early": 1},
            {"attempts": 22, "early": 1, "gave_up": 1},
            {"extra": 0},
        ):
            cases.append({**row, "boards": {key: {**board, **change}}})
        for index, bad in enumerate(cases):
            with self.subTest(index=index), self.assertRaises(ValueError):
                counts.validate_row(bad, DATES[0], 0)
